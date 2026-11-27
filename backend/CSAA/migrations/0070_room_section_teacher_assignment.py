from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0069_room_migration_and_class_teacher'),
    ]

    operations = [
        migrations.CreateModel(
            name='RoomSectionTeacherAssignment',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('day', models.CharField(max_length=3)),
                ('section_label', models.CharField(max_length=40)),
                ('teacher_name', models.CharField(max_length=80)),
                ('effective_from', models.DateField()),
                ('effective_to', models.DateField(blank=True, null=True)),
                ('note', models.CharField(blank=True, default='', max_length=500)),
                ('created_time', models.DateTimeField(auto_now_add=True)),
                ('updated_time', models.DateTimeField(auto_now=True)),
                ('room', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='section_teacher_assignments', to='CSAA.tag')),
                ('time', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='room_section_teacher_assignments', to='CSAA.time')),
                ('updated_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='updated_room_section_teacher_assignments', to='CSAA.user')),
            ],
            options={
                'db_table': 'b_room_section_teacher_assignment',
            },
        ),
        migrations.AddConstraint(
            model_name='roomsectionteacherassignment',
            constraint=models.UniqueConstraint(fields=('room', 'day', 'time', 'section_label', 'effective_from'), name='unique_room_section_teacher_effective_from'),
        ),
        migrations.AddIndex(
            model_name='roomsectionteacherassignment',
            index=models.Index(fields=['room', 'day', 'time', 'section_label', 'effective_from', 'effective_to'], name='b_room_section_tchr_date_idx'),
        ),
    ]
