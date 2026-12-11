# Generated manually for goods can_sale / can_purchase / can_produce

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0025_ai_assistant_m1"),
    ]

    operations = [
        migrations.AddField(
            model_name="goods",
            name="can_sale",
            field=models.BooleanField(
                db_index=True, default=True, verbose_name="可销售"
            ),
        ),
        migrations.AddField(
            model_name="goods",
            name="can_purchase",
            field=models.BooleanField(
                db_index=True, default=True, verbose_name="可采购"
            ),
        ),
        migrations.AddField(
            model_name="goods",
            name="can_produce",
            field=models.BooleanField(
                db_index=True, default=False, verbose_name="可生产"
            ),
        ),
    ]
