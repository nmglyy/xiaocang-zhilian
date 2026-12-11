# C-19: warranty fields + parts consumption tracking on CRM tickets

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0016_crm_ticket_visit_fields"),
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
                    ("pending_parts", "待备件"),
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
        migrations.AddField(
            model_name="crmticket",
            name="warranty_start_date",
            field=models.DateField(blank=True, null=True, verbose_name="质保起算日"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="warranty_months",
            field=models.PositiveIntegerField(default=12, verbose_name="质保月数"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="warranty_source",
            field=models.CharField(blank=True, max_length=32, null=True, verbose_name="质保起算来源"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="parts_items",
            field=models.JSONField(blank=True, default=list, verbose_name="备件耗用明细"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="related_other_out_id",
            field=models.CharField(blank=True, max_length=36, null=True, verbose_name="关联其他出库ID"),
        ),
        migrations.AddField(
            model_name="crmticket",
            name="related_other_out_no",
            field=models.CharField(blank=True, max_length=64, null=True, verbose_name="关联其他出库单号"),
        ),
    ]
