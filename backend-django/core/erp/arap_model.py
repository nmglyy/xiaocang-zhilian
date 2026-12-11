# -*- coding: utf-8 -*-
"""往来预收/预付池（贸易一体）。"""
from django.db import models

from common.fu_model import RootModel


class AdvanceBalance(RootModel):
    """
    预收/预付余额池。

    收款未指定出库/期初 → 预收；付款未指定入库/期初 → 预付。
    冲抵业务单时扣减 amount，并生成 2203↔1122 / 1123↔2202 凭证。
    """

    DIRECTION_CHOICES = [
        ('advance_receipt', '预收'),
        ('advance_payment', '预付'),
    ]

    direction = models.CharField(
        max_length=32, choices=DIRECTION_CHOICES, db_index=True, verbose_name='方向'
    )
    client = models.ForeignKey(
        'core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='advance_balances',
        verbose_name='客户',
    )
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='advance_balances',
        verbose_name='供应商',
    )
    source_receipt = models.ForeignKey(
        'core.Receipt',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='advance_balances',
        verbose_name='来源收款单',
    )
    source_payment = models.ForeignKey(
        'core.Payment',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='advance_balances',
        verbose_name='来源付款单',
    )
    sales_order = models.ForeignKey(
        'core.SalesOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='advance_balances',
        verbose_name='来源销售订单',
    )
    purchase_order = models.ForeignKey(
        'core.PurchaseOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='advance_balances',
        verbose_name='来源采购订单',
    )
    original_amount = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='原入池金额'
    )
    amount = models.DecimalField(
        max_digits=16, decimal_places=2, default=0, verbose_name='剩余余额'
    )
    advance_date = models.DateField(verbose_name='入池日期')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_advance_balance'
        ordering = ('advance_date', 'sys_create_datetime')
        verbose_name = '预收预付余额'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['direction', 'client'], name='erp_adv_dir_cli_idx'),
            models.Index(fields=['direction', 'supplier'], name='erp_adv_dir_sup_idx'),
        ]

    def __str__(self):
        return f'{self.get_direction_display()} {self.amount}'


class AdvanceApplication(RootModel):
    """Auditable batch for applying advances to receivable/payable items."""

    STATUS_CHOICES = [('posted', '已冲抵'), ('reversed', '已撤销')]

    direction = models.CharField(max_length=16, choices=[('receivable', '预收冲应收'), ('payable', '预付冲应付')])
    application_date = models.DateField()
    amount = models.DecimalField(max_digits=16, decimal_places=2)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='posted', db_index=True)
    voucher_id = models.CharField(max_length=36, null=True, blank=True)
    remark = models.CharField(max_length=512, null=True, blank=True)

    class Meta:
        db_table = 'erp_advance_application'
        ordering = ('-application_date', '-sys_create_datetime')


class AdvanceApplicationLine(RootModel):
    """Exact source advance to target writeoff allocation for safe reversal."""

    application = models.ForeignKey(AdvanceApplication, on_delete=models.CASCADE, related_name='lines')
    advance_balance = models.ForeignKey(AdvanceBalance, on_delete=models.PROTECT, related_name='application_lines')
    writeoff = models.ForeignKey('core.WriteOff', on_delete=models.PROTECT, related_name='advance_application_lines')
    amount = models.DecimalField(max_digits=16, decimal_places=2)

    class Meta:
        db_table = 'erp_advance_application_line'
