# -*- coding: utf-8 -*-
"""轻量生产：BOM + 生产工单"""
from django.db import models

from common.fu_model import RootModel


class Bom(RootModel):
    """物料清单（S30：版本生命周期）"""

    APPROVAL_STATUS_CHOICES = [
        ('draft', '草稿'),
        ('released', '已发布'),
        ('obsolete', '已停用'),
    ]

    number = models.CharField(max_length=64, verbose_name='BOM编号')
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='boms',
        verbose_name='产成品',
    )
    version = models.CharField(max_length=32, default='1.0', verbose_name='版本')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    approval_status = models.CharField(
        max_length=16,
        choices=APPROVAL_STATUS_CHOICES,
        default='released',
        db_index=True,
        verbose_name='发布状态',
        help_text='存量与新建默认 released，保持与旧行为等价；新建可显式传 draft',
    )
    effective_date = models.DateField(
        null=True, blank=True, db_index=True, verbose_name='生效日期', help_text='空表示不限'
    )
    expiry_date = models.DateField(
        null=True, blank=True, verbose_name='失效日期', help_text='空表示不限'
    )
    released_at = models.DateTimeField(null=True, blank=True, verbose_name='发布时间')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_bom'
        ordering = ('-sys_create_datetime',)
        verbose_name = '物料清单'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['product', 'version'], name='uniq_erp_bom_product_version'),
        ]

    def __str__(self):
        return f'{self.number} {self.product_id}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'BOM001')


class BomItem(RootModel):
    """BOM 明细"""

    bom = models.ForeignKey(Bom, on_delete=models.CASCADE, related_name='items', verbose_name='BOM')
    material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='bom_as_material',
        verbose_name='物料',
    )
    unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='bom_items',
        verbose_name='单位',
    )
    qty_per = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='单位用量')
    loss_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='损耗率(%)')
    sort = models.PositiveSmallIntegerField(default=1, verbose_name='排序')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_bom_item'
        ordering = ('sort', 'sys_create_datetime')
        verbose_name = 'BOM明细'
        verbose_name_plural = verbose_name


class BomSubstitute(RootModel):
    """BOM 行替代料（P0 每行先支持一条主替）"""

    bom_item = models.ForeignKey(
        BomItem,
        on_delete=models.CASCADE,
        related_name='substitutes',
        verbose_name='BOM明细',
    )
    material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='bom_as_substitute',
        verbose_name='替代物料',
    )
    unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='bom_substitutes',
        verbose_name='单位',
    )
    priority = models.PositiveSmallIntegerField(default=1, verbose_name='优先序')
    ratio = models.DecimalField(
        default=1,
        max_digits=14,
        decimal_places=4,
        verbose_name='替代比例',
        help_text='1 主料用量对应的替代料用量倍率',
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_bom_substitute'
        ordering = ('priority', 'sys_create_datetime')
        verbose_name = 'BOM替代料'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['bom_item', 'material'],
                name='uniq_erp_bom_substitute_item_material',
            ),
        ]


class WorkOrder(RootModel):
    """生产工单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('released', '已下达'),
        ('processing', '生产中'),
        ('completed', '已完工'),
        ('closed', '已关单'),
        ('cancelled', '已取消'),
    ]
    SOURCE_TYPE_CHOICES = [
        ('manual', '手工'),
        ('sales_order', '销售订单'),
        ('plan', '计划'),
        ('mrp', 'MRP'),
        ('rework', '返工/重工'),
    ]
    REMAINING_ACTION_CHOICES = [
        ('return', '退库'),
        ('scrap', '转损耗'),
        ('waive', '放弃'),
    ]

    number = models.CharField(max_length=64, verbose_name='工单号')
    bom = models.ForeignKey(
        Bom,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='work_orders',
        verbose_name='BOM',
    )
    parent_work_order = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='rework_orders',
        verbose_name='原工单（返工）',
    )
    routing = models.ForeignKey(
        'core.Routing',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='work_orders',
        verbose_name='工艺路线',
    )
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='work_orders',
        verbose_name='产成品',
    )
    warehouse = models.ForeignKey(
        'core.Warehouse',
        on_delete=models.PROTECT,
        related_name='work_orders',
        verbose_name='仓库',
    )
    plan_qty = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='计划数量')
    completed_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='已完工数量')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    plan_date = models.DateField(null=True, blank=True, verbose_name='计划日期')
    start_date = models.DateField(null=True, blank=True, verbose_name='开工日期')
    finish_date = models.DateField(null=True, blank=True, verbose_name='完工日期')
    materials_issued = models.BooleanField(default=False, verbose_name='已领料')
    total_material_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='领料成本合计'
    )
    total_labor_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='人工成本合计'
    )
    total_overhead_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='制造费用合计'
    )
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    source_type = models.CharField(
        max_length=16,
        choices=SOURCE_TYPE_CHOICES,
        default='manual',
        verbose_name='来源类型',
    )
    source_id = models.CharField(max_length=64, null=True, blank=True, verbose_name='来源单据ID')
    source_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='来源单号')
    close_remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='关单说明')
    remaining_action = models.CharField(
        max_length=16,
        choices=REMAINING_ACTION_CHOICES,
        null=True,
        blank=True,
        verbose_name='关单余料策略',
    )
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='关单时间')
    closed_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='关单人')
    schedule_priority = models.IntegerField(
        default=100, verbose_name='排程优先级', help_text='数值越小越优先'
    )
    mes_claimed_at = models.DateTimeField(null=True, blank=True, verbose_name='MES认领时间')
    mes_claimed_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='MES认领人')
    other_out = models.ForeignKey(
        'core.OtherOut',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='work_orders',
        verbose_name='领料出库单',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_order'
        ordering = ('-sys_create_datetime',)
        verbose_name = '生产工单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number']),
            models.Index(fields=['status', 'plan_date']),
            models.Index(fields=['project_id']),
            models.Index(fields=['source_type', 'source_number']),
        ]

    def __str__(self):
        return self.number

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'WO001')


class WorkOrderMaterial(RootModel):
    """工单用料（计划 + 实发）"""

    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.CASCADE,
        related_name='materials',
        verbose_name='工单',
    )
    material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='work_order_materials',
        verbose_name='物料',
    )
    unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='work_order_materials',
        verbose_name='单位',
    )
    planned_qty = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='计划用量')
    issued_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='已领用量')
    unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单位成本')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='成本金额')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_order_material'
        ordering = ('sys_create_datetime',)
        verbose_name = '工单用料'
        verbose_name_plural = verbose_name


class WorkOrderIssue(RootModel):
    """工单领退料单（一次领料或退料）"""

    TYPE_CHOICES = [
        ('issue', '领料'),
        ('return', '退料'),
    ]

    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.CASCADE,
        related_name='issues',
        verbose_name='工单',
    )
    number = models.CharField(max_length=64, verbose_name='领退单号')
    issue_type = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='类型')
    issue_date = models.DateField(verbose_name='业务日期')
    total_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='数量合计')
    total_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='成本合计')
    other_out = models.ForeignKey(
        'core.OtherOut',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='work_order_issues',
        verbose_name='关联出库单',
    )
    other_in = models.ForeignKey(
        'core.OtherIn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='work_order_issues',
        verbose_name='关联入库单',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_order_issue'
        ordering = ('-sys_create_datetime',)
        verbose_name = '工单领退料'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['work_order', 'issue_type']),
            models.Index(fields=['number']),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'WOI001')


class WorkOrderIssueLine(RootModel):
    """工单领退料明细"""

    issue = models.ForeignKey(
        WorkOrderIssue,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='领退料单',
    )
    material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='work_order_issue_lines',
        verbose_name='实发物料',
    )
    planned_material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='work_order_issue_planned_lines',
        verbose_name='计划物料',
        help_text='使用替代料时记录原计划品号；为空表示实发=计划',
    )
    unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='work_order_issue_lines',
        verbose_name='单位',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='数量')
    unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单位成本')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='成本金额')
    is_substitute = models.BooleanField(default=False, verbose_name='是否替代料')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_order_issue_line'
        ordering = ('sys_create_datetime',)
        verbose_name = '工单领退料明细'
        verbose_name_plural = verbose_name
