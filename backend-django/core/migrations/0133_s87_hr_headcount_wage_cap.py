# Generated manually for S87 HR P2 编制占用 + 工资总额
import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0132_s86_hr_attendance_payroll'),
    ]

    operations = [
        migrations.CreateModel(
            name='HeadcountQuota',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('quota', models.PositiveIntegerField(default=0, verbose_name='编制数')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('dept', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='hr_headcount_quotas', to='core.dept', verbose_name='部门')),
                ('post', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='hr_headcount_quotas', to='core.post', verbose_name='岗位')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '编制',
                'verbose_name_plural': '编制',
                'db_table': 'hr_headcount_quota',
                'ordering': ('dept_id', 'post_id'),
            },
        ),
        migrations.CreateModel(
            name='WageYearCap',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('year', models.PositiveSmallIntegerField(verbose_name='年度')),
                ('amount', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=16, verbose_name='总额上限')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '工资总额',
                'verbose_name_plural': '工资总额',
                'db_table': 'hr_wage_year_cap',
                'ordering': ('-year',),
            },
        ),
        migrations.CreateModel(
            name='EmployeeChangeLog',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('field', models.CharField(max_length=64, verbose_name='字段')),
                ('old_value', models.CharField(blank=True, default='', max_length=256, verbose_name='旧值')),
                ('new_value', models.CharField(blank=True, default='', max_length=256, verbose_name='新值')),
                ('operator_id', models.CharField(blank=True, default='', max_length=36, verbose_name='操作者ID')),
                ('operator_name', models.CharField(blank=True, default='', max_length=64, verbose_name='操作者')),
                ('remark', models.CharField(blank=True, default='', max_length=256, verbose_name='备注')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='change_logs', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '员工变更日志',
                'verbose_name_plural': '员工变更日志',
                'db_table': 'hr_employee_change_log',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.AddConstraint(
            model_name='headcountquota',
            constraint=models.UniqueConstraint(
                condition=models.Q(is_deleted=False, post__isnull=False),
                fields=('dept', 'post'),
                name='uniq_hr_headcount_dept_post',
            ),
        ),
        migrations.AddConstraint(
            model_name='headcountquota',
            constraint=models.UniqueConstraint(
                condition=models.Q(is_deleted=False, post__isnull=True),
                fields=('dept',),
                name='uniq_hr_headcount_dept_only',
            ),
        ),
        migrations.AddConstraint(
            model_name='wageyearcap',
            constraint=models.UniqueConstraint(
                condition=models.Q(is_deleted=False),
                fields=('year',),
                name='uniq_hr_wage_year_cap',
            ),
        ),
    ]
