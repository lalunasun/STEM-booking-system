from django.db import migrations


def seed_vex_iq_sunday_class(apps, schema_editor):
    Lesson = apps.get_model('CSAA', 'Lesson')
    Tag = apps.get_model('CSAA', 'Tag')
    Thing = apps.get_model('CSAA', 'Thing')
    Time = apps.get_model('CSAA', 'Time')

    room = Tag.objects.filter(title__iexact='VEX IQ Lab').first()
    time_slot, _ = Time.objects.get_or_create(time='16:30-18:00')
    if room is None:
        return

    thing = Thing.objects.filter(
        title__iexact='VEX IQ',
        tag=room,
        day='Sun',
        time=time_slot,
    ).first()
    if thing is None:
        template = Thing.objects.filter(title__iexact='VEX IQ').first()
        thing = Thing.objects.create(
            title='VEX IQ',
            tag=room,
            day='Sun',
            time=time_slot,
            status='0',
            classification_id=template.classification_id if template else None,
            cover=template.cover if template else None,
            description=template.description if template else None,
            price=template.price if template else None,
            repertory=template.repertory if template else None,
        )
    Lesson.objects.get_or_create(thing=thing)


class Migration(migrations.Migration):
    dependencies = [
        ('CSAA', '0060_seed_1730_1900_time_slot'),
    ]

    operations = [
        migrations.RunPython(seed_vex_iq_sunday_class, migrations.RunPython.noop),
    ]
