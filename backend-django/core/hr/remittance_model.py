# -*- coding: utf-8 -*-
"""社保/公积金缴纳清缴：冲减 2211 留存 → 现金/银行。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class SocialRemittance(RootModel):
    """社保公积金缴纳单（挂计提批次；可部分清缴）。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('posted', '已缴纳'),
        ('void', '已作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='缴纳单号')
    accrual = models.ForeignKey(
        'core.PayrollAccrual',
        on_delete=models.PROTECT,
        related_name='remittances',
        verbose_name='计提单',
    )
    account = models.ForeignKey(
        'core.Account',
        on_delete=models.PROTECT,
        related_name='hr_social_remittances',
        verbose_name='付款账户',
    )
    remit_date = models.DateField(verbose_name='缴纳日期')
    amount = models.DecimalField(
        default=Decimal('0'), max_digits=16, decimal_places=2, verbose_name='缴纳金额'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    voucher_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='凭证ID')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_social_remittance'
        ordering = ('-remit_date', '-sys_create_datetime')
        verbose_name = '社保公积金缴纳'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'SR001')
