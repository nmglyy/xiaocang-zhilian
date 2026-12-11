# FIN-P1-01 往来核销单
#
# 原先收付款只回写业务单据的 paid_amount / received_amount，没有独立核销记录：
# 核销关系不可查、无法单笔反核销、也无法支持自动核销。
# 本迁移新建 erp_writeoff 表承载勾对明细。
import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0059_finance_p1_report_line_formula'),
    ]

    operations = [
        migrations.CreateModel(
            name='WriteOff',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=64, verbose_name='核销单号')),
                ('direction', models.CharField(choices=[('receivable', '应收核销'), ('payable', '应付核销')], db_index=True, max_length=16, verbose_name='往来方向')),
                ('writeoff_date', models.DateField(verbose_name='核销日期')),
                ('amount', models.DecimalField(decimal_places=2, max_digits=16, verbose_name='核销金额')),
                ('target_type', models.CharField(choices=[('sales_out', '销售出库单'), ('sales_order', '销售订单'), ('purchase_in', '采购入库单'), ('purchase_order', '采购订单'), ('opening', '期初往来')], max_length=32, verbose_name='被核销单据类型')),
                ('target_id', models.CharField(max_length=36, verbose_name='被核销单据ID')),
                ('target_number', models.CharField(blank=True, default='', max_length=64, verbose_name='被核销单号')),
                ('status', models.CharField(choices=[('confirmed', '已核销'), ('reversed', '已反核销')], db_index=True, default='confirmed', max_length=16, verbose_name='状态')),
                ('operator', models.CharField(blank=True, default='', max_length=64, verbose_name='核销人')),
                ('reversed_at', models.DateTimeField(blank=True, null=True, verbose_name='反核销时间')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('client', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='writeoffs', to='core.client', verbose_name='客户')),
                ('payment', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='writeoffs', to='core.payment', verbose_name='付款单')),
                ('receipt', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='writeoffs', to='core.receipt', verbose_name='收款单')),
                ('supplier', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='writeoffs', to='core.supplier', verbose_name='供应商')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '往来核销',
                'verbose_name_plural': '往来核销',
                'db_table': 'erp_writeoff',
                'ordering': ('-writeoff_date', '-sys_create_datetime'),
                'indexes': [
                    models.Index(fields=['direction', 'client'], name='erp_writeoff_dir_cli_idx'),
                    models.Index(fields=['direction', 'supplier'], name='erp_writeoff_dir_sup_idx'),
                    models.Index(fields=['target_type', 'target_id'], name='erp_writeoff_target_idx'),
                    models.Index(fields=['receipt'], name='erp_writeoff_receipt_idx'),
                    models.Index(fields=['payment'], name='erp_writeoff_payment_idx'),
                ],
            },
        ),
    ]
