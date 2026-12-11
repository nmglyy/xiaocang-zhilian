# P2-3: 客户群简易入群 SOP

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0043_wecom_group_join_way"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmwecomgroupchat",
            name="sop_enabled",
            field=models.BooleanField(default=False, verbose_name="启用入群SOP"),
        ),
        migrations.AddField(
            model_name="crmwecomgroupchat",
            name="sop_follow_hours",
            field=models.PositiveIntegerField(
                default=24,
                help_text="外部成员入群后 N 小时建待办，范围 1～720",
                verbose_name="入群跟进时限(小时)",
            ),
        ),
        migrations.AddField(
            model_name="crmwecomgroupchat",
            name="sop_task_title",
            field=models.CharField(
                blank=True,
                default="",
                help_text="空则用默认「客户群新成员首跟」",
                max_length=128,
                verbose_name="入群SOP待办标题",
            ),
        ),
    ]
