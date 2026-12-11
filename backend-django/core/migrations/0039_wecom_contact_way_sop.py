# 加好友最短 SOP：活码级自动跟进待办配置

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0038_wecom_transfer_log"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="sop_enabled",
            field=models.BooleanField(
                default=True,
                help_text="加好友成功后自动建跟进待办并写入下次跟进时间",
                verbose_name="启用加好友SOP",
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="sop_create_task",
            field=models.BooleanField(default=True, verbose_name="SOP创建跟进待办"),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="sop_follow_hours",
            field=models.PositiveIntegerField(
                default=24,
                help_text="待办截止 / 下次跟进 = 加好友后 N 小时，范围 1～720",
                verbose_name="SOP跟进时限(小时)",
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="sop_task_title",
            field=models.CharField(
                blank=True,
                default="",
                help_text="空则用默认「企微新好友首跟」",
                max_length=128,
                verbose_name="SOP待办标题",
            ),
        ),
    ]
