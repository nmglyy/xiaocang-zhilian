# -*- coding: utf-8 -*-
"""S10：需求来源 / MPS / MRP / LRP"""
from django.db import models

from common.fu_model import RootModel


class DemandSource(RootModel):
    """独立需求来源"""

    SOURCE_TYPE_CHOICES = [
        ('sales_order', '销售订单'),
        ('forecast', '预测'),
        ('safety_stock', '安全库存'),
        ('manual', '手工计划'),
    ]
    STATUS_CHOICES = [
        ('open', '开放'),
        ('closed', '关闭'),
        ('cancelled', '取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='需求编号')
    source_type = models.CharField(max_length=16, choices=SOURCE_TYPE_CHOICES, verbose_name='来源类型')
    product = models.ForeignKey(
        'core.Goods', on_delete=models.PROTECT, related_name='demand_sources', verbose_name='产品'
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='需求数量')
    due_date = models.DateField(verbose_name='需求交期')
    warehouse = models.ForeignKey(
        'core.Warehouse',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='demand_sources',
        verbose_name='仓库',
    )
    source_id = models.CharField(max_length=64, null=True, blank=True, verbose_name='来源单据ID')
    source_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='来源单号')
    source_line_id = models.CharField(max_length=64, null=True, blank=True, verbose_name='来源行ID')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='open', verbose_name='状态')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_demand_source'
        ordering = ('due_date', 'sys_create_datetime')
        verbose_name = '需求来源'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['source_type', 'status']),
            models.Index(fields=['product', 'due_date']),
            models.Index(fields=['source_id', 'source_line_id']),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'DM001')


class MpsPlan(RootModel):
    """主生产计划头"""

    PERIOD_TYPE_CHOICES = [
        ('day', '日'),
        ('week', '周'),
    ]

    number = models.CharField(max_length=64, verbose_name='MPS编号')
    name = models.CharField(max_length=128, verbose_name='名称')
    period_type = models.CharField(
        max_length=8, choices=PERIOD_TYPE_CHOICES, default='week', verbose_name='期间类型'
    )
    start_date = models.DateField(verbose_name='开始日期')
    end_date = models.DateField(verbose_name='结束日期')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_mps_plan'
        ordering = ('-sys_create_datetime',)
        verbose_name = '主生产计划'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'MPS001')


class MpsPlanLine(RootModel):
    """MPS 行"""

    plan = models.ForeignKey(MpsPlan, on_delete=models.CASCADE, related_name='lines', verbose_name='MPS')
    product = models.ForeignKey(
        'core.Goods', on_delete=models.PROTECT, related_name='mps_lines', verbose_name='产品'
    )
    period_start = models.DateField(verbose_name='期间起')
    period_end = models.DateField(verbose_name='期间止')
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='计划数量')
    is_locked = models.BooleanField(default=False, verbose_name='锁定')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_mps_plan_line'
        ordering = ('period_start', 'product_id')
        verbose_name = 'MPS明细'
        verbose_name_plural = verbose_name
        indexes = [models.Index(fields=['plan', 'product'])]


class MrpRun(RootModel):
    """MRP / LRP 运行记录"""

    RUN_TYPE_CHOICES = [
        ('mrp', 'MRP'),
        ('lrp', 'LRP'),
        ('simulate', '模拟'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('completed', '已完成'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='运行编号')
    run_type = models.CharField(max_length=16, choices=RUN_TYPE_CHOICES, default='mrp', verbose_name='类型')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    run_date = models.DateField(verbose_name='运行日期')
    horizon_start = models.DateField(null=True, blank=True, verbose_name='展望起')
    horizon_end = models.DateField(null=True, blank=True, verbose_name='展望止')
    mps_plan = models.ForeignKey(
        MpsPlan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mrp_runs',
        verbose_name='关联MPS',
    )
    sales_order_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='LRP销售订单')
    sales_order_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='销售订单号')
    is_simulate = models.BooleanField(default=False, verbose_name='仅模拟')
    demand_count = models.PositiveIntegerField(default=0, verbose_name='需求条数')
    suggestion_count = models.PositiveIntegerField(default=0, verbose_name='建议条数')
    exception_count = models.PositiveIntegerField(default=0, verbose_name='例外条数')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_mrp_run'
        ordering = ('-sys_create_datetime',)
        verbose_name = 'MRP运行'
        verbose_name_plural = verbose_name
        indexes = [models.Index(fields=['run_type', 'status']), models.Index(fields=['number'])]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'MRP001')


class MrpSuggestion(RootModel):
    """MRP/LRP 建议"""

    SUGGEST_TYPE_CHOICES = [
        ('work_order', '建议工单'),
        ('purchase', '建议请购'),
        ('subcontract', '建议委外'),
    ]
    STATUS_CHOICES = [
        ('open', '待发放'),
        ('released', '已发放'),
        ('cancelled', '已取消'),
    ]

    run = models.ForeignKey(MrpRun, on_delete=models.CASCADE, related_name='suggestions', verbose_name='运行')
    suggest_type = models.CharField(max_length=16, choices=SUGGEST_TYPE_CHOICES, verbose_name='建议类型')
    product = models.ForeignKey(
        'core.Goods', on_delete=models.PROTECT, related_name='mrp_suggestions', verbose_name='物料'
    )
    warehouse = models.ForeignKey(
        'core.Warehouse',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mrp_suggestions',
        verbose_name='仓库',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='建议数量')
    due_date = models.DateField(null=True, blank=True, verbose_name='需求日')
    start_date = models.DateField(null=True, blank=True, verbose_name='建议开工/下单日')
    gross_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='毛需求')
    on_hand_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='现存量')
    supply_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='在制/在途')
    net_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='净需求')
    level = models.PositiveSmallIntegerField(default=0, verbose_name='BOM阶次')
    parent_product_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='父件ID')
    demand_source_ids = models.TextField(null=True, blank=True, verbose_name='需求来源ID列表')
    source_sales_order_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='销售订单ID')
    source_sales_order_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='销售订单号')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='open', verbose_name='状态')
    released_doc_type = models.CharField(max_length=32, null=True, blank=True, verbose_name='发放单据类型')
    released_doc_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='发放单据ID')
    released_doc_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='发放单号')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_mrp_suggestion'
        ordering = ('level', 'due_date', 'product_id')
        verbose_name = 'MRP建议'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['run', 'status']),
            models.Index(fields=['suggest_type', 'status']),
        ]


class MrpException(RootModel):
    """MRP 例外消息"""

    SEVERITY_CHOICES = [
        ('info', '提示'),
        ('warn', '警告'),
        ('error', '严重'),
    ]
    ACTION_CHOICES = [
        ('expedite', '提前'),
        ('defer', '延期'),
        ('cancel', '取消'),
        ('shortage', '短缺'),
        ('substitute', '替代'),
        ('other', '其他'),
    ]
    STATUS_CHOICES = [
        ('open', '未处理'),
        ('done', '已处理'),
        ('ignored', '忽略'),
    ]

    run = models.ForeignKey(MrpRun, on_delete=models.CASCADE, related_name='exceptions', verbose_name='运行')
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mrp_exceptions',
        verbose_name='物料',
    )
    severity = models.CharField(max_length=8, choices=SEVERITY_CHOICES, default='warn', verbose_name='严重度')
    action = models.CharField(max_length=16, choices=ACTION_CHOICES, default='other', verbose_name='建议动作')
    message = models.CharField(max_length=512, verbose_name='消息')
    due_date = models.DateField(null=True, blank=True, verbose_name='相关日期')
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='相关数量')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='open', verbose_name='状态')

    class Meta:
        db_table = 'erp_mrp_exception'
        ordering = ('-severity', 'due_date')
        verbose_name = 'MRP例外'
        verbose_name_plural = verbose_name
