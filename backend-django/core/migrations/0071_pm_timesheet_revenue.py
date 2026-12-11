# PM: timesheet/revenue voucher sources + receipt plan + revenue confirm

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0070_pm_p1_budget_purchase'),
    ]

    operations = [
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
                ],
                default='manual',
                max_length=32,
                verbose_name='来源类型',
            ),
        ),
        migrations.CreateModel(
            name='ProjectReceiptPlan',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sales_order_id', models.CharField(blank=True, max_length=36, null=True, verbose_name='销售订单ID')),
                ('sales_order_number', models.CharField(blank=True, max_length=64, null=True, verbose_name='销售订单号')),
                ('name', models.CharField(max_length=128, verbose_name='期次名称')),
                ('plan_date', models.DateField(blank=True, null=True, verbose_name='计划收款日')),
                ('plan_amount', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='计划金额')),
                ('received_amount', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='已收金额')),
                ('status', models.CharField(choices=[('pending', '待收'), ('partial', '部分收款'), ('received', '已收齐'), ('cancelled', '已取消')], default='pending', max_length=16, verbose_name='状态')),
                ('sort', models.PositiveSmallIntegerField(default=1, verbose_name='排序')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='receipt_plans', to='core.businessproject', verbose_name='项目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '项目收款计划',
                'verbose_name_plural': '项目收款计划',
                'db_table': 'erp_project_receipt_plan',
                'ordering': ('sort', 'plan_date', 'sys_create_datetime'),
            },
        ),
        migrations.CreateModel(
            name='ProjectRevenueConfirm',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('method', models.CharField(choices=[('milestone', '里程碑'), ('percent', '完工百分比'), ('manual', '手工金额')], default='manual', max_length=16, verbose_name='确认方式')),
                ('confirm_date', models.DateField(verbose_name='确认日期')),
                ('progress_pct', models.DecimalField(decimal_places=2, default=0, max_digits=5, verbose_name='确认进度%')),
                ('amount', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='确认金额')),
                ('contract_amount', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='合同总额口径')),
                ('status', models.CharField(choices=[('draft', '草稿'), ('posted', '已入账'), ('void', '已作废')], default='draft', max_length=16, verbose_name='状态')),
                ('voucher_id', models.CharField(blank=True, max_length=36, null=True, verbose_name='凭证ID')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('milestone', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='revenue_confirms', to='core.projectmilestone', verbose_name='关联里程碑')),
                ('project', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='revenue_confirms', to='core.businessproject', verbose_name='项目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '项目收入确认',
                'verbose_name_plural': '项目收入确认',
                'db_table': 'erp_project_revenue_confirm',
                'ordering': ('-confirm_date', '-sys_create_datetime'),
            },
        ),
    ]
