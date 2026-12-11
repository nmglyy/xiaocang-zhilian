# Generated manually for PurchaseOrder.dept (missing from earlier schemas / new tenants)

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0049_crm_account_tag_meta'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(
                    model_name='purchaseorder',
                    name='dept',
                    field=models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='purchase_orders',
                        to='core.dept',
                        verbose_name='采购部门',
                    ),
                ),
            ],
            database_operations=[
                # heyi/public 可能已手工加过列；新租户没有 → IF NOT EXISTS 幂等
                migrations.RunSQL(
                    sql=(
                        'ALTER TABLE purchase_order '
                        'ADD COLUMN IF NOT EXISTS dept_id varchar(36) NULL;'
                    ),
                    reverse_sql=(
                        'ALTER TABLE purchase_order '
                        'DROP COLUMN IF EXISTS dept_id;'
                    ),
                ),
            ],
        ),
    ]
