from django.db import migrations, models
import django.db.models.deletion


def backfill_converted_outcomes(apps, schema_editor):
    AdminTrialSession = apps.get_model('CSAA', 'AdminTrialSession')
    AdminTrialSession.objects.filter(converted_time__isnull=False).update(
        outcome_status='converted',
    )


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0062_trial_teacher_conversion'),
    ]

    operations = [
        migrations.AddField(
            model_name='admintrialsession',
            name='outcome_status',
            field=models.CharField(
                choices=[
                    ('pending', 'Pending outcome'),
                    ('converted', 'Converted'),
                    ('not_converted', 'Not converted'),
                    ('follow_up', 'Follow-up'),
                ],
                db_index=True,
                default='pending',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='admintrialsession',
            name='outcome_note',
            field=models.CharField(blank=True, default='', max_length=500),
        ),
        migrations.AddField(
            model_name='admintrialsession',
            name='outcome_recorded_by',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='recorded_trial_outcomes',
                to='CSAA.user',
            ),
        ),
        migrations.AddField(
            model_name='admintrialsession',
            name='outcome_time',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.RunPython(backfill_converted_outcomes, migrations.RunPython.noop),
    ]
