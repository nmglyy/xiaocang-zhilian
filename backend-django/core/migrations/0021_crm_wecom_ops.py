# W-01~W-04: 企微运营补强 — 流失字段 / 活码流失计数

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0020_crm_notify_policy_log"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmaccountprofile",
            name="wecom_follow_userids",
            field=models.JSONField(blank=True, default=list, verbose_name="添加该客户的员工userid"),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="wecom_friend_status",
            field=models.CharField(
                db_index=True,
                default="active",
                help_text="active=正常 / lost=已流失(删好友)",
                max_length=16,
                verbose_name="企微好友状态",
            ),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="wecom_lost_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="企微流失时间"),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="wecom_lost_by_userid",
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name="流失相关员工userid"),
        ),
        migrations.AddField(
            model_name="crmaccountprofile",
            name="wecom_contact_way_code",
            field=models.CharField(
                blank=True, db_index=True, max_length=64, null=True, verbose_name="获客活码渠道编码"
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="lost_count",
            field=models.IntegerField(default=0, verbose_name="流失次数"),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="last_lost_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="最近流失时间"),
        ),
    ]
