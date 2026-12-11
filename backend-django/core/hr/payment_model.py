# -*- coding: utf-8 -*-
"""薪酬发放：冲减 2211 → 现金/银行 + 日记账。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class PayrollPayment(RootModel):
    """薪酬发放单（可挂计提批次；支持部分发放）。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('posted', '已发放'),
        ('void', '已作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='发放单号')
    accrual = models.ForeignKey(
        'core.PayrollAccrual',
        on_delete=models.PROTECT,
        related_name='payments',
        verbose_name='计提单',
    )
    account = models.ForeignKey(
        'core.Account',
        on_delete=models.PROTECT,
        related_name='hr_payroll_payments',
        verbose_name='付款账户',
    )
    pay_date = models.DateField(verbose_name='发放日期')
    amount = models.DecimalField(default=Decimal('0'), max_digits=16, decimal_places=2, verbose_name='发放金额')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    voucher_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='凭证ID')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_payroll_payment'
        ordering = ('-pay_date', '-sys_create_datetime')
        verbose_name = '薪酬发放'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'PP001')
