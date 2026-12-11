# Generated manually for multi-level goods category

from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0011_pos_checkout_expected_cash"),
    ]

    operations = [
        migrations.AddField(
            model_name="goodscategory",
            name="parent",
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="children",
                to="core.goodscategory",
                verbose_name="上级分类",
            ),
        ),
        migrations.AddIndex(
            model_name="goodscategory",
            index=models.Index(fields=["parent", "is_deleted"], name="goods_categ_parent__idx"),
        ),
    ]
