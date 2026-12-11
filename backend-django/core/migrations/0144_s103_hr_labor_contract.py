# Generated manually for S103 劳动合同
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0143_s102_hr_leave_record'),
    ]

    operations = [
        migrations.CreateModel(
            name='LaborContract',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='合同编号')),
                ('contract_type', models.CharField(choices=[('fixed', '固定期限'), ('open', '无固定期限'), ('internship', '实习/见习'), ('other', '其他')], default='fixed', max_length=16, verbose_name='合同类型')),
                ('start_date', models.DateField(verbose_name='开始日期')),
                ('end_date', models.DateField(blank=True, null=True, verbose_name='结束日期')),
                ('sign_date', models.DateField(blank=True, null=True, verbose_name='签订日期')),
                ('party_a', models.CharField(blank=True, default='', max_length=128, verbose_name='用人单位')),
                ('position_name', models.CharField(blank=True, default='', max_length=128, verbose_name='岗位名称')),
                ('probation_months', models.PositiveSmallIntegerField(default=0, verbose_name='试用期月数')),
                ('status', models.CharField(choices=[('draft', '草稿'), ('active', '履行中'), ('expired', '已到期'), ('terminated', '已解除'), ('void', '作废')], db_index=True, default='draft', max_length=16, verbose_name='状态')),
                ('terminated_at', models.DateField(blank=True, null=True, verbose_name='解除日期')),
                ('terminate_reason', models.CharField(blank=True, default='', max_length=256, verbose_name='解除原因')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='labor_contracts', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '劳动合同',
                'verbose_name_plural': '劳动合同',
                'db_table': 'hr_labor_contract',
                'ordering': ('-start_date', '-sys_create_datetime'),
            },
        ),
        migrations.AddIndex(
            model_name='laborcontract',
            index=models.Index(fields=['employee', 'status'], name='hr_contract_emp_status_idx'),
        ),
        migrations.AddIndex(
            model_name='laborcontract',
            index=models.Index(fields=['end_date', 'status'], name='hr_contract_end_status_idx'),
        ),
        migrations.AddConstraint(
            model_name='laborcontract',
            constraint=models.UniqueConstraint(
                condition=models.Q(('is_deleted', False)),
                fields=('number',),
                name='uniq_hr_labor_contract_number',
            ),
        ),
    ]
