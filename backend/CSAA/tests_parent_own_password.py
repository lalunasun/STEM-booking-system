from django.test import TestCase
from rest_framework.test import APIClient

from CSAA import utils
from CSAA.models import Child, User


class ParentOwnPasswordTests(TestCase):
    endpoint = '/CSAA/index/user/updatePwd'

    def setUp(self):
        self.client = APIClient()
        self.parent = User.objects.create(
            username='parent-own', password=utils.md5value('oldpass'),
            role='1', status='0', token='parent-own-token',
        )
        self.other_parent = User.objects.create(
            username='other-parent', password=utils.md5value('otherpass'),
            role='1', status='0', token='other-parent-token',
        )
        self.child = Child.objects.create(name='Linked Child', parent=self.parent)

    def post(self, data, query_id=None, token='parent-own-token'):
        path = self.endpoint
        if query_id is not None:
            path += f'?id={query_id}'
        return self.client.post(path, data, format='json', HTTP_TOKEN=token)

    def test_parent_changes_own_password_and_keeps_child_link(self):
        response = self.post({
            'password': 'oldpass',
            'newPassword1': 'new4',
            'newPassword2': 'new4',
        })
        self.assertEqual(response.data['code'], 0)
        self.parent.refresh_from_db()
        self.child.refresh_from_db()
        self.assertEqual(self.parent.password, utils.md5value('new4'))
        self.assertEqual(self.child.parent_id, self.parent.id)

    def test_query_id_cannot_change_another_parent(self):
        response = self.post({
            'password': 'oldpass',
            'newPassword1': 'mine4',
            'newPassword2': 'mine4',
        }, query_id=self.other_parent.id)
        self.assertEqual(response.data['code'], 0)
        self.other_parent.refresh_from_db()
        self.assertEqual(self.other_parent.password, utils.md5value('otherpass'))

    def test_short_or_wrong_current_password_is_rejected(self):
        short = self.post({
            'password': 'oldpass', 'newPassword1': 'abc', 'newPassword2': 'abc',
        })
        wrong = self.post({
            'password': 'wrong', 'newPassword1': 'new4', 'newPassword2': 'new4',
        })
        self.assertEqual(short.data['code'], 1)
        self.assertEqual(wrong.data['code'], 1)
