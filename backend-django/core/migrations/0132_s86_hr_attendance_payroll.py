# Generated manually for S86 HR P1 考勤可报工时 + 薪酬计提
import django.db.models.deletion
import uuid
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0131_s85_hr_employee'),
    ]

    operations = [
        migrations.CreateModel(
            name='AttendanceDay',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('work_date', models.DateField(db_index=True, verbose_name='日期')),
                ('available_hours', models.DecimalField(decimal_places=2, default=Decimal('8'), max_digits=8, verbose_name='可报工时')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='attendance_days', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '出勤日',
                'verbose_name_plural': '出勤日',
                'db_table': 'hr_attendance_day',
                'ordering': ('-work_date', '-sys_create_datetime'),
            },
        ),
        migrations.CreateModel(
            name='PayrollAccrual',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=32, verbose_name='计提单号')),
                ('year', models.PositiveSmallIntegerField(verbose_name='年')),
                ('month', models.PositiveSmallIntegerField(verbose_name='月')),
                ('status', models.CharField(choices=[('draft', '草稿'), ('posted', '已过账'), ('void', '已作废')], db_index=True, default='draft', max_length=16, verbose_name='状态')),
                ('total_amount', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=16, verbose_name='计提合计')),
                ('voucher_id', models.CharField(blank=True, max_length=36, null=True, verbose_name='凭证ID')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '薪酬计提',
                'verbose_name_plural': '薪酬计提',
                'db_table': 'hr_payroll_accrual',
                'ordering': ('-year', '-month', '-sys_create_datetime'),
            },
        ),
        migrations.CreateModel(
            name='PayrollAccrualLine',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('amount', models.DecimalField(decimal_places=2, default=Decimal('0'), max_digits=14, verbose_name='应发金额')),
                ('remark', models.CharField(blank=True, max_length=256, null=True, verbose_name='备注')),
                ('accrual', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lines', to='core.payrollaccrual', verbose_name='计提单')),
                ('dept', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='payroll_lines', to='core.dept', verbose_name='部门')),
                ('employee', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='payroll_lines', to='core.employee', verbose_name='员工')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '薪酬计提明细',
                'verbose_name_plural': '薪酬计提明细',
                'db_table': 'hr_payroll_accrual_line',
                'ordering': ('id',),
            },
        ),
        migrations.AddConstraint(
            model_name='attendanceday',
            constraint=models.UniqueConstraint(
                condition=models.Q(is_deleted=False),
                fields=('employee', 'work_date'),
                name='uniq_hr_attendance_employee_day',
            ),
        ),
        migrations.AddConstraint(
            model_name='payrollaccrual',
            constraint=models.UniqueConstraint(
                condition=models.Q(is_deleted=False) & ~models.Q(status='void'),
                fields=('year', 'month'),
                name='uniq_hr_payroll_year_month_active',
            ),
        ),
        migrations.AlterField(
            model_name='voucher',
            name='source_type',
            field=models.CharField(
                choices=[
                    ('manual', '手工'),
                    ('receipt', '收款单'),
                    ('payment', '付款单'),
                    ('advance_apply', '预收预付冲抵'),
                    ('charge', '其他收支'),
                    ('account_transfer', '账户转账'),
                    ('purchase_in', '采购入库'),
                    ('purchase_return', '采购退货'),
                    ('other_out', '其他出库'),
                    ('sales_out', '销售出库'),
                    ('sales_return', '销售退货'),
                    ('return_refund', '退货退款'),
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
                    ('hr_payroll', '薪酬计提'),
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
    ]
