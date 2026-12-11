# ERP 主单经手人/部门快照（销售、付款、收款、盘点）

from django.db import migrations, models
import django.db.models.deletion


def _add_owner_dept_sql(table: str) -> str:
    return (
        f'ALTER TABLE {table} '
        f'ADD COLUMN IF NOT EXISTS handler varchar(64) NULL;'
        f'ALTER TABLE {table} '
        f'ADD COLUMN IF NOT EXISTS dept_id varchar(36) NULL;'
    )


def _drop_owner_dept_sql(table: str) -> str:
    return (
        f'ALTER TABLE {table} DROP COLUMN IF EXISTS handler;'
        f'ALTER TABLE {table} DROP COLUMN IF EXISTS dept_id;'
    )


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0050_purchase_order_dept'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='salesorder',
                    name='handler',
                    field=models.CharField(
                        blank=True, max_length=64, null=True, verbose_name='经手人'
                    ),
                ),
                migrations.AddField(
                    model_name='salesorder',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='sales_orders',
                        to='core.dept',
                        verbose_name='销售部门',
                    ),
                ),
                migrations.AddField(
                    model_name='payment',
                    name='handler',
                    field=models.CharField(
                        blank=True, max_length=64, null=True, verbose_name='经手人'
                    ),
                ),
                migrations.AddField(
                    model_name='payment',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='payments',
                        to='core.dept',
                        verbose_name='业务部门',
                    ),
                ),
                migrations.AddField(
                    model_name='receipt',
                    name='handler',
                    field=models.CharField(
                        blank=True, max_length=64, null=True, verbose_name='经手人'
                    ),
                ),
                migrations.AddField(
                    model_name='receipt',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='receipts',
                        to='core.dept',
                        verbose_name='业务部门',
                    ),
                ),
                migrations.AddField(
                    model_name='stockcheckorder',
                    name='handler',
                    field=models.CharField(
                        blank=True, max_length=64, null=True, verbose_name='经手人'
                    ),
                ),
                migrations.AddField(
                    model_name='stockcheckorder',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='stock_checks',
                        to='core.dept',
                        verbose_name='业务部门',
                    ),
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql=_add_owner_dept_sql('sales_order'),
                    reverse_sql=_drop_owner_dept_sql('sales_order'),
                ),
                migrations.RunSQL(
                    sql=_add_owner_dept_sql('payment'),
                    reverse_sql=_drop_owner_dept_sql('payment'),
                ),
                migrations.RunSQL(
                    sql=_add_owner_dept_sql('receipt'),
                    reverse_sql=_drop_owner_dept_sql('receipt'),
                ),
                migrations.RunSQL(
                    sql=_add_owner_dept_sql('stock_check_order'),
                    reverse_sql=_drop_owner_dept_sql('stock_check_order'),
                ),
            ],
        ),
    ]
