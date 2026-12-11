# Generated manually for inventory health alerts (P1)

from django.db import migrations, models
import django.db.models.deletion
import uuid


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0051_erp_owner_dept_fields"),
    ]

    operations = [
        migrations.CreateModel(
            name="InventoryHealthAlert",
            fields=[
                (
                    "id",
                    models.CharField(
                        default=uuid.uuid4,
                        editable=False,
                        help_text="主键ID",
                        max_length=36,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                (
                    "sys_create_datetime",
                    models.DateTimeField(
                        auto_now_add=True, db_index=True, help_text="创建时间"
                    ),
                ),
                (
                    "sys_update_datetime",
                    models.DateTimeField(
                        auto_now=True, db_index=True, help_text="更新时间"
                    ),
                ),
                (
                    "is_deleted",
                    models.BooleanField(
                        db_index=True, default=False, help_text="是否删除（软删除标识）"
                    ),
                ),
                (
                    "sort",
                    models.IntegerField(
                        db_index=True, default=0, help_text="排序（数字越大越靠前）"
                    ),
                ),
                (
                    "level",
                    models.CharField(
                        choices=[("red", "红线"), ("yellow", "黄线")],
                        db_index=True,
                        max_length=16,
                    ),
                ),
                (
                    "action",
                    models.CharField(
                        choices=[
                            ("replenish", "补货"),
                            ("promote", "促销"),
                            ("transfer", "调拨"),
                            ("scrap", "报废/其他出库"),
                            ("watch", "关注"),
                        ],
                        db_index=True,
                        max_length=16,
                    ),
                ),
                ("action_label", models.CharField(max_length=64, verbose_name="建议动作文案")),
                ("reason_tags", models.JSONField(default=list, verbose_name="原因标签")),
                ("metrics_snapshot", models.JSONField(default=dict, verbose_name="指标快照")),
                (
                    "suggest_qty",
                    models.DecimalField(
                        decimal_places=4,
                        default=0,
                        max_digits=14,
                        verbose_name="建议数量",
                    ),
                ),
                (
                    "due_date",
                    models.DateField(
                        blank=True, db_index=True, null=True, verbose_name="处理期限"
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("open", "待处理"),
                            ("doing", "处理中"),
                            ("done", "已完成"),
                            ("ignored", "已忽略"),
                        ],
                        db_index=True,
                        default="open",
                        max_length=16,
                    ),
                ),
                ("period_days", models.IntegerField(default=30, verbose_name="分析窗口天数")),
                ("detected_at", models.DateTimeField(auto_now_add=True, verbose_name="首次检出")),
                ("last_detected_at", models.DateTimeField(auto_now=True, verbose_name="最近检出")),
                (
                    "resolved_at",
                    models.DateTimeField(blank=True, null=True, verbose_name="关闭时间"),
                ),
                (
                    "remark",
                    models.CharField(
                        blank=True, max_length=512, null=True, verbose_name="备注"
                    ),
                ),
                (
                    "fingerprint",
                    models.CharField(db_index=True, max_length=128, verbose_name="指纹"),
                ),
                (
                    "goods",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="health_alerts",
                        to="core.goods",
                        verbose_name="商品",
                    ),
                ),
                (
                    "owner",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="inventory_health_alerts",
                        to="core.user",
                        verbose_name="责任人",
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
                (
                    "warehouse",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="health_alerts",
                        to="core.warehouse",
                        verbose_name="仓库",
                    ),
                ),
            ],
            options={
                "verbose_name": "库存健康度预警",
                "verbose_name_plural": "库存健康度预警",
                "db_table": "inventory_health_alert",
                "ordering": ("-level", "due_date", "-last_detected_at"),
            },
        ),
        migrations.AddIndex(
            model_name="inventoryhealthalert",
            index=models.Index(
                fields=["status", "level"], name="inventory_h_status_7a0c8d_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="inventoryhealthalert",
            index=models.Index(
                fields=["goods", "warehouse", "action", "status"],
                name="inventory_h_goods_i_8f2a1b_idx",
            ),
        ),
    ]
