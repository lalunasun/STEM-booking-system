from django.test import TestCase
from rest_framework.test import APIClient

from CSAA import utils
from CSAA.models import Child, OpLog, User


class ParentPasswordResetTests(TestCase):
    endpoint = '/CSAA/admin/user/resetParentPassword'

    def setUp(self):
        self.client = APIClient()
        self.admin = User.objects.create(
            username='admin',
            password=utils.md5value('Admin123'),
            role='0',
            status='0',
            admin_token='parent-reset-admin-token',
        )
        self.parent = User.objects.create(
            username='parent_01',
            password=utils.md5value('OldPassword1'),
            role='1',
            status='0',
            token='old-parent-session',
        )
        self.child = Child.objects.create(name='Linked-Student', parent=self.parent)
        self.teacher = User.objects.create(
            username='teacher',
            password=utils.md5value('Teacher123'),
            role='2',
            status='0',
        )

    def post(self, target, password='NewPassword1', confirm='NewPassword1', token=None):
        return self.client.post(
            self.endpoint,
            {
                'user_id': target.id,
                'new_password': password,
                'confirm_password': confirm,
            },
            format='json',
            HTTP_ADMINTOKEN=token or self.admin.admin_token,
        )

    def test_admin_can_reset_parent_without_breaking_child_link(self):
        response = self.post(self.parent)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['code'], 0)
        self.parent.refresh_from_db()
        self.child.refresh_from_db()
        self.assertEqual(self.parent.password, utils.md5value('NewPassword1'))
        self.assertIsNone(self.parent.token)
        self.assertEqual(self.child.parent_id, self.parent.id)
        self.assertEqual(response.data['data']['children'], ['Linked-Student'])

        audit = OpLog.objects.get(re_url='parent_password_reset')
        self.assertIn('parent_01', audit.re_content)
        self.assertNotIn('NewPassword1', audit.re_content)

    def test_non_parent_target_is_rejected(self):
        response = self.post(self.teacher)
        self.assertEqual(response.data['code'], 1)
        self.assertIn('Only parent', response.data['msg'])

    def test_invalid_password_is_rejected(self):
        mismatch = self.post(self.parent, password='NewPassword1', confirm='Different1')
        short = self.post(self.parent, password='abc', confirm='abc')
        self.assertEqual(mismatch.data['code'], 1)
        self.assertEqual(short.data['code'], 1)

    def test_admin_authentication_is_required(self):
        response = self.post(self.parent, token='invalid-token')
        self.assertEqual(response.status_code, 403)

    def test_admin_can_bulk_reset_parent_passwords(self):
        second_parent = User.objects.create(
            username='parent_02', password=utils.md5value('OldPassword2'),
            role='1', status='0', token='second-session',
        )
        response = self.client.post(
            '/CSAA/admin/user/resetParentPasswords',
            {
                'user_ids': [self.parent.id, second_parent.id],
                'new_password': 'Temp4',
                'confirm_password': 'Temp4',
            },
            format='json',
            HTTP_ADMINTOKEN=self.admin.admin_token,
        )
        self.assertEqual(response.data['code'], 0)
        self.assertEqual(response.data['data']['count'], 2)
        self.parent.refresh_from_db()
        second_parent.refresh_from_db()
        self.assertEqual(self.parent.password, utils.md5value('Temp4'))
        self.assertEqual(second_parent.password, utils.md5value('Temp4'))
        self.assertIsNone(self.parent.token)
        self.assertIsNone(second_parent.token)

    def test_bulk_reset_rejects_mixed_roles_without_changing_anyone(self):
        old_hash = self.parent.password
        response = self.client.post(
            '/CSAA/admin/user/resetParentPasswords',
            {
                'user_ids': [self.parent.id, self.teacher.id],
                'new_password': 'Temp4',
                'confirm_password': 'Temp4',
            },
            format='json',
            HTTP_ADMINTOKEN=self.admin.admin_token,
        )
        self.assertEqual(response.data['code'], 1)
        self.parent.refresh_from_db()
        self.assertEqual(self.parent.password, old_hash)
