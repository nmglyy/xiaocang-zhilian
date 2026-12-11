# FIN-P1-07 财务操作审计日志
#
# 覆盖反结账、反记账、作废、红字冲销、强制保存期初、核销/反核销、折旧计提等敏感动作，
# 含操作前后快照、操作人与 IP。表只读追加。
import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0060_finance_p1_writeoff'),
    ]

    operations = [
        migrations.CreateModel(
            name='FinanceAuditLog',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('biz_type', models.CharField(choices=[('voucher', '记账凭证'), ('period', '会计期间'), ('opening', '期初余额'), ('writeoff', '往来核销'), ('fixed_asset', '固定资产')], db_index=True, max_length=32, verbose_name='业务类型')),
                ('biz_id', models.CharField(blank=True, default='', max_length=36, verbose_name='业务对象ID')),
                ('biz_number', models.CharField(blank=True, default='', max_length=64, verbose_name='业务单号')),
                ('action', models.CharField(choices=[('create', '新增'), ('update', '修改'), ('approve', '审核'), ('unapprove', '反审核'), ('post', '记账'), ('unpost', '反记账'), ('void', '作废'), ('reverse', '红字冲销'), ('close', '期末结账'), ('reopen', '反结账'), ('force_save', '强制保存'), ('depreciate', '计提折旧'), ('writeoff', '核销'), ('writeoff_reverse', '反核销')], db_index=True, max_length=32, verbose_name='操作')),
                ('period_year', models.IntegerField(blank=True, db_index=True, null=True, verbose_name='会计年')),
                ('period_month', models.IntegerField(blank=True, db_index=True, null=True, verbose_name='会计月')),
                ('snapshot_before', models.JSONField(blank=True, null=True, verbose_name='操作前')),
                ('snapshot_after', models.JSONField(blank=True, null=True, verbose_name='操作后')),
                ('operator_id', models.CharField(blank=True, default='', max_length=36, verbose_name='操作人ID')),
                ('operator_name', models.CharField(blank=True, db_index=True, default='', max_length=64, verbose_name='操作人')),
                ('ip_address', models.CharField(blank=True, default='', max_length=64, verbose_name='IP')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('book', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='finance_audit_logs', to='core.accountbook', verbose_name='账套')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '财务操作日志',
                'verbose_name_plural': '财务操作日志',
                'db_table': 'erp_finance_audit_log',
                'ordering': ('-sys_create_datetime',),
                'indexes': [
                    models.Index(fields=['biz_type', 'biz_id'], name='erp_finaud_biz_idx'),
                    models.Index(fields=['action', 'period_year', 'period_month'], name='erp_finaud_act_idx'),
                ],
            },
        ),
    ]
