from django.test import TestCase

from CSAA.models import Tag, Time
from CSAA.serializers import ThingSerializer, UpdateThingSerializer


class ClassSessionOptionalFieldTests(TestCase):
    def setUp(self):
        self.room = Tag.objects.create(title='Optional Field Room', seat=4)
        self.time = Time.objects.create(time='13:00-14:30')

    def test_classification_and_price_are_optional(self):
        serializer = ThingSerializer(data={
            'title': 'Tech Innovator',
            'tag': self.room.id,
            'time': self.time.id,
            'day': 'Sun',
            'status': '0',
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)
        thing = serializer.save()
        self.assertIsNone(thing.classification)
        self.assertIn(thing.price, (None, ''))

        update = UpdateThingSerializer(thing, data={
            'title': thing.title,
            'tag': self.room.id,
            'time': self.time.id,
            'day': thing.day,
            'status': thing.status,
        })
        self.assertTrue(update.is_valid(), update.errors)
