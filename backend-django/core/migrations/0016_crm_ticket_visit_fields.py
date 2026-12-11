# C-18: ticket visit dispatch / engineer check-in fields

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0015_crm_ticket_and_activity_notify"),
    ]

    operations = [
        migrations.AlterField(
            model_name="crmticket",
            name="status",
            field=models.CharField(
                choices=[
                    ("new", "新建"),
                    ("assigned", "已分派"),
                    ("processing", "处理中"),
                    ("pending_visit", "待上门"),
                    ("visiting", "上门中"),
                    ("pending_return", "待退换审核"),
                    ("pending_confirm", "待客户确认"),
                    ("closed", "已结案"),
                    ("escalated", "已升级"),
                ],
                db_index=True,
                default="new",
                max_length=24,
                verbose_name="状态",
            ),
        ),
        migrations.AlterField(
            model_name="crmticket",
            name="assignee",
            field=models.ForeignKey(
                blank=True,
                db_constraint=False,
                null=True,
                on_delete=models.deletion.SET_NULL,
                related_name="crm_assigned_tickets",
                to="core.user",
                verbose_name="处理人/工程师",
            ),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="accepted_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="工程师接单时间"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="checkin_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="签到时间"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="checkout_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="签退时间"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="checkin_lat",
            field=models.DecimalField(
                blank=True, decimal_places=6, max_digits=10, null=True, verbose_name="签到纬度"
            ),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="checkin_lng",
            field=models.DecimalField(
                blank=True, decimal_places=6, max_digits=10, null=True, verbose_name="签到经度"
            ),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="checkin_address",
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name="签到地址"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="service_note",
            field=models.TextField(blank=True, null=True, verbose_name="服务纪要"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="fault_phenomenon",
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name="故障现象"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="treatment_measures",
            field=models.CharField(blank=True, max_length=512, null=True, verbose_name="处理措施"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="parts_replaced",
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name="更换配件"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="exception_code",
            field=models.CharField(
                blank=True,
                choices=[
                    ("customer_absent", "客户不在"),
                    ("refuse_repair", "拒修"),
                    ("reschedule", "改约"),
                    ("other", "其他异常"),
                ],
                max_length=32,
                null=True,
                verbose_name="上门异常",
            ),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="exception_note",
            field=models.CharField(blank=True, max_length=256, null=True, verbose_name="异常说明"),
        ),
    ]
