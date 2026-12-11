# -*- coding: utf-8 -*-
"""S16–S18：计划参数 / 工单变更 / 工厂 / 标准成本"""
from django.db import models

from common.fu_model import RootModel


class ManufactureSetting(RootModel):
    """生产全局参数（单行有效）"""

    over_issue_tolerance_pct = models.DecimalField(
        default=0,
        max_digits=8,
        decimal_places=2,
        verbose_name='超领容差%',
        help_text='0=不允许超领；>0 允许超出计划用量该比例',
    )
    require_over_issue_approval = models.BooleanField(
        default=False, verbose_name='超容差须审批（预留，当前仍硬拦）'
    )
    default_loss_threshold_pct = models.DecimalField(
        default=5, max_digits=8, decimal_places=2, verbose_name='默认损耗阈值%'
    )
    kit_complete_ratio = models.DecimalField(
        default=1,
        max_digits=8,
        decimal_places=4,
        verbose_name='完工齐套率门槛',
        help_text='0~1，默认1=须100%齐套；按用料行 min(issued,planned)/planned 汇总',
    )
    allow_incomplete_complete = models.BooleanField(
        default=False,
        verbose_name='允许缺料特批完工',
        help_text='开启后须填写 incomplete_remark 方可低于齐套门槛完工',
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_manufacture_setting'
        verbose_name = '生产参数'
        verbose_name_plural = verbose_name


class PlanParam(RootModel):
    """计划参数：物料 → 物料组(分类) → 全局"""

    number = models.CharField(max_length=64, verbose_name='参数编号')
    name = models.CharField(max_length=128, verbose_name='名称')
    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='plan_params',
        verbose_name='物料（优先）',
    )
    category = models.ForeignKey(
        'core.GoodsCategory',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='plan_params',
        verbose_name='物料组/分类',
    )
    lot_size = models.DecimalField(
        default=1, max_digits=14, decimal_places=4, verbose_name='批量'
    )
    lead_time_days = models.PositiveIntegerField(default=1, verbose_name='提前期(天)')
    safety_stock = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='安全库存'
    )
    scrap_rate = models.DecimalField(
        default=0, max_digits=8, decimal_places=2, verbose_name='损耗率%'
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_plan_param'
        ordering = ('goods_id', 'category_id', 'number')
        verbose_name = '计划参数'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['goods', 'is_active']),
            models.Index(fields=['category', 'is_active']),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'PP001')


class WorkOrderChangeLog(RootModel):
    """工单变更留痕"""

    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.CASCADE,
        related_name='change_logs',
        verbose_name='工单',
    )
    field_name = models.CharField(max_length=64, verbose_name='字段')
    old_value = models.CharField(max_length=256, null=True, blank=True, verbose_name='原值')
    new_value = models.CharField(max_length=256, null=True, blank=True, verbose_name='新值')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='说明')

    class Meta:
        db_table = 'erp_work_order_change_log'
        ordering = ('-sys_create_datetime',)
        verbose_name = '工单变更日志'
        verbose_name_plural = verbose_name


class OverIssueRequest(RootModel):
    """超领审批单（超出容差时须审批）"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审'),
        ('approved', '已批准'),
        ('rejected', '已驳回'),
        ('used', '已使用'),
        ('void', '作废'),
    ]

    number = models.CharField(max_length=64, verbose_name='超领单号')
    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.CASCADE,
        related_name='over_issue_requests',
        verbose_name='工单',
    )
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    reason = models.CharField(max_length=512, verbose_name='申请原因')
    approved_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='审批人')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    reject_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name='驳回原因')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_over_issue_request'
        ordering = ('-sys_create_datetime',)
        verbose_name = '超领审批'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'OIR001')


class OverIssueRequestLine(RootModel):
    """超领明细：允许超出「计划×(1+容差)」的额外数量"""

    request = models.ForeignKey(
        OverIssueRequest,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='超领单',
    )
    material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='over_issue_lines',
        verbose_name='物料',
    )
    extra_qty = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='额外可领数量')
    used_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='已使用数量')

    class Meta:
        db_table = 'erp_over_issue_request_line'
        ordering = ('sys_create_datetime',)
        verbose_name = '超领明细'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['request', 'material'],
                name='uniq_erp_over_issue_req_material',
            ),
        ]


class Factory(RootModel):
    """工厂（P3 组织维）"""

    number = models.CharField(max_length=64, verbose_name='工厂编号')
    name = models.CharField(max_length=128, verbose_name='工厂名称')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_factory'
        ordering = ('number',)
        verbose_name = '工厂'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.number} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'FAC001')


class StandardCost(RootModel):
    """物料标准成本"""

    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.CASCADE,
        related_name='standard_costs',
        verbose_name='物料',
    )
    material_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='标准料费'
    )
    labor_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='标准人工'
    )
    overhead_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='标准制费'
    )
    unit_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='标准单位成本'
    )
    effective_date = models.DateField(verbose_name='生效日')
    is_active = models.BooleanField(default=True, verbose_name='当前有效')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_standard_cost'
        ordering = ('-effective_date',)
        verbose_name = '标准成本'
        verbose_name_plural = verbose_name
        indexes = [models.Index(fields=['goods', 'is_active', 'effective_date'])]


class StandardCostReval(RootModel):
    """标准成本重估单（差异凭证，不改历史工单成本）"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('posted', '已过账'),
        ('void', '作废'),
    ]

    number = models.CharField(max_length=64, verbose_name='重估单号')
    reval_date = models.DateField(verbose_name='重估日期')
    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='standard_cost_revals',
        verbose_name='物料',
    )
    old_unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='原标准成本')
    new_unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='新标准成本')
    inventory_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='重估库存量')
    variance_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='差异金额')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    voucher_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='差异凭证ID')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_standard_cost_reval'
        ordering = ('-sys_create_datetime',)
        verbose_name = '标准成本重估'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SCRV001')
