import datetime

from django.test import TestCase

from CSAA.models import Child, Order, Tag, Term, Thing, Time, User


class ParentOrderCapacityTests(TestCase):
    def setUp(self):
        self.parent = User.objects.create(
            username='capacity-parent',
            password='unused',
            role='1',
            token='capacity-parent-token',
            status='0',
        )
        self.child = Child.objects.create(name='Capacity Child', parent=self.parent)
        self.other_child = Child.objects.create(name='Existing Student', parent=self.parent)
        self.room = Tag.objects.create(title='Capacity Room', seat=1)
        self.time = Time.objects.create(time='16:00-17:00')
        self.term = Term.objects.create(
            title='Capacity Term',
            expect_time=datetime.datetime(2026, 9, 1),
            return_time=datetime.datetime(2027, 6, 30),
        )
        self.thing = Thing.objects.create(
            title='Capacity Course',
            tag=self.room,
            time=self.time,
            day='Tue',
            status='0',
            price='100',
        )

    def payload(self):
        return {
            'user': self.parent.id,
            'child': self.child.id,
            'thing': self.thing.id,
            'term': self.term.id,
            'count': 1,
            'num': 10,
            'amount': '100',
            'expect_time': '2026-09-01T00:00:00',
            'return_time': '2027-06-30T00:00:00',
        }

    def test_pending_order_does_not_hide_or_reserve_a_seat(self):
        Order.objects.create(
            order_number='PENDING000001',
            user=self.parent,
            child=self.other_child,
            thing=self.thing,
            term=self.term,
            status=1,
        )

        response = self.client.post(
            '/CSAA/index/order/create',
            self.payload(),
            HTTP_TOKEN=self.parent.token,
        )

        self.assertEqual(response.json()['code'], 0)

    def test_confirmed_enrollment_blocks_the_last_seat(self):
        Order.objects.create(
            order_number='CONFIRMED001',
            user=self.parent,
            child=self.other_child,
            thing=self.thing,
            term=self.term,
            status=6,
        )

        response = self.client.post(
            '/CSAA/index/order/create',
            self.payload(),
            HTTP_TOKEN=self.parent.token,
        )

        self.assertEqual(response.json()['code'], 1)
        self.assertIn('FULL', response.json()['msg'])
        self.assertEqual(Order.objects.filter(child=self.child).count(), 0)
