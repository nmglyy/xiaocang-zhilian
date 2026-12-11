# 贸易一体往来：预收预付池 + 收付款明细结算类型
import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0066_doc_aux_dept_project'),
    ]

    operations = [
        migrations.CreateModel(
            name='AdvanceBalance',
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
                (
                    'direction',
                    models.CharField(
                        choices=[('advance_receipt', '预收'), ('advance_payment', '预付')],
                        db_index=True,
                        max_length=32,
                        verbose_name='方向',
                    ),
                ),
                (
                    'original_amount',
                    models.DecimalField(
                        decimal_places=2, default=0, max_digits=16, verbose_name='原入池金额'
                    ),
                ),
                (
                    'amount',
                    models.DecimalField(
                        decimal_places=2, default=0, max_digits=16, verbose_name='剩余余额'
                    ),
                ),
                ('advance_date', models.DateField(verbose_name='入池日期')),
                (
                    'remark',
                    models.CharField(blank=True, max_length=512, null=True, verbose_name='备注'),
                ),
                (
                    'client',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='advance_balances',
                        to='core.client',
                        verbose_name='客户',
                    ),
                ),
                (
                    'source_payment',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='advance_balances',
                        to='core.payment',
                        verbose_name='来源付款单',
                    ),
                ),
                (
                    'source_receipt',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='advance_balances',
                        to='core.receipt',
                        verbose_name='来源收款单',
                    ),
                ),
                (
                    'supplier',
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='advance_balances',
                        to='core.supplier',
                        verbose_name='供应商',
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
                'verbose_name': '预收预付余额',
                'verbose_name_plural': '预收预付余额',
                'db_table': 'erp_advance_balance',
                'ordering': ('advance_date', 'sys_create_datetime'),
            },
        ),
        migrations.AddIndex(
            model_name='advancebalance',
            index=models.Index(fields=['direction', 'client'], name='erp_adv_dir_cli_idx'),
        ),
        migrations.AddIndex(
            model_name='advancebalance',
            index=models.Index(fields=['direction', 'supplier'], name='erp_adv_dir_sup_idx'),
        ),
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='receiptitem',
                    name='settle_type',
                    field=models.CharField(
                        blank=True,
                        choices=[
                            ('sales_out', '销售出库'),
                            ('opening', '期初往来'),
                            ('advance', '预收'),
                        ],
                        default='',
                        max_length=16,
                        verbose_name='结算类型',
                    ),
                ),
                migrations.AddField(
                    model_name='paymentitem',
                    name='settle_type',
                    field=models.CharField(
                        blank=True,
                        choices=[
                            ('purchase_in', '采购入库'),
                            ('opening', '期初往来'),
                            ('advance', '预付'),
                        ],
                        default='',
                        max_length=16,
                        verbose_name='结算类型',
                    ),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql=(
                        "ALTER TABLE receipt_item "
                        "ADD COLUMN IF NOT EXISTS settle_type varchar(16) NULL DEFAULT '';"
                        "ALTER TABLE payment_item "
                        "ADD COLUMN IF NOT EXISTS settle_type varchar(16) NULL DEFAULT '';"
                    ),
                    reverse_sql=(
                        "ALTER TABLE receipt_item DROP COLUMN IF EXISTS settle_type;"
                        "ALTER TABLE payment_item DROP COLUMN IF EXISTS settle_type;"
                    ),
                ),
            ],
        ),
    ]
