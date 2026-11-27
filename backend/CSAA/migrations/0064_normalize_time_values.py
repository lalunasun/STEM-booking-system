import re

from django.db import migrations


def normalize_time_values(apps, schema_editor):
    Time = apps.get_model('CSAA', 'Time')
    Thing = apps.get_model('CSAA', 'Thing')
    canonical_ids = {}

    for item in Time.objects.order_by('id'):
        match = re.fullmatch(
            r'\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*',
            item.time or '',
        )
        if not match:
            continue
        start_hour, start_minute, end_hour, end_minute = map(int, match.groups())
        if not (
            0 <= start_hour < 24 and 0 <= end_hour < 24
            and 0 <= start_minute < 60 and 0 <= end_minute < 60
            and start_hour * 60 + start_minute < end_hour * 60 + end_minute
        ):
            continue
        normalized = (
            f'{start_hour:02d}:{start_minute:02d}-'
            f'{end_hour:02d}:{end_minute:02d}'
        )
        canonical_id = canonical_ids.get(normalized)
        if canonical_id is not None:
            Thing.objects.filter(time_id=item.id).update(time_id=canonical_id)
            item.delete()
            continue
        canonical_ids[normalized] = item.id
        if item.time != normalized:
            Time.objects.filter(pk=item.id).update(time=normalized)


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0063_trial_outcome'),
    ]

    operations = [
        migrations.RunPython(normalize_time_values, migrations.RunPython.noop),
    ]
