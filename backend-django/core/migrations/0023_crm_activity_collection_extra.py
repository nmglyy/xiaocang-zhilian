# Generated manually for CRM Phase B — activity.extra + collection type

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0022_crm_ops_hardening"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmactivity",
            name="extra",
            field=models.JSONField(blank=True, default=dict, verbose_name="扩展信息"),
        ),
        migrations.AlterField(
            model_name="crmactivity",
            name="activity_type",
            field=models.CharField(
                choices=[
                    ("follow", "跟进记录"),
                    ("task", "待办任务"),
                    ("visit", "拜访"),
                    ("collection", "催收任务"),
                ],
                db_index=True,
                default="follow",
                max_length=16,
                verbose_name="类型",
            ),
        ),
    ]
