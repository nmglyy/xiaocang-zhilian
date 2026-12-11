# Generated manually for goods.goods_type

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0026_goods_can_sale_purchase_produce"),
    ]

    operations = [
        migrations.AddField(
            model_name="goods",
            name="goods_type",
            field=models.CharField(
                choices=[
                    ("physical", "实物"),
                    ("service", "服务"),
                    ("package", "套餐"),
                ],
                db_index=True,
                default="physical",
                max_length=16,
                verbose_name="商品类型",
            ),
        ),
        migrations.AddIndex(
            model_name="goods",
            index=models.Index(
                fields=["goods_type", "is_active"],
                name="goods_goods_t_is_act_idx",
            ),
        ),
    ]
