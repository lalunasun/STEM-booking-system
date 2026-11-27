from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ('CSAA', '0070_room_section_teacher_assignment'),
    ]

    operations = [
        migrations.AddField(
            model_name='dailystudentadjustment',
            name='room_section_label',
            field=models.CharField(blank=True, default='', max_length=40),
        ),
        migrations.AddField(
            model_name='dailystudentadjustment',
            name='room_section_teacher',
            field=models.CharField(blank=True, default='', max_length=80),
        ),
    ]
