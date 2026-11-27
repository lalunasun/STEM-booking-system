from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0061_seed_vex_iq_sunday_1630'),
    ]

    operations = [
        migrations.AddField(
            model_name='admintrialsession',
            name='teacher_name',
            field=models.CharField(blank=True, default='', max_length=100),
        ),
        migrations.AddField(
            model_name='admintrialsession',
            name='converted_order',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='converted_trial_sessions',
                to='CSAA.order',
            ),
        ),
        migrations.AddField(
            model_name='admintrialsession',
            name='converted_time',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='admintrialsession',
            name='conversion_recorded_by',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='recorded_trial_conversions',
                to='CSAA.user',
            ),
        ),
    ]
