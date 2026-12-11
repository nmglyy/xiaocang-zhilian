# Generated manually for C-13 ticket + C-12 overdue notify field

import django.db.models.deletion
from django.db import migrations, models
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0014_crm_pool_fields"),
    ]

    operations = [
        migrations.AddField(
            model_name="crmactivity",
            name="overdue_notified_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="逾期通知时间"),
        ),
        migrations.CreateModel(
            name="CrmTicket",
            fields=[
                ("id", models.CharField(default=uuid.uuid4, editable=False, help_text="主键ID", max_length=36, primary_key=True, serialize=False)),
                ("sys_create_datetime", models.DateTimeField(auto_now_add=True, db_index=True, help_text="创建时间")),
                ("sys_update_datetime", models.DateTimeField(auto_now=True, db_index=True, help_text="更新时间")),
                ("is_deleted", models.BooleanField(db_index=True, default=False, help_text="是否删除（软删除标识）")),
                ("sort", models.IntegerField(db_index=True, default=0, help_text="排序（数字越大越靠前）")),
                ("ticket_no", models.CharField(db_index=True, max_length=32, unique=True, verbose_name="服务单号")),
                (
                    "ticket_type",
                    models.CharField(
                        choices=[
                            ("consult", "咨询解答"),
                            ("complaint", "投诉建议"),
                            ("return", "退货退款"),
                            ("exchange", "换货"),
                            ("repair", "质保维修"),
                            ("install", "安装调试"),
                            ("maintenance", "保养巡检"),
                            ("pickup", "上门取送"),
                        ],
                        db_index=True,
                        default="consult",
                        max_length=16,
                        verbose_name="类型",
                    ),
                ),
                (
                    "priority",
                    models.CharField(
                        choices=[
                            ("urgent", "紧急"),
                            ("high", "高"),
                            ("medium", "中"),
                            ("low", "低"),
                        ],
                        db_index=True,
                        default="medium",
                        max_length=16,
                        verbose_name="优先级",
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("new", "新建"),
                            ("assigned", "已分派"),
                            ("processing", "处理中"),
                            ("pending_visit", "待上门"),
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
                (
                    "channel",
                    models.CharField(
                        choices=[
                            ("manual", "后台手工"),
                            ("wecom", "企业微信"),
                            ("phone", "电话"),
                            ("store", "门店"),
                            ("revisit", "回访转单"),
                            ("other", "其他"),
                        ],
                        default="manual",
                        max_length=16,
                        verbose_name="来源渠道",
                    ),
                ),
                ("contact_name", models.CharField(blank=True, max_length=64, null=True, verbose_name="联系人")),
                ("contact_phone", models.CharField(blank=True, max_length=32, null=True, verbose_name="联系电话")),
                ("subject", models.CharField(max_length=128, verbose_name="主题")),
                ("description", models.TextField(blank=True, null=True, verbose_name="问题描述")),
                (
                    "order_ref_type",
                    models.CharField(
                        choices=[
                            ("sales_order", "ERP销售单"),
                            ("pos_order", "POS订单"),
                            ("sales_out", "销售出库"),
                            ("none", "无"),
                        ],
                        default="none",
                        max_length=16,
                        verbose_name="关联单据类型",
                    ),
                ),
                ("order_ref_id", models.CharField(blank=True, max_length=36, null=True, verbose_name="关联单据ID")),
                ("order_ref_no", models.CharField(blank=True, max_length=64, null=True, verbose_name="关联单据号")),
                ("goods_name", models.CharField(blank=True, max_length=128, null=True, verbose_name="商品")),
                ("serial_no", models.CharField(blank=True, max_length=64, null=True, verbose_name="序列号")),
                (
                    "warranty_status",
                    models.CharField(
                        choices=[("in", "保内"), ("out", "保外"), ("unknown", "未知")],
                        default="unknown",
                        max_length=16,
                        verbose_name="质保状态",
                    ),
                ),
                ("appointment_at", models.DateTimeField(blank=True, null=True, verbose_name="预约上门时间")),
                ("address", models.CharField(blank=True, max_length=256, null=True, verbose_name="上门地址")),
                ("sla_first_response_at", models.DateTimeField(blank=True, null=True, verbose_name="首响截止")),
                ("sla_resolve_at", models.DateTimeField(blank=True, null=True, verbose_name="解决截止")),
                ("first_responded_at", models.DateTimeField(blank=True, null=True, verbose_name="实际首响时间")),
                ("resolved_at", models.DateTimeField(blank=True, null=True, verbose_name="实际解决时间")),
                ("related_erp_return_id", models.CharField(blank=True, max_length=36, null=True, verbose_name="关联ERP退货单")),
                ("related_pos_refund_id", models.CharField(blank=True, max_length=36, null=True, verbose_name="关联POS退款单")),
                ("close_reason", models.CharField(blank=True, max_length=256, null=True, verbose_name="结案原因")),
                ("result_note", models.TextField(blank=True, null=True, verbose_name="处理结果")),
                ("satisfaction", models.DecimalField(blank=True, decimal_places=1, max_digits=3, null=True, verbose_name="满意度评分")),
                ("sla_notified_at", models.DateTimeField(blank=True, null=True, verbose_name="SLA超时通知时间")),
                ("remark", models.CharField(blank=True, max_length=512, null=True, verbose_name="备注")),
                (
                    "assignee",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="crm_assigned_tickets",
                        to="core.user",
                        verbose_name="处理人",
                    ),
                ),
                (
                    "client",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="crm_tickets",
                        to="core.client",
                        verbose_name="客户",
                    ),
                ),
                (
                    "sys_creator",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="创建人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_created",
                        to="core.user",
                    ),
                ),
                (
                    "sys_modifier",
                    models.ForeignKey(
                        blank=True,
                        db_constraint=False,
                        help_text="修改人",
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="%(app_label)s_%(class)s_modified",
                        to="core.user",
                    ),
                ),
            ],
            options={
                "verbose_name": "CRM售后工单",
                "verbose_name_plural": "CRM售后工单",
                "db_table": "crm_ticket",
            },
        ),
        migrations.AddIndex(
            model_name="crmticket",
            index=models.Index(fields=["status", "assignee"], name="crm_ticket_status_a_idx"),
        ),
        migrations.AddIndex(
            model_name="crmticket",
            index=models.Index(fields=["client", "is_deleted"], name="crm_ticket_client__idx"),
        ),
        migrations.AddIndex(
            model_name="crmticket",
            index=models.Index(fields=["ticket_type", "priority"], name="crm_ticket_ticket__idx"),
        ),
    ]
