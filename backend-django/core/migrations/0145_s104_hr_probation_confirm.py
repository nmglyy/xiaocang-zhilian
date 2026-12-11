# Generated manually for S104 试用期转正
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0144_s103_hr_labor_contract'),
    ]

    operations = [
        migrations.CreateModel(
            name='ProbationConfirm',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='单据号')),
                ('effective_date', models.DateField(verbose_name='生效日期')),
                ('result', models.CharField(choices=[('pass', '转正通过'), ('extend', '延期试用'), ('fail', '不通过')], default='pass', max_length=16, verbose_name='结论')),
                ('status_from', models.CharField(blank=True, default='', max_length=16, verbose_name='原状态')),
                ('status_to', models.CharField(blank=True, default='', max_length=16, verbose_name='新状态')),
                ('grade_code_to', models.CharField(blank=True, default='', max_length=32, verbose_name='转正职级编码')),
                ('grade_name_to', models.CharField(blank=True, default='', max_length=64, verbose_name='转正职级名称')),
                ('hourly_rate_to', models.DecimalField(blank=True, decimal_places=2, max_digits=14, null=True, verbose_name='转正小时费率')),
                ('extend_months', models.PositiveSmallIntegerField(default=0, verbose_name='延期月数')),
                ('status', models.CharField(choices=[('effective', '已生效'), ('void', '作废')], db_index=True, default='effective', max_length=16, verbose_name='单据状态')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='probation_confirms', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '试用期转正',
                'verbose_name_plural': '试用期转正',
                'db_table': 'hr_probation_confirm',
                'ordering': ('-effective_date', '-sys_create_datetime'),
            },
        ),
        migrations.AddIndex(
            model_name='probationconfirm',
            index=models.Index(fields=['employee', 'effective_date'], name='hr_prob_emp_date_idx'),
        ),
    ]
