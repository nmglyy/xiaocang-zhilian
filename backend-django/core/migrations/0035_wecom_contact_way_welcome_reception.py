# P0: 企微活码欢迎语 + 接待策略（轮询/每日上限）

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0034_finance_sync"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="reception_strategy",
            field=models.CharField(
                choices=[
                    ("assigned", "全部接待人（企微分流）"),
                    ("round_robin", "轮询单人接待"),
                ],
                default="assigned",
                help_text="assigned=同步全部接待人；round_robin=二维码仅挂当前轮询员工",
                max_length=32,
                verbose_name="接待策略",
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="reception_daily_limit",
            field=models.PositiveIntegerField(
                blank=True,
                help_text="空=不限制；轮询时跳过已达上限的员工",
                null=True,
                verbose_name="单人每日接待上限",
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="rr_cursor",
            field=models.PositiveIntegerField(default=0, verbose_name="轮询游标"),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="reception_daily_stats",
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text='{"date":"YYYY-MM-DD","counts":{"userid":n}}',
                verbose_name="当日接待计数",
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="welcome_enabled",
            field=models.BooleanField(default=False, verbose_name="启用欢迎语"),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="welcome_text",
            field=models.TextField(blank=True, default="", verbose_name="欢迎语文本"),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="welcome_link_title",
            field=models.CharField(
                blank=True, max_length=128, null=True, verbose_name="欢迎语链接标题"
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="welcome_link_url",
            field=models.CharField(
                blank=True, max_length=512, null=True, verbose_name="欢迎语链接URL"
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="welcome_link_picurl",
            field=models.CharField(
                blank=True, max_length=512, null=True, verbose_name="欢迎语链接封面"
            ),
        ),
        migrations.AddField(
            model_name="crmwecomcontactway",
            name="welcome_link_desc",
            field=models.CharField(
                blank=True, max_length=256, null=True, verbose_name="欢迎语链接描述"
            ),
        ),
    ]
