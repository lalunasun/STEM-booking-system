import datetime
import json

from django.test import TestCase

from CSAA.models import AdminTrialSession, Child, Lesson, Order, Tag, Term, Thing, Time, User


class ParentTrialPackageTests(TestCase):
    def setUp(self):
        self.parent = User.objects.create(
            username='package-parent', role='1', status='0', token='package-parent-token',
        )
        self.other_parent = User.objects.create(
            username='other-parent', role='1', status='0', token='other-parent-token',
        )
        self.student = Child.objects.create(name='Package Student', parent=self.parent)
        self.room = Tag.objects.create(title='Package Room', seat=2)
        self.time = Time.objects.create(time='16:00-17:00')
        self.lesson = Lesson.objects.create(thing=Thing.objects.create(
            title='Creator', tag=self.room, time=self.time, day='Tue', status='0',
        ))
        self.term = Term.objects.create(
            title='Package Term',
            expect_time=datetime.datetime(2026, 9, 1),
            return_time=datetime.datetime(2027, 6, 30, 23, 59, 59),
        )
        self.headers = {'HTTP_TOKEN': self.parent.token}

    def test_templates_match_admin_packages(self):
        response = self.client.get('/CSAA/index/trial/templates', **self.headers).json()
        self.assertEqual(response['code'], 0)
        self.assertEqual(
            [item['key'] for item in response['data']],
            ['standard', 'creator', 'creator_2x90', 'vex_v5'],
        )

    def test_options_use_live_room_capacity(self):
        available = self.client.get('/CSAA/index/trial/options', {
            'child_id': self.student.id,
            'date': '2026-09-22',
            'subject': 'Robotics',
            'course': 'Creator',
            'duration': 60,
            'start_interval': 60,
        }, **self.headers).json()
        self.assertEqual(available['data'][0]['remaining'], 2)

        for index in range(2):
            child = Child.objects.create(name=f'Full Student {index}', parent=self.parent)
            Order.objects.create(
                user=self.parent, child=child, thing=self.lesson.thing, term=self.term,
                status=6, expect_time=datetime.datetime(2026, 9, 1),
                return_time=datetime.datetime(2027, 6, 30, 23, 59, 59),
            )
        full = self.client.get('/CSAA/index/trial/options', {
            'child_id': self.student.id,
            'date': '2026-09-22',
            'subject': 'Robotics',
            'course': 'Creator',
            'duration': 60,
            'start_interval': 60,
        }, **self.headers).json()
        self.assertEqual(full['data'], [])

    def test_parent_can_create_creator_package_for_own_student(self):
        sessions = [
            {'subject': 'Robotics', 'date': date, 'lesson_id': self.lesson.id, 'start': '16:00'}
            for date in ('2026-09-22', '2026-09-29', '2026-10-06')
        ]
        response = self.client.post('/CSAA/index/trial/createPackage', json.dumps({
            'child_id': self.student.id,
            'package_type': 'creator',
            'sessions': sessions,
        }), content_type='application/json', **self.headers).json()
        self.assertEqual(response['code'], 0)
        created = AdminTrialSession.objects.filter(student=self.student).order_by('session_index')
        self.assertEqual(created.count(), 3)
        self.assertEqual([item.course_name for item in created], ['Creator', 'Creator', 'Creator'])

    def test_parent_cannot_book_another_parents_student(self):
        other_student = Child.objects.create(name='Other Student', parent=self.other_parent)
        response = self.client.get('/CSAA/index/trial/options', {
            'child_id': other_student.id,
            'date': '2026-09-22',
            'subject': 'Robotics',
            'duration': 60,
        }, **self.headers).json()
        self.assertEqual(response['code'], 1)
