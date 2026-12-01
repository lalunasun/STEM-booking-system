import datetime as dt
import json
from unittest.mock import patch

from django.test import TestCase

from CSAA.models import Child, Course, CourseFreeze, EnrollmentRenewalPlan, EnrollmentTeacherAssignment, Lesson, Order, PermanentCourseChange, RoomCoursePermission, SystemSetting, Tag, Term, Thing, Time, User
from CSAA.room_permissions import candidate_classes
from CSAA.serializers import AdminStudentSerializer, TimeSerializer
from CSAA.views.admin.daily_adjustment import _occupied_count
from CSAA.views.admin.student import _active_enrollment_count


class ScheduleRegressionTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create(username='regression-admin', role='0', admin_token='regression-token')
        self.headers = {'HTTP_ADMINTOKEN': self.admin.admin_token}
        self.student = Child.objects.create(name='Regression Student')
        self.term = Term.objects.create(title='Regression Year', expect_time=dt.datetime(2026, 9, 8),
                                        return_time=dt.datetime(2027, 6, 27, 23, 59, 59))
        self.room = Tag.objects.create(title='Regression Room', seat=4)
        self.time = Time.objects.create(time='16:00-17:00')
        self.course, _ = Course.objects.get_or_create(title='Spike')
        self.source = Thing.objects.create(title='Spike', tag=self.room, time=self.time, day='Tue', status='0')
        self.source_lesson = Lesson.objects.create(thing=self.source)
        self.order = Order.objects.create(order_number='REGRESSION001', child=self.student, thing=self.source,
                                         term=self.term, status=6, num=20, expect_time=self.term.expect_time,
                                         return_time=self.term.return_time)
        self.target = Thing.objects.create(title='Spike', tag=self.room, day='Sat',
                                          time=Time.objects.create(time='9:00-10:00'), status='0')
        self.target_lesson = Lesson.objects.create(thing=self.target)

    def change(self, **overrides):
        payload = {
            'student_id': self.student.id, 'source_lesson_id': self.source_lesson.id,
            'source_date': '2026-10-06', 'effective_date': '2026-10-10',
            'target_lesson_id': self.target_lesson.id, 'reason': 'Confirmed with parent',
        }
        payload.update(overrides)
        return self.client.post('/CSAA/admin/permanentCourseChange/create', payload, **self.headers).json()

    def scheduled(self, date):
        response = self.client.get('/CSAA/admin/lesson/list', {'date': date}).json()
        return [row for row in response['data'] if any(
            child.get('student_id') == self.student.id for child in row.get('scheduled_students', [])
        )]

    def test_null_class_order_does_not_break_quick_add_or_existing_student_search(self):
        orphan = Order.objects.create(child=self.student, thing=None, term=self.term, status=6,
                                      expect_time=dt.datetime(2026, 6, 1), return_time=dt.datetime(2026, 9, 1))
        params = {'term': self.term.id, 'course': 'Spike', 'day': 'Sat', 'time': self.target.time_id}
        for student_id in (None, self.student.id):
            if student_id:
                params['student'] = student_id
            response = self.client.get('/CSAA/admin/student/availableSlots', params, **self.headers).json()
            self.assertEqual(response['code'], 0)
            self.assertEqual(response['data'][0]['available_seats'], 4)
        self.assertEqual(_active_enrollment_count(self.target, self.term, orders=[orphan]), 0)
        created = self.client.post('/CSAA/admin/student/quickCreate', {
            'name': 'Added Student', 'term': self.term.id, 'thing': self.target.id,
        }, **self.headers).json()
        self.assertEqual(created['code'], 0, created)
        self.assertTrue(Order.objects.filter(pk=orphan.pk).exists())

    def test_equivalent_times_are_one_candidate_and_share_room_capacity(self):
        padded = Time.objects.create(time='09:00-10:00')
        duplicate = Thing.objects.create(title='Spike', tag=self.room, time=padded, day='Sat', status='0')
        duplicate_lesson = Lesson.objects.create(thing=duplicate)
        for index, thing in enumerate([self.target, duplicate]):
            child = Child.objects.create(name=f'Time Regression {index}')
            Order.objects.create(child=child, thing=thing, term=self.term, status=6,
                                 expect_time=self.term.expect_time, return_time=self.term.return_time)
        for time_id in [self.target.time_id, padded.id]:
            candidates = candidate_classes(self.term, 'Spike', 'Sat', time_id)
            self.assertEqual(len(candidates), 1)
            self.assertEqual(_active_enrollment_count(candidates[0], self.term), 2)
        for lesson in [self.target_lesson, duplicate_lesson]:
            self.assertEqual(_occupied_count(lesson, dt.date(2026, 10, 10)), 2)

    def test_time_creation_normalizes_and_rejects_semantic_duplicates(self):
        self.assertEqual(TimeSerializer(self.target.time).data['time'], '09:00-10:00')
        duplicate = TimeSerializer(data={'time': '09:00-10:00'})
        self.assertFalse(duplicate.is_valid())
        valid = TimeSerializer(data={'time': '8:00-9:00'})
        self.assertTrue(valid.is_valid(), valid.errors)
        self.assertEqual(valid.save().time, '08:00-09:00')
        self.assertFalse(TimeSerializer(data={'time': '25:00-26:00'}).is_valid())

    def test_daily_lesson_api_normalizes_legacy_time_labels(self):
        response = self.client.get('/CSAA/admin/lesson/list', {'date': '2026-10-10'}).json()
        self.assertEqual(response['code'], 0, response)
        target = next(item for item in response['data'] if item['lesson_id'] == self.target_lesson.id)
        self.assertEqual(target['time'], '09:00-10:00')

    def test_daily_schedule_exposes_enrollment_teacher_only_after_effective_date(self):
        EnrollmentTeacherAssignment.objects.create(
            order=self.order,
            teacher_name='Tathony',
            section_label='Room 3A',
            effective_from=dt.date(2026, 10, 13),
        )

        before = self.client.get('/CSAA/admin/lesson/list', {'date': '2026-10-06'}).json()
        before_student = next(
            student
            for lesson in before['data']
            for student in lesson.get('scheduled_students', [])
            if student['student_id'] == self.student.id
        )
        self.assertIsNone(before_student['assigned_teacher'])
        self.assertIsNone(before_student['section_label'])

        active = self.client.get('/CSAA/admin/lesson/list', {'date': '2026-10-13'}).json()
        active_student = next(
            student
            for lesson in active['data']
            for student in lesson.get('scheduled_students', [])
            if student['student_id'] == self.student.id
        )
        self.assertEqual(active_student['assigned_teacher'], 'Tathony')
        self.assertEqual(active_student['section_label'], 'Room 3A')

    def test_permanent_change_replaces_selected_old_occurrence_and_preserves_history(self):
        response = self.change()
        self.assertEqual(response['code'], 0, response)
        self.order.refresh_from_db()
        self.assertEqual(self.order.return_time.date(), dt.date(2026, 10, 4))
        self.assertEqual(len(self.scheduled('2026-09-29')), 1)
        self.assertEqual(self.scheduled('2026-10-06'), [])
        self.assertEqual(len(self.scheduled('2026-10-10')), 1)
        self.assertEqual(self.scheduled('2026-10-13'), [])
        self.assertEqual(len(self.scheduled('2026-10-17')), 1)
        context = {'as_of_date': dt.date(2026, 10, 3)}
        data = AdminStudentSerializer(self.student, context=context).data
        self.assertEqual(len(data['active_classes']), 1)
        self.assertIn('Sat', data['active_classes'][0])
        self.assertIn('From 2026-10-10', data['active_classes'][0])
        self.assertEqual(len(data['course_history']), 2)

    def test_future_week_change_keeps_current_week_class(self):
        response = self.change(effective_date='2026-10-17')
        self.assertEqual(response['code'], 0, response)
        self.order.refresh_from_db()
        self.assertEqual(self.order.return_time.date(), dt.date(2026, 10, 11))
        self.assertEqual(len(self.scheduled('2026-10-06')), 1)
        self.assertEqual(self.scheduled('2026-10-13'), [])
        self.assertEqual(len(self.scheduled('2026-10-17')), 1)

    def test_end_course_preserves_past_schedule_and_removes_future_classes(self):
        response = self.client.post('/CSAA/admin/student/endCourse', {
            'student_id': self.student.id,
            'order_id': self.order.id,
            'end_date': '2026-10-06',
        }, **self.headers).json()
        self.assertEqual(response['code'], 0, response)

        self.order.refresh_from_db()
        self.assertEqual(self.order.status, 6)
        self.assertEqual(self.order.num, 0)
        self.assertEqual(self.order.return_time.date(), dt.date(2026, 10, 6))
        self.assertEqual(len(self.scheduled('2026-10-06')), 1)
        self.assertEqual(self.scheduled('2026-10-13'), [])
        self.assertTrue(Order.objects.filter(pk=self.order.id, child=self.student).exists())

        invalid = self.client.post('/CSAA/admin/student/endCourse', {
            'student_id': self.student.id,
            'order_id': self.order.id,
            'end_date': '2026-09-01',
        }, **self.headers).json()
        self.assertEqual(invalid['code'], 1)

    def test_course_freeze_hides_student_temporarily_and_keeps_enrollment(self):
        response = self.client.post('/CSAA/admin/student/freezeCourse', {
            'student_id': self.student.id,
            'order_id': self.order.id,
            'start_date': '2026-10-27',
            'resume_date': '2026-11-10',
            'reason': 'Temporary family travel',
        }, **self.headers).json()
        self.assertEqual(response['code'], 0, response)

        freeze = CourseFreeze.objects.get(pk=response['data']['freeze_id'])
        self.assertEqual(freeze.order_id, self.order.id)
        self.assertEqual(freeze.student_id, self.student.id)
        self.assertEqual(self.order.num, 20)
        self.assertEqual(len(self.scheduled('2026-10-20')), 1)
        self.assertEqual(self.scheduled('2026-10-27'), [])
        self.assertEqual(self.scheduled('2026-11-03'), [])
        self.assertEqual(len(self.scheduled('2026-11-10')), 1)
        self.assertEqual(_active_enrollment_count(self.source, self.term), 1)

        detail = AdminStudentSerializer(
            self.student,
            context={'as_of_date': dt.date(2026, 11, 3)},
        ).data
        course = next(item for item in detail['course_history'] if item['order_id'] == self.order.id)
        self.assertEqual(course['course_status'], 'Frozen')
        self.assertEqual(course['current_freeze']['id'], freeze.id)
        self.assertEqual(course['current_freeze']['resume_date'], '2026-11-10')

        with patch('CSAA.views.admin.student.datetime') as mocked_datetime:
            mocked_datetime.now.return_value = dt.datetime(2026, 10, 21, 12, 0, 0)
            canceled = self.client.post('/CSAA/admin/student/resumeCourse', {
                'student_id': self.student.id,
                'freeze_id': freeze.id,
            }, **self.headers).json()
        self.assertEqual(canceled['code'], 0, canceled)
        self.assertEqual(canceled['data']['action'], 'canceled')
        freeze.refresh_from_db()
        self.assertEqual(freeze.status, 'reverted')
        self.assertEqual(len(self.scheduled('2026-10-27')), 1)

    def test_course_freeze_rejects_overlapping_date_ranges(self):
        CourseFreeze.objects.create(
            student=self.student,
            order=self.order,
            start_date=dt.date(2026, 10, 27),
            resume_date=dt.date(2026, 11, 10),
            created_by=self.admin,
        )
        response = self.client.post('/CSAA/admin/student/freezeCourse', {
            'student_id': self.student.id,
            'order_id': self.order.id,
            'start_date': '2026-11-03',
            'resume_date': '2026-11-17',
        }, **self.headers).json()
        self.assertEqual(response['code'], 1)
        self.assertIn('overlapping', response['msg'])
        self.assertEqual(CourseFreeze.objects.count(), 1)

    def test_course_freeze_accepts_historical_date_range(self):
        response = self.client.post('/CSAA/admin/student/freezeCourse', {
            'student_id': self.student.id,
            'order_id': self.order.id,
            'start_date': '2026-10-06',
            'resume_date': '2026-10-13',
            'reason': 'Historical freeze entered later',
        }, **self.headers).json()
        self.assertEqual(response['code'], 0, response)

        self.assertEqual(self.scheduled('2026-10-06'), [])
        self.assertEqual(len(self.scheduled('2026-10-13')), 1)
        detail = AdminStudentSerializer(
            self.student,
            context={'as_of_date': dt.date(2026, 10, 21)},
        ).data
        course = next(item for item in detail['course_history'] if item['order_id'] == self.order.id)
        self.assertIsNone(course['current_freeze'])
        self.assertEqual(course['freeze_history'][0]['display_status'], 'Completed')
        self.assertEqual(course['freeze_history'][0]['start_date'], '2026-10-06')
        self.assertEqual(course['freeze_history'][0]['resume_date'], '2026-10-13')

    def test_expiry_report_groups_students_by_term_and_keeps_course_rows(self):
        expiring_term = Term.objects.create(
            title='2026 Fall Expiry',
            expect_time=dt.datetime(2026, 9, 1),
            return_time=dt.datetime(2026, 11, 15, 23, 59, 59),
        )
        second_student = Child.objects.create(name='Second Expiring Student')
        another_course = Thing.objects.create(
            title='Roblox',
            tag=self.room,
            time=self.time,
            day='Thu',
            status='0',
        )
        for index, (student, thing, end_date) in enumerate([
            (self.student, self.source, dt.datetime(2026, 11, 5, 23, 59, 59)),
            (self.student, another_course, dt.datetime(2026, 11, 15, 23, 59, 59)),
            (second_student, self.source, dt.datetime(2026, 11, 15, 23, 59, 59)),
        ]):
            Order.objects.create(
                order_number=f'EXPIRY{index:07d}',
                child=student,
                thing=thing,
                term=expiring_term,
                status=6,
                num=10,
                expect_time=expiring_term.expect_time,
                return_time=end_date,
            )

        with patch('CSAA.views.admin.student.datetime') as mocked_datetime:
            mocked_datetime.now.return_value = dt.datetime(2026, 10, 21, 12, 0, 0)
            response = self.client.get(
                '/CSAA/admin/student/expiryReport',
                {'days': 30},
                **self.headers,
            ).json()

        self.assertEqual(response['code'], 0, response)
        self.assertEqual(response['data']['summary']['expiring_students'], 2)
        self.assertEqual(response['data']['summary']['expiring_enrollments'], 3)
        term_row = next(
            row for row in response['data']['terms']
            if row['term_id'] == expiring_term.id
        )
        self.assertEqual(term_row['active_students'], 2)
        self.assertEqual(term_row['active_enrollments'], 3)
        self.assertEqual(term_row['expiring_students'], 2)
        self.assertEqual(term_row['expiring_enrollments'], 3)
        self.assertEqual(term_row['next_expiry_date'], '2026-11-05')
        self.assertEqual(len(response['data']['rows']), 3)
        self.assertEqual(response['data']['rows'][0]['days_remaining'], 15)

    def test_teacher_renewal_report_tracks_teacher_counts_and_renewal_outcomes(self):
        reporting_term = Term.objects.create(
            title='2026 Fall Teacher Report',
            expect_time=dt.datetime(2026, 9, 1),
            return_time=dt.datetime(2026, 11, 30, 23, 59, 59),
        )
        renewal_term = Term.objects.create(
            title='2027 Winter Renewal',
            expect_time=dt.datetime(2026, 12, 1),
            return_time=dt.datetime(2027, 3, 31, 23, 59, 59),
        )
        renewed_student = Child.objects.create(name='Renewed Student')
        pending_student = Child.objects.create(name='Pending Student')
        expired_student = Child.objects.create(name='Expired Student')
        expiry_dates = {
            renewed_student.id: dt.datetime(2026, 11, 5, 23, 59, 59),
            pending_student.id: dt.datetime(2026, 11, 15, 23, 59, 59),
            expired_student.id: dt.datetime(2026, 10, 15, 23, 59, 59),
        }
        for index, student in enumerate([renewed_student, pending_student, expired_student]):
            Order.objects.create(
                order_number=f'TEACHER{index:06d}',
                child=student,
                thing=self.source,
                term=reporting_term,
                status=6,
                num=10,
                expect_time=reporting_term.expect_time,
                return_time=expiry_dates[student.id],
            )
        Order.objects.create(
            order_number='RENEWED000001',
            child=renewed_student,
            thing=self.source,
            term=renewal_term,
            status=6,
            num=10,
            expect_time=renewal_term.expect_time,
            return_time=renewal_term.return_time,
        )
        SystemSetting.objects.create(
            key='teacher_assignments',
            value=json.dumps({f'{self.room.id}:Tue': 'Frieda'}),
        )

        with patch('CSAA.views.admin.student.datetime') as mocked_datetime:
            mocked_datetime.now.return_value = dt.datetime(2026, 10, 21, 12, 0, 0)
            response = self.client.get(
                '/CSAA/admin/student/teacherRenewalReport',
                {'days': 60, 'term_id': reporting_term.id},
                **self.headers,
            ).json()

        self.assertEqual(response['code'], 0, response)
        self.assertEqual(response['data']['selected_term_id'], reporting_term.id)
        self.assertEqual(response['data']['summary']['enrollments'], 3)
        self.assertEqual(response['data']['summary']['distinct_students'], 3)
        self.assertEqual(response['data']['summary']['renewed_students'], 1)
        self.assertEqual(response['data']['summary']['pending_students'], 1)
        self.assertEqual(response['data']['summary']['not_renewed_students'], 1)
        teacher = next(row for row in response['data']['teachers'] if row['teacher_name'] == 'Frieda')
        self.assertEqual(teacher['class_rows'], 1)
        self.assertEqual(teacher['enrollments'], 3)
        self.assertEqual(teacher['distinct_students'], 3)
        statuses = {row['student_name']: row['renewal_status'] for row in response['data']['rows']}
        self.assertEqual(statuses['Renewed Student'], 'renewed_same_course')
        self.assertEqual(statuses['Pending Student'], 'pending')
        self.assertEqual(statuses['Expired Student'], 'not_renewed')

    def test_teacher_report_uses_current_assignment_and_distinct_student_counts(self):
        reporting_term = Term.objects.create(
            title='Current Allocation Term',
            expect_time=dt.datetime(2026, 9, 1),
            return_time=dt.datetime(2027, 6, 30, 23, 59, 59),
        )
        second_class = Thing.objects.create(
            title='Roblox',
            tag=self.room,
            time=self.time,
            day='Tue',
            status='0',
        )
        for index, thing in enumerate([self.source, second_class]):
            Order.objects.create(
                order_number=f'CURRENT{index:06d}',
                child=self.student,
                thing=thing,
                term=reporting_term,
                status=6,
                expect_time=reporting_term.expect_time,
                return_time=reporting_term.return_time,
            )
        setting = SystemSetting.objects.create(
            key='teacher_assignments',
            value=json.dumps({f'{self.room.id}:Tue': 'Teacher A'}),
        )

        def load_report():
            with patch('CSAA.views.admin.student.datetime') as mocked_datetime:
                mocked_datetime.now.return_value = dt.datetime(2026, 11, 16, 12, 0, 0)
                return self.client.get(
                    '/CSAA/admin/student/teacherRenewalReport',
                    {'days': 60, 'term_id': reporting_term.id},
                    **self.headers,
                ).json()

        first = load_report()
        teacher_a = next(row for row in first['data']['teachers'] if row['teacher_name'] == 'Teacher A')
        self.assertEqual(teacher_a['class_rows'], 2)
        self.assertEqual(teacher_a['enrollments'], 2)
        self.assertEqual(teacher_a['distinct_students'], 1)

        setting.value = json.dumps({f'{self.room.id}:Tue': 'Teacher B'})
        setting.save(update_fields=['value', 'updated_time'])
        second = load_report()
        self.assertFalse(any(row['teacher_name'] == 'Teacher A' for row in second['data']['teachers']))
        teacher_b = next(row for row in second['data']['teachers'] if row['teacher_name'] == 'Teacher B')
        self.assertEqual(teacher_b['enrollments'], 2)
        self.assertEqual(teacher_b['distinct_students'], 1)

    def test_teacher_report_prefers_enrollment_assignment_over_room_default(self):
        self.room.title = 'Room 3'
        self.room.save(update_fields=['title'])
        reporting_term = Term.objects.create(
            title='Split Room Term',
            expect_time=dt.datetime(2026, 9, 1),
            return_time=dt.datetime(2027, 6, 30, 23, 59, 59),
        )
        split_student = Child.objects.create(name='Split Room Student')
        unassigned_student = Child.objects.create(name='Unassigned Split Student')
        split_order = Order.objects.create(
            order_number='SPLIT00000001',
            child=split_student,
            thing=self.source,
            term=reporting_term,
            status=6,
            expect_time=reporting_term.expect_time,
            return_time=reporting_term.return_time,
        )
        Order.objects.create(
            order_number='SPLIT00000002',
            child=unassigned_student,
            thing=self.source,
            term=reporting_term,
            status=6,
            expect_time=reporting_term.expect_time,
            return_time=reporting_term.return_time,
        )
        SystemSetting.objects.create(
            key='teacher_assignments',
            value=json.dumps({f'{self.room.id}:Tue': 'Room Default'}),
        )
        EnrollmentTeacherAssignment.objects.create(
            order=split_order,
            teacher_name='Harsh',
            section_label='Room 3B',
            effective_from=dt.date(2026, 9, 8),
        )

        with patch('CSAA.views.admin.student.datetime') as mocked_datetime:
            mocked_datetime.now.return_value = dt.datetime(2026, 11, 16, 12, 0, 0)
            response = self.client.get(
                '/CSAA/admin/student/teacherRenewalReport',
                {'days': 365, 'term_id': reporting_term.id},
                **self.headers,
            ).json()

        self.assertEqual(response['code'], 0, response)
        row = next(item for item in response['data']['rows'] if item['student_id'] == split_student.id)
        self.assertEqual(row['teacher_name'], 'Harsh')
        self.assertTrue(any(
            item['teacher_name'] == 'Harsh' and item['enrollments'] == 1
            for item in response['data']['teachers']
        ))
        unassigned_row = next(
            item for item in response['data']['rows']
            if item['student_id'] == unassigned_student.id
        )
        self.assertEqual(unassigned_row['teacher_name'], 'Unassigned')
        self.assertTrue(any(
            item['teacher_name'] == 'Unassigned' and item['enrollments'] == 1
            for item in response['data']['teachers']
        ))
        self.assertFalse(any(
            item['teacher_name'] == 'Room Default'
            for item in response['data']['teachers']
        ))

    def test_renewal_plan_is_separate_from_completed_renewal(self):
        reporting_term = Term.objects.create(
            title='Renewal Plan Reporting Term',
            expect_time=dt.datetime(2026, 9, 1),
            return_time=dt.datetime(2026, 12, 20, 23, 59, 59),
        )
        next_term = Term.objects.create(
            title='Renewal Plan Next Term',
            expect_time=dt.datetime(2027, 1, 4),
            return_time=dt.datetime(2027, 6, 30, 23, 59, 59),
        )
        order = Order.objects.create(
            order_number='PLAN000000001',
            child=self.student,
            thing=self.source,
            term=reporting_term,
            status=6,
            expect_time=reporting_term.expect_time,
            return_time=reporting_term.return_time,
        )
        SystemSetting.objects.create(
            key='teacher_assignments',
            value=json.dumps({f'{self.room.id}:Tue': 'Frieda'}),
        )

        saved = self.client.post('/CSAA/admin/student/renewalPlan', {
            'student_id': self.student.id,
            'order_id': order.id,
            'status': 'upgrade_same_teacher',
            'planned_term_id': next_term.id,
            'planned_course': 'Roblox',
            'note': 'Parent confirmed the upgrade plan',
        }, **self.headers).json()
        self.assertEqual(saved['code'], 0, saved)
        plan = EnrollmentRenewalPlan.objects.get(order=order)
        self.assertEqual(plan.planned_teacher, 'Frieda')
        self.assertEqual(plan.planned_course, 'Roblox')

        def report():
            with patch('CSAA.views.admin.student.datetime') as mocked_datetime:
                mocked_datetime.now.return_value = dt.datetime(2026, 11, 16, 12, 0, 0)
                return self.client.get(
                    '/CSAA/admin/student/teacherRenewalReport',
                    {'days': 365, 'term_id': reporting_term.id},
                    **self.headers,
                ).json()['data']

        planned_report = report()
        self.assertEqual(planned_report['summary']['planned_students'], 1)
        self.assertEqual(planned_report['summary']['renewed_students'], 0)
        self.assertEqual(planned_report['summary']['needs_follow_up_students'], 0)
        self.assertEqual(planned_report['rows'][0]['renewal_plan']['status'], 'upgrade_same_teacher')

        upgraded_class = Thing.objects.create(
            title='Roblox', tag=self.room, time=self.time, day='Tue', status='0',
        )
        Order.objects.create(
            order_number='PLANRENEW0001',
            child=self.student,
            thing=upgraded_class,
            term=next_term,
            status=6,
            expect_time=next_term.expect_time,
            return_time=next_term.return_time,
        )
        renewed_report = report()
        self.assertEqual(renewed_report['summary']['planned_students'], 0)
        self.assertEqual(renewed_report['summary']['renewed_students'], 1)
        self.assertEqual(renewed_report['summary']['needs_follow_up_students'], 0)
        self.assertEqual(renewed_report['rows'][0]['renewal_status'], 'renewed_other_course')

        cleared = self.client.post('/CSAA/admin/student/renewalPlan', {
            'student_id': self.student.id,
            'order_id': order.id,
            'status': '',
        }, **self.headers).json()
        self.assertEqual(cleared['code'], 0, cleared)
        self.assertFalse(EnrollmentRenewalPlan.objects.filter(order=order).exists())

    def test_permanent_change_dates_include_virtual_permitted_course(self):
        java = Course.objects.create(title='Regression Java')
        rule = RoomCoursePermission.objects.create(room=self.room, term=self.term)
        rule.courses.add(self.course, java)

        dates = self.client.get('/CSAA/admin/permanentCourseChange/options', {
            'student_id': self.student.id,
            'source_lesson_id': self.source_lesson.id,
            'source_date': '2026-10-06',
            'effective_date': '2026-10-06',
        }, **self.headers).json()
        self.assertEqual(dates['code'], 0, dates)
        self.assertTrue(any(
            option['class_name'] == java.title and option['day'] == 'Tue'
            for option in dates['data']
        ))

        slots = self.client.get('/CSAA/admin/permanentCourseChange/options', {
            'student_id': self.student.id,
            'source_lesson_id': self.source_lesson.id,
            'source_date': '2026-10-06',
            'effective_date': '2026-10-06',
            'course': java.title,
        }, **self.headers).json()
        self.assertEqual(slots['code'], 0, slots)
        self.assertTrue(any(
            option['room_id'] == self.room.id and option['time_id'] == self.time.id
            for option in slots['data']
        ))

        changed = self.change(
            source_date='2026-10-06',
            effective_date='2026-10-06',
            target_lesson_id='',
            target_room_id=self.room.id,
            target_time_id=self.time.id,
            course=java.title,
        )
        self.assertEqual(changed['code'], 0, changed)
        self.order.refresh_from_db()
        self.assertEqual(self.order.return_time.date(), dt.date(2026, 10, 4))
        new_order = Order.objects.get(child=self.student, status=6, thing__title=java.title)
        self.assertEqual(new_order.expect_time.date(), dt.date(2026, 10, 6))
        self.assertEqual(new_order.thing.day, 'Tue')
        self.assertEqual(new_order.thing.time_id, self.time.id)
        self.assertEqual(new_order.thing.tag_id, self.room.id)
        self.assertEqual(len(self.scheduled('2026-10-06')), 1)

    def test_full_room_allows_in_place_course_upgrade_using_students_own_seat(self):
        cpp = Course.objects.create(title='C++')
        rule = RoomCoursePermission.objects.create(room=self.room, term=self.term)
        rule.courses.add(self.course, cpp)
        for index in range(3):
            child = Child.objects.create(name=f'Other Full Room Student {index}')
            Order.objects.create(
                order_number=f'FULLROOM{index}', child=child, thing=self.source,
                term=self.term, status=6, expect_time=self.term.expect_time,
                return_time=self.term.return_time,
            )

        slots = self.client.get('/CSAA/admin/permanentCourseChange/options', {
            'student_id': self.student.id,
            'source_lesson_id': self.source_lesson.id,
            'source_date': '2026-10-06',
            'effective_date': '2026-10-06',
            'course': cpp.title,
        }, **self.headers).json()
        self.assertEqual(slots['code'], 0, slots)
        same_slot = next(
            option for option in slots['data']
            if option['room_id'] == self.room.id and option['time_id'] == self.time.id
        )
        self.assertEqual(same_slot['remaining'], 1)

        changed = self.change(
            source_date='2026-10-06', effective_date='2026-10-06',
            target_lesson_id='', target_room_id=self.room.id,
            target_time_id=self.time.id, course=cpp.title,
        )
        self.assertEqual(changed['code'], 0, changed)
        target_order = Order.objects.get(child=self.student, status=6, thing__title=cpp.title)
        self.assertEqual(target_order.thing.tag_id, self.room.id)
        self.assertEqual(target_order.thing.time_id, self.time.id)
        self.assertEqual(_occupied_count(target_order.thing.thing_lesson.first(), dt.date(2026, 10, 6)), 4)

    def test_revert_restores_original_enrollment_after_explicit_cutoff(self):
        response = self.change()
        self.assertEqual(response['code'], 0)
        result = self.client.post('/CSAA/admin/permanentCourseChange/revert', {
            'id': response['data']['id'],
        }, **self.headers).json()
        self.assertEqual(result['code'], 0)
        self.order.refresh_from_db()
        self.assertEqual(self.order.return_time, self.term.return_time)
        self.assertEqual(self.order.num, 20)
        self.assertEqual(len(self.scheduled('2026-10-06')), 1)
        self.assertEqual(self.scheduled('2026-10-10'), [])

    def test_invalid_source_date_is_rejected_without_changes(self):
        for date in ['2026-10-07', '2026-02-30', '']:
            self.assertEqual(self.change(source_date=date)['code'], 1)
        self.order.refresh_from_db()
        self.assertEqual(self.order.return_time, self.term.return_time)
        self.assertFalse(PermanentCourseChange.objects.exists())

    def test_full_virtual_target_does_not_leave_empty_class_on_failure(self):
        other_course = Course.objects.create(title='Regression Coding')
        rule = RoomCoursePermission.objects.create(room=self.room, term=self.term)
        rule.courses.add(self.course, other_course)
        self.room.seat = 1
        self.room.save()
        Order.objects.create(child=Child.objects.create(name='Other Student'), thing=self.target,
                             term=self.term, status=6, expect_time=self.term.expect_time,
                             return_time=self.term.return_time)
        response = self.change(target_lesson_id='', target_room_id=self.room.id,
                               target_time_id=self.target.time_id, course=other_course.title)
        self.assertEqual(response['code'], 1)
        self.assertIn('full', response['msg'])
        self.assertFalse(Thing.objects.filter(title=other_course.title).exists())
        self.assertFalse(PermanentCourseChange.objects.exists())

    def test_closed_time_alias_does_not_generate_virtual_course(self):
        coding = Course.objects.create(title='Regression Coding')
        rule = RoomCoursePermission.objects.create(room=self.room, term=self.term)
        rule.courses.add(coding)
        padded = Time.objects.create(time='09:00-10:00')
        Thing.objects.create(title=coding.title, tag=self.room, time=padded, day='Sat', status='1')
        self.assertEqual(candidate_classes(self.term, coding.title, 'Sat', self.target.time_id), [])
