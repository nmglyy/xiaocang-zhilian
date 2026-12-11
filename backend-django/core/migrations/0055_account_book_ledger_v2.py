# -*- coding: utf-8 -*-
"""账套 / 总账增强：AccountBook、辅助核算、凭证状态、日记账、报表余额、固资、税务。"""

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0054_goods_default_supplier'),
    ]

    operations = [
        migrations.CreateModel(
            name='AccountBook',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('name', models.CharField(max_length=128, verbose_name='账套名称')),
                ('company_name', models.CharField(blank=True, default='', max_length=256, verbose_name='企业名称')),
                ('tax_no', models.CharField(blank=True, default='', max_length=64, verbose_name='税号')),
                ('standard', models.CharField(choices=[('small', '小企业会计准则'), ('enterprise', '企业会计准则')], default='small', max_length=16, verbose_name='会计准则')),
                ('taxpayer_type', models.CharField(choices=[('general', '一般纳税人'), ('small_scale', '小规模纳税人')], default='general', max_length=16, verbose_name='纳税性质')),
                ('industry', models.CharField(blank=True, default='', max_length=64, verbose_name='所属行业')),
                ('start_year', models.PositiveSmallIntegerField(verbose_name='启用年')),
                ('start_month', models.PositiveSmallIntegerField(default=1, verbose_name='启用月')),
                ('base_currency', models.CharField(default='CNY', max_length=8, verbose_name='本位币')),
                ('status', models.CharField(choices=[('active', '启用'), ('disabled', '停用')], db_index=True, default='active', max_length=16, verbose_name='状态')),
                ('is_default', models.BooleanField(db_index=True, default=False, verbose_name='默认账套')),
                ('require_approve', models.BooleanField(default=True, verbose_name='凭证须先审核再记账')),
                ('accountant', models.CharField(blank=True, default='', max_length=64, verbose_name='会计主管')),
                ('closed_through_year', models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='已结至年')),
                ('closed_through_month', models.PositiveSmallIntegerField(blank=True, null=True, verbose_name='已结至月')),
                ('remark', models.CharField(blank=True, max_length=512, null=True, verbose_name='备注')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '账套',
                'verbose_name_plural': '账套',
                'db_table': 'erp_account_book',
                'ordering': ('-is_default', 'sys_create_datetime'),
            },
        ),
        migrations.RemoveConstraint(
            model_name='accountingperiod',
            name='uniq_erp_accounting_period_ym',
        ),
        # 旧凭证索引（按 number / date 的全局索引）改为按账套
        migrations.RemoveIndex(
            model_name='voucher',
            name='erp_voucher_number_b5d9e3_idx',
        ),
        migrations.RemoveIndex(
            model_name='voucher',
            name='erp_voucher_voucher_8edd2d_idx',
        ),
        migrations.AddField(
            model_name='accountingperiod',
            name='pl_closed',
            field=models.BooleanField(default=False, verbose_name='已结转损益'),
        ),
        migrations.AddField(
            model_name='accountingperiod',
            name='book',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='periods', to='core.accountbook', verbose_name='账套'),
        ),
        migrations.AddConstraint(
            model_name='accountingperiod',
            constraint=models.UniqueConstraint(fields=('book', 'year', 'month'), name='uniq_erp_accounting_period_book_ym'),
        ),
        # 科目
        migrations.AlterField(
            model_name='accountsubject',
            name='code',
            field=models.CharField(max_length=32, verbose_name='科目编码'),
        ),
        migrations.AlterField(
            model_name='accountsubject',
            name='subject_type',
            field=models.CharField(choices=[('asset', '资产'), ('liability', '负债'), ('equity', '权益'), ('cost', '成本'), ('income', '收入'), ('expense', '费用')], max_length=16, verbose_name='科目类型'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='book',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='subjects', to='core.accountbook', verbose_name='账套'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='level',
            field=models.PositiveSmallIntegerField(default=1, verbose_name='级次'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='aux_customer',
            field=models.BooleanField(default=False, verbose_name='客户核算'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='aux_supplier',
            field=models.BooleanField(default=False, verbose_name='供应商核算'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='aux_dept',
            field=models.BooleanField(default=False, verbose_name='部门核算'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='aux_employee',
            field=models.BooleanField(default=False, verbose_name='员工核算'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='aux_project',
            field=models.BooleanField(default=False, verbose_name='项目核算'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='aux_inventory',
            field=models.BooleanField(default=False, verbose_name='存货核算'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='is_cash_journal',
            field=models.BooleanField(default=False, verbose_name='现金日记账'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='is_bank_journal',
            field=models.BooleanField(default=False, verbose_name='银行日记账'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='enable_qty',
            field=models.BooleanField(default=False, verbose_name='数量核算'),
        ),
        migrations.AddField(
            model_name='accountsubject',
            name='enable_fx',
            field=models.BooleanField(default=False, verbose_name='外币核算'),
        ),
        migrations.AddConstraint(
            model_name='accountsubject',
            constraint=models.UniqueConstraint(fields=('book', 'code'), name='uniq_erp_account_subject_book_code'),
        ),
        # 凭证
        migrations.AddField(
            model_name='voucher',
            name='book',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='vouchers', to='core.accountbook', verbose_name='账套'),
        ),
        migrations.AddField(
            model_name='voucher',
            name='voucher_word',
            field=models.CharField(choices=[('记', '记账凭证'), ('收', '收款凭证'), ('付', '付款凭证'), ('转', '转账凭证')], default='记', max_length=8, verbose_name='凭证字'),
        ),
        migrations.AddField(
            model_name='voucher',
            name='attachment_count',
            field=models.PositiveSmallIntegerField(default=0, verbose_name='附单据数'),
        ),
        migrations.AddField(
            model_name='voucher',
            name='approved_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='审核人'),
        ),
        migrations.AddField(
            model_name='voucher',
            name='approved_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='审核时间'),
        ),
        migrations.AddField(
            model_name='voucher',
            name='posted_by',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='记账人'),
        ),
        migrations.AddField(
            model_name='voucher',
            name='posted_at',
            field=models.DateTimeField(blank=True, null=True, verbose_name='记账时间'),
        ),
        migrations.AddField(
            model_name='voucher',
            name='reversed_from',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='reversals', to='core.voucher', verbose_name='冲销原凭证'),
        ),
        migrations.AlterField(
            model_name='voucher',
            name='status',
            field=models.CharField(choices=[('draft', '草稿'), ('approved', '已审核'), ('posted', '已过账'), ('void', '已作废')], default='draft', max_length=16, verbose_name='状态'),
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
                    ('sales_out', '销售出库'),
                    ('sales_return', '销售退货'),
                    ('tax_invoice_certify', '进项认证结转'),
                    ('tax_invoice_sales', '销项发票'),
                    ('tax_invoice_purchase', '进项发票'),
                    ('period_pl_close', '损益结转'),
                    ('cash_journal', '现金日记账'),
                    ('bank_journal', '银行日记账'),
                    ('fixed_asset_depr', '固定资产折旧'),
                    ('red_reversal', '红字冲销'),
                ],
                default='manual',
                max_length=32,
                verbose_name='来源类型',
            ),
        ),
        migrations.AddIndex(
            model_name='voucher',
            index=models.Index(fields=['book', 'number'], name='erp_voucher_book_number_idx'),
        ),
        migrations.AddIndex(
            model_name='voucher',
            index=models.Index(fields=['book', 'voucher_date', 'status'], name='erp_voucher_book_date_st_idx'),
        ),
        # 分录辅助核算
        migrations.AddField(
            model_name='voucherentry',
            name='quantity',
            field=models.DecimalField(decimal_places=4, default=0, max_digits=14, verbose_name='数量'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='unit_price',
            field=models.DecimalField(decimal_places=4, default=0, max_digits=14, verbose_name='单价'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_customer_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='客户ID'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_customer_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='客户'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_supplier_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='供应商ID'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_supplier_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='供应商'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_dept_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='部门ID'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_dept_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='部门'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_employee_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='员工ID'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_employee_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='员工'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_project_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='项目ID'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_project_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='项目'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_inventory_id',
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name='存货ID'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='aux_inventory_name',
            field=models.CharField(blank=True, max_length=128, null=True, verbose_name='存货'),
        ),
        migrations.AddField(
            model_name='voucherentry',
            name='cash_flow_item',
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name='现金流项目'),
        ),
        # 辅助核算项目
        migrations.CreateModel(
            name='AccountingProject',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('code', models.CharField(max_length=32, verbose_name='项目编码')),
                ('name', models.CharField(max_length=128, verbose_name='项目名称')),
                ('is_enabled', models.BooleanField(default=True, verbose_name='启用')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='projects', to='core.accountbook', verbose_name='账套')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '核算项目',
                'verbose_name_plural': '核算项目',
                'db_table': 'erp_accounting_project',
                'ordering': ('code',),
            },
        ),
        migrations.AddConstraint(
            model_name='accountingproject',
            constraint=models.UniqueConstraint(fields=('book', 'code'), name='uniq_erp_accounting_project_book_code'),
        ),
        # 科目余额
        migrations.CreateModel(
            name='SubjectBalance',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('year', models.PositiveSmallIntegerField(verbose_name='年')),
                ('month', models.PositiveSmallIntegerField(verbose_name='月')),
                ('opening_debit', models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ('opening_credit', models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ('period_debit', models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ('period_credit', models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ('closing_debit', models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ('closing_credit', models.DecimalField(decimal_places=2, default=0, max_digits=16)),
                ('aux_customer_id', models.CharField(blank=True, max_length=36, null=True)),
                ('aux_supplier_id', models.CharField(blank=True, max_length=36, null=True)),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='balances', to='core.accountbook', verbose_name='账套')),
                ('subject', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='balances', to='core.accountsubject', verbose_name='科目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '科目余额',
                'verbose_name_plural': '科目余额',
                'db_table': 'erp_subject_balance',
            },
        ),
        migrations.AddIndex(
            model_name='subjectbalance',
            index=models.Index(fields=['book', 'year', 'month', 'subject'], name='erp_subj_bal_book_ym_subj_idx'),
        ),
        # 报表行映射
        migrations.CreateModel(
            name='ReportLineMap',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('report_type', models.CharField(choices=[('balance_sheet', '资产负债表'), ('income_statement', '利润表'), ('cash_flow', '现金流量表')], max_length=32)),
                ('line_code', models.CharField(max_length=32, verbose_name='行编码')),
                ('line_name', models.CharField(max_length=128, verbose_name='行名称')),
                ('section', models.CharField(blank=True, default='', max_length=64, verbose_name='区块')),
                ('subject_codes', models.JSONField(blank=True, default=list, verbose_name='科目编码列表')),
                ('subject_type', models.CharField(blank=True, default='', max_length=16, verbose_name='按科目类型汇总')),
                ('sign', models.SmallIntegerField(default=1, verbose_name='符号')),
                ('book', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.CASCADE, related_name='report_maps', to='core.accountbook')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '报表行映射',
                'verbose_name_plural': '报表行映射',
                'db_table': 'erp_report_line_map',
                'ordering': ('report_type', 'sort', 'line_code'),
            },
        ),
        # 日记账
        migrations.CreateModel(
            name='JournalEntry',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('journal_type', models.CharField(choices=[('cash', '现金日记账'), ('bank', '银行日记账')], db_index=True, max_length=8)),
                ('entry_date', models.DateField(verbose_name='日期')),
                ('direction', models.CharField(choices=[('in', '收入'), ('out', '支出')], max_length=8, verbose_name='收支')),
                ('counterparty', models.CharField(blank=True, default='', max_length=128, verbose_name='对方户名')),
                ('amount', models.DecimalField(decimal_places=2, max_digits=14, verbose_name='金额')),
                ('summary', models.CharField(blank=True, default='', max_length=256, verbose_name='摘要')),
                ('bank_account_name', models.CharField(blank=True, default='', max_length=128, verbose_name='银行账户')),
                ('remark', models.CharField(blank=True, max_length=256, null=True)),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='journals', to='core.accountbook')),
                ('subject', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='journal_entries', to='core.accountsubject', verbose_name='对方科目')),
                ('voucher', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='journal_sources', to='core.voucher', verbose_name='生成凭证')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '日记账',
                'verbose_name_plural': '日记账',
                'db_table': 'erp_journal_entry',
                'ordering': ('-entry_date', '-sys_create_datetime'),
            },
        ),
        # 固定资产
        migrations.CreateModel(
            name='FixedAsset',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('code', models.CharField(max_length=32, verbose_name='资产编码')),
                ('name', models.CharField(max_length=128, verbose_name='资产名称')),
                ('category', models.CharField(blank=True, default='', max_length=64, verbose_name='类别')),
                ('entry_date', models.DateField(verbose_name='入账日期')),
                ('original_value', models.DecimalField(decimal_places=2, max_digits=14, verbose_name='原值')),
                ('residual_rate', models.DecimalField(decimal_places=2, default=5, max_digits=6, verbose_name='残值率%')),
                ('useful_months', models.PositiveIntegerField(default=60, verbose_name='使用月数')),
                ('depr_method', models.CharField(choices=[('straight_line', '平均年限法')], default='straight_line', max_length=32)),
                ('dept_name', models.CharField(blank=True, default='', max_length=128, verbose_name='使用部门')),
                ('accumulated_depr', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='累计折旧')),
                ('status', models.CharField(choices=[('in_use', '在用'), ('disposed', '已清理')], default='in_use', max_length=16)),
                ('remark', models.CharField(blank=True, max_length=256, null=True)),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='fixed_assets', to='core.accountbook')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '固定资产',
                'verbose_name_plural': '固定资产',
                'db_table': 'erp_fixed_asset',
                'ordering': ('code',),
            },
        ),
        migrations.AddConstraint(
            model_name='fixedasset',
            constraint=models.UniqueConstraint(fields=('book', 'code'), name='uniq_erp_fixed_asset_book_code'),
        ),
        # 税务测算
        migrations.CreateModel(
            name='TaxEstimate',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('tax_type', models.CharField(choices=[('vat', '增值税'), ('cit', '企业所得税')], max_length=16)),
                ('year', models.PositiveSmallIntegerField()),
                ('month', models.PositiveSmallIntegerField()),
                ('input_amount', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='进项/成本')),
                ('output_amount', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='销项/收入')),
                ('tax_rate', models.DecimalField(decimal_places=2, default=0, max_digits=6, verbose_name='税率%')),
                ('estimated_tax', models.DecimalField(decimal_places=2, default=0, max_digits=14, verbose_name='测算税额')),
                ('remark', models.CharField(blank=True, max_length=256, null=True)),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='tax_estimates', to='core.accountbook')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '税务测算',
                'verbose_name_plural': '税务测算',
                'db_table': 'erp_tax_estimate',
                'ordering': ('-year', '-month'),
            },
        ),
        migrations.AddConstraint(
            model_name='taxestimate',
            constraint=models.UniqueConstraint(fields=('book', 'tax_type', 'year', 'month'), name='uniq_erp_tax_estimate_book_type_ym'),
        ),
    ]
