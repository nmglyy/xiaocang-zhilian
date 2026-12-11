import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('core', '0108_return_refund')]

    operations = [
        migrations.AddField(
            model_name='advancebalance',
            name='sales_order',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='advance_balances',
                to='core.salesorder',
                verbose_name='来源销售订单',
            ),
        ),
        migrations.AddField(
            model_name='advancebalance',
            name='purchase_order',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='advance_balances',
                to='core.purchaseorder',
                verbose_name='来源采购订单',
            ),
        ),
    ]
