import datetime as dt
import io
import json
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase

from CSAA.models import (
    Child,
    Course,
    Lesson,
    Order,
    RoomCoursePermission,
    RoomMigration,
    SystemSetting,
    Tag,
    Term,
    Thing,
    Time,
    User,
)
from CSAA.room_history import room_for_thing_on_date


class RoomMigrationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create(
            username='migration-admin', role='0', admin_token='migration-token',
        )
        self.headers = {'HTTP_ADMINTOKEN': self.admin.admin_token}
        self.source_room = Tag.objects.create(title='Room 4', seat=4)
        self.target_room = Tag.objects.create(title='Library', seat=4)
        self.time = Time.objects.create(time='16:00-17:00')
        self.course = Course.objects.create(title='Python')
        self.term = Term.objects.create(
            title='Migration Term',
            expect_time=dt.datetime(2026, 8, 1),
            return_time=dt.datetime(2027, 6, 30, 23, 59, 59),
        )
        self.occupied = Thing.objects.create(
            title='Python', tag=self.source_room, time=self.time, day='Tue', status='0',
        )
        self.empty = Thing.objects.create(
            title='Python', tag=self.source_room,
            time=Time.objects.create(time='17:00-18:00'), day='Tue', status='1',
        )
        self.lesson = Lesson.objects.create(thing=self.occupied)
        Lesson.objects.create(thing=self.empty)
        self.student = Child.objects.create(name='Room Migration Student')
        self.order = Order.objects.create(
            order_number='ROOMMOVE00001',
            child=self.student,
            thing=self.occupied,
            term=self.term,
            status=6,
            expect_time=self.term.expect_time,
            return_time=self.term.return_time,
        )
        source_rule = RoomCoursePermission.objects.create(
            room=self.source_room, term=self.term,
        )
        source_rule.courses.add(self.course)

    def run_migration(self, effective_date='2026-09-08', apply=False):
        kwargs = {
            'source_room': 'Room 4',
            'target_room': 'Library',
            'effective_date': effective_date,
            'teacher': 'Michael',
            'reference': 'room4-michael-library',
            'note': 'School confirmed move',
            'stdout': io.StringIO(),
        }
        if apply:
            kwargs['apply'] = True
        call_command('migrate_room_classes', **kwargs)
        return kwargs['stdout'].getvalue()

    def test_preview_is_read_only_and_apply_moves_occupied_and_empty_sessions(self):
        preview = self.run_migration()
        self.assertIn('class_sessions: 2', preview)
        self.assertIn('empty_sessions: 1', preview)
        self.assertEqual(RoomMigration.objects.count(), 0)
        self.occupied.refresh_from_db()
        self.assertEqual(self.occupied.tag_id, self.source_room.id)

        self.run_migration(apply=True)
        self.occupied.refresh_from_db()
        self.empty.refresh_from_db()
        self.assertEqual(self.occupied.tag_id, self.target_room.id)
        self.assertEqual(self.empty.tag_id, self.target_room.id)
        self.assertEqual(self.occupied.teacher_name, 'Michael')
        self.assertEqual(self.empty.teacher_name, 'Michael')
        migration = RoomMigration.objects.get(reference='room4-michael-library')
        self.assertEqual(migration.affected_things.count(), 2)
        self.assertEqual(migration.snapshot['empty_sessions'], 1)
        self.assertTrue(
            RoomCoursePermission.objects.get(room=self.target_room, term=self.term)
            .courses.filter(pk=self.course.pk).exists()
        )

    def test_effective_date_preserves_history_and_can_be_changed(self):
        self.run_migration(apply=True)
        self.occupied.refresh_from_db()
        self.assertEqual(
            room_for_thing_on_date(self.occupied, dt.date(2026, 9, 1)).id,
            self.source_room.id,
        )
        self.assertEqual(
            room_for_thing_on_date(self.occupied, dt.date(2026, 9, 8)).id,
            self.target_room.id,
        )

        self.run_migration(effective_date='2026-09-15', apply=True)
        self.occupied.refresh_from_db()
        self.assertEqual(
            room_for_thing_on_date(self.occupied, dt.date(2026, 9, 10)).id,
            self.source_room.id,
        )
        self.assertEqual(
            room_for_thing_on_date(self.occupied, dt.date(2026, 9, 15)).id,
            self.target_room.id,
        )

    def test_daily_schedule_resolves_room_by_class_date(self):
        self.run_migration(apply=True)
        before = self.client.get('/CSAA/admin/lesson/list', {'date': '2026-09-01'}).json()
        after = self.client.get('/CSAA/admin/lesson/list', {'date': '2026-09-08'}).json()
        before_lesson = next(row for row in before['data'] if row['lesson_id'] == self.lesson.id)
        after_lesson = next(row for row in after['data'] if row['lesson_id'] == self.lesson.id)
        self.assertEqual(before_lesson['room_name'], 'Room 4')
        self.assertEqual(after_lesson['room_name'], 'Library')
        self.assertEqual(after_lesson['class_teacher'], 'Michael')

    def test_teacher_report_prefers_class_teacher_over_target_room_default(self):
        self.run_migration(apply=True)
        SystemSetting.objects.create(
            key='teacher_assignments',
            value=json.dumps({f'{self.target_room.id}:Tue': 'Library Default'}),
        )
        with patch('CSAA.views.admin.student.datetime') as mocked_datetime:
            mocked_datetime.now.return_value = dt.datetime(2026, 11, 23, 12, 0, 0)
            response = self.client.get(
                '/CSAA/admin/student/teacherRenewalReport',
                {'days': 365, 'term_id': self.term.id},
                **self.headers,
            ).json()
        self.assertEqual(response['code'], 0, response)
        self.assertEqual(response['data']['rows'][0]['teacher_name'], 'Michael')
        self.assertFalse(any(
            row['teacher_name'] == 'Library Default'
            for row in response['data']['teachers']
        ))
