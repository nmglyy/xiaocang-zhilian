# Generated manually for light ROP fields

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0052_inventory_health_alert"),
    ]

    operations = [
        migrations.AddField(
            model_name="goods",
            name="lead_time_days",
            field=models.PositiveIntegerField(
                default=0,
                help_text="0=使用系统默认；再订货点 = 日均 × (提前期+安全天数)",
                verbose_name="采购提前期(天)",
            ),
        ),
        migrations.AddField(
            model_name="goods",
            name="safety_days",
            field=models.PositiveIntegerField(
                default=0,
                help_text="0=使用系统默认；安全库存≈日均×安全天数",
                verbose_name="安全天数",
            ),
        ),
        migrations.AddField(
            model_name="supplier",
            name="lead_time_days",
            field=models.PositiveIntegerField(
                default=0,
                help_text="0=不覆盖；商品未设提前期时可回退用此值",
                verbose_name="默认采购提前期(天)",
            ),
        ),
    ]
