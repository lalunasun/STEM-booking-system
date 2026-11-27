import datetime as dt

from django.test import TestCase

from CSAA.models import (
    Child,
    DailyStudentAdjustment,
    EnrollmentTeacherAssignment,
    Lesson,
    Order,
    RoomSectionTeacherAssignment,
    Tag,
    Term,
    Thing,
    Time,
    User,
)
from CSAA.teacher_assignments import assignment_for_order


class Room3AssignmentTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create(
            username='room3-admin', role='0', status='0', admin_token='room3-admin-token',
        )
        self.headers = {'HTTP_ADMINTOKEN': self.admin.admin_token}
        self.room = Tag.objects.create(title='Room 3', seat=8)
        self.time = Time.objects.create(time='18:00-19:00')
        self.thing = Thing.objects.create(
            title='Spike', tag=self.room, time=self.time, day='Fri', status='0',
        )
        self.lesson = Lesson.objects.create(thing=self.thing)
        self.term = Term.objects.create(
            title='Room 3 Term',
            expect_time=dt.datetime(2026, 9, 1),
            return_time=dt.datetime(2027, 6, 30, 23, 59, 59),
        )
        self.student_a = Child.objects.create(name='Room3 New A')
        self.student_b = Child.objects.create(name='Room3 New B')
        self.order_a = self.make_order(self.student_a, 'ROOM3ASSIGN01')
        self.order_b = self.make_order(self.student_b, 'ROOM3ASSIGN02')

    def make_order(self, student, number):
        return Order.objects.create(
            order_number=number,
            child=student,
            thing=self.thing,
            term=self.term,
            status=6,
            expect_time=self.term.expect_time,
            return_time=self.term.return_time,
        )

    def assign(self, order, section='Room 3A', teacher='Jayson', date='2026-11-27'):
        payload = {
            'order_id': order.id,
            'section_label': section,
            'effective_date': date,
        }
        if teacher is not None:
            payload['teacher_name'] = teacher
        return self.client.post(
            '/CSAA/admin/room3Assignment/assignStudent', payload, **self.headers,
        ).json()

    def test_first_student_assignment_creates_section_teacher_schedule(self):
        response = self.assign(self.order_a)

        self.assertEqual(response['code'], 0, response)
        section = RoomSectionTeacherAssignment.objects.get()
        self.assertEqual(section.section_label, 'Room 3A')
        self.assertEqual(section.teacher_name, 'Jayson')
        assignment = assignment_for_order(self.order_a, dt.date(2026, 11, 27))
        self.assertEqual(assignment.section_label, 'Room 3A')
        self.assertEqual(assignment.teacher_name, 'Jayson')

    def test_later_student_uses_configured_section_teacher(self):
        self.assign(self.order_a)
        response = self.assign(self.order_b, teacher=None)

        self.assertEqual(response['code'], 0, response)
        assignment = assignment_for_order(self.order_b, dt.date(2026, 11, 27))
        self.assertEqual(assignment.teacher_name, 'Jayson')
        self.assertEqual(RoomSectionTeacherAssignment.objects.count(), 1)

    def test_group_teacher_change_preserves_section_and_history(self):
        self.assign(self.order_a, date='2026-11-27')
        self.assign(self.order_b, date='2026-11-27')

        response = self.client.post(
            '/CSAA/admin/room3Assignment/changeSectionTeacher',
            {
                'day': 'Fri',
                'time_id': self.time.id,
                'section_label': 'Room 3A',
                'teacher_name': 'Tathony',
                'effective_date': '2026-12-04',
                'note': 'Teacher handoff',
            },
            **self.headers,
        ).json()

        self.assertEqual(response['code'], 0, response)
        self.assertEqual(response['data']['updated_count'], 2)
        for order in (self.order_a, self.order_b):
            before = assignment_for_order(order, dt.date(2026, 12, 3))
            after = assignment_for_order(order, dt.date(2026, 12, 4))
            self.assertEqual((before.section_label, before.teacher_name), ('Room 3A', 'Jayson'))
            self.assertEqual((after.section_label, after.teacher_name), ('Room 3A', 'Tathony'))

    def test_group_change_does_not_touch_other_section(self):
        self.assign(self.order_a, section='Room 3A', teacher='Jayson')
        self.assign(self.order_b, section='Room 3B', teacher='Anna')

        response = self.client.post(
            '/CSAA/admin/room3Assignment/changeSectionTeacher',
            {
                'day': 'Fri',
                'time_id': self.time.id,
                'section_label': 'Room 3A',
                'teacher_name': 'Tathony',
                'effective_date': '2026-12-04',
            },
            **self.headers,
        ).json()

        self.assertEqual(response['code'], 0, response)
        self.assertEqual(response['data']['updated_count'], 1)
        assignment_b = assignment_for_order(self.order_b, dt.date(2026, 12, 4))
        self.assertEqual((assignment_b.section_label, assignment_b.teacher_name), ('Room 3B', 'Anna'))

    def test_sections_returns_teacher_for_selected_date(self):
        self.assign(self.order_a)
        response = self.client.get(
            '/CSAA/admin/room3Assignment/sections', {'date': '2026-11-27'}, **self.headers,
        ).json()
        self.assertEqual(response['code'], 0, response)
        self.assertEqual(response['data']['sections'][0]['teacher_name'], 'Jayson')
        self.assertIn('Tathony', response['data']['teachers'])

    def test_temporary_move_assignment_does_not_change_enrollment_history(self):
        source_thing = Thing.objects.create(
            title='Python', tag=Tag.objects.create(title='Library', seat=6),
            time=self.time, day='Sat', status='0',
        )
        source_lesson = Lesson.objects.create(thing=source_thing)
        adjustment = DailyStudentAdjustment.objects.create(
            student=self.student_a,
            lesson_date=dt.date(2026, 11, 21),
            target_lesson_date=dt.date(2026, 11, 27),
            adjustment_type='move',
            source_lesson=source_lesson,
            target_lesson=self.lesson,
            source_order=self.order_a,
            created_by=self.admin,
        )

        response = self.client.post(
            '/CSAA/admin/room3Assignment/assignTemporaryStudent',
            {
                'adjustment_id': adjustment.id,
                'lesson_date': '2026-11-27',
                'section_label': 'Room 3B',
                'teacher_name': 'Harsh',
            },
            **self.headers,
        ).json()

        self.assertEqual(response['code'], 0, response)
        adjustment.refresh_from_db()
        self.assertEqual(adjustment.room_section_label, 'Room 3B')
        self.assertEqual(adjustment.room_section_teacher, 'Harsh')
        self.assertFalse(EnrollmentTeacherAssignment.objects.filter(order=self.order_a).exists())
        self.assertFalse(RoomSectionTeacherAssignment.objects.exists())

    def test_temporary_move_rejects_a_different_date(self):
        adjustment = DailyStudentAdjustment.objects.create(
            student=self.student_a,
            lesson_date=dt.date(2026, 11, 20),
            target_lesson_date=dt.date(2026, 11, 27),
            adjustment_type='move',
            source_lesson=self.lesson,
            target_lesson=self.lesson,
            source_order=self.order_a,
            created_by=self.admin,
        )
        response = self.client.post(
            '/CSAA/admin/room3Assignment/assignTemporaryStudent',
            {
                'adjustment_id': adjustment.id,
                'lesson_date': '2026-12-04',
                'section_label': 'Room 3A',
                'teacher_name': 'Jayson',
            },
            **self.headers,
        ).json()
        self.assertEqual(response['code'], 1, response)
