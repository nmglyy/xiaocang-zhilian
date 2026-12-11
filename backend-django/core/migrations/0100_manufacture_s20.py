# Generated manually for S20: UOM / subcontract→PO / plan-param category / reval voucher source

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0099_manufacture_s19'),
    ]

    operations = [
        migrations.CreateModel(
            name='GoodsUnitConversion',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('factor', models.DecimalField(decimal_places=6, help_text='1 源单位 = factor 目标单位', max_digits=18, verbose_name='换算率')),
                ('is_active', models.BooleanField(default=True, verbose_name='启用')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('from_unit', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='uom_from_conversions', to='core.goodsunit', verbose_name='源单位')),
                ('goods', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='unit_conversions', to='core.goods', verbose_name='物料')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('to_unit', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='uom_to_conversions', to='core.goodsunit', verbose_name='目标单位（多为库存单位）')),
            ],
            options={
                'verbose_name': '单位换算',
                'verbose_name_plural': '单位换算',
                'db_table': 'erp_goods_unit_conversion',
                'ordering': ('goods_id', 'from_unit_id'),
            },
        ),
        migrations.AddField(
            model_name='planparam',
            name='category',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='plan_params', to='core.goodscategory', verbose_name='物料组/分类'),
        ),
        migrations.AddField(
            model_name='subcontractorder',
            name='purchase_order',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='subcontract_orders', to='core.purchaseorder', verbose_name='转采购订单'),
        ),
        migrations.AlterModelOptions(
            name='planparam',
            options={
                'ordering': ('goods_id', 'category_id', 'number'),
                'verbose_name': '计划参数',
                'verbose_name_plural': '计划参数',
            },
        ),
        migrations.AlterField(
            model_name='voucher',
            name='source_type',
            field=models.CharField(
                choices=[
                    ('manual', '手工'),
                    ('receipt', '收款单'),
                    ('payment', '付款单'),
                    ('charge', '其他收支'),
                    ('account_transfer', '账户转账'),
                    ('purchase_in', '采购入库'),
                    ('purchase_return', '采购退货'),
                    ('other_out', '其他出库'),
                    ('sales_out', '销售出库'),
                    ('sales_return', '销售退货'),
                    ('tax_invoice_certify', '进项认证结转'),
                    ('tax_invoice_sales', '销项发票'),
                    ('tax_invoice_purchase', '进项发票'),
                    ('period_pl_close', '损益结转'),
                    ('cash_journal', '现金日记账'),
                    ('bank_journal', '银行日记账'),
                    ('fixed_asset_depr', '固定资产折旧'),
                    ('expense_alloc', '费用分摊'),
                    ('red_reversal', '红字冲销'),
                    ('pm_timesheet', '项目报工'),
                    ('pm_revenue', '项目收入确认'),
                    ('work_order_return', '工单退料'),
                    ('production_in', '完工入库'),
                    ('subcontract_issue', '委外发料'),
                    ('subcontract_receipt', '委外收货'),
                    ('standard_cost_reval', '标准成本重估'),
                ],
                default='manual',
                max_length=32,
                verbose_name='来源类型',
            ),
        ),
        migrations.AlterField(
            model_name='planparam',
            name='goods',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='plan_params',
                to='core.goods',
                verbose_name='物料（优先）',
            ),
        ),
        migrations.AddIndex(
            model_name='planparam',
            index=models.Index(fields=['category', 'is_active'], name='erp_plan_pa_categor_7dcdce_idx'),
        ),
        migrations.AddIndex(
            model_name='goodsunitconversion',
            index=models.Index(fields=['goods', 'is_active'], name='erp_goods_u_goods_i_4bee10_idx'),
        ),
        migrations.AddConstraint(
            model_name='goodsunitconversion',
            constraint=models.UniqueConstraint(fields=('goods', 'from_unit', 'to_unit'), name='uniq_erp_goods_uom_from_to'),
        ),
    ]
