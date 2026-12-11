# Generated manually for S102 请假回写可报工时
import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0142_s99_hr_social_scheme'),
    ]

    operations = [
        migrations.CreateModel(
            name='LeaveRecord',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('leave_date', models.DateField(db_index=True, verbose_name='请假日期')),
                ('hours', models.DecimalField(decimal_places=2, default=Decimal('8'), max_digits=8, verbose_name='请假工时')),
                ('leave_type', models.CharField(choices=[('annual', '年假'), ('sick', '病假'), ('personal', '事假'), ('other', '其他')], default='personal', max_length=16, verbose_name='请假类型')),
                ('source', models.CharField(choices=[('manual', '手工'), ('wecom', '企业微信'), ('dingtalk', '钉钉')], db_index=True, default='manual', max_length=16, verbose_name='来源')),
                ('external_id', models.CharField(blank=True, db_index=True, default='', max_length=128, verbose_name='外部单号')),
                ('status', models.CharField(choices=[('active', '生效'), ('void', '作废')], db_index=True, default='active', max_length=16, verbose_name='状态')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='leave_records', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '请假记录',
                'verbose_name_plural': '请假记录',
                'db_table': 'hr_leave_record',
                'ordering': ('-leave_date', '-sys_create_datetime'),
            },
        ),
        migrations.AddIndex(
            model_name='leaverecord',
            index=models.Index(fields=['employee', 'leave_date'], name='hr_leave_emp_date_idx'),
        ),
        migrations.AddIndex(
            model_name='leaverecord',
            index=models.Index(fields=['source', 'external_id'], name='hr_leave_src_ext_idx'),
        ),
    ]
