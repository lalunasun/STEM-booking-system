import datetime
from collections import defaultdict

from django.db.models import Q
from rest_framework.decorators import api_view, authentication_classes

from CSAA import utils
from CSAA.auth.authentication import AdminTokenAuthtication
from CSAA.handler import APIResponse
from CSAA.models import AdminTrialSession, Classification, Thing, Tag, Lesson, Order, CourseAdjustment, TrialRequest, DailyStudentAdjustment, StudentComment, StudentAttendance, ClassPassBooking
from CSAA.room_permissions import allowed_empty_class_instances
from CSAA.room_history import room_for_thing_on_date
from CSAA.serializers import ThingSerializer, UpdateThingSerializer, LessonSerializer, LessonDetailSerializer, DailyLessonSerializer
from CSAA.time_slots import time_slot_key


# 查询课程数据
@api_view(['GET'])  # 装饰器，只接受get请求
def list_api(request):
    if request.method == 'GET':  # 可以不用判断请求方式
        class_date = None
        date_value = request.GET.get('date')
        if date_value:
            try:
                class_date = datetime.date.fromisoformat(date_value)
            except ValueError:
                return APIResponse(code=1, msg='Invalid class date')

        lessons = Lesson.objects.filter(
            thing__status='0',
        ).select_related(
            'thing',
            'thing__time',
            'thing__tag',
        ).prefetch_related(
            'students',
            'leave_students',
            'reschedule_students',
            'try_students',
            'thing__room_migrations__source_room',
            'thing__room_migrations__target_room',
        )
        if class_date:
            day_code = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][class_date.weekday()]
            lessons = lessons.filter(thing__day=day_code)

        if not class_date:
            serializer = LessonSerializer(lessons, many=True)
            return APIResponse(code=0, msg='查询成功', data=serializer.data)

        lessons = list(lessons)
        lesson_ids = [lesson.id for lesson in lessons]
        thing_ids = [lesson.thing_id for lesson in lessons]

        orders_by_thing = defaultdict(list)
        orders = Order.objects.filter(
            thing_id__in=thing_ids,
            child__isnull=False,
            term__isnull=False,
            expect_time__date__lte=class_date,
            return_time__date__gte=class_date,
            status=6,
        ).exclude(
            course_freezes__status='active',
            course_freezes__start_date__lte=class_date,
            course_freezes__resume_date__gt=class_date,
        ).select_related('child', 'term').prefetch_related('teacher_assignments')
        for order in orders:
            orders_by_thing[order.thing_id].append(order)

        cancels_by_thing = defaultdict(list)
        cancels = CourseAdjustment.objects.filter(
            original_class_id__in=thing_ids,
            original_lesson_date=class_date,
            request_type='cancel_class',
            status='approved',
            student__isnull=False,
        ).select_related('student', 'original_term')
        for adjustment in cancels:
            cancels_by_thing[adjustment.original_class_id].append(adjustment)

        makeups_by_thing = defaultdict(list)
        makeups = CourseAdjustment.objects.filter(
            selected_target_class_id__in=thing_ids,
            selected_target_date=class_date,
            request_type='makeup_class',
            status='completed',
            student__isnull=False,
        ).select_related('student', 'original_term')
        for adjustment in makeups:
            makeups_by_thing[adjustment.selected_target_class_id].append(adjustment)

        trials_by_thing = defaultdict(list)
        trials = TrialRequest.objects.filter(
            Q(robotics_class_id__in=thing_ids) | Q(coding_class_id__in=thing_ids),
            child__isnull=False,
            package_order__status__in=[2, 6],
            status__in=['approved', 'scheduled'],
        ).select_related(
            'child',
            'package_order',
            'robotics_class',
            'coding_class',
        )
        day_index = {'Mon': 0, 'Tue': 1, 'Wed': 2, 'Thu': 3, 'Fri': 4, 'Sat': 5, 'Sun': 6}
        for trial in trials:
            base_date = trial.package_order.order_time.date()
            for thing in [trial.robotics_class, trial.coding_class]:
                if not thing or thing.id not in thing_ids:
                    continue
                trial_date = base_date + datetime.timedelta(
                    days=(day_index[thing.day] - base_date.weekday()) % 7
                )
                if trial_date != class_date:
                    continue
                trials_by_thing[thing.id].append({
                    'trial_request_id': trial.id,
                    'student_id': trial.child.id,
                    'order_id': trial.package_order_id,
                    'name': trial.child.name,
                    'date': trial_date.strftime('%Y-%m-%d'),
                    'status': 'trial',
                })

        continuing_trials_by_lesson = defaultdict(list)
        flexible_trial_cards = {}
        admin_trials = AdminTrialSession.objects.filter(
            session_date=class_date,
            status='active',
        ).select_related('student', 'lesson__thing__tag', 'lesson__thing__time', 'room')
        for trial in admin_trials:
            thing = trial.lesson.thing if trial.lesson_id else None
            room = trial.room or (room_for_thing_on_date(thing, class_date) if thing else None)
            course_name = trial.course_name or (thing.title if thing else 'Trial')
            start_item = {
                'trial_session_id': trial.id,
                'student_id': trial.student_id,
                'name': trial.student.name,
                'date': class_date.strftime('%Y-%m-%d'),
                'status': 'trial',
                'trial_course': course_name,
                'trial_time': f'{trial.starts_at.strftime("%H:%M")}-{trial.ends_at.strftime("%H:%M")}',
                'teacher_confirmation_required': trial.teacher_confirmation_required,
            }
            if not trial.lesson_id:
                if not room:
                    continue
                key = (room.id, course_name, trial.starts_at, trial.ends_at)
                card = flexible_trial_cards.setdefault(key, {
                    'id': -trial.id,
                    'lesson_id': None,
                    'thing': None,
                    'thing_id': None,
                    'class_name': course_name,
                    'day': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'][class_date.weekday()],
                    'time': start_item['trial_time'],
                    'room_id': room.id,
                    'room_name': room.title,
                    'room_capacity': room.seat,
                    'scheduled_students': [],
                    'canceled_students': [],
                    'scheduled_reschedule_students': [],
                    'scheduled_trial_students': [],
                    'continuing_trial_students': [],
                    'scheduled_class_pass_students': [],
                    'moved_students': [],
                    'sick_leave_students': [],
                    'virtual_trial': True,
                    'teacher_confirmation_required': trial.teacher_confirmation_required,
                })
                card['scheduled_trial_students'].append(start_item)
                continue
            if trial.lesson_id in lesson_ids:
                trials_by_thing[thing.id].append(start_item)
            try:
                _, source_end_label = thing.time.time.split('-', 1)
                continuation_start = datetime.time.fromisoformat(source_end_label.strip().zfill(5))
            except (AttributeError, ValueError):
                continuation_start = trial.starts_at
            if continuation_start >= trial.ends_at:
                continue

            continuation_slots = {}
            for lesson in lessons:
                lesson_room = room_for_thing_on_date(lesson.thing, class_date)
                if lesson.id == trial.lesson_id or not lesson_room or lesson_room.id != room.id:
                    continue
                if (lesson.thing.title or '').strip().casefold() != course_name.strip().casefold():
                    continue
                try:
                    start_label, end_label = lesson.thing.time.time.split('-', 1)
                    lesson_start = datetime.time.fromisoformat(start_label.strip().zfill(5))
                    lesson_end = datetime.time.fromisoformat(end_label.strip().zfill(5))
                except (AttributeError, ValueError):
                    continue
                if lesson_start >= trial.ends_at or lesson_end <= continuation_start:
                    continue
                slot = time_slot_key(lesson.thing.time)
                current = continuation_slots.get(slot)
                priority = lesson.id
                if current is None or priority < current[0]:
                    continuation_slots[slot] = (priority, lesson)
            for _, lesson in continuation_slots.values():
                continuing_trials_by_lesson[lesson.id].append({**start_item, 'continuing': True})

        adjusted_out_by_lesson = defaultdict(set)
        moved_in_by_lesson = defaultdict(list)
        sick_leave_by_lesson = defaultdict(list)
        daily_adjustments = DailyStudentAdjustment.objects.filter(
            Q(lesson_date=class_date) | Q(target_lesson_date=class_date),
            status='active',
        ).select_related(
            'student',
            'source_order__term',
            'source_lesson',
            'target_lesson',
        )
        for adjustment in daily_adjustments:
            term = adjustment.source_order.term if adjustment.source_order else None
            item = {
                'adjustment_id': adjustment.id,
                'student_id': adjustment.student_id,
                'name': adjustment.student.name,
                'date': class_date.strftime('%Y-%m-%d'),
                'term_id': term.id if term else None,
                'term_title': term.title if term else None,
                'reason': adjustment.reason,
                'lesson_count_delta': adjustment.lesson_count_delta,
                'assigned_teacher': adjustment.room_section_teacher or None,
                'section_label': adjustment.room_section_label or None,
            }
            target_date = adjustment.target_lesson_date or adjustment.lesson_date
            if adjustment.adjustment_type in ('move', 'sick_leave') and adjustment.lesson_date == class_date:
                adjusted_out_by_lesson[adjustment.source_lesson_id].add(adjustment.student_id)
            if adjustment.adjustment_type == 'move' and adjustment.target_lesson_id and target_date == class_date:
                moved_in_by_lesson[adjustment.target_lesson_id].append(item)
            elif adjustment.adjustment_type == 'sick_leave' and adjustment.lesson_date == class_date:
                sick_leave_by_lesson[adjustment.source_lesson_id].append(item)

        class_pass_bookings_by_lesson = defaultdict(list)
        class_pass_bookings = ClassPassBooking.objects.filter(
            target_lesson_id__in=lesson_ids,
            requested_date=class_date,
            status__in=['approved', 'completed'],
        ).select_related('child', 'class_pass')
        for booking in class_pass_bookings:
            class_pass_bookings_by_lesson[booking.target_lesson_id].append({
                'booking_id': booking.id,
                'class_pass_id': booking.class_pass_id,
                'student_id': booking.child_id,
                'name': booking.child.name,
                'date': class_date.strftime('%Y-%m-%d'),
                'status': 'class_pass',
                'pass_title': booking.class_pass.title if booking.class_pass else 'Class Pass',
            })

        allowed_empty_thing_ids = {
            thing.id
            for thing in allowed_empty_class_instances(
                (lesson.thing for lesson in lessons),
                class_date,
            )
        }

        def has_daily_activity(lesson):
            return any((
                orders_by_thing[lesson.thing_id],
                cancels_by_thing[lesson.thing_id],
                makeups_by_thing[lesson.thing_id],
                trials_by_thing[lesson.thing_id],
                continuing_trials_by_lesson[lesson.id],
                moved_in_by_lesson[lesson.id],
                sick_leave_by_lesson[lesson.id],
                class_pass_bookings_by_lesson[lesson.id],
            ))

        # Keep real student activity visible even when a room rule changed, but
        # do not expose stale empty classes on operational screens such as iPad.
        lessons = [
            lesson for lesson in lessons
            if lesson.thing_id in allowed_empty_thing_ids or has_daily_activity(lesson)
        ]
        lesson_ids = [lesson.id for lesson in lessons]

        lesson_comment_keys = set(
            StudentComment.objects.filter(
                lesson_id__in=lesson_ids,
                lesson_date=class_date,
                student_id__isnull=False,
            ).values_list('lesson_id', 'student_id')
        )
        absent_keys = set(
            StudentAttendance.objects.filter(
                lesson_id__in=lesson_ids,
                lesson_date=class_date,
                is_absent=True,
            ).values_list('lesson_id', 'student_id')
        )

        serializer = DailyLessonSerializer(
            lessons,
            many=True,
            context={
                'orders_by_thing': orders_by_thing,
                'cancels_by_thing': cancels_by_thing,
                'makeups_by_thing': makeups_by_thing,
                'trials_by_thing': trials_by_thing,
                'continuing_trials_by_lesson': continuing_trials_by_lesson,
                'adjusted_out_by_lesson': adjusted_out_by_lesson,
                'moved_in_by_lesson': moved_in_by_lesson,
                'sick_leave_by_lesson': sick_leave_by_lesson,
                'class_pass_bookings_by_lesson': class_pass_bookings_by_lesson,
                'lesson_comment_keys': lesson_comment_keys,
                'absent_keys': absent_keys,
                'class_date': class_date,
            },
        )
        return APIResponse(code=0, msg='查询成功', data=list(serializer.data) + list(flexible_trial_cards.values()))


# 课程详情
@api_view(['GET'])
def detail(request):
    try:
        lesson_id = request.GET.get('lesson_id')
        if lesson_id:
            lesson = Lesson.objects.get(pk=lesson_id)
        else:
            pk = request.GET.get('id', -1)
            thing = Thing.objects.get(pk=pk)
            lesson = Lesson.objects.get(thing=thing)
    except Lesson.DoesNotExist:
        utils.log_error(request, '课程不存在')
        return APIResponse(code=1, msg='课程不存在')

    if request.method == 'GET':
        class_date = request.GET.get('date')
        if class_date:
            try:
                class_date = datetime.date.fromisoformat(class_date)
            except ValueError:
                return APIResponse(code=1, msg='Invalid class date')

        serializer = LessonDetailSerializer(
            lesson,
            context={'class_date': class_date},
        )
        return APIResponse(code=0, msg='查询成功', data=serializer.data)


# 创建课程
@api_view(['POST'])  # 直接受post请求
@authentication_classes([AdminTokenAuthtication])  # 管理员身份验证
def create(request):
    serializer = LessonSerializer(data=request.data)
    if serializer.is_valid():
        serializer.save()
        return APIResponse(code=0, msg='创建成功', data=serializer.data)
    else:
        print(serializer.errors)
        utils.log_error(request, '输入课程参数错误')
    return APIResponse(code=1, msg='创建失败')


# 修改课程
@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
def update(request):
    try:
        pk = request.GET.get('id', -1)
        lesson = Lesson.objects.get(pk=pk)
    except Lesson.DoesNotExist:
        return APIResponse(code=1, msg='课程不存在')

    serializer = UpdateLessonSerializer(lesson, data=request.data)
    if serializer.is_valid():
        serializer.save()
        return APIResponse(code=0, msg='查询成功', data=serializer.data)
    else:
        # print(serializer.errors)
        utils.log_error(request, '输入课程修改参数错误')

    return APIResponse(code=1, msg='更新失败')


# 删除课程
@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
def delete(request):
    try:
        ids = request.GET.get('ids')
        ids_arr = ids.split(',')
        Lesson.objects.filter(id__in=ids_arr).delete()
    except Lesson.DoesNotExist:
        return APIResponse(code=1, msg='课程不存在')
    return APIResponse(code=0, msg='删除成功')
