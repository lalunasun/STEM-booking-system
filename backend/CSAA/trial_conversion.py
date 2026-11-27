from django.utils import timezone

from CSAA.models import AdminTrialSession


def trial_session_has_ended(session, now=None):
    current = now or timezone.now()
    if timezone.is_aware(current):
        current = timezone.localtime(current)
    if session.session_date != current.date():
        return session.session_date < current.date()
    return session.ends_at <= current.time().replace(tzinfo=None)


def trial_package_has_ended(sessions, now=None):
    return bool(sessions) and all(trial_session_has_ended(session, now) for session in sessions)


def latest_open_trial_sessions(student):
    latest = AdminTrialSession.objects.filter(
        student=student,
        status='active',
        converted_time__isnull=True,
    ).order_by('-created_time', '-id').first()
    if not latest:
        return []
    return list(AdminTrialSession.objects.filter(
        student=student,
        package_key=latest.package_key,
        status='active',
    ).order_by('session_index'))


def record_trial_conversion(student, order, recorded_by=None):
    """Link the student's latest active trial package to a formal enrollment."""
    latest = AdminTrialSession.objects.filter(
        student=student,
        status='active',
        converted_time__isnull=True,
    ).order_by('-created_time', '-id').first()
    if not latest:
        return 0
    recorded_time = timezone.now()
    return AdminTrialSession.objects.filter(
        student=student,
        package_key=latest.package_key,
        converted_time__isnull=True,
    ).update(
        converted_order=order,
        converted_time=recorded_time,
        conversion_recorded_by=recorded_by,
        outcome_status='converted',
        outcome_note='',
        outcome_time=recorded_time,
        outcome_recorded_by=recorded_by,
    )
