from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0064_normalize_time_values'),
    ]

    operations = [
        migrations.CreateModel(
            name='CourseFreeze',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('start_date', models.DateField()),
                ('resume_date', models.DateField()),
                ('reason', models.CharField(blank=True, default='', max_length=500)),
                ('status', models.CharField(choices=[('active', 'Active'), ('reverted', 'Reverted')], default='active', max_length=20)),
                ('created_time', models.DateTimeField(auto_now_add=True)),
                ('updated_time', models.DateTimeField(auto_now=True)),
                ('reverted_time', models.DateTimeField(blank=True, null=True)),
                ('created_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='created_course_freezes', to='CSAA.user')),
                ('order', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='course_freezes', to='CSAA.order')),
                ('reverted_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='reverted_course_freezes', to='CSAA.user')),
                ('student', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='course_freezes', to='CSAA.child')),
            ],
            options={
                'db_table': 'b_course_freeze',
            },
        ),
        migrations.AddIndex(
            model_name='coursefreeze',
            index=models.Index(fields=['order', 'status'], name='b_course_fr_order_status_idx'),
        ),
        migrations.AddIndex(
            model_name='coursefreeze',
            index=models.Index(fields=['student', 'status'], name='b_course_fr_student_status_idx'),
        ),
        migrations.AddIndex(
            model_name='coursefreeze',
            index=models.Index(fields=['start_date', 'resume_date'], name='b_course_fr_date_range_idx'),
        ),
    ]
