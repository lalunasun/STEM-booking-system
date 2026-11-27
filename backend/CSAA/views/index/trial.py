import datetime
import uuid

from django.db import transaction
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view, authentication_classes

from CSAA import utils
from CSAA.auth.authentication import TokenAuthtication
from CSAA.course_conflicts import selected_slot_conflict, student_slot_conflict
from CSAA.handler import APIResponse
from CSAA.models import AdminTrialSession, Child, Lesson, Order, Tag, Thing, TrialRequest, User
from CSAA.room_permissions import course_allowed_for_date
from CSAA.serializers import TrialRequestSerializer
from CSAA.trial_packages import TRIAL_PACKAGE_TEMPLATES, public_trial_package_templates
from CSAA.views.admin.trial_booking import (
    DAY_CODES,
    SUBJECT_COURSES,
    _existing_start_times,
    _remaining,
    _student_has_conflict,
)


def _normalize(value):
    return str(value or '').strip().lower()


def _category_is(thing, category):
    return _normalize(thing.classification.title if thing.classification else '') == _normalize(category)


def _active_occupancy(thing):
    if not thing.tag or not thing.time or not thing.day:
        return Order.objects.filter(
            thing=thing,
            child__isnull=False,
            status__in=[2, 6],
            trial_package_requests__isnull=True,
        ).count()

    same_room_things = Thing.objects.filter(tag=thing.tag, day=thing.day, time=thing.time)
    return Order.objects.filter(
        thing__in=same_room_things,
        child__isnull=False,
        status__in=[2, 6],
        trial_package_requests__isnull=True,
    ).count()


def _validate_available_slot(thing, expected_category):
    if not _category_is(thing, expected_category):
        return False, f'{expected_category} trial slot does not match the selected category'

    if str(thing.status) == '1':
        return False, f'{thing.title} is closed'

    if thing.tag and thing.tag.seat is not None and _active_occupancy(thing) >= int(thing.tag.seat):
        return False, f'{thing.title} is full'

    return True, ''


def _create_trial_package_order(parent, child, primary_thing):
    return Order.objects.create(
        order_number=str(utils.get_timestamp()),
        user=parent,
        thing=primary_thing,
        count=1,
        num=2,
        child=child,
        amount='98',
        status=1,
        receiver_phone=parent.mobile,
        remark='Trial Package',
    )


def _token_parent(request):
    token = request.META.get('HTTP_TOKEN', '')
    return User.objects.filter(token=token, role='1').first()


@api_view(['GET'])
@authentication_classes([TokenAuthtication])
def templates(request):
    if not _token_parent(request):
        return APIResponse(code=1, msg='Please log in as a parent')
    return APIResponse(code=0, msg='Query successful', data=public_trial_package_templates())


@api_view(['GET'])
@authentication_classes([TokenAuthtication])
def options(request):
    parent = _token_parent(request)
    if not parent:
        return APIResponse(code=1, msg='Please log in as a parent')
    try:
        child = Child.objects.get(id=int(request.GET.get('child_id')), parent=parent)
        duration = int(request.GET.get('duration') or 90)
        start_interval = int(request.GET.get('start_interval') or 30)
    except (Child.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Select a valid student')
    session_date = parse_date(str(request.GET.get('date') or ''))
    subject = str(request.GET.get('subject') or '')
    course_filter = str(request.GET.get('course') or '').strip()
    if not session_date or subject not in SUBJECT_COURSES:
        return APIResponse(code=1, msg='Select a valid subject and date')
    if duration not in (60, 90, 120) or start_interval not in (30, 60):
        return APIResponse(code=1, msg='Select a valid trial duration')
    if course_filter and course_filter not in SUBJECT_COURSES[subject]:
        return APIResponse(code=1, msg='Selected course does not match this trial subject')

    lessons = Lesson.objects.filter(
        thing__title__in=SUBJECT_COURSES[subject],
        thing__day=DAY_CODES[session_date.weekday()],
        thing__status='0',
        thing__tag__isnull=False,
        thing__time__isnull=False,
    ).select_related('thing__tag', 'thing__time').order_by('thing__time__time', 'thing__title')
    data = []
    for lesson in lessons:
        if course_filter and lesson.thing.title != course_filter:
            continue
        if not course_allowed_for_date(lesson.thing.tag_id, lesson.thing.title, session_date):
            continue
        for start in _existing_start_times(lesson, session_date, duration, start_interval):
            end = (
                datetime.datetime.combine(session_date, start)
                + datetime.timedelta(minutes=duration)
            ).time()
            remaining = _remaining(lesson.thing.tag, session_date, start, end)
            conflict = _student_has_conflict(child, session_date, start, end)
            if remaining < 1 or conflict:
                continue
            data.append({
                'option_key': f'existing:{lesson.id}:{start.strftime("%H:%M")}',
                'lesson_id': lesson.id,
                'course': lesson.thing.title,
                'room': lesson.thing.tag.title,
                'start': start.strftime('%H:%M'),
                'end': end.strftime('%H:%M'),
                'remaining': remaining,
            })
    return APIResponse(code=0, msg='Query successful', data=data)


@api_view(['POST'])
@authentication_classes([TokenAuthtication])
@transaction.atomic
def create_package(request):
    parent = _token_parent(request)
    if not parent:
        return APIResponse(code=1, msg='Please log in as a parent')
    try:
        child = Child.objects.get(id=int(request.data.get('child_id')), parent=parent)
    except (Child.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Select a valid student')
    package_type = str(request.data.get('package_type') or '')
    template = TRIAL_PACKAGE_TEMPLATES.get(package_type)
    sessions = request.data.get('sessions')
    if not template or not isinstance(sessions, list) or len(sessions) != len(template['sessions']):
        return APIResponse(code=1, msg='Trial sessions do not match the selected package')

    prepared = []
    for item, spec in zip(sessions, template['sessions']):
        session_date = parse_date(str(item.get('date') or ''))
        subject = str(item.get('subject') or spec['subject'])
        required_course = str(spec.get('course') or '').strip()
        duration = int(spec['duration'])
        start_interval = int(spec.get('start_interval') or 30)
        try:
            lesson = Lesson.objects.select_related('thing__tag', 'thing__time').get(
                id=int(item.get('lesson_id')), thing__status='0',
            )
            start = datetime.time.fromisoformat(str(item.get('start') or '').strip().zfill(5))
        except (Lesson.DoesNotExist, TypeError, ValueError):
            return APIResponse(code=1, msg='Selected trial class does not exist')
        if not session_date or subject not in SUBJECT_COURSES:
            return APIResponse(code=1, msg='Select a valid trial date and subject')
        if lesson.thing.day != DAY_CODES[session_date.weekday()] or lesson.thing.title not in SUBJECT_COURSES[subject]:
            return APIResponse(code=1, msg='Selected class does not match this trial session')
        if required_course and lesson.thing.title.casefold() != required_course.casefold():
            return APIResponse(code=1, msg='Selected class does not match the trial package')
        if start not in _existing_start_times(lesson, session_date, duration, start_interval):
            return APIResponse(code=1, msg='Selected trial start time is not available')
        if not course_allowed_for_date(lesson.thing.tag_id, lesson.thing.title, session_date):
            return APIResponse(code=1, msg='Selected course is not allowed in this room')
        end = (
            datetime.datetime.combine(session_date, start)
            + datetime.timedelta(minutes=duration)
        ).time()
        prepared.append({
            'lesson': lesson,
            'room': lesson.thing.tag,
            'room_id': lesson.thing.tag_id,
            'date': session_date,
            'start': start,
            'end': end,
            'course': lesson.thing.title,
        })

    list(Tag.objects.select_for_update().filter(id__in={item['room'].id for item in prepared}))
    checked = []
    for item in prepared:
        if any(
            previous['date'] == item['date']
            and previous['start'] < item['end']
            and previous['end'] > item['start']
            for previous in checked
        ):
            return APIResponse(code=1, msg='Trial sessions cannot overlap')
        if _remaining(item['room'], item['date'], item['start'], item['end'], checked) < 1:
            return APIResponse(code=1, msg=f'{item["room"].title} is full during this trial session')
        if _student_has_conflict(child, item['date'], item['start'], item['end']):
            return APIResponse(code=1, msg='The student already has another class at this time')
        checked.append(item)

    package_key = uuid.uuid4()
    note = str(request.data.get('parent_note') or '').strip()[:500]
    for index, item in enumerate(prepared, start=1):
        AdminTrialSession.objects.create(
            package_key=package_key,
            session_index=index,
            student=child,
            lesson=item['lesson'],
            room=item['room'],
            course_name=item['course'],
            booking_mode='existing',
            teacher_confirmation_required=False,
            session_date=item['date'],
            starts_at=item['start'],
            ends_at=item['end'],
            note=note,
        )
    return APIResponse(code=0, msg='Trial package submitted', data={
        'package_key': str(package_key),
        'package_type': package_type,
        'student_id': child.id,
    })


@api_view(['POST'])
@authentication_classes([TokenAuthtication])
def create(request):
    data = request.data.copy()
    parent_id = data.get('parent') or data.get('user')
    child_id = data.get('child')
    robotics_id = data.get('robotics_class')
    coding_id = data.get('coding_class')

    if not parent_id or not child_id or not robotics_id or not coding_id:
        return APIResponse(
            code=1,
            msg='Please select one Robotics and one Coding trial',
        )

    try:
        parent = User.objects.get(pk=parent_id, token=request.META.get('HTTP_TOKEN', ''), role='1')
        child = Child.objects.get(pk=child_id, parent=parent)
        robotics_class = Thing.objects.get(pk=robotics_id)
        coding_class = Thing.objects.get(pk=coding_id)
    except (User.DoesNotExist, Child.DoesNotExist, Thing.DoesNotExist):
        return APIResponse(code=1, msg='Trial request data is invalid')

    for thing, category in (
        (robotics_class, 'Robotics'),
        (coding_class, 'Coding'),
    ):
        ok, msg = _validate_available_slot(thing, category)
        if not ok:
            return APIResponse(code=1, msg=msg)

    selected_things = [robotics_class, coding_class]
    conflict = selected_slot_conflict(selected_things)
    if conflict:
        return APIResponse(code=1, msg=conflict)

    for thing in selected_things:
        conflict = student_slot_conflict(child, thing)
        if conflict:
            return APIResponse(code=1, msg=conflict)

    package_order = _create_trial_package_order(parent, child, robotics_class)

    trial_request = TrialRequest.objects.create(
        parent=parent,
        child=child,
        robotics_class=robotics_class,
        coding_class=coding_class,
        math_class=None,
        package_order=package_order,
        parent_note=data.get('parent_note') or '',
        status='pending',
    )
    serializer = TrialRequestSerializer(trial_request)
    return APIResponse(code=0, msg='Trial request submitted', data=serializer.data)
