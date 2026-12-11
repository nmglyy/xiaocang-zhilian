# -*- coding: utf-8 -*-
"""S11：整单委外 — 委外单 / 发料 / 收货"""
from django.db import models

from common.fu_model import RootModel


class SubcontractOrder(RootModel):
    """整单委外订单"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('confirmed', '已确认'),
        ('issued', '已发料'),
        ('partial_received', '部分收货'),
        ('received', '已收货'),
        ('closed', '已关闭'),
        ('cancelled', '已取消'),
    ]

    number = models.CharField(max_length=64, verbose_name='委外单号')
    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subcontract_orders',
        verbose_name='关联工单',
    )
    work_order_op = models.ForeignKey(
        'core.WorkOrderOp',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subcontract_orders',
        verbose_name='工序委外（空=整单）',
    )
    purchase_order = models.ForeignKey(
        'core.PurchaseOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subcontract_orders',
        verbose_name='转采购订单',
    )
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.PROTECT,
        related_name='subcontract_orders',
        verbose_name='加工商',
    )
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='subcontract_orders',
        verbose_name='产成品',
    )
    warehouse = models.ForeignKey(
        'core.Warehouse',
        on_delete=models.PROTECT,
        related_name='subcontract_orders',
        verbose_name='仓库',
    )
    plan_qty = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='计划数量')
    received_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='合格收货数量')
    scrap_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='不合格数量')
    process_unit_price = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='加工单价'
    )
    process_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='加工费合计'
    )
    material_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='发料成本合计'
    )
    payable_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='应付加工费'
    )
    settled_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='已结算金额'
    )
    due_date = models.DateField(null=True, blank=True, verbose_name='交期')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_subcontract_order'
        ordering = ('-sys_create_datetime',)
        verbose_name = '委外订单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number']),
            models.Index(fields=['status', 'due_date']),
            models.Index(fields=['supplier', 'status']),
        ]

    def __str__(self):
        return self.number

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SC001')


class SubcontractIssue(RootModel):
    """委外发料单（保管责任转移，不计入工单料费）"""

    order = models.ForeignKey(
        SubcontractOrder,
        on_delete=models.CASCADE,
        related_name='issues',
        verbose_name='委外单',
    )
    number = models.CharField(max_length=64, verbose_name='发料单号')
    issue_date = models.DateField(verbose_name='发料日期')
    total_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='数量合计')
    total_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='成本合计')
    other_out = models.ForeignKey(
        'core.OtherOut',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subcontract_issues',
        verbose_name='关联出库单',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_subcontract_issue'
        ordering = ('-sys_create_datetime',)
        verbose_name = '委外发料'
        verbose_name_plural = verbose_name
        indexes = [models.Index(fields=['order', 'issue_date'])]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SCI001')


class SubcontractIssueLine(RootModel):
    """委外发料明细"""

    issue = models.ForeignKey(
        SubcontractIssue,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='发料单',
    )
    material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='subcontract_issue_lines',
        verbose_name='物料',
    )
    unit = models.ForeignKey(
        'core.GoodsUnit',
        on_delete=models.PROTECT,
        related_name='subcontract_issue_lines',
        verbose_name='单位',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='数量')
    unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单位成本')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='金额')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_subcontract_issue_line'
        ordering = ('sys_create_datetime',)
        verbose_name = '委外发料明细'
        verbose_name_plural = verbose_name


class SubcontractReceipt(RootModel):
    """委外收货（合格入库 / 不合格登记）"""

    order = models.ForeignKey(
        SubcontractOrder,
        on_delete=models.CASCADE,
        related_name='receipts',
        verbose_name='委外单',
    )
    number = models.CharField(max_length=64, verbose_name='收货单号')
    receipt_date = models.DateField(verbose_name='收货日期')
    good_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='合格数量')
    scrap_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='不合格数量')
    process_unit_price = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='加工单价'
    )
    process_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='加工费'
    )
    material_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='分摊发料成本'
    )
    unit_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='入库单位成本'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_subcontract_receipt'
        ordering = ('-sys_create_datetime',)
        verbose_name = '委外收货'
        verbose_name_plural = verbose_name
        indexes = [models.Index(fields=['order', 'receipt_date'])]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SCR001')


class SubcontractLoss(RootModel):
    """委外损耗登记（M4-06）"""

    order = models.ForeignKey(
        SubcontractOrder,
        on_delete=models.CASCADE,
        related_name='losses',
        verbose_name='委外单',
    )
    number = models.CharField(max_length=64, verbose_name='损耗单号')
    loss_date = models.DateField(verbose_name='登记日期')
    material = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='subcontract_losses',
        verbose_name='损耗物料',
    )
    loss_qty = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='损耗数量')
    loss_rate = models.DecimalField(
        default=0, max_digits=8, decimal_places=2, verbose_name='损耗率%'
    )
    threshold_rate = models.DecimalField(
        default=5, max_digits=8, decimal_places=2, verbose_name='阈值%'
    )
    over_threshold = models.BooleanField(default=False, verbose_name='超阈值')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='损耗金额')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_subcontract_loss'
        ordering = ('-sys_create_datetime',)
        verbose_name = '委外损耗'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SCL001')


class SubcontractByproduct(RootModel):
    """委外副料回收入库（M4-06）"""

    order = models.ForeignKey(
        SubcontractOrder,
        on_delete=models.CASCADE,
        related_name='byproducts',
        verbose_name='委外单',
    )
    number = models.CharField(max_length=64, verbose_name='回收单号')
    recovery_date = models.DateField(verbose_name='回收日期')
    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='subcontract_byproducts',
        verbose_name='副料',
    )
    warehouse = models.ForeignKey(
        'core.Warehouse',
        on_delete=models.PROTECT,
        related_name='subcontract_byproducts',
        verbose_name='入库仓库',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='回收数量')
    unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单位成本')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='金额')
    other_in = models.ForeignKey(
        'core.OtherIn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='subcontract_byproducts',
        verbose_name='关联入库单',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_subcontract_byproduct'
        ordering = ('-sys_create_datetime',)
        verbose_name = '委外副料回收'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SCB001')
