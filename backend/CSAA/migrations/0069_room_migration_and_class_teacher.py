from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0068_enrollment_teacher_assignment'),
    ]

    operations = [
        migrations.AddField(
            model_name='thing',
            name='teacher_name',
            field=models.CharField(blank=True, default='', max_length=80),
        ),
        migrations.CreateModel(
            name='RoomMigration',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('reference', models.CharField(max_length=100, unique=True)),
                ('effective_date', models.DateField()),
                ('teacher_name', models.CharField(blank=True, default='', max_length=80)),
                ('note', models.CharField(blank=True, default='', max_length=500)),
                ('snapshot', models.JSONField(blank=True, default=dict)),
                ('is_active', models.BooleanField(default=True)),
                ('created_time', models.DateTimeField(auto_now_add=True)),
                ('updated_time', models.DateTimeField(auto_now=True)),
                ('affected_things', models.ManyToManyField(related_name='room_migrations', to='CSAA.thing')),
                ('source_room', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='outgoing_room_migrations', to='CSAA.tag')),
                ('target_room', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='incoming_room_migrations', to='CSAA.tag')),
            ],
            options={
                'db_table': 'b_room_migration',
            },
        ),
        migrations.AddIndex(
            model_name='roommigration',
            index=models.Index(fields=['effective_date', 'is_active'], name='b_room_migration_date_idx'),
        ),
    ]
