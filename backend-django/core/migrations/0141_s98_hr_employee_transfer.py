# Generated manually for S98 HR 调岗单（H2-02）
import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0140_s96_hr_performance_result'),
    ]

    operations = [
        migrations.CreateModel(
            name='EmployeeTransfer',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='调岗单号')),
                ('effective_date', models.DateField(verbose_name='生效日期')),
                ('hourly_rate_from', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='原小时费率')),
                ('hourly_rate_to', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='新小时费率')),
                ('grade_code_from', models.CharField(blank=True, default='', max_length=32, verbose_name='原职级编码')),
                ('grade_code_to', models.CharField(blank=True, default='', max_length=32, verbose_name='新职级编码')),
                ('grade_name_from', models.CharField(blank=True, default='', max_length=64, verbose_name='原职级名称')),
                ('grade_name_to', models.CharField(blank=True, default='', max_length=64, verbose_name='新职级名称')),
                ('status', models.CharField(choices=[('scheduled', '待生效'), ('effective', '已生效'), ('void', '作废')], db_index=True, default='scheduled', max_length=16, verbose_name='状态')),
                ('applied_at', models.DateTimeField(blank=True, null=True, verbose_name='生效时间')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('dept_from', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.dept', verbose_name='原部门')),
                ('dept_to', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.dept', verbose_name='新部门')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='transfers', to='core.employee', verbose_name='员工')),
                ('post_from', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.post', verbose_name='原岗位')),
                ('post_to', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to='core.post', verbose_name='新岗位')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '员工调岗',
                'verbose_name_plural': '员工调岗',
                'db_table': 'hr_employee_transfer',
                'ordering': ('-effective_date', '-sys_create_datetime'),
            },
        ),
        migrations.AddIndex(
            model_name='employeetransfer',
            index=models.Index(fields=['employee', 'effective_date'], name='hr_xfer_emp_date_idx'),
        ),
        migrations.AddIndex(
            model_name='employeetransfer',
            index=models.Index(fields=['status', 'effective_date'], name='hr_xfer_status_date_idx'),
        ),
    ]
