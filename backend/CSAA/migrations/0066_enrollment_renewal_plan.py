from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('CSAA', '0065_course_freeze'),
    ]

    operations = [
        migrations.CreateModel(
            name='EnrollmentRenewalPlan',
            fields=[
                ('id', models.BigAutoField(primary_key=True, serialize=False)),
                ('status', models.CharField(choices=[('same_course_same_teacher', 'Same course and teacher'), ('upgrade_same_teacher', 'Upgrade with same teacher'), ('renew_different', 'Different class or teacher'), ('follow_up', 'Follow up later'), ('not_renewing', 'Not renewing')], max_length=40)),
                ('planned_course', models.CharField(blank=True, default='', max_length=100)),
                ('planned_teacher', models.CharField(blank=True, default='', max_length=80)),
                ('follow_up_date', models.DateField(blank=True, null=True)),
                ('note', models.CharField(blank=True, default='', max_length=500)),
                ('created_time', models.DateTimeField(auto_now_add=True)),
                ('updated_time', models.DateTimeField(auto_now=True)),
                ('order', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='renewal_plan', to='CSAA.order')),
                ('planned_term', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='renewal_plans', to='CSAA.term')),
                ('student', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='renewal_plans', to='CSAA.child')),
                ('updated_by', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='updated_renewal_plans', to='CSAA.user')),
            ],
            options={
                'db_table': 'b_enrollment_renewal_plan',
            },
        ),
        migrations.AddIndex(
            model_name='enrollmentrenewalplan',
            index=models.Index(fields=['student', 'status'], name='b_renew_student_status_idx'),
        ),
        migrations.AddIndex(
            model_name='enrollmentrenewalplan',
            index=models.Index(fields=['follow_up_date'], name='b_renew_plan_follow_up_idx'),
        ),
    ]
