from datetime import date, datetime


def assignment_for_order(order, on_date=None):
    on_date = on_date or date.today()
    if isinstance(on_date, datetime):
        on_date = on_date.date()

    assignments = getattr(order, '_report_teacher_assignments', None)
    if assignments is None:
        cache = getattr(order, '_prefetched_objects_cache', {})
        assignments = cache.get('teacher_assignments')
    if assignments is None:
        assignments = order.teacher_assignments.all()

    active = [
        assignment
        for assignment in assignments
        if assignment.effective_from <= on_date
        and (assignment.effective_to is None or assignment.effective_to >= on_date)
    ]
    if not active:
        return None
    return max(active, key=lambda assignment: (assignment.effective_from, assignment.id))
