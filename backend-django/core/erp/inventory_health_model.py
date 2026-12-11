# -*- coding: utf-8 -*-
"""库存健康度预警（P1）"""
from django.db import models

from common.fu_model import RootModel


class InventoryHealthAlert(RootModel):
    """动销/DOS/库龄组合预警"""

    LEVEL_CHOICES = [
        ("red", "红线"),
        ("yellow", "黄线"),
    ]
    ACTION_CHOICES = [
        ("replenish", "补货"),
        ("promote", "促销"),
        ("transfer", "调拨"),
        ("scrap", "报废/其他出库"),
        ("watch", "关注"),
    ]
    STATUS_CHOICES = [
        ("open", "待处理"),
        ("doing", "处理中"),
        ("done", "已完成"),
        ("ignored", "已忽略"),
    ]

    goods = models.ForeignKey(
        to="core.Goods",
        on_delete=models.CASCADE,
        related_name="health_alerts",
        verbose_name="商品",
    )
    warehouse = models.ForeignKey(
        to="core.Warehouse",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="health_alerts",
        verbose_name="仓库",
    )
    level = models.CharField(max_length=16, choices=LEVEL_CHOICES, db_index=True)
    action = models.CharField(max_length=16, choices=ACTION_CHOICES, db_index=True)
    action_label = models.CharField(max_length=64, verbose_name="建议动作文案")
    reason_tags = models.JSONField(default=list, verbose_name="原因标签")
    metrics_snapshot = models.JSONField(default=dict, verbose_name="指标快照")
    suggest_qty = models.DecimalField(
        max_digits=14, decimal_places=4, default=0, verbose_name="建议数量"
    )
    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="inventory_health_alerts",
        verbose_name="责任人",
    )
    due_date = models.DateField(null=True, blank=True, db_index=True, verbose_name="处理期限")
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default="open", db_index=True
    )
    period_days = models.IntegerField(default=30, verbose_name="分析窗口天数")
    detected_at = models.DateTimeField(auto_now_add=True, verbose_name="首次检出")
    last_detected_at = models.DateTimeField(auto_now=True, verbose_name="最近检出")
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name="关闭时间")
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name="备注")
    # 去重键：goods + warehouse + action
    fingerprint = models.CharField(max_length=128, db_index=True, verbose_name="指纹")

    class Meta:
        db_table = "inventory_health_alert"
        ordering = ("-level", "due_date", "-last_detected_at")
        verbose_name = "库存健康度预警"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["status", "level"]),
            models.Index(fields=["goods", "warehouse", "action", "status"]),
        ]
