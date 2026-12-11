from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0048_wecom_tables_add_sort"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmaccountprofile",
            name="tag_meta",
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text='{"高价值":{"origin":"rule|channel|manual|wecom","updated_at":"..."}}',
                verbose_name="标签来源",
            ),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="wecom_tags_synced_at",
            field=models.DateTimeField(
                blank=True, null=True, verbose_name="最近从企微同步标签时间"
            ),
        ),
    ]
