# -*- coding: utf-8 -*-
"""S12：质量检验 — IQC / IPQC / FQC"""
from django.db import models

from common.fu_model import RootModel


class QcAqlPlan(RootModel):
    """抽检 AQL 方案（M5-05）"""

    number = models.CharField(max_length=64, verbose_name='方案编号')
    name = models.CharField(max_length=128, verbose_name='方案名称')
    lot_size_min = models.DecimalField(
        default=1, max_digits=14, decimal_places=4, verbose_name='批量下限'
    )
    lot_size_max = models.DecimalField(
        default=999999, max_digits=14, decimal_places=4, verbose_name='批量上限'
    )
    sample_size = models.DecimalField(
        default=1, max_digits=14, decimal_places=4, verbose_name='样本量'
    )
    accept_number = models.PositiveIntegerField(default=0, verbose_name='接收数 Ac')
    reject_number = models.PositiveIntegerField(default=1, verbose_name='拒收数 Re')
    aql_value = models.DecimalField(
        default=1, max_digits=8, decimal_places=2, verbose_name='AQL'
    )
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_qc_aql_plan'
        ordering = ('lot_size_min', 'number')
        verbose_name = 'AQL 抽检方案'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.number} {self.name}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'AQL001')


class QcGateConfig(RootModel):
    """质检门禁配置（单行有效；S122/审计#02：三门禁默认开启，可后台手动关闭回退）"""

    block_complete_on_fail = models.BooleanField(
        default=True, verbose_name='FQC不合格阻断缴库'
    )
    require_ipqc_before_report = models.BooleanField(
        default=True, verbose_name='工序报工前须IPQC合格'
    )
    require_fqc_before_complete = models.BooleanField(
        default=True, verbose_name='完工前须FQC判定'
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_qc_gate_config'
        verbose_name = '质检门禁配置'
        verbose_name_plural = verbose_name


class QcOrder(RootModel):
    """检验单"""

    QC_TYPE_CHOICES = [
        ('iqc', '来料检验'),
        ('ipqc', '过程检验'),
        ('fqc', '完工检验'),
    ]
    SCHEME_CHOICES = [
        ('full', '全检'),
        ('sample', '抽检'),
        ('exempt', '免检'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('inspecting', '检验中'),
        ('judged', '已判定'),
        ('cancelled', '已取消'),
    ]
    JUDGMENT_CHOICES = [
        ('pending', '待判定'),
        ('pass', '合格'),
        ('concession', '让步接收'),
        ('reject', '退货/拒收'),
        ('rework', '返工'),
        ('scrap', '报废'),
    ]

    number = models.CharField(max_length=64, verbose_name='检验单号')
    qc_type = models.CharField(max_length=8, choices=QC_TYPE_CHOICES, verbose_name='检验类型')
    scheme = models.CharField(
        max_length=8, choices=SCHEME_CHOICES, default='full', verbose_name='抽样方案'
    )
    sample_qty = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='抽样数量'
    )
    inspect_qty = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='送检数量'
    )
    pass_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='合格数量')
    fail_qty = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='不良数量')
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='qc_orders',
        verbose_name='物料/产品',
    )
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='qc_orders',
        verbose_name='供应商',
    )
    work_order = models.ForeignKey(
        'core.WorkOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='qc_orders',
        verbose_name='工单',
    )
    work_order_op = models.ForeignKey(
        'core.WorkOrderOp',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='qc_orders',
        verbose_name='工序',
    )
    purchase_in_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='采购入库ID')
    purchase_in_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='采购入库单号')
    batch_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='批次号')
    aql_plan = models.ForeignKey(
        QcAqlPlan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='qc_orders',
        verbose_name='AQL方案',
    )
    purchase_return_id = models.CharField(
        max_length=36, null=True, blank=True, verbose_name='触发退货单ID'
    )
    purchase_return_number = models.CharField(
        max_length=64, null=True, blank=True, verbose_name='触发退货单号'
    )
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    judgment = models.CharField(
        max_length=16, choices=JUDGMENT_CHOICES, default='pending', verbose_name='判定'
    )
    defect_code = models.CharField(max_length=32, null=True, blank=True, verbose_name='不良代码')
    defect_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name='不良原因')
    inspect_date = models.DateField(null=True, blank=True, verbose_name='检验日期')
    judge_date = models.DateField(null=True, blank=True, verbose_name='判定日期')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_qc_order'
        ordering = ('-sys_create_datetime',)
        verbose_name = '检验单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number']),
            models.Index(fields=['qc_type', 'status']),
            models.Index(fields=['product', 'judgment']),
            models.Index(fields=['work_order', 'qc_type']),
            models.Index(fields=['batch_no']),
            models.Index(fields=['supplier', 'qc_type']),
        ]

    def __str__(self):
        return self.number

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'QC001')


class QcOrderLine(RootModel):
    """检验项明细（一张检验单可多项；M5-01 / M5-03 的明细载体）"""

    ITEM_RESULT_CHOICES = [
        ('pass', '合格'),
        ('fail', '不合格'),
        ('na', '不适用'),
    ]

    qc_order = models.ForeignKey(
        QcOrder,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='检验单',
    )
    seq = models.PositiveIntegerField(default=1, verbose_name='序号')
    item_name = models.CharField(max_length=64, verbose_name='检验项')
    standard_value = models.CharField(max_length=128, null=True, blank=True, verbose_name='标准值')
    actual_value = models.CharField(max_length=128, null=True, blank=True, verbose_name='实测值')
    result = models.CharField(
        max_length=8, choices=ITEM_RESULT_CHOICES, default='pass', verbose_name='单项结论'
    )
    defect_qty = models.DecimalField(
        default=0, max_digits=14, decimal_places=4, verbose_name='不良数量'
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_qc_order_line'
        ordering = ('seq', 'sys_create_datetime')
        verbose_name = '检验项明细'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.qc_order_id} #{self.seq} {self.item_name}'


class QcDefectStat(RootModel):
    """不良登记明细（可多行；便于统计）"""

    qc_order = models.ForeignKey(
        QcOrder,
        on_delete=models.CASCADE,
        related_name='defects',
        verbose_name='检验单',
    )
    defect_code = models.CharField(max_length=32, verbose_name='不良代码')
    defect_reason = models.CharField(max_length=256, verbose_name='不良原因')
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='数量')

    class Meta:
        db_table = 'erp_qc_defect'
        ordering = ('sys_create_datetime',)
        verbose_name = '不良明细'
        verbose_name_plural = verbose_name
