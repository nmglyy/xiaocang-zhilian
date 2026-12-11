# Generated manually for S90 HR 干部任免薄做
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0134_s88_hr_payroll_payment'),
    ]

    operations = [
        migrations.CreateModel(
            name='CadreAppointment',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='任免单号')),
                ('action', models.CharField(choices=[('appoint', '任职'), ('remove', '免职'), ('transfer', '调任'), ('promote', '提拔'), ('demote', '降职'), ('other', '其他')], default='appoint', max_length=16, verbose_name='任免类型')),
                ('title_from', models.CharField(blank=True, default='', max_length=128, verbose_name='原职务')),
                ('title_to', models.CharField(blank=True, default='', max_length=128, verbose_name='新职务')),
                ('dept_from_name', models.CharField(blank=True, default='', max_length=128, verbose_name='原部门')),
                ('dept_to_name', models.CharField(blank=True, default='', max_length=128, verbose_name='新部门')),
                ('effective_date', models.DateField(verbose_name='生效日期')),
                ('decision_org', models.CharField(blank=True, default='', max_length=128, verbose_name='决定机关')),
                ('doc_ref', models.CharField(blank=True, default='', max_length=128, verbose_name='文号')),
                ('status', models.CharField(choices=[('effective', '生效'), ('void', '作废')], db_index=True, default='effective', max_length=16, verbose_name='状态')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='cadre_appointments', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '干部任免',
                'verbose_name_plural': '干部任免',
                'db_table': 'hr_cadre_appointment',
                'ordering': ('-effective_date', '-sys_create_datetime'),
            },
        ),
        migrations.AddIndex(
            model_name='cadreappointment',
            index=models.Index(fields=['employee', 'effective_date'], name='hr_cadre_emp_date_idx'),
        ),
    ]
