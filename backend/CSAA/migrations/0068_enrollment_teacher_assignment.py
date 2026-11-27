from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0067_password_reset_token'),
    ]

    operations = [
        migrations.CreateModel(
            name='EnrollmentTeacherAssignment',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('teacher_name', models.CharField(max_length=80)),
                ('section_label', models.CharField(blank=True, default='', max_length=40)),
                ('effective_from', models.DateField()),
                ('effective_to', models.DateField(blank=True, null=True)),
                ('source_note', models.CharField(blank=True, default='', max_length=500)),
                ('created_time', models.DateTimeField(auto_now_add=True)),
                ('updated_time', models.DateTimeField(auto_now=True)),
                ('order', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='teacher_assignments', to='CSAA.order')),
                ('updated_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='updated_enrollment_teacher_assignments', to='CSAA.user')),
            ],
            options={
                'db_table': 'b_enrollment_teacher_assignment',
            },
        ),
        migrations.AddConstraint(
            model_name='enrollmentteacherassignment',
            constraint=models.UniqueConstraint(fields=('order', 'effective_from'), name='unique_order_teacher_effective_from'),
        ),
        migrations.AddIndex(
            model_name='enrollmentteacherassignment',
            index=models.Index(fields=['order', 'effective_from', 'effective_to'], name='b_enroll_teacher_date_idx'),
        ),
        migrations.AddIndex(
            model_name='enrollmentteacherassignment',
            index=models.Index(fields=['teacher_name', 'effective_from'], name='b_enroll_teacher_name_idx'),
        ),
    ]
