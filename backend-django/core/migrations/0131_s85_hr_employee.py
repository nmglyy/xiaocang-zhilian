# Generated manually for S85 HR P0 员工档案 + 报工费率溯源
import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0130_s84_cash_journal_source'),
    ]

    operations = [
        migrations.CreateModel(
            name='Employee',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('code', models.CharField(db_index=True, max_length=32, verbose_name='工号')),
                ('name', models.CharField(db_index=True, max_length=64, verbose_name='姓名')),
                ('status', models.CharField(choices=[('active', '在职'), ('probation', '试用'), ('left', '离职')], db_index=True, default='active', max_length=16, verbose_name='状态')),
                ('hire_date', models.DateField(blank=True, null=True, verbose_name='入职日期')),
                ('leave_date', models.DateField(blank=True, null=True, verbose_name='离职日期')),
                ('grade_code', models.CharField(blank=True, default='', max_length=32, verbose_name='职级编码')),
                ('grade_name', models.CharField(blank=True, default='', max_length=64, verbose_name='职级名称')),
                ('hourly_rate', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='默认小时费率')),
                ('can_timesheet', models.BooleanField(default=True, verbose_name='允许项目报工')),
                ('mobile', models.CharField(blank=True, default='', max_length=32, verbose_name='手机')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('dept', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='hr_employees', to='core.dept', verbose_name='部门')),
                ('post', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='hr_employees', to='core.post', verbose_name='岗位')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('user', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='hr_employees', to='core.user', verbose_name='绑定账号')),
            ],
            options={
                'verbose_name': '员工档案',
                'verbose_name_plural': '员工档案',
                'db_table': 'hr_employee',
                'ordering': ('code',),
            },
        ),
        migrations.AddField(
            model_name='projecttimesheet',
            name='employee',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='project_timesheets',
                to='core.employee',
                verbose_name='员工档案',
            ),
        ),
        migrations.AddField(
            model_name='projecttimesheet',
            name='rate_source',
            field=models.CharField(
                blank=True,
                choices=[
                    ('hr_employee', 'HR员工费率'),
                    ('hr_grade', 'HR职级费率'),
                    ('work_center', '工作中心费率'),
                    ('manual', '手工录入'),
                    ('none', '未指定'),
                ],
                default='none',
                max_length=16,
                verbose_name='费率来源',
            ),
        ),
        migrations.AddIndex(
            model_name='employee',
            index=models.Index(fields=['status', 'can_timesheet'], name='hr_emp_status_ts_idx'),
        ),
        migrations.AddConstraint(
            model_name='employee',
            constraint=models.UniqueConstraint(
                condition=models.Q(is_deleted=False),
                fields=('code',),
                name='uniq_hr_employee_code_active',
            ),
        ),
    ]
