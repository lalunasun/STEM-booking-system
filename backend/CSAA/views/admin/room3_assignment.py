import datetime

from django.db import transaction
from django.db.models import Q
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view, authentication_classes

from CSAA.auth.authentication import AdminOrTeacherTokenAuthtication, AdminTokenAuthtication
from CSAA.handler import APIResponse
from CSAA.models import (
    DailyStudentAdjustment,
    EnrollmentTeacherAssignment,
    Order,
    RoomSectionTeacherAssignment,
    Tag,
    Time,
)
from CSAA.teacher_assignments import assignment_for_order
from CSAA.views.admin.trial_booking import TRIAL_TEACHERS


ROOM3_SECTIONS = ('Room 3A', 'Room 3B')
DAY_CODES = ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')


def _date_value(raw):
    value = parse_date(str(raw or ''))
    if not value:
        raise ValueError('Effective date must use YYYY-MM-DD')
    return value


def _room3():
    rooms = list(Tag.objects.filter(title__iexact='Room 3'))
    if len(rooms) != 1:
        raise ValueError('Room 3 is not configured uniquely')
    return rooms[0]


def _active_section_teacher(room, day, time, section_label, on_date):
    return RoomSectionTeacherAssignment.objects.filter(
        room=room,
        day=day,
        time=time,
        section_label=section_label,
        effective_from__lte=on_date,
    ).filter(
        Q(effective_to__isnull=True) | Q(effective_to__gte=on_date),
    ).order_by('-effective_from', '-id').first()


def _write_section_teacher(room, day, time, section_label, teacher_name, effective_date, admin, note=''):
    rows = RoomSectionTeacherAssignment.objects.select_for_update().filter(
        room=room,
        day=day,
        time=time,
        section_label=section_label,
    )
    next_row = rows.filter(effective_from__gt=effective_date).order_by('effective_from', 'id').first()
    effective_to = next_row.effective_from - datetime.timedelta(days=1) if next_row else None
    previous = rows.filter(effective_from__lt=effective_date).order_by('-effective_from', '-id').first()
    if previous and (previous.effective_to is None or previous.effective_to >= effective_date):
        previous.effective_to = effective_date - datetime.timedelta(days=1)
        previous.save(update_fields=['effective_to', 'updated_time'])
    row, _ = rows.update_or_create(
        effective_from=effective_date,
        defaults={
            'room': room,
            'day': day,
            'time': time,
            'section_label': section_label,
            'teacher_name': teacher_name,
            'effective_to': effective_to,
            'note': note,
            'updated_by': admin,
        },
    )
    return row


def _write_enrollment_assignment(order, section_label, teacher_name, effective_date, admin, note=''):
    rows = EnrollmentTeacherAssignment.objects.select_for_update().filter(order=order)
    next_row = rows.filter(effective_from__gt=effective_date).order_by('effective_from', 'id').first()
    effective_to = next_row.effective_from - datetime.timedelta(days=1) if next_row else None
    previous = rows.filter(effective_from__lt=effective_date).order_by('-effective_from', '-id').first()
    if previous and (previous.effective_to is None or previous.effective_to >= effective_date):
        previous.effective_to = effective_date - datetime.timedelta(days=1)
        previous.save(update_fields=['effective_to', 'updated_time'])
    row, _ = rows.update_or_create(
        effective_from=effective_date,
        defaults={
            'order': order,
            'teacher_name': teacher_name,
            'section_label': section_label,
            'effective_to': effective_to,
            'source_note': note,
            'updated_by': admin,
        },
    )
    return row


def _serialize_section(row):
    return {
        'id': row.id,
        'room_id': row.room_id,
        'day': row.day,
        'time_id': row.time_id,
        'time': row.time.time,
        'section_label': row.section_label,
        'teacher_name': row.teacher_name,
        'effective_from': row.effective_from.isoformat(),
        'effective_to': row.effective_to.isoformat() if row.effective_to else None,
        'note': row.note,
    }


@api_view(['GET'])
@authentication_classes([AdminOrTeacherTokenAuthtication])
def sections(request):
    try:
        class_date = _date_value(request.GET.get('date'))
        room = _room3()
    except ValueError as exc:
        return APIResponse(code=1, msg=str(exc))
    day = DAY_CODES[class_date.weekday()]
    rows = RoomSectionTeacherAssignment.objects.filter(
        room=room,
        day=day,
        effective_from__lte=class_date,
    ).filter(
        Q(effective_to__isnull=True) | Q(effective_to__gte=class_date),
    ).select_related('room', 'time').order_by('time__time', 'section_label', '-effective_from')
    return APIResponse(code=0, msg='Query successful', data={
        'room_id': room.id,
        'date': class_date.isoformat(),
        'sections': [_serialize_section(row) for row in rows],
        'teachers': list(TRIAL_TEACHERS),
    })


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def assign_student(request):
    try:
        order = Order.objects.select_for_update().select_related(
            'child', 'thing__tag', 'thing__time', 'term',
        ).get(pk=request.data.get('order_id'), child__isnull=False, status__in=[2, 6])
        effective_date = _date_value(request.data.get('effective_date'))
        section_label = str(request.data.get('section_label') or '').strip()
        if section_label not in ROOM3_SECTIONS:
            raise ValueError('Choose Room 3A or Room 3B')
        if not order.thing or not order.thing.tag or order.thing.tag.title.strip().casefold() != 'room 3':
            raise ValueError('This enrollment is not in Room 3')
        if not order.thing.time or order.thing.day not in DAY_CODES:
            raise ValueError('This enrollment does not have a valid weekly schedule')
        if order.expect_time and effective_date < order.expect_time.date():
            raise ValueError('Effective date cannot be before the enrollment start date')
        if order.return_time and effective_date > order.return_time.date():
            raise ValueError('Effective date cannot be after the enrollment end date')
    except (Order.DoesNotExist, TypeError, ValueError) as exc:
        return APIResponse(code=1, msg=str(exc) or 'Enrollment not found')

    section_teacher = _active_section_teacher(
        order.thing.tag, order.thing.day, order.thing.time, section_label, effective_date,
    )
    teacher_name = section_teacher.teacher_name if section_teacher else str(
        request.data.get('teacher_name') or ''
    ).strip()
    if not teacher_name:
        return APIResponse(code=1, msg='Choose a teacher for this Room 3 section')
    if teacher_name not in TRIAL_TEACHERS:
        return APIResponse(code=1, msg='Choose a teacher from the approved teacher list')

    note = str(request.data.get('note') or 'Room 3 section assignment').strip()[:500]
    if not section_teacher:
        section_teacher = _write_section_teacher(
            order.thing.tag,
            order.thing.day,
            order.thing.time,
            section_label,
            teacher_name,
            effective_date,
            request.user,
            note,
        )
    assignment = _write_enrollment_assignment(
        order, section_label, section_teacher.teacher_name, effective_date, request.user, note,
    )
    return APIResponse(code=0, msg='Room 3 student assignment saved', data={
        'order_id': order.id,
        'student_id': order.child_id,
        'student_name': order.child.name,
        'section_label': assignment.section_label,
        'teacher_name': assignment.teacher_name,
        'effective_from': assignment.effective_from.isoformat(),
    })


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def assign_temporary_student(request):
    try:
        adjustment = DailyStudentAdjustment.objects.select_for_update().select_related(
            'student', 'target_lesson__thing__tag', 'target_lesson__thing__time',
        ).get(
            pk=request.data.get('adjustment_id'),
            adjustment_type='move',
            status='active',
            target_lesson__isnull=False,
        )
        target_date = adjustment.target_lesson_date or adjustment.lesson_date
        requested_date = _date_value(request.data.get('lesson_date'))
        if requested_date != target_date:
            raise ValueError('This temporary assignment must use the adjustment date')
        target_thing = adjustment.target_lesson.thing
        if not target_thing or not target_thing.tag or target_thing.tag.title.strip().casefold() != 'room 3':
            raise ValueError('This temporary move does not target Room 3')
        section_label = str(request.data.get('section_label') or '').strip()
        if section_label not in ROOM3_SECTIONS:
            raise ValueError('Choose Room 3A or Room 3B')
        teacher_name = str(request.data.get('teacher_name') or '').strip()
        if teacher_name not in TRIAL_TEACHERS:
            raise ValueError('Choose a teacher from the approved teacher list')
    except (DailyStudentAdjustment.DoesNotExist, TypeError, ValueError) as exc:
        return APIResponse(code=1, msg=str(exc) or 'Temporary move not found')

    adjustment.room_section_label = section_label
    adjustment.room_section_teacher = teacher_name
    adjustment.save(update_fields=['room_section_label', 'room_section_teacher'])
    return APIResponse(code=0, msg='Temporary Room 3 assignment saved', data={
        'adjustment_id': adjustment.id,
        'student_id': adjustment.student_id,
        'student_name': adjustment.student.name,
        'lesson_date': target_date.isoformat(),
        'section_label': section_label,
        'teacher_name': teacher_name,
        'temporary': True,
    })


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def change_section_teacher(request):
    try:
        room = _room3()
        time = Time.objects.get(pk=request.data.get('time_id'))
        day = str(request.data.get('day') or '').strip()
        if day not in DAY_CODES:
            raise ValueError('Invalid weekday')
        section_label = str(request.data.get('section_label') or '').strip()
        if section_label not in ROOM3_SECTIONS:
            raise ValueError('Choose Room 3A or Room 3B')
        teacher_name = str(request.data.get('teacher_name') or '').strip()
        if teacher_name not in TRIAL_TEACHERS:
            raise ValueError('Choose a teacher from the approved teacher list')
        effective_date = _date_value(request.data.get('effective_date'))
        if DAY_CODES[effective_date.weekday()] != day:
            raise ValueError('Effective date must match the selected weekday')
    except (Time.DoesNotExist, TypeError, ValueError) as exc:
        return APIResponse(code=1, msg=str(exc) or 'Invalid Room 3 section')

    note = str(request.data.get('note') or 'Room 3 section teacher change').strip()[:500]
    section = _write_section_teacher(
        room, day, time, section_label, teacher_name, effective_date, request.user, note,
    )
    orders = list(Order.objects.select_for_update().filter(
        thing__tag=room,
        thing__day=day,
        thing__time=time,
        child__isnull=False,
        status__in=[2, 6],
        expect_time__date__lte=effective_date,
        return_time__date__gte=effective_date,
    ).select_related('child', 'thing').prefetch_related('teacher_assignments'))
    affected = []
    for order in orders:
        current = assignment_for_order(order, effective_date)
        if not current or current.section_label != section_label:
            continue
        _write_enrollment_assignment(
            order, section_label, teacher_name, effective_date, request.user, note,
        )
        affected.append({'order_id': order.id, 'student_id': order.child_id, 'student_name': order.child.name})

    return APIResponse(code=0, msg='Room 3 section teacher saved', data={
        'section': _serialize_section(section),
        'updated_students': affected,
        'updated_count': len(affected),
    })
