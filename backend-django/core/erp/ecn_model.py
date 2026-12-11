# -*- coding: utf-8 -*-
"""S19：工程变更 — ECR 申请 → ECN 执行"""
from django.db import models

from common.fu_model import RootModel


class EcnOrder(RootModel):
    """工程变更：ECR 评审通过后转为 ECN；ECN 生效冻结旧 BOM、启用新版；在制工单仍挂旧版。"""

    STAGE_CHOICES = [
        ('ecr', 'ECR'),
        ('ecn', 'ECN'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '已提交'),
        ('approved', '已批准'),
        ('rejected', '已驳回'),
        ('posted', '已生效'),
        ('void', '作废'),
    ]
    SWITCH_CHOICES = [
        ('immediate', '立即切换'),
        ('natural', '自然切换'),
    ]

    number = models.CharField(max_length=64, verbose_name='变更单号')
    stage = models.CharField(
        max_length=8, choices=STAGE_CHOICES, default='ecn', db_index=True, verbose_name='阶段'
    )
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='ecn_orders',
        verbose_name='产成品',
    )
    from_bom = models.ForeignKey(
        'core.Bom',
        on_delete=models.PROTECT,
        related_name='ecn_from',
        null=True,
        blank=True,
        verbose_name='旧版 BOM',
    )
    to_bom = models.ForeignKey(
        'core.Bom',
        on_delete=models.PROTECT,
        related_name='ecn_to',
        null=True,
        blank=True,
        verbose_name='新版 BOM',
    )
    project = models.ForeignKey(
        'core.BusinessProject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ecn_orders',
        verbose_name='关联项目',
    )
    effective_date = models.DateField(null=True, blank=True, verbose_name='生效日')
    switch_strategy = models.CharField(
        max_length=16,
        choices=SWITCH_CHOICES,
        default='natural',
        verbose_name='切换策略',
    )
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    reason = models.CharField(max_length=512, verbose_name='变更原因')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    submitted_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='提交人')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='批准时间')
    approved_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='批准人')
    reject_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name='驳回原因')

    class Meta:
        db_table = 'erp_ecn_order'
        ordering = ('-sys_create_datetime',)
        verbose_name = '工程变更单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['product', 'status']),
            models.Index(fields=['stage', 'status'], name='erp_ecn_stage_st_idx'),
        ]

    def __str__(self):
        return self.number

    @classmethod
    def get_number(cls, prefix: str = 'ECN001'):
        from core.erp.number_service import next_number

        return next_number(cls, prefix)


class EcnExecItem(RootModel):
    """S37：ECN 执行清单项 —— 生效后逐项确认（在制工单 / 旧料库存 / 产成品 / 文档 / 手工）。"""

    CATEGORY_CHOICES = [
        ('wo', '在制工单'),
        ('material', '旧料库存'),
        ('product', '产成品库存'),
        ('doc', '图纸文档'),
        ('manual', '手工确认'),
    ]
    STATUS_CHOICES = [
        ('pending', '待处理'),
        ('done', '已完成'),
        ('na', '不适用'),
    ]

    ecn = models.ForeignKey(
        'core.EcnOrder',
        on_delete=models.CASCADE,
        related_name='exec_items',
        verbose_name='变更单',
    )
    category = models.CharField(
        max_length=16, choices=CATEGORY_CHOICES, default='manual', db_index=True, verbose_name='类别'
    )
    ref_id = models.CharField(max_length=64, null=True, blank=True, verbose_name='关联对象ID')
    ref_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='关联单号')
    title = models.CharField(max_length=256, verbose_name='事项')
    detail = models.CharField(max_length=512, null=True, blank=True, verbose_name='说明')
    qty = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True, verbose_name='涉及数量'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', db_index=True, verbose_name='状态'
    )
    handler = models.CharField(max_length=64, null=True, blank=True, verbose_name='处理人')
    done_at = models.DateTimeField(null=True, blank=True, verbose_name='完成时间')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_ecn_exec_item'
        ordering = ('category', '-sys_create_datetime')
        verbose_name = 'ECN 执行清单项'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['ecn', 'status']),
        ]

    def __str__(self):
        return self.title
