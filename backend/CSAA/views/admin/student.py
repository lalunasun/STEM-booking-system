import csv
import io
import json
from datetime import date, datetime, time, timedelta
import re
from zoneinfo import ZoneInfo

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.utils.dateparse import parse_date
from django.utils import timezone
from openpyxl import load_workbook
from rest_framework.decorators import api_view, authentication_classes

from CSAA import utils
from CSAA.auth.authentication import AdminOrTeacherTokenAuthtication, AdminTokenAuthtication
from CSAA.course_conflicts import student_slot_conflict, thing_label, things_overlap
from CSAA.handler import APIResponse
from CSAA.models import Child, CourseAdjustment, CourseFreeze, DailyStudentAdjustment, EnrollmentRenewalPlan, EnrollmentTeacherAssignment, Lesson, OpLog, Order, StudentAttendance, StudentComment, SystemSetting, Term, Thing, User, Tag
from CSAA.room_permissions import candidate_classes, course_allowed
from CSAA.trial_conversion import (
    latest_open_trial_sessions,
    record_trial_conversion,
    trial_package_has_ended,
)
from CSAA.serializers import AdminStudentSerializer
from CSAA.student_creation_audit import STUDENT_CREATED_EVENT, record_student_created
from CSAA.teacher_assignments import assignment_for_order


STUDENT_AUDIT_SOURCE_TIMEZONE = ZoneInfo('Asia/Shanghai')
STUDENT_AUDIT_DISPLAY_TIMEZONE = ZoneInfo('America/Toronto')


def _format_student_audit_time(value):
    if not value:
        return ''
    if timezone.is_naive(value):
        value = value.replace(tzinfo=STUDENT_AUDIT_SOURCE_TIMEZONE)
    return value.astimezone(STUDENT_AUDIT_DISPLAY_TIMEZONE).strftime('%Y-%m-%d %H:%M')


@api_view(['GET'])
@authentication_classes([AdminOrTeacherTokenAuthtication])
def list_api(request):
    keyword = request.GET.get('keyword', '')
    students = Child.objects.select_related('parent').prefetch_related(
        Prefetch(
            'child_order',
            queryset=Order.objects.filter(status__in=[2, 6]).select_related(
                'thing',
                'thing__time',
                'thing__tag',
                'term',
            ),
            to_attr='prefetched_active_orders',
        ),
        Prefetch(
            'course_adjustments',
            queryset=CourseAdjustment.objects.filter(
                request_type='cancel_class',
            ).only('id', 'student_id'),
            to_attr='prefetched_absences',
        ),
        Prefetch(
            'attendance_records',
            queryset=StudentAttendance.objects.filter(is_absent=True).only('id', 'student_id'),
            to_attr='prefetched_attendance_absences',
        ),
        Prefetch(
            'daily_adjustments',
            queryset=DailyStudentAdjustment.objects.filter(
                adjustment_type='sick_leave',
            ).only('id', 'student_id'),
            to_attr='prefetched_sick_leaves',
        ),
    ).all().order_by('parent__username', 'name')

    if keyword:
        students = students.filter(
            Q(name__contains=keyword)
            | Q(parent__username__contains=keyword)
            | Q(parent__nickname__contains=keyword)
            | Q(parent__mobile__contains=keyword)
        )

    serializer = AdminStudentSerializer(
        students,
        many=True,
        context={'summary_only': True},
    )
    return APIResponse(code=0, msg='查询成功', data=serializer.data)


@api_view(['GET'])
@authentication_classes([AdminTokenAuthtication])
def creation_log(request):
    events = list(OpLog.objects.filter(re_url=STUDENT_CREATED_EVENT).order_by('-re_time')[:100])
    parsed = []
    for event in events:
        try:
            payload = json.loads(event.re_content or '{}')
            student_id = int(payload['student_id'])
        except (TypeError, ValueError, KeyError):
            continue
        parsed.append((event, student_id, payload))

    students = Child.objects.in_bulk([student_id for _, student_id, _ in parsed])
    actors = User.objects.in_bulk([
        payload['actor_id'] for _, _, payload in parsed if payload.get('actor_id')
    ])
    rows = []
    for event, student_id, payload in parsed:
        actor = actors.get(payload.get('actor_id'))
        student = students.get(student_id)
        rows.append({
            'id': f'created-{event.id}',
            'created_time': _format_student_audit_time(event.re_time),
            'student_id': student_id,
            'student_name': student.name if student else None,
            'source': payload.get('source', 'other'),
            'actor': (actor.nickname or actor.username) if actor else None,
            'confirmed': True,
        })

    legacy = OpLog.objects.filter(re_url__in=[
        '/CSAA/admin/student/create',
        '/CSAA/admin/student/quickCreate',
        '/CSAA/index/child/create',
    ])
    first_event = OpLog.objects.filter(re_url=STUDENT_CREATED_EVENT).order_by('re_time').first()
    if first_event:
        legacy = legacy.filter(re_time__lt=first_event.re_time)
    for entry in legacy.order_by('-re_time')[:50]:
        try:
            legacy_name = json.loads(entry.re_content or '{}').get('name')
        except (TypeError, ValueError, AttributeError):
            legacy_name = None
        rows.append({
            'id': f'legacy-{entry.id}',
            'created_time': _format_student_audit_time(entry.re_time),
            'student_id': None,
            'student_name': legacy_name if isinstance(legacy_name, str) else None,
            'source': (
                'admin_quick' if entry.re_url.endswith('/quickCreate') else
                'parent' if '/index/' in entry.re_url else 'admin'
            ),
            'actor': None,
            'confirmed': False,
        })
    rows.sort(key=lambda row: row['created_time'], reverse=True)
    return APIResponse(code=0, msg='Student addition history', data=rows)


@api_view(['GET'])
@authentication_classes([AdminTokenAuthtication])
def expiry_report(request):
    try:
        days = int(request.GET.get('days', 30))
    except (TypeError, ValueError):
        return APIResponse(code=1, msg='Expiry window must be a number of days')
    if days < 1 or days > 365:
        return APIResponse(code=1, msg='Expiry window must be between 1 and 365 days')

    today = datetime.now(ZoneInfo('America/Toronto')).date()
    window_end = today + timedelta(days=days)
    orders = Order.objects.filter(
        child__isnull=False,
        thing__isnull=False,
        term__isnull=False,
        expect_time__isnull=False,
        return_time__isnull=False,
        status__in=[2, 6],
        trial_package_requests__isnull=True,
        trial_robotics_requests__isnull=True,
        trial_coding_requests__isnull=True,
        trial_math_requests__isnull=True,
        expect_time__date__lte=today,
        return_time__date__gte=today,
    ).select_related(
        'child',
        'child__parent',
        'thing',
        'thing__tag',
        'thing__time',
        'term',
    ).distinct().order_by('return_time', 'child__name', 'thing__title')

    terms = {}
    rows = []
    for order in orders:
        term = order.term
        expiry_date = order.return_time.date()
        term_row = terms.setdefault(term.id, {
            'term_id': term.id,
            'term_title': term.title or f'Term {term.id}',
            'term_start_date': term.expect_time.date().isoformat() if term.expect_time else None,
            'term_end_date': term.return_time.date().isoformat() if term.return_time else None,
            'active_students_set': set(),
            'active_enrollments': 0,
            'expiring_students_set': set(),
            'expiring_enrollments': 0,
            'next_expiry_date': None,
        })
        term_row['active_students_set'].add(order.child_id)
        term_row['active_enrollments'] += 1

        if expiry_date > window_end:
            continue

        term_row['expiring_students_set'].add(order.child_id)
        term_row['expiring_enrollments'] += 1
        expiry_iso = expiry_date.isoformat()
        if not term_row['next_expiry_date'] or expiry_iso < term_row['next_expiry_date']:
            term_row['next_expiry_date'] = expiry_iso
        rows.append({
            'order_id': order.id,
            'student_id': order.child_id,
            'student_name': order.child.name,
            'parent_account': order.child.parent.username if order.child.parent else None,
            'term_id': term.id,
            'term_title': term.title or f'Term {term.id}',
            'course': order.thing.title,
            'day': order.thing.day,
            'time': order.thing.time.time if order.thing.time else None,
            'room': order.thing.tag.title if order.thing.tag else None,
            'expiry_date': expiry_iso,
            'days_remaining': (expiry_date - today).days,
        })

    term_rows = []
    for term_row in terms.values():
        term_rows.append({
            'term_id': term_row['term_id'],
            'term_title': term_row['term_title'],
            'term_start_date': term_row['term_start_date'],
            'term_end_date': term_row['term_end_date'],
            'active_students': len(term_row['active_students_set']),
            'active_enrollments': term_row['active_enrollments'],
            'expiring_students': len(term_row['expiring_students_set']),
            'expiring_enrollments': term_row['expiring_enrollments'],
            'next_expiry_date': term_row['next_expiry_date'],
        })
    term_rows.sort(key=lambda row: (
        row['term_end_date'] or '9999-12-31',
        row['term_title'].lower(),
    ))

    return APIResponse(code=0, msg='Enrollment expiry report', data={
        'as_of_date': today.isoformat(),
        'window_days': days,
        'window_end_date': window_end.isoformat(),
        'summary': {
            'active_terms': len(term_rows),
            'expiring_students': len({row['student_id'] for row in rows}),
            'expiring_enrollments': len(rows),
            'nearest_expiry_date': rows[0]['expiry_date'] if rows else None,
        },
        'terms': term_rows,
        'rows': rows,
    })


def _teacher_assignment_map():
    setting = SystemSetting.objects.filter(key='teacher_assignments').first()
    if not setting or not setting.value:
        return {}
    try:
        value = json.loads(setting.value)
    except (TypeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _is_split_room(order):
    room_title = order.thing.tag.title if order.thing and order.thing.tag else ''
    return re.sub(r'[^a-z0-9]', '', room_title.casefold()) == 'room3'


def _current_teacher_for_order(order, on_date, assignments):
    enrollment_assignment = assignment_for_order(order, on_date)
    if enrollment_assignment:
        return enrollment_assignment.teacher_name
    if _is_split_room(order):
        return ''
    class_teacher = str(getattr(order.thing, 'teacher_name', '') or '').strip()
    if class_teacher:
        return class_teacher
    room_id = order.thing.tag_id
    day = order.thing.day or ''
    return assignments.get(f'{room_id}:{day}') or assignments.get(str(room_id)) or ''


def _formal_orders():
    return Order.objects.filter(
        child__isnull=False,
        thing__isnull=False,
        term__isnull=False,
        expect_time__isnull=False,
        return_time__isnull=False,
        status__in=[2, 6],
        trial_package_requests__isnull=True,
        trial_robotics_requests__isnull=True,
        trial_coding_requests__isnull=True,
        trial_math_requests__isnull=True,
    ).distinct()


def _renewal_student_status(rows):
    statuses = {row['renewal_status'] for row in rows}
    if 'renewed_same_course' in statuses or 'renewed_other_course' in statuses:
        return 'renewed'
    if 'pending' in statuses:
        return 'pending'
    return 'not_renewed'


@api_view(['GET'])
@authentication_classes([AdminTokenAuthtication])
def teacher_renewal_report(request):
    try:
        days = int(request.GET.get('days', 60))
    except (TypeError, ValueError):
        return APIResponse(code=1, msg='Expiry window must be a number of days')
    if days < 1 or days > 365:
        return APIResponse(code=1, msg='Expiry window must be between 1 and 365 days')

    today = datetime.now(ZoneInfo('America/Toronto')).date()
    formal_orders = _formal_orders()
    term_enrollment_counts = dict(
        formal_orders.values('term_id')
        .annotate(total=Count('id'))
        .values_list('term_id', 'total')
    )
    term_ids = list(formal_orders.values_list('term_id', flat=True).distinct())
    terms = list(Term.objects.filter(id__in=term_ids).order_by('return_time', 'title'))
    term_options = [{
        'term_id': term.id,
        'term_title': term.title or f'Term {term.id}',
        'term_start_date': term.expect_time.date().isoformat() if term.expect_time else None,
        'term_end_date': term.return_time.date().isoformat() if term.return_time else None,
        'enrollments': term_enrollment_counts.get(term.id, 0),
    } for term in terms]

    requested_term_id = request.GET.get('term_id')
    selected_term = None
    if requested_term_id:
        try:
            selected_term = next(term for term in terms if term.id == int(requested_term_id))
        except (TypeError, ValueError, StopIteration):
            return APIResponse(code=1, msg='Selected term does not exist')
    else:
        active_terms = [
            term for term in terms
            if term.expect_time and term.return_time
            and term.expect_time.date() <= today <= term.return_time.date()
        ]
        if active_terms:
            current_year_terms = [
                term for term in active_terms
                if term.expect_time.date().year == today.year
            ]
            default_terms = current_year_terms or active_terms
            selected_term = min(default_terms, key=lambda term: (
                -term_enrollment_counts.get(term.id, 0),
                term.return_time.date(),
            ))
        else:
            future_terms = [term for term in terms if term.return_time and term.return_time.date() >= today]
            if future_terms:
                selected_term = min(future_terms, key=lambda term: term.return_time)
            elif terms:
                selected_term = max(
                    terms,
                    key=lambda term: term.return_time.date() if term.return_time else date.min,
                )

    if not selected_term:
        return APIResponse(code=0, msg='Teacher renewal report', data={
            'as_of_date': today.isoformat(),
            'window_days': days,
            'selected_term_id': None,
            'terms': term_options,
            'summary': {},
            'teachers': [],
            'rows': [],
        })

    selected_orders = list(formal_orders.filter(term=selected_term).select_related(
        'child', 'child__parent', 'thing', 'thing__tag', 'thing__time', 'term',
        'renewal_plan', 'renewal_plan__planned_term',
    ).prefetch_related(Prefetch(
        'teacher_assignments',
        queryset=EnrollmentTeacherAssignment.objects.order_by('effective_from', 'id'),
        to_attr='_report_teacher_assignments',
    )).order_by('thing__tag__title', 'thing__day', 'thing__time__time', 'child__name'))
    assignments = _teacher_assignment_map()

    teacher_data = {}
    for order in selected_orders:
        teacher_name = _current_teacher_for_order(order, today, assignments) or 'Unassigned'
        order._report_teacher_name = teacher_name
        teacher = teacher_data.setdefault(teacher_name, {
            'class_ids': set(),
            'enrollments': 0,
            'student_ids': set(),
            'expiry_rows': [],
        })
        teacher['class_ids'].add(order.thing_id)
        teacher['enrollments'] += 1
        teacher['student_ids'].add(order.child_id)

    window_start = today - timedelta(days=days)
    window_end = today + timedelta(days=days)
    expiring_orders = [
        order for order in selected_orders
        if window_start <= order.return_time.date() <= window_end
    ]
    expiring_child_ids = {order.child_id for order in expiring_orders}
    renewal_orders = list(formal_orders.filter(
        child_id__in=expiring_child_ids,
    ).exclude(term=selected_term).select_related(
        'thing', 'term',
    ).order_by('expect_time', 'id')) if expiring_child_ids else []
    renewals_by_student = {}
    for renewal in renewal_orders:
        renewals_by_student.setdefault(renewal.child_id, []).append(renewal)

    rows = []
    for order in expiring_orders:
        expiry_date = order.return_time.date()
        candidates = [
            renewal for renewal in renewals_by_student.get(order.child_id, [])
            if renewal.expect_time.date() > expiry_date
        ]
        same_course = [
            renewal for renewal in candidates
            if (renewal.thing.title or '').strip().casefold() == (order.thing.title or '').strip().casefold()
        ]
        renewal = same_course[0] if same_course else (candidates[0] if candidates else None)
        if renewal:
            renewal_status = 'renewed_same_course' if same_course else 'renewed_other_course'
        else:
            renewal_status = 'pending' if expiry_date >= today else 'not_renewed'

        row = {
            'order_id': order.id,
            'student_id': order.child_id,
            'student_name': order.child.name,
            'parent_account': order.child.parent.username if order.child.parent else None,
            'teacher_name': order._report_teacher_name,
            'term_id': selected_term.id,
            'term_title': selected_term.title or f'Term {selected_term.id}',
            'course': order.thing.title,
            'day': order.thing.day,
            'time': order.thing.time.time if order.thing.time else None,
            'room': order.thing.tag.title if order.thing.tag else None,
            'expiry_date': expiry_date.isoformat(),
            'days_remaining': (expiry_date - today).days,
            'renewal_status': renewal_status,
            'renewal_term': renewal.term.title if renewal and renewal.term else None,
            'renewal_course': renewal.thing.title if renewal and renewal.thing else None,
            'renewal_start_date': renewal.expect_time.date().isoformat() if renewal else None,
            'renewal_plan': None,
        }
        try:
            plan = order.renewal_plan
        except EnrollmentRenewalPlan.DoesNotExist:
            plan = None
        if plan:
            row['renewal_plan'] = {
                'id': plan.id,
                'status': plan.status,
                'planned_term_id': plan.planned_term_id,
                'planned_term': plan.planned_term.title if plan.planned_term else None,
                'planned_course': plan.planned_course,
                'planned_teacher': plan.planned_teacher,
                'follow_up_date': plan.follow_up_date.isoformat() if plan.follow_up_date else None,
                'note': plan.note,
                'updated_time': plan.updated_time.isoformat(),
            }
        rows.append(row)
        teacher_data[order._report_teacher_name]['expiry_rows'].append(row)

    def status_counts(report_rows):
        by_student = {}
        for report_row in report_rows:
            by_student.setdefault(report_row['student_id'], []).append(report_row)
        statuses = [_renewal_student_status(student_rows) for student_rows in by_student.values()]
        return {
            'expiring_students': len(by_student),
            'renewed_students': statuses.count('renewed'),
            'pending_students': statuses.count('pending'),
            'not_renewed_students': statuses.count('not_renewed'),
        }

    teacher_rows = []
    for teacher_name, teacher in teacher_data.items():
        teacher_rows.append({
            'teacher_name': teacher_name,
            'class_rows': len(teacher['class_ids']),
            'enrollments': teacher['enrollments'],
            'distinct_students': len(teacher['student_ids']),
            'expiring_enrollments': len(teacher['expiry_rows']),
            **status_counts(teacher['expiry_rows']),
        })
    teacher_rows.sort(key=lambda row: (row['teacher_name'] == 'Unassigned', row['teacher_name'].casefold()))
    rows.sort(key=lambda row: (row['expiry_date'], row['teacher_name'].casefold(), row['student_name'].casefold()))
    overall_statuses = status_counts(rows)

    planned_statuses = {
        'same_course_same_teacher', 'upgrade_same_teacher', 'renew_different',
    }
    actual_renewed_statuses = {'renewed_same_course', 'renewed_other_course'}

    def plan_counts(report_rows):
        by_student = {}
        for report_row in report_rows:
            by_student.setdefault(report_row['student_id'], []).append(report_row)
        planned_students = set()
        not_renewing_students = set()
        needs_follow_up_students = set()
        for student_id, student_rows in by_student.items():
            if any(row['renewal_status'] in actual_renewed_statuses for row in student_rows):
                continue
            plans = [row['renewal_plan'] for row in student_rows if row['renewal_plan']]
            statuses = {plan['status'] for plan in plans}
            if statuses & planned_statuses:
                planned_students.add(student_id)
            elif 'not_renewing' in statuses:
                not_renewing_students.add(student_id)
            else:
                needs_follow_up_students.add(student_id)
        return {
            'planned_students': len(planned_students),
            'needs_follow_up_students': len(needs_follow_up_students),
            'not_renewing_students': len(not_renewing_students),
        }

    for teacher_row in teacher_rows:
        teacher_row.update(plan_counts(teacher_data[teacher_row['teacher_name']]['expiry_rows']))
    overall_plan_counts = plan_counts(rows)

    return APIResponse(code=0, msg='Teacher renewal report', data={
        'as_of_date': today.isoformat(),
        'window_days': days,
        'window_start_date': window_start.isoformat(),
        'window_end_date': window_end.isoformat(),
        'selected_term_id': selected_term.id,
        'terms': term_options,
        'summary': {
            'teachers': len([row for row in teacher_rows if row['teacher_name'] != 'Unassigned']),
            'class_rows': len({order.thing_id for order in selected_orders}),
            'enrollments': len(selected_orders),
            'distinct_students': len({order.child_id for order in selected_orders}),
            'expiring_enrollments': len(rows),
            **overall_statuses,
            **overall_plan_counts,
        },
        'teachers': teacher_rows,
        'rows': rows,
    })


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def save_renewal_plan(request):
    try:
        order = _formal_orders().select_for_update().select_related(
            'child', 'thing', 'thing__tag',
        ).get(
            pk=request.data.get('order_id'),
            child_id=request.data.get('student_id'),
        )
    except (Order.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Formal enrollment does not exist')

    status = str(request.data.get('status') or '').strip()
    if not status:
        EnrollmentRenewalPlan.objects.filter(order=order).delete()
        return APIResponse(code=0, msg='Renewal plan cleared', data=None)

    valid_statuses = {value for value, _ in EnrollmentRenewalPlan.STATUS_CHOICES}
    if status not in valid_statuses:
        return APIResponse(code=1, msg='Renewal plan status is invalid')

    planned_term = None
    planned_term_id = request.data.get('planned_term_id')
    if planned_term_id:
        try:
            planned_term = Term.objects.get(pk=planned_term_id)
        except (Term.DoesNotExist, TypeError, ValueError):
            return APIResponse(code=1, msg='Planned term does not exist')

    planned_course = str(request.data.get('planned_course') or '').strip()
    planned_teacher = str(request.data.get('planned_teacher') or '').strip()
    note = str(request.data.get('note') or '').strip()
    if len(planned_course) > 100 or len(planned_teacher) > 80 or len(note) > 500:
        return APIResponse(code=1, msg='Renewal plan details are too long')

    follow_up_date = None
    raw_follow_up_date = request.data.get('follow_up_date')
    if raw_follow_up_date:
        follow_up_date = parse_date(str(raw_follow_up_date))
        if not follow_up_date:
            return APIResponse(code=1, msg='Follow-up date is invalid')

    assignments = _teacher_assignment_map()
    current_teacher = _current_teacher_for_order(
        order,
        datetime.now(ZoneInfo('America/Toronto')).date(),
        assignments,
    )
    if status == 'same_course_same_teacher':
        planned_course = planned_course or order.thing.title or ''
        planned_teacher = planned_teacher or current_teacher
    elif status == 'upgrade_same_teacher':
        planned_teacher = planned_teacher or current_teacher

    plan, _ = EnrollmentRenewalPlan.objects.update_or_create(
        order=order,
        defaults={
            'student': order.child,
            'status': status,
            'planned_term': planned_term,
            'planned_course': planned_course,
            'planned_teacher': planned_teacher,
            'follow_up_date': follow_up_date,
            'note': note,
            'updated_by': request.user,
        },
    )
    return APIResponse(code=0, msg='Renewal plan saved', data={
        'id': plan.id,
        'order_id': order.id,
        'student_id': order.child_id,
        'status': plan.status,
    })


@api_view(['GET'])
@authentication_classes([AdminOrTeacherTokenAuthtication])
def detail(request):
    try:
        student = Child.objects.select_related('parent').get(pk=request.GET.get('id'))
    except (Child.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Student does not exist')

    data = AdminStudentSerializer(student).data
    comments = StudentComment.objects.filter(student=student).select_related(
        'created_by',
    ).order_by('-created_time')
    data['comments'] = [
        {
            'id': comment.id,
            'content': comment.content,
            'created_by': (
                comment.created_by.nickname or comment.created_by.username
                if comment.created_by
                else 'Unknown administrator'
            ),
            'created_time': comment.created_time.strftime('%Y-%m-%d %H:%M:%S'),
        }
        for comment in comments
    ]
    return APIResponse(code=0, msg='Success', data=data)


@api_view(['POST'])
@authentication_classes([AdminOrTeacherTokenAuthtication])
def create_comment(request):
    content = str(request.data.get('content', '')).strip()
    if not content:
        return APIResponse(code=1, msg='Comment cannot be empty')
    if len(content) > 2000:
        return APIResponse(code=1, msg='Comment is too long')

    try:
        student = Child.objects.get(pk=request.data.get('student_id'))
    except (Child.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Student does not exist')

    lesson = None
    lesson_id = request.data.get('lesson_id')
    if lesson_id:
        lesson = Lesson.objects.filter(pk=lesson_id).first()
        if not lesson:
            return APIResponse(code=1, msg='Lesson does not exist')

    lesson_date = None
    if request.data.get('lesson_date'):
        lesson_date = parse_date(str(request.data.get('lesson_date')))
        if not lesson_date:
            return APIResponse(code=1, msg='Lesson date is invalid')

    comment = StudentComment.objects.create(
        student=student,
        lesson=lesson,
        lesson_date=lesson_date,
        content=content,
        created_by=request.user,
    )
    if lesson and lesson_date:
        StudentAttendance.objects.filter(
            student=student,
            lesson=lesson,
            lesson_date=lesson_date,
        ).delete()
    return APIResponse(
        code=0,
        msg='Comment saved',
        data={
            'id': comment.id,
            'content': comment.content,
            'created_by': request.user.nickname or request.user.username,
            'created_time': comment.created_time.strftime('%Y-%m-%d %H:%M:%S'),
        },
    )


def _comment_row(comment):
    lesson = comment.lesson
    thing = lesson.thing if lesson else None
    creator = comment.created_by
    course_name = thing.title if thing else _course_from_comment_content(comment.content)
    return {
        'id': comment.id,
        'student_id': comment.student_id,
        'student_name': comment.student.name,
        'parent_name': (
            comment.student.parent.nickname or comment.student.parent.username
            if comment.student.parent else ''
        ),
        'lesson_date': comment.lesson_date.isoformat() if comment.lesson_date else '',
        'course': course_name,
        'room': thing.tag.title if thing and thing.tag else '',
        'content': comment.content,
        'created_by': (creator.nickname or creator.username) if creator else 'Imported record',
        'created_time': comment.created_time.strftime('%Y-%m-%d %H:%M:%S'),
    }


@api_view(['GET'])
@authentication_classes([AdminOrTeacherTokenAuthtication])
def comment_list(request):
    comments = StudentComment.objects.select_related(
        'student', 'student__parent', 'lesson__thing', 'lesson__thing__tag', 'created_by',
    ).all()

    keyword = str(request.GET.get('keyword') or '').strip()
    if keyword:
        comments = comments.filter(
            Q(student__name__icontains=keyword)
            | Q(student__parent__username__icontains=keyword)
            | Q(student__parent__nickname__icontains=keyword)
            | Q(content__icontains=keyword)
        )

    course = str(request.GET.get('course') or '').strip()
    if course:
        comments = comments.filter(
            Q(lesson__thing__title=course)
            | Q(lesson__isnull=True, content__icontains=f'Course: {course}')
            | Q(lesson__isnull=True, content__icontains=f', {course},')
        )

    date_from = parse_date(str(request.GET.get('date_from') or ''))
    date_to = parse_date(str(request.GET.get('date_to') or ''))
    if date_from:
        comments = comments.filter(
            Q(lesson_date__gte=date_from)
            | Q(lesson_date__isnull=True, created_time__date__gte=date_from)
        )
    if date_to:
        comments = comments.filter(
            Q(lesson_date__lte=date_to)
            | Q(lesson_date__isnull=True, created_time__date__lte=date_to)
        )

    total = comments.count()
    try:
        page = max(int(request.GET.get('page') or 1), 1)
        page_size = min(max(int(request.GET.get('page_size') or 20), 1), 100)
    except (TypeError, ValueError):
        page, page_size = 1, 20
    start = (page - 1) * page_size
    rows = [
        _comment_row(comment)
        for comment in comments.order_by('-lesson_date', '-created_time')[start:start + page_size]
    ]
    courses = set(
        StudentComment.objects.exclude(lesson__thing__title__isnull=True)
        .exclude(lesson__thing__title='')
        .values_list('lesson__thing__title', flat=True)
        .distinct()
    )
    for content in StudentComment.objects.filter(lesson__isnull=True).values_list('content', flat=True):
        imported_course = _course_from_comment_content(content)
        if imported_course:
            courses.add(imported_course)
    return APIResponse(
        code=0,
        msg='Comments loaded',
        data={'rows': rows, 'total': total, 'courses': sorted(courses, key=str.lower)},
    )


def _parse_comment_time(raw_value):
    value = str(raw_value or '').strip()
    if not value:
        return None

    formats = (
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%Y-%m-%d',
        '%m/%d/%Y %H:%M:%S',
        '%m/%d/%Y %H:%M',
        '%m/%d/%Y',
    )
    for date_format in formats:
        try:
            parsed = datetime.strptime(value, date_format)
            if date_format in ('%Y-%m-%d', '%m/%d/%Y'):
                parsed = parsed.replace(hour=12)
            if not settings.USE_TZ:
                return parsed
            return timezone.make_aware(parsed, timezone.get_current_timezone())
        except ValueError:
            continue
    return None


def _parse_comment_date(raw_value):
    if isinstance(raw_value, datetime):
        return raw_value.date()
    if isinstance(raw_value, date):
        return raw_value
    value = str(raw_value or '').strip()
    if not value:
        return None
    parsed = parse_date(value)
    if parsed:
        return parsed
    for date_format in (
        '%Y-%m-%d %H:%M:%S',
        '%m/%d/%Y',
        '%m/%d/%y',
        '%b %d, %Y',
        '%b %d %Y',
        '%b %d',
    ):
        try:
            result = datetime.strptime(value, date_format).date()
            if '%Y' not in date_format and '%y' not in date_format:
                current_time = timezone.now()
                if timezone.is_aware(current_time):
                    current_time = timezone.localtime(current_time)
                result = result.replace(year=current_time.year)
            return result
        except ValueError:
            continue
    return None


COMMENT_COLUMN_ALIASES = {
    'student id': 'student_id',
    'child id': 'student_id',
    'student name': 'student_name',
    'student': 'student_name',
    'name': 'student_name',
    'parent username': 'parent_username',
    'parent': 'parent_username',
    'comment': 'comment',
    'comments': 'comment',
    'teacher comment': 'comment',
    'created time': 'created_time',
    'created at': 'created_time',
    'class date': 'lesson_date',
    'lesson date': 'lesson_date',
    'date': 'lesson_date',
    'course': 'course',
    'class': 'course',
    'lesson progress': 'lesson_progress',
    'progress': 'lesson_progress',
    'lesson': 'lesson_progress',
    '学生编号': 'student_id',
    '学生姓名': 'student_name',
    '学生': 'student_name',
    '家长账号': 'parent_username',
    '家长': 'parent_username',
    '评语': 'comment',
    '老师评语': 'comment',
    '创建时间': 'created_time',
    '上课日期': 'lesson_date',
    '日期': 'lesson_date',
    '课程': 'course',
    '课程进度': 'lesson_progress',
    '教案进度': 'lesson_progress',
}


def _comment_column_name(value):
    text = re.sub(r'[_\-]+', ' ', str(value or '').strip().lower())
    text = re.sub(r'\s+', ' ', text)
    return COMMENT_COLUMN_ALIASES.get(text, text.replace(' ', '_'))


def _xlsx_value(value):
    if isinstance(value, datetime):
        return value.strftime('%Y-%m-%d %H:%M:%S')
    if isinstance(value, date):
        return value.isoformat()
    return '' if value is None else str(value).strip()


def _parse_wide_comment(value):
    content = _xlsx_value(value).strip()
    if not content:
        return None
    first_line = next((line.strip() for line in content.splitlines() if line.strip()), '')
    parts = [part.strip() for part in first_line.split(',')]
    lesson_date = _parse_comment_date(parts[0]) if parts else None
    return {
        'comment': content,
        'lesson_date': lesson_date.isoformat() if lesson_date else '',
        'course': parts[1] if len(parts) > 1 else '',
    }


def _course_from_comment_content(content):
    first_line = next((line.strip() for line in str(content or '').splitlines() if line.strip()), '')
    if first_line.lower().startswith('course:'):
        return first_line.split(':', 1)[1].strip()
    parts = [part.strip() for part in first_line.split(',')]
    if len(parts) > 1 and _parse_comment_date(parts[0]):
        return parts[1]
    return ''


def _xlsx_comment_rows(upload):
    try:
        workbook = load_workbook(upload, read_only=True, data_only=True)
        sheet = workbook.active
        values = list(sheet.iter_rows(values_only=True))
    except Exception as exc:
        raise ValueError('The Excel file could not be read') from exc
    finally:
        try:
            workbook.close()
        except (NameError, AttributeError):
            pass

    header_index = None
    headers = []
    for index, row in enumerate(values[:30]):
        candidate = [_comment_column_name(value) for value in row]
        if 'student_id' in candidate or 'student_name' in candidate:
            header_index = index
            headers = candidate
            break
    if header_index is None:
        raise ValueError('Excel needs a Student name or Student ID column')

    rows = []
    has_comment_column = 'comment' in headers
    student_columns = {
        index for index, header in enumerate(headers)
        if header in {'student_id', 'student_name', 'parent_username'}
    }
    for values_row in values[header_index + 1:]:
        base = {
            header: _xlsx_value(values_row[index] if index < len(values_row) else '')
            for index, header in enumerate(headers)
            if header
        }
        if has_comment_column:
            if any(base.values()):
                rows.append(base)
            continue

        identity = {
            headers[index]: _xlsx_value(values_row[index] if index < len(values_row) else '')
            for index in student_columns
        }
        for index, cell in enumerate(values_row):
            if index in student_columns:
                continue
            parsed = _parse_wide_comment(cell)
            if parsed:
                rows.append({**identity, **parsed})
    return rows


def _resolve_comment_student(row):
    student_id = str(row.get('student_id') or row.get('child_id') or '').strip()
    if student_id:
        return Child.objects.filter(pk=student_id).select_related('parent').first()

    student_name = str(row.get('student_name') or row.get('name') or '').strip()
    parent_username = str(row.get('parent_username') or row.get('parent') or '').strip()
    if not student_name:
        return None

    students = Child.objects.select_related('parent').filter(name__iexact=student_name)
    if parent_username:
        students = students.filter(
            Q(parent__username__iexact=parent_username)
            | Q(parent__nickname__iexact=parent_username)
        )
    return students.first()


def _resolve_comment_lesson(student, course_name, lesson_date):
    if not course_name:
        return None
    orders = Order.objects.filter(
        child=student,
        thing__isnull=False,
        status__in=[2, 6, 8],
    ).select_related('thing')
    if lesson_date:
        day_start = datetime.combine(lesson_date, time.min)
        day_end = datetime.combine(lesson_date, time.max)
        if settings.USE_TZ:
            day_start = timezone.make_aware(day_start, timezone.get_current_timezone())
            day_end = timezone.make_aware(day_end, timezone.get_current_timezone())
        orders = orders.filter(
            Q(expect_time__isnull=True) | Q(expect_time__lte=day_end),
            Q(return_time__isnull=True) | Q(return_time__gte=day_start),
        )
    target_key = re.sub(r'[^a-z0-9]+', '', course_name.lower()).replace('junior', 'jr')
    order = next((
        item for item in orders.order_by('-expect_time')
        if re.sub(r'[^a-z0-9]+', '', (item.thing.title or '').lower()).replace('junior', 'jr') == target_key
    ), None)
    return Lesson.objects.filter(thing=order.thing).first() if order else None


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
def import_comments(request):
    rows = request.data.get('rows')
    raw_text = str(request.data.get('text', '')).strip()
    upload = request.FILES.get('file') or request.FILES.get('csv')

    if upload:
        filename = str(getattr(upload, 'name', '')).lower()
        if filename.endswith(('.xlsx', '.xlsm')):
            try:
                rows = _xlsx_comment_rows(upload)
            except ValueError as exc:
                return APIResponse(code=1, msg=str(exc))
        else:
            try:
                raw_text = upload.read().decode('utf-8-sig').strip()
            except UnicodeDecodeError:
                return APIResponse(code=1, msg='CSV file must be saved as UTF-8')

    if not rows and raw_text:
        reader = csv.DictReader(io.StringIO(raw_text))
        rows = list(reader)

    if not isinstance(rows, list) or not rows:
        return APIResponse(
            code=1,
            msg='No comment rows found. Use CSV headers: student_id,comment,created_time or student_name,parent_username,comment,created_time',
        )

    created = []
    errors = []
    with transaction.atomic():
        for index, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                errors.append({'row': index, 'error': 'Invalid row format'})
                continue

            row = {_comment_column_name(key): value for key, value in row.items()}
            content = str(row.get('comment') or row.get('content') or '').strip()
            progress = str(row.get('lesson_progress') or '').strip()
            if progress and progress not in content:
                content = f'{progress}\n\n{content}'.strip()
            if not content:
                errors.append({'row': index, 'error': 'Comment cannot be empty'})
                continue
            if len(content) > 2000:
                errors.append({'row': index, 'error': 'Comment is too long'})
                continue

            student = _resolve_comment_student(row)
            if not student:
                errors.append({'row': index, 'error': 'Student not found'})
                continue

            lesson_date = _parse_comment_date(row.get('lesson_date'))
            course_name = str(row.get('course') or '').strip()
            lesson = _resolve_comment_lesson(student, course_name, lesson_date)
            if course_name and not lesson and not _course_from_comment_content(content):
                content = f'Course: {course_name}\n{content}'

            duplicate = StudentComment.objects.filter(
                student=student,
                lesson_date=lesson_date,
                content=content,
            ).exists()
            if duplicate:
                continue

            comment = StudentComment.objects.create(
                student=student,
                lesson=lesson,
                lesson_date=lesson_date,
                content=content,
                created_by=request.user,
            )
            imported_time = _parse_comment_time(
                row.get('created_time') or row.get('time')
            )
            if imported_time:
                StudentComment.objects.filter(pk=comment.pk).update(created_time=imported_time)
                comment.created_time = imported_time

            created.append(
                {
                    'id': comment.id,
                    'student_id': student.id,
                    'student_name': student.name,
                    'created_time': comment.created_time.strftime('%Y-%m-%d %H:%M:%S'),
                }
            )

    duplicate_count = len(rows) - len(created) - len(errors)
    return APIResponse(
        code=0,
        msg=f'Imported {len(created)} comments',
        data={
            'created_count': len(created),
            'duplicate_count': duplicate_count,
            'error_count': len(errors),
            'created': created,
            'errors': errors,
        },
    )


def _student_payload(request):
    """Normalize the small admin form before passing it to the model serializer."""
    data = request.data.copy()
    name = str(data.get('name', '')).strip()
    if not name:
        return None, 'Student name is required'
    if len(name) > 30:
        return None, 'Student name is too long'

    data['name'] = name
    parent_id = data.get('parent')
    if parent_id in (None, ''):
        data['parent'] = None
    else:
        try:
            parent = User.objects.get(pk=parent_id, role='1', status='0')
        except (User.DoesNotExist, TypeError, ValueError):
            return None, 'Selected parent account does not exist or is inactive'
        data['parent'] = parent.id

    for field in ('gender', 'remark'):
        if data.get(field) == '':
            data[field] = None
    return data, None


def _enrollment_window(term, params):
    start_value = params.get('start_date')
    end_value = params.get('end_date')
    if not term.expect_time or not term.return_time:
        if start_value or end_value:
            return None, 'This term has no dates to contain a custom enrollment'
        return (None, None), None

    try:
        start_date = parse_date(start_value) if start_value else term.expect_time.date()
        end_date = parse_date(end_value) if end_value else term.return_time.date()
    except ValueError:
        return None, 'Use YYYY-MM-DD for class dates'
    if start_date is None or end_date is None:
        return None, 'Use YYYY-MM-DD for class dates'
    if start_date > end_date:
        return None, 'Class start date must be on or before the end date'
    if start_date < term.expect_time.date() or end_date > term.return_time.date():
        return None, 'Class dates must be within the selected term'

    start = max(term.expect_time, datetime.combine(start_date, time.min)) if start_value else term.expect_time
    end = min(term.return_time, datetime.combine(end_date, time.max)) if end_value else term.return_time
    return (start, end), None


def _active_enrollment_count(thing, term, start_date=None, end_date=None, orders=None):
    """Count peak concurrent students in the requested date and room/time window."""
    if not thing or not thing.tag or not thing.time or not thing.day:
        return Order.objects.filter(
            thing=thing,
            term=term,
            child__isnull=False,
            status__in=[2, 6],
            trial_package_requests__isnull=True,
        ).count()

    def minutes(label):
        match = re.fullmatch(r'\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*', label or '')
        if not match:
            return None
        h1, m1, h2, m2 = map(int, match.groups())
        return h1 * 60 + m1, h2 * 60 + m2

    target = minutes(thing.time.time)
    if orders is None:
        orders = Order.objects.filter(
            thing__tag=thing.tag, thing__day=thing.day,
            child__isnull=False,
            status__in=[2, 6],
            trial_package_requests__isnull=True,
        ).select_related('thing__time', 'term')
    intervals = []
    for order in orders:
        if not order.thing_id or order.thing.tag_id != thing.tag_id or order.thing.day != thing.day:
            continue
        span = minutes(order.thing.time.time) if order.thing.time else None
        if target and span:
            left, right = max(target[0], span[0]), min(target[1], span[1])
            if left >= right:
                continue
        elif order.thing.time_id != thing.time_id:
            continue
        else:
            left, right = 0, 1
        start = order.expect_time or (order.term.expect_time if order.term else None)
        end = order.return_time or (order.term.return_time if order.term else None)
        start = max(start.date() if start else datetime.min.date(),
                    start_date or (term.expect_time.date() if term.expect_time else datetime.min.date()))
        end = min(end.date() if end else datetime.max.date(),
                  end_date or (term.return_time.date() if term.return_time else datetime.max.date()))
        if start <= end:
            weekday = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'].index(thing.day)
            first_day = start + timedelta(days=(weekday - start.weekday()) % 7)
            if first_day <= end:
                intervals.append((first_day, end, left, right, order.child_id))
    # Peak concurrent students across overlapping terms and partial-hour classes.
    return max((
        len({child for begin, end, left, right, child in intervals
             if begin <= date <= end and left <= minute < right})
        for date in {item[0] for item in intervals}
        for minute in {item[2] for item in intervals}
    ), default=0)


def _slot_payload(thing, term, start_date=None, end_date=None, orders=None):
    capacity = thing.tag.seat if thing.tag else None
    enrolled_count = _active_enrollment_count(
        thing, term, start_date, end_date, orders=orders,
    )
    available_seats = None if capacity is None else max(int(capacity) - enrolled_count, 0)
    return {
        'id': thing.id,
        'slot_key': f'{thing.tag_id}:{thing.day}:{thing.time_id}',
        'room_id': thing.tag_id,
        'time_id': thing.time_id,
        'new_class': thing.pk is None,
        'title': thing.title,
        'day': thing.day,
        'time': thing.time.time if thing.time else None,
        'room': thing.tag.title if thing.tag else None,
        'capacity': capacity,
        'enrolled_count': enrolled_count,
        'available_seats': available_seats,
        'term_id': term.id,
        'term_title': term.title,
    }


def _resolve_enrollment_selection(params):
    try:
        term = Term.objects.get(pk=params.get('term'))
        if params.get('thing'):
            thing = Thing.objects.select_related('tag', 'time').get(
                pk=params.get('thing'), status='0',
            )
            room_id = thing.tag_id
        else:
            room_id = int(params.get('room'))
            thing = None
        Tag.objects.select_for_update().get(pk=room_id)
        if thing is None:
            candidates = candidate_classes(
                term, str(params.get('course') or '').strip(),
                params.get('day'), int(params.get('time')),
            )
            thing = next((item for item in candidates if item.tag_id == room_id), None)
            if thing is None:
                return None, 'This room or time is no longer available'
    except (Term.DoesNotExist, Thing.DoesNotExist, Tag.DoesNotExist, TypeError, ValueError):
        return None, 'Selected term or class does not exist'

    window, error = _enrollment_window(term, params)
    if error:
        return None, error
    start, end = window
    if not course_allowed(room_id, term, thing.title, thing.day):
        return None, 'This course is no longer allowed in this room for the selected term'
    return (term, thing, start, end), None


def _recurring_student_conflict(student, thing, start, end, existing_orders=None):
    if not start or not end:
        return student_slot_conflict(student, thing)
    if existing_orders is None:
        existing_orders = Order.objects.filter(
            child=student,
            status__in=[2, 6],
            expect_time__lte=end,
            return_time__gte=start,
        ).select_related('thing', 'thing__time', 'thing__tag')
    for order in existing_orders:
        if things_overlap(order.thing, thing):
            return f'Schedule conflict: this student already has {thing_label(order.thing)} at this time'
    return None


def _ensure_class_saved(thing):
    if thing.pk is not None:
        return
    template = Thing.objects.filter(title__iexact=thing.title, status='0').first()
    if template:
        thing.classification = template.classification
        thing.cover = template.cover
        thing.price = template.price
    thing.save()
    Lesson.objects.get_or_create(thing=thing)


@api_view(['GET'])
@authentication_classes([AdminTokenAuthtication])
def available_slots(request):
    """Return permitted existing or not-yet-materialized class slots."""
    term_id = request.GET.get('term')
    course = str(request.GET.get('course') or '').strip()
    day = str(request.GET.get('day') or '').strip()
    time_id = request.GET.get('time')

    if not term_id or not course:
        return APIResponse(code=1, msg='Term and course are required')

    try:
        term = Term.objects.get(pk=term_id)
    except (Term.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Term does not exist')

    window, error = _enrollment_window(term, request.GET)
    if error:
        return APIResponse(code=1, msg=error)
    start, end = window

    try:
        things = candidate_classes(term, course, day, int(time_id) if time_id else None)
    except (TypeError, ValueError):
        return APIResponse(code=1, msg='Invalid time')
    capacity_orders = list(Order.objects.filter(
        child__isnull=False,
        thing__isnull=False,
        thing__tag_id__in={thing.tag_id for thing in things},
        thing__day__in={thing.day for thing in things},
        status__in=[2, 6],
        trial_package_requests__isnull=True,
    ).select_related('thing__tag', 'thing__time', 'term'))
    slots = [_slot_payload(
        thing, term, start.date() if start else None,
        end.date() if end else None, orders=capacity_orders,
    ) for thing in things]
    student_id = request.GET.get('student')
    if student_id:
        try:
            student = Child.objects.get(pk=student_id)
        except (Child.DoesNotExist, TypeError, ValueError):
            return APIResponse(code=1, msg='Student does not exist')
        existing_orders = list(Order.objects.filter(
            child=student,
            status__in=[2, 6],
            expect_time__lte=end,
            return_time__gte=start,
        ).select_related('thing', 'thing__time', 'thing__tag')) if start and end else None
        for thing, slot in zip(things, slots):
            slot['conflict'] = _recurring_student_conflict(
                student, thing, start, end, existing_orders=existing_orders,
            )
    return APIResponse(code=0, msg='Available slots loaded', data=slots)


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def quick_create(request):
    """Create an administrator-entered student and their first active enrollment."""
    data, error = _student_payload(request)
    if error:
        return APIResponse(code=1, msg=error)

    selection, error = _resolve_enrollment_selection(request.data)
    if error:
        return APIResponse(code=1, msg=error)
    term, thing, start, end = selection
    parent = None
    if data.get('parent'):
        parent = User.objects.get(pk=data['parent'])

    if parent and Child.objects.filter(name=data['name'], parent=parent).exists():
        return APIResponse(code=1, msg='This parent already has a student with the same name')

    capacity = thing.tag.seat if thing.tag else None
    if capacity is not None and _active_enrollment_count(
        thing, term, start.date() if start else None, end.date() if end else None,
    ) >= int(capacity):
        return APIResponse(code=1, msg=f'{thing.title} is full for {thing.day} {thing.time.time if thing.time else ""}')

    with transaction.atomic():
        _ensure_class_saved(thing)
        student = Child.objects.create(
            parent=parent,
            name=data['name'],
            age=data.get('age'),
            gender=data.get('gender'),
            remark=data.get('remark'),
        )
        Order.objects.create(
            order_number=str(utils.get_timestamp()),
            user=parent,
            thing=thing,
            count=1,
            num=1,
            child=student,
            expect_time=start,
            return_time=end,
            term=term,
            amount='0',
            status=6,
            pay_time=timezone.now(),
            receiver_name=student.name,
            receiver_phone=parent.mobile if parent else None,
            remark='Admin created',
        )
        record_student_created(student, 'admin_quick', request.user)

    return APIResponse(
        code=0,
        msg='Student and first class created',
        data={
            'student_id': student.id,
            'student_name': student.name,
            'slot': _slot_payload(thing, term, start.date() if start else None,
                                  end.date() if end else None),
        },
    )


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def add_course(request):
    """Add a new active enrollment to an existing student."""
    try:
        student = Child.objects.select_for_update().select_related('parent').get(
            pk=request.data.get('student'),
        )
    except (Child.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Student does not exist')

    open_trial_sessions = latest_open_trial_sessions(student)
    if open_trial_sessions and not trial_package_has_ended(open_trial_sessions):
        return APIResponse(
            code=1,
            msg='The final trial session must end before adding a formal course',
        )

    selection, error = _resolve_enrollment_selection(request.data)
    if error:
        return APIResponse(code=1, msg=error)
    term, thing, start, end = selection

    duplicates = Order.objects.filter(
        child=student,
        status__in=[2, 6],
    )
    if thing.pk is not None:
        duplicates = duplicates.filter(thing=thing)
    else:
        duplicates = duplicates.filter(
            thing__title__iexact=thing.title,
            thing__tag_id=thing.tag_id,
            thing__day=thing.day,
            thing__time_id=thing.time_id,
        )
    if start and end:
        duplicates = duplicates.filter(expect_time__lte=end, return_time__gte=start)
    duplicate = duplicates.exists()
    if duplicate:
        return APIResponse(code=1, msg='This student is already enrolled in this class for the selected dates')

    conflict = _recurring_student_conflict(student, thing, start, end)
    if conflict:
        return APIResponse(code=1, msg=conflict)

    capacity = thing.tag.seat if thing.tag else None
    if capacity is not None and _active_enrollment_count(
        thing, term, start.date() if start else None, end.date() if end else None,
    ) >= int(capacity):
        return APIResponse(
            code=1,
            msg=f'{thing.title} is full for {thing.day} {thing.time.time if thing.time else ""}',
        )

    _ensure_class_saved(thing)
    order = Order.objects.create(
        order_number=str(utils.get_timestamp()),
        user=student.parent,
        thing=thing,
        count=1,
        num=1,
        child=student,
        expect_time=start,
        return_time=end,
        term=term,
        amount='0',
        status=6,
        pay_time=timezone.now(),
        receiver_name=student.name,
        receiver_phone=student.parent.mobile if student.parent else None,
        remark='Admin added course',
    )
    lesson, _ = Lesson.objects.get_or_create(thing=thing)
    lesson.students.add(student)
    converted_sessions = record_trial_conversion(student, order, request.user)

    return APIResponse(
        code=0,
        msg='Course added to student',
        data={
            'order_id': order.id,
            'student_id': student.id,
            'converted_trial_sessions': converted_sessions,
            'slot': _slot_payload(
                thing, term, start.date() if start else None, end.date() if end else None,
            ),
        },
    )


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def end_course(request):
    """End one enrollment on a chosen cutoff date without deleting its history."""
    try:
        end_date = parse_date(str(request.data.get('end_date', '')))
    except ValueError:
        end_date = None
    if not end_date:
        return APIResponse(code=1, msg='A valid end date is required')

    try:
        order = Order.objects.select_for_update().select_related(
            'child', 'thing', 'thing__time', 'thing__tag', 'term',
        ).get(
            pk=request.data.get('order_id'),
            child_id=request.data.get('student_id'),
            status__in=[2, 6],
            thing__isnull=False,
        )
    except (Order.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Active course enrollment does not exist')

    start_value = order.expect_time or (order.term.expect_time if order.term else None)
    current_end_value = order.return_time or (order.term.return_time if order.term else None)
    if not start_value or not current_end_value:
        return APIResponse(code=1, msg='This enrollment has no valid date range')
    if end_date < start_value.date():
        return APIResponse(code=1, msg='End date cannot be before the course start date')
    if end_date > current_end_value.date():
        return APIResponse(code=1, msg='End date cannot extend the current enrollment')

    order.return_time = datetime.combine(end_date, time.max)
    order.num = 0
    order.save(update_fields=['return_time', 'num'])

    return APIResponse(
        code=0,
        msg='Course ended; past records have been preserved',
        data={
            'order_id': order.id,
            'student_id': order.child_id,
            'class_name': order.thing.title,
            'end_date': end_date.isoformat(),
        },
    )


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def freeze_course(request):
    """Create or update a temporary pause without changing the enrollment."""
    start_date = parse_date(str(request.data.get('start_date', '')))
    resume_date = parse_date(str(request.data.get('resume_date', '')))
    if not start_date or not resume_date:
        return APIResponse(code=1, msg='Valid freeze and resume dates are required')
    if resume_date <= start_date:
        return APIResponse(code=1, msg='Resume date must be after the freeze start date')

    try:
        order = Order.objects.select_for_update().select_related(
            'child', 'thing', 'term',
        ).get(
            pk=request.data.get('order_id'),
            child_id=request.data.get('student_id'),
            status__in=[2, 6],
            thing__isnull=False,
        )
    except (Order.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Active course enrollment does not exist')

    enrollment_start = order.expect_time or (order.term.expect_time if order.term else None)
    enrollment_end = order.return_time or (order.term.return_time if order.term else None)
    if not enrollment_start or not enrollment_end:
        return APIResponse(code=1, msg='This enrollment has no valid date range')
    if start_date < enrollment_start.date() or resume_date > enrollment_end.date():
        return APIResponse(code=1, msg='Freeze dates must stay within the enrollment period')

    freeze_id = request.data.get('freeze_id')
    freeze = None
    if freeze_id:
        try:
            freeze = CourseFreeze.objects.select_for_update().get(
                pk=freeze_id,
                order=order,
                student=order.child,
                status='active',
            )
        except (CourseFreeze.DoesNotExist, TypeError, ValueError):
            return APIResponse(code=1, msg='Active course freeze does not exist')

    today = datetime.now(ZoneInfo('America/Toronto')).date()
    if freeze and today >= freeze.resume_date:
        return APIResponse(code=1, msg='Completed freezes cannot be edited')

    overlaps = CourseFreeze.objects.filter(
        order=order,
        student=order.child,
        status='active',
        start_date__lt=resume_date,
        resume_date__gt=start_date,
    )
    if freeze:
        overlaps = overlaps.exclude(pk=freeze.pk)
    if overlaps.exists():
        return APIResponse(code=1, msg='This course already has an overlapping freeze')

    reason = str(request.data.get('reason', '') or '').strip()[:500]
    if freeze:
        freeze.start_date = start_date
        freeze.resume_date = resume_date
        freeze.reason = reason
        freeze.save(update_fields=['start_date', 'resume_date', 'reason', 'updated_time'])
        message = 'Course freeze updated'
    else:
        freeze = CourseFreeze.objects.create(
            student=order.child,
            order=order,
            start_date=start_date,
            resume_date=resume_date,
            reason=reason,
            created_by=request.user,
        )
        message = 'Course frozen for the selected period'

    return APIResponse(
        code=0,
        msg=message,
        data={
            'freeze_id': freeze.id,
            'order_id': order.id,
            'student_id': order.child_id,
            'start_date': freeze.start_date.isoformat(),
            'resume_date': freeze.resume_date.isoformat(),
        },
    )


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def resume_course(request):
    """Resume a current freeze now, or cancel a freeze that has not started."""
    try:
        freeze = CourseFreeze.objects.select_for_update().select_related('order').get(
            pk=request.data.get('freeze_id'),
            student_id=request.data.get('student_id'),
            status='active',
        )
    except (CourseFreeze.DoesNotExist, TypeError, ValueError):
        return APIResponse(code=1, msg='Active course freeze does not exist')

    today = datetime.now(ZoneInfo('America/Toronto')).date()
    if today >= freeze.resume_date:
        return APIResponse(code=1, msg='This course freeze has already completed')

    if today <= freeze.start_date:
        freeze.status = 'reverted'
        freeze.reverted_by = request.user
        freeze.reverted_time = timezone.now()
        freeze.save(update_fields=['status', 'reverted_by', 'reverted_time', 'updated_time'])
        message = 'Scheduled course freeze canceled'
        action = 'canceled'
    else:
        freeze.resume_date = today
        freeze.save(update_fields=['resume_date', 'updated_time'])
        message = 'Course resumed today'
        action = 'resumed'

    return APIResponse(
        code=0,
        msg=message,
        data={
            'freeze_id': freeze.id,
            'order_id': freeze.order_id,
            'student_id': freeze.student_id,
            'action': action,
            'resume_date': freeze.resume_date.isoformat(),
        },
    )


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
@transaction.atomic
def create(request):
    data, error = _student_payload(request)
    if error:
        return APIResponse(code=1, msg=error)

    parent_id = data.get('parent')
    if parent_id and Child.objects.filter(name=data['name'], parent_id=parent_id).exists():
        return APIResponse(code=1, msg='This parent already has a student with the same name')

    serializer = AdminStudentSerializer(data=data)
    if serializer.is_valid():
        student = serializer.save()
        record_student_created(student, 'admin', request.user)
        return APIResponse(code=0, msg='创建成功', data=serializer.data)

    utils.log_error(request, f'添加student输入参数错误: {serializer.errors}')
    return APIResponse(code=1, msg='创建失败，请检查学生资料')


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
def update(request):
    try:
        pk = request.GET.get('id', -1)
        student = Child.objects.get(pk=pk)
    except Child.DoesNotExist:
        return APIResponse(code=1, msg='Student不存在')

    data, error = _student_payload(request)
    if error:
        return APIResponse(code=1, msg=error)

    parent_id = data.get('parent')
    if parent_id and Child.objects.filter(
        name=data['name'], parent_id=parent_id,
    ).exclude(pk=student.pk).exists():
        return APIResponse(code=1, msg='This parent already has a student with the same name')

    serializer = AdminStudentSerializer(student, data=data)
    if serializer.is_valid():
        serializer.save()
        if 'parent' in request.data:
            Order.objects.filter(child=student).update(
                user=student.parent,
                receiver_phone=student.parent.mobile if student.parent else None,
            )
        return APIResponse(code=0, msg='更新成功', data=serializer.data)

    utils.log_error(request, f'修改student输入参数错误: {serializer.errors}')
    return APIResponse(code=1, msg='更新失败，请检查学生资料')


@api_view(['POST'])
@authentication_classes([AdminTokenAuthtication])
def delete(request):
    try:
        ids = request.GET.get('ids')
        ids_arr = ids.split(',')
        Child.objects.filter(id__in=ids_arr).delete()
    except Exception:
        return APIResponse(code=1, msg='Student不存在')

    return APIResponse(code=0, msg='删除成功')
