# Generated manually for goods default supplier

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0053_goods_supplier_rop_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="goods",
            name="default_supplier",
            field=models.ForeignKey(
                blank=True,
                help_text="补货转采购优先使用；无历史 PO 时尤重要",
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="default_goods_set",
                to="core.supplier",
                verbose_name="默认供应商",
            ),
        ),
    ]
