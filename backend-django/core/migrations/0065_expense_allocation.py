# 费用分摊单（部门/项目）
import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0064_voucher_attachment_aux_balance'),
    ]

    operations = [
        migrations.CreateModel(
            name='ExpenseAllocation',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('number', models.CharField(max_length=64, verbose_name='分摊单号')),
                ('alloc_date', models.DateField(verbose_name='分摊日期')),
                ('year', models.PositiveSmallIntegerField(verbose_name='年')),
                ('month', models.PositiveSmallIntegerField(verbose_name='月')),
                ('dim', models.CharField(choices=[('dept', '按部门'), ('project', '按项目')], default='dept', max_length=16, verbose_name='分摊维度')),
                ('method', models.CharField(choices=[('ratio', '按比例'), ('equal', '平均分摊')], default='ratio', max_length=16, verbose_name='分摊方式')),
                ('total_amount', models.DecimalField(decimal_places=2, default=0, max_digits=16, verbose_name='分摊总额')),
                ('status', models.CharField(choices=[('draft', '草稿'), ('posted', '已生成凭证'), ('void', '已作废')], db_index=True, default='draft', max_length=16)),
                ('remark', models.CharField(blank=True, max_length=256, null=True)),
                ('book', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='expense_allocations', to='core.accountbook')),
                ('subject', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='expense_allocations', to='core.accountsubject', verbose_name='费用科目')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
                ('voucher', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='expense_allocations', to='core.voucher', verbose_name='生成凭证')),
            ],
            options={
                'verbose_name': '费用分摊单',
                'verbose_name_plural': '费用分摊单',
                'db_table': 'erp_expense_allocation',
                'ordering': ('-alloc_date', '-sys_create_datetime'),
            },
        ),
        migrations.CreateModel(
            name='ExpenseAllocationLine',
            fields=[
                ('id', models.CharField(default=uuid.uuid4, editable=False, help_text='主键ID', max_length=36, primary_key=True, serialize=False)),
                ('sys_create_datetime', models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间')),
                ('sys_update_datetime', models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间')),
                ('is_deleted', models.BooleanField(db_index=True, default=False, help_text='是否删除（软删除标识）')),
                ('sort', models.IntegerField(db_index=True, default=0, help_text='排序（数字越大越靠前）')),
                ('target_id', models.CharField(max_length=36, verbose_name='部门/项目ID')),
                ('target_name', models.CharField(max_length=128, verbose_name='部门/项目名称')),
                ('weight', models.DecimalField(decimal_places=4, default=1, max_digits=12, verbose_name='权重/比例')),
                ('amount', models.DecimalField(decimal_places=2, default=0, max_digits=16, verbose_name='分摊金额')),
                ('line_no', models.PositiveSmallIntegerField(default=1, verbose_name='行号')),
                ('allocation', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='lines', to='core.expenseallocation', verbose_name='分摊单')),
                ('sys_creator', models.ForeignKey(blank=True, db_constraint=False, help_text='创建人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_created', to='core.user')),
                ('sys_modifier', models.ForeignKey(blank=True, db_constraint=False, help_text='修改人', null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='%(app_label)s_%(class)s_modified', to='core.user')),
            ],
            options={
                'verbose_name': '费用分摊明细',
                'verbose_name_plural': '费用分摊明细',
                'db_table': 'erp_expense_allocation_line',
                'ordering': ('line_no', 'sys_create_datetime'),
            },
        ),
        migrations.AddIndex(
            model_name='expenseallocation',
            index=models.Index(fields=['book', 'year', 'month', 'status'], name='erp_exp_alloc_ym_st_idx'),
        ),
    ]
