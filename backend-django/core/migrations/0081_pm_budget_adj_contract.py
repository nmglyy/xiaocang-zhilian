# 预算调整单 + 版本快照字段 + 销售合同

import django.db.models.deletion
import uuid
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0080_pm_budget_period'),
    ]

    operations = [
        migrations.AddField(
            model_name='projectbudgetchangelog',
            name='lines_snapshot',
            field=models.JSONField(blank=True, null=True, verbose_name='变更后预算行快照'),
        ),
        migrations.CreateModel(
            name='ProjectBudgetAdjustment',
            fields=[
                (
                    'id',
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text='主键ID',
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    'sys_create_datetime',
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间'),
                ),
                (
                    'sys_update_datetime',
                    models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间'),
                ),
                (
                    'is_deleted',
                    models.BooleanField(
                        db_index=True, default=False, help_text='是否删除（软删除标识）'
                    ),
                ),
                (
                    'sort',
                    models.IntegerField(
                        db_index=True, default=0, help_text='排序（数字越大越靠前）'
                    ),
                ),
                ('title', models.CharField(max_length=128, verbose_name='标题')),
                (
                    'reason',
                    models.CharField(blank=True, max_length=512, null=True, verbose_name='调整原因'),
                ),
                (
                    'status',
                    models.CharField(
                        choices=[
                            ('draft', '草稿'),
                            ('submitted', '待审'),
                            ('approved', '已通过'),
                            ('rejected', '已驳回'),
                        ],
                        db_index=True,
                        default='draft',
                        max_length=16,
                        verbose_name='状态',
                    ),
                ),
                ('lines_json', models.JSONField(default=list, verbose_name='调整明细')),
                (
                    'before_version',
                    models.PositiveIntegerField(blank=True, null=True, verbose_name='调整前版本'),
                ),
                (
                    'after_version',
                    models.PositiveIntegerField(blank=True, null=True, verbose_name='调整后版本'),
                ),
                ('submitted_at', models.DateTimeField(blank=True, null=True, verbose_name='提交时间')),
                ('approved_at', models.DateTimeField(blank=True, null=True, verbose_name='审批时间')),
                (
                    'approver_name',
                    models.CharField(blank=True, max_length=64, null=True, verbose_name='审批人'),
                ),
                (
                    'reject_reason',
                    models.CharField(blank=True, max_length=256, null=True, verbose_name='驳回原因'),
                ),
                (
                    'remark',
                    models.CharField(blank=True, max_length=256, null=True, verbose_name='备注'),
                ),
                (
                    'project',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='budget_adjustments',
                        to='core.businessproject',
                        verbose_name='项目',
                    ),
                ),
                (
                    'sys_creator',
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text='创建人',
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='%(app_label)s_%(class)s_created',
                        to='core.user',
                    ),
                ),
                (
                    'sys_modifier',
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text='修改人',
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='%(app_label)s_%(class)s_modified',
                        to='core.user',
                    ),
                ),
            ],
            options={
                'verbose_name': '项目预算调整单',
                'verbose_name_plural': '项目预算调整单',
                'db_table': 'erp_project_budget_adjustment',
                'ordering': ('-sys_create_datetime',),
            },
        ),
        migrations.CreateModel(
            name='ProjectSalesContract',
            fields=[
                (
                    'id',
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text='主键ID',
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    'sys_create_datetime',
                    models.DateTimeField(auto_now_add=True, db_index=True, help_text='创建时间'),
                ),
                (
                    'sys_update_datetime',
                    models.DateTimeField(auto_now=True, db_index=True, help_text='更新时间'),
                ),
                (
                    'is_deleted',
                    models.BooleanField(
                        db_index=True, default=False, help_text='是否删除（软删除标识）'
                    ),
                ),
                (
                    'sort',
                    models.IntegerField(
                        db_index=True, default=0, help_text='排序（数字越大越靠前）'
                    ),
                ),
                ('number', models.CharField(max_length=64, verbose_name='合同编号')),
                ('name', models.CharField(max_length=128, verbose_name='合同名称')),
                ('sign_date', models.DateField(blank=True, null=True, verbose_name='签订日')),
                ('start_date', models.DateField(blank=True, null=True, verbose_name='生效日')),
                ('end_date', models.DateField(blank=True, null=True, verbose_name='到期日')),
                (
                    'amount',
                    models.DecimalField(
                        decimal_places=2, default=0, max_digits=14, verbose_name='合同金额'
                    ),
                ),
                (
                    'tax_amount',
                    models.DecimalField(
                        decimal_places=2, default=0, max_digits=14, verbose_name='税额'
                    ),
                ),
                (
                    'payment_terms',
                    models.CharField(blank=True, max_length=512, null=True, verbose_name='付款条款'),
                ),
                (
                    'delivery_terms',
                    models.CharField(blank=True, max_length=512, null=True, verbose_name='交付条款'),
                ),
                (
                    'status',
                    models.CharField(
                        choices=[
                            ('draft', '草稿'),
                            ('active', '履约中'),
                            ('closed', '已关闭'),
                            ('cancelled', '已作废'),
                        ],
                        db_index=True,
                        default='draft',
                        max_length=16,
                        verbose_name='状态',
                    ),
                ),
                (
                    'sales_order_id',
                    models.CharField(
                        blank=True, max_length=36, null=True, verbose_name='关联销售订单ID'
                    ),
                ),
                (
                    'sales_order_number',
                    models.CharField(
                        blank=True, max_length=64, null=True, verbose_name='关联销售订单号'
                    ),
                ),
                (
                    'remark',
                    models.CharField(blank=True, max_length=256, null=True, verbose_name='备注'),
                ),
                (
                    'client',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='project_sales_contracts',
                        to='core.client',
                        verbose_name='客户',
                    ),
                ),
                (
                    'project',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='sales_contracts',
                        to='core.businessproject',
                        verbose_name='项目',
                    ),
                ),
                (
                    'sys_creator',
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text='创建人',
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='%(app_label)s_%(class)s_created',
                        to='core.user',
                    ),
                ),
                (
                    'sys_modifier',
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text='修改人',
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='%(app_label)s_%(class)s_modified',
                        to='core.user',
                    ),
                ),
            ],
            options={
                'verbose_name': '项目销售合同',
                'verbose_name_plural': '项目销售合同',
                'db_table': 'erp_project_sales_contract',
                'ordering': ('-sign_date', '-sys_create_datetime'),
            },
        ),
        migrations.AddConstraint(
            model_name='projectsalescontract',
            constraint=models.UniqueConstraint(
                fields=('project', 'number'), name='uniq_erp_project_sales_contract_number'
            ),
        ),
        migrations.AddField(
            model_name='projectreceiptplan',
            name='contract',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='receipt_plans',
                to='core.projectsalescontract',
                verbose_name='销售合同',
            ),
        ),
    ]
