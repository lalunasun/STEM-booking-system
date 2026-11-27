from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from CSAA.models import EnrollmentTeacherAssignment, Order, Tag
from CSAA.time_slots import normalized_time_range


EFFECTIVE_DATE = date(2026, 9, 8)
SOURCE_NOTE = 'Confirmed Room 3 split: weekdays received 2026-11-19; weekends received 2026-11-22'

ROOM3_SPLIT = (
    ('Tue', '16:00-17:00', 'Tathony', ('Cyril-OY2018',)),
    ('Tue', '16:00-17:00', 'Harsh', ('Liam-L2019',)),
    ('Tue', '17:00-18:00', 'Tathony', ('Anson-L', 'Mason-L', 'Austin-Y2013', 'Daylen-Y2017')),
    ('Tue', '18:00-19:00', 'Tathony', ('Robert-Q2014', 'Ryan-Z2016', 'Kal-H2017', 'Gavin-X2013')),
    ('Tue', '18:00-19:00', 'Harsh', ('Zachary-L2017',)),
    ('Wed', '16:00-17:00', 'Jayson', ('Kayson-S2016', 'Andy-L2016', 'Ethan-C2016')),
    ('Wed', '17:00-18:00', 'Jayson', ('Winston-L2016', 'Jay-C2017', 'Cosmas-L2017', 'Kimi-S2018')),
    ('Wed', '18:00-19:00', 'Jayson', ('Jay-C2017', 'Abigail-L2019', 'Gavin-Z2016')),
    ('Thu', '16:00-17:00', 'Tathony', ('Jonathan-J2016', 'Sunny-L2015', 'Owen-Z2018', 'William-W2016')),
    ('Thu', '17:00-18:00', 'Tathony', ('Jaydon-Y2017', 'Austin-C2016', 'William-W2016', 'Sunny-L2015')),
    ('Thu', '18:00-19:00', 'Tathony', ('Isabella-L2013', 'Nora-L2014', 'Stephanie-L2017', 'Jayden-L2017')),
    ('Fri', '16:00-17:00', 'Jayson', ('Chelsea-Z2017', 'Ryan-C2015', 'Brayden-S2018')),
    ('Fri', '17:00-18:00', 'Jayson', ('Nicholas-G2017', 'Brayden-S2018')),
    ('Fri', '18:00-19:00', 'Jayson', ('Benjamin-L2017',)),
    ('Sat', '09:00-10:00', 'Jayson', ('Max-Cao2017', 'Steven-Z2017', 'Ryan-W2015', 'Jayden-Q2016')),
    ('Sat', '09:00-10:00', 'Anna', ('Austin-P2017',)),
    ('Sat', '10:00-11:00', 'Tathony', ('Aiden-G2017', 'Tyler-T2016')),
    ('Sat', '10:00-11:00', 'Anna', ('David-S2016',)),
    ('Sat', '11:00-12:00', 'Tathony', ('Jasper-Zhuang2017', 'Jasper-M2014')),
    ('Sat', '11:00-12:00', 'Anna', ('Matthew-L2012', 'Leonard-L2016')),
    ('Sat', '13:00-14:00', 'Jayson', ('Lucas-C2012', 'Fiona-M2017')),
    ('Sat', '13:00-14:00', 'Anna', ('Marcus-M2013', 'Ares-K2013', 'Sean-L2010', 'Jeffrey-L2013')),
    ('Sat', '14:00-15:00', 'Jayson', ('Daniel-N2017', 'Caleb-T2016', 'Fiona-M2017')),
    ('Sat', '14:00-15:00', 'Anna', ('Jacob-M2016', 'Eric-Z2015')),
    ('Sat', '15:00-16:00', 'Jayson', ('Daniel-N2017', 'Marcus-L2017', 'Anderson-L2015', 'Andres-W2016', 'Alan-L2016')),
    ('Sat', '15:00-16:00', 'Anna', ('Jacob-M2016', 'Bernie-Y2015', 'Hero-C2016', 'Norman-H2016')),
    ('Sat', '16:00-17:00', 'Jayson', ('Adam-D2017', 'Jason-L2017', 'Jaydon-Y2017', 'Dylan-Z2017')),
    ('Sat', '16:00-17:00', 'Anna', ('Shane-K2017', 'Eric-Z2015', 'Vienne-W2015', 'Daniel-C2016')),
    ('Sat', '17:00-18:00', 'Jayson', ('Dylan-Z2017',)),
    ('Sat', '17:00-18:00', 'Anna', ('Evan-G2016', 'Ethan-L2016')),
    ('Sun', '09:00-10:00', 'Tathony', ('Tony-J2015',)),
    ('Sun', '10:00-11:00', 'Tathony', ('Emma-S2016', 'Jayden-W2019', 'Nicholas-S2015')),
    ('Sun', '11:00-12:00', 'Tathony', ('Emma-S2016', 'Marcus-M2016', 'Caiden-L2015')),
    ('Sun', '13:00-14:00', 'Tathony', ('Amanda-W2011', 'Aalayna-M2017')),
    ('Sun', '14:00-15:00', 'Tathony', ('Justin-F2016',)),
    ('Sun', '17:00-18:00', 'Tathony', ('Victor-W2016', 'Jerry-Y2015')),
)


def time_range_minutes(value):
    normalized = normalized_time_range(value)
    if not normalized:
        return None
    start, end = normalized.split('-')
    start_hour, start_minute = map(int, start.split(':'))
    end_hour, end_minute = map(int, end.split(':'))
    return start_hour * 60 + start_minute, end_hour * 60 + end_minute


def overlaps(first, second):
    first_range = time_range_minutes(first)
    second_range = time_range_minutes(second)
    return bool(first_range and second_range and first_range[0] < second_range[1] and second_range[0] < first_range[1])


def section_for_teacher(teacher_name):
    return 'Room 3B' if teacher_name in {'Harsh', 'Anna'} else 'Room 3A'


class Command(BaseCommand):
    help = 'Preview or apply the confirmed Room 3 teacher split.'

    def add_arguments(self, parser):
        parser.add_argument('--apply', action='store_true', help='Write assignments; otherwise preview only.')
        parser.add_argument(
            '--allow-unmatched',
            action='store_true',
            help='Apply uniquely matched rows while leaving unmatched school rows unchanged.',
        )

    def handle(self, *args, **options):
        rooms = list(Tag.objects.filter(title__iexact='Room 3'))
        if len(rooms) != 1:
            raise CommandError(f'Expected exactly one Room 3, found {len(rooms)}')
        room = rooms[0]

        orders = list(Order.objects.filter(
            thing__tag=room,
            thing__day__in=['Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
            child__isnull=False,
            thing__time__isnull=False,
            status__in=[2, 6],
        ).select_related('child', 'thing', 'thing__time', 'term'))

        planned = {}
        unmatched = []
        ambiguous = []
        for day, time_label, teacher_name, student_names in ROOM3_SPLIT:
            for student_name in student_names:
                matches = [
                    order for order in orders
                    if order.child.name == student_name
                    and order.thing.day == day
                    and overlaps(order.thing.time.time, time_label)
                ]
                if not matches:
                    unmatched.append(f'{day} {time_label} | {student_name} | {teacher_name}')
                    continue
                # Course changes split one student's history into consecutive orders.
                # Keep the confirmed teacher on every matching segment so reports retain history.
                for order in matches:
                    effective_from = max(
                        EFFECTIVE_DATE,
                        order.expect_time.date() if order.expect_time else EFFECTIVE_DATE,
                    )
                    candidate = {
                        'order': order,
                        'teacher_name': teacher_name,
                        'section_label': section_for_teacher(teacher_name),
                        'effective_from': effective_from,
                    }
                    existing = planned.get(order.id)
                    if existing and (
                        existing['teacher_name'] != teacher_name
                        or existing['section_label'] != candidate['section_label']
                    ):
                        ambiguous.append(
                            f'Order {order.id} ({student_name}) matched conflicting teachers '
                            f'{existing["teacher_name"]} and {teacher_name}'
                        )
                        continue
                    planned[order.id] = candidate

        self.stdout.write(f'Room 3 assignment preview: {len(planned)} enrollment records')
        for item in sorted(planned.values(), key=lambda row: (row['order'].thing.day, row['order'].thing.time.time, row['order'].child.name)):
            order = item['order']
            self.stdout.write(
                f'order {order.id} | {order.child.name} | {order.thing.day} {order.thing.time.time} | '
                f'{item["section_label"]} | {item["teacher_name"]} | from {item["effective_from"]}'
            )

        if unmatched:
            self.stderr.write('Unmatched school rows:')
            for row in unmatched:
                self.stderr.write(f'  {row}')
        if ambiguous:
            self.stderr.write('Ambiguous school rows:')
            for row in ambiguous:
                self.stderr.write(f'  {row}')
        if ambiguous or (unmatched and not options['allow_unmatched']):
            raise CommandError(
                f'Room 3 split was not written: {len(unmatched)} unmatched, {len(ambiguous)} ambiguous.'
            )

        if not options['apply']:
            self.stdout.write('Preview only. Pass --apply to save.')
            return

        created = 0
        updated = 0
        with transaction.atomic():
            for item in planned.values():
                _, was_created = EnrollmentTeacherAssignment.objects.update_or_create(
                    order=item['order'],
                    effective_from=item['effective_from'],
                    defaults={
                        'teacher_name': item['teacher_name'],
                        'section_label': item['section_label'],
                        'effective_to': None,
                        'source_note': SOURCE_NOTE,
                    },
                )
                created += int(was_created)
                updated += int(not was_created)
        self.stdout.write(self.style.SUCCESS(
            f'Room 3 assignments saved: {created} created, {updated} updated; '
            f'{len(unmatched)} unmatched school rows left unchanged.'
        ))
