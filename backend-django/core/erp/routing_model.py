# -*- coding: utf-8 -*-
"""工艺路线 / 工作中心 / 工厂日历（S6）"""
from django.db import models

from common.fu_model import RootModel


class Workshop(RootModel):
    """车间"""

    number = models.CharField(max_length=64, verbose_name='车间编号')
    name = models.CharField(max_length=128, verbose_name='车间名称')
    factory = models.ForeignKey(
        'core.Factory',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='workshops',
        verbose_name='所属工厂',
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_workshop'
        ordering = ('number',)
        verbose_name = '车间'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.number} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'WS001')


class WorkCenter(RootModel):
    """工作中心"""

    number = models.CharField(max_length=64, verbose_name='中心编号')
    name = models.CharField(max_length=128, verbose_name='中心名称')
    workshop = models.ForeignKey(
        Workshop,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='work_centers',
        verbose_name='所属车间',
    )
    daily_capacity = models.DecimalField(
        default=8, max_digits=14, decimal_places=2, verbose_name='日产能(小时)'
    )
    shift_count = models.PositiveSmallIntegerField(default=1, verbose_name='班次数')
    efficiency = models.DecimalField(
        default=100, max_digits=8, decimal_places=2, verbose_name='效率系数(%)'
    )
    is_outsource = models.BooleanField(default=False, verbose_name='外协中心')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_center'
        ordering = ('number',)
        verbose_name = '工作中心'
        verbose_name_plural = verbose_name
        indexes = [models.Index(fields=['number']), models.Index(fields=['is_active'])]

    def __str__(self):
        return f'{self.number} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'WC001')


class Routing(RootModel):
    """工艺路线"""

    number = models.CharField(max_length=64, verbose_name='路线编号')
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='routings',
        verbose_name='产成品',
    )
    version = models.CharField(max_length=32, default='1.0', verbose_name='版本')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_routing'
        ordering = ('-sys_create_datetime',)
        verbose_name = '工艺路线'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['product', 'version'], name='uniq_erp_routing_product_version'),
        ]

    def __str__(self):
        return f'{self.number} v{self.version}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'RT001')


class RoutingOp(RootModel):
    """工艺工序"""

    routing = models.ForeignKey(
        Routing, on_delete=models.CASCADE, related_name='ops', verbose_name='工艺路线'
    )
    seq = models.PositiveSmallIntegerField(default=10, verbose_name='工序序')
    name = models.CharField(max_length=128, verbose_name='工序名称')
    work_center = models.ForeignKey(
        WorkCenter,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='routing_ops',
        verbose_name='工作中心',
    )
    std_hours = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='标准工时(小时)'
    )
    is_outsource = models.BooleanField(default=False, verbose_name='外协工序')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_routing_op'
        ordering = ('seq', 'sys_create_datetime')
        verbose_name = '工艺工序'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['routing', 'seq'], name='uniq_erp_routing_op_seq'),
        ]


class WorkCalendar(RootModel):
    """工厂日历"""

    number = models.CharField(max_length=64, verbose_name='日历编号')
    name = models.CharField(max_length=128, verbose_name='日历名称')
    is_default = models.BooleanField(default=False, verbose_name='默认日历')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_calendar'
        ordering = ('-is_default', 'number')
        verbose_name = '工厂日历'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'CAL001')


class WorkCalendarDay(RootModel):
    """工厂日历日明细"""

    DAY_TYPE_CHOICES = [
        ('work', '工作日'),
        ('off', '休息日'),
        ('holiday', '节假日'),
        ('downtime', '停机日'),
    ]

    calendar = models.ForeignKey(
        WorkCalendar, on_delete=models.CASCADE, related_name='days', verbose_name='日历'
    )
    day_date = models.DateField(verbose_name='日期')
    day_type = models.CharField(
        max_length=16, choices=DAY_TYPE_CHOICES, default='work', verbose_name='日类型'
    )
    shift_count = models.PositiveSmallIntegerField(default=1, verbose_name='班次数')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_calendar_day'
        ordering = ('day_date',)
        verbose_name = '工厂日历日'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['calendar', 'day_date'], name='uniq_erp_work_calendar_day'),
        ]


class WorkOrderOp(RootModel):
    """工单工序快照（下达时由工艺路线带出；S7 报工/移转）"""

    STATUS_CHOICES = [
        ('pending', '待开工'),
        ('started', '进行中'),
        ('done', '已完工'),
        ('skipped', '已跳过'),
    ]

    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.CASCADE,
        related_name='ops',
        verbose_name='工单',
    )
    seq = models.PositiveSmallIntegerField(default=10, verbose_name='工序序')
    name = models.CharField(max_length=128, verbose_name='工序名称')
    work_center = models.ForeignKey(
        WorkCenter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='work_order_ops',
        verbose_name='工作中心',
    )
    std_hours = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='标准工时(小时)'
    )
    is_outsource = models.BooleanField(default=False, verbose_name='外协工序')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', verbose_name='状态'
    )
    input_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='投入数量')
    good_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='合格数量')
    scrap_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='不良数量')
    transferred_qty = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='已移转数量'
    )
    actual_hours = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='实际工时'
    )
    plan_start = models.DateTimeField(null=True, blank=True, verbose_name='计划开工')
    plan_end = models.DateTimeField(null=True, blank=True, verbose_name='计划完工')
    started_at = models.DateTimeField(null=True, blank=True, verbose_name='开工时间')
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name='完工时间')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_work_order_op'
        ordering = ('seq', 'sys_create_datetime')
        verbose_name = '工单工序'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['work_order', 'seq'], name='uniq_erp_work_order_op_seq'),
        ]

    @property
    def wip_qty(self):
        """在制 = 投入 − 合格 − 不良（守恒余量）。"""
        from core.erp.money_utils import to_money

        return to_money(
            to_money(self.input_qty, '0.0001')
            - to_money(self.good_qty, '0.0001')
            - to_money(self.scrap_qty, '0.0001'),
            '0.0001',
        )

    @property
    def transferable_qty(self):
        from core.erp.money_utils import to_money

        return to_money(
            max(
                to_money(self.good_qty, '0.0001') - to_money(self.transferred_qty, '0.0001'),
                0,
            ),
            '0.0001',
        )


class ShopReport(RootModel):
    """工序报工单"""

    STATUS_CHOICES = [
        ('posted', '已过账'),
        ('voided', '已作废'),
    ]

    number = models.CharField(max_length=64, verbose_name='报工单号')
    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.CASCADE,
        related_name='shop_reports',
        verbose_name='工单',
    )
    work_order_op = models.ForeignKey(
        WorkOrderOp,
        on_delete=models.CASCADE,
        related_name='reports',
        verbose_name='工单工序',
    )
    work_center = models.ForeignKey(
        WorkCenter,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='shop_reports',
        verbose_name='工作中心',
    )
    report_date = models.DateField(verbose_name='报工日期')
    good_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='合格数量')
    scrap_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='不良数量')
    labor_hours = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='工时')
    operator_name = models.CharField(max_length=64, null=True, blank=True, verbose_name='操作工')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='posted', verbose_name='状态'
    )
    void_remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='作废说明')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_shop_report'
        ordering = ('-sys_create_datetime',)
        verbose_name = '工序报工'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['work_order', 'status']),
            models.Index(fields=['number']),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'SR001')


class OpTransfer(RootModel):
    """工序移转记录"""

    number = models.CharField(max_length=64, verbose_name='移转单号')
    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.CASCADE,
        related_name='op_transfers',
        verbose_name='工单',
    )
    from_op = models.ForeignKey(
        WorkOrderOp,
        on_delete=models.CASCADE,
        related_name='transfers_out',
        verbose_name='转出工序',
    )
    to_op = models.ForeignKey(
        WorkOrderOp,
        on_delete=models.CASCADE,
        related_name='transfers_in',
        verbose_name='转入工序',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='移转数量')
    transfer_date = models.DateField(verbose_name='移转日期')
    status = models.CharField(
        max_length=16,
        choices=[('posted', '已过账'), ('voided', '已作废')],
        default='posted',
        verbose_name='状态',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_op_transfer'
        ordering = ('-sys_create_datetime',)
        verbose_name = '工序移转'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'OT001')
