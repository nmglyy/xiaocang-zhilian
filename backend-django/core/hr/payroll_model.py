# -*- coding: utf-8 -*-
"""薪酬计提：期间批次 → 2211。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class PayrollAccrual(RootModel):
    """薪酬计提单（按年月一批）。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('posted', '已过账'),
        ('void', '已作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='计提单号')
    year = models.PositiveSmallIntegerField(verbose_name='年')
    month = models.PositiveSmallIntegerField(verbose_name='月')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    total_amount = models.DecimalField(
        default=Decimal('0'), max_digits=16, decimal_places=2, verbose_name='应发合计'
    )
    total_social_company = models.DecimalField(
        default=Decimal('0'), max_digits=16, decimal_places=2, verbose_name='单位社保合计'
    )
    total_housing_company = models.DecimalField(
        default=Decimal('0'), max_digits=16, decimal_places=2, verbose_name='单位公积金合计'
    )
    total_social_personal = models.DecimalField(
        default=Decimal('0'), max_digits=16, decimal_places=2, verbose_name='个人社保合计'
    )
    total_housing_personal = models.DecimalField(
        default=Decimal('0'), max_digits=16, decimal_places=2, verbose_name='个人公积金合计'
    )
    voucher_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='凭证ID')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    @property
    def employer_burden(self) -> Decimal:
        """费用侧合计 = 应发 + 单位社保 + 单位公积金。"""
        return (
            (self.total_amount or Decimal('0'))
            + (self.total_social_company or Decimal('0'))
            + (self.total_housing_company or Decimal('0'))
        )

    @property
    def personal_withholding(self) -> Decimal:
        """个人代扣合计 = 个人社保 + 个人公积金。"""
        return (self.total_social_personal or Decimal('0')) + (
            self.total_housing_personal or Decimal('0')
        )

    @property
    def net_payable(self) -> Decimal:
        """实发基数 = 应发 − 个人代扣（不低于 0）。"""
        net = (self.total_amount or Decimal('0')) - self.personal_withholding
        return net if net > 0 else Decimal('0')

    class Meta:
        db_table = 'hr_payroll_accrual'
        ordering = ('-year', '-month', '-sys_create_datetime')
        verbose_name = '薪酬计提'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['year', 'month'],
                condition=models.Q(is_deleted=False) & ~models.Q(status='void'),
                name='uniq_hr_payroll_year_month_active',
            ),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'PA001')


class PayrollAccrualLine(RootModel):
    """薪酬计提明细。"""

    accrual = models.ForeignKey(
        PayrollAccrual,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='计提单',
    )
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.PROTECT,
        related_name='payroll_lines',
        verbose_name='员工',
    )
    amount = models.DecimalField(default=Decimal('0'), max_digits=14, decimal_places=2, verbose_name='应发金额')
    social_personal = models.DecimalField(
        default=Decimal('0'), max_digits=14, decimal_places=2, verbose_name='个人社保'
    )
    social_company = models.DecimalField(
        default=Decimal('0'), max_digits=14, decimal_places=2, verbose_name='单位社保'
    )
    housing_personal = models.DecimalField(
        default=Decimal('0'), max_digits=14, decimal_places=2, verbose_name='个人公积金'
    )
    housing_company = models.DecimalField(
        default=Decimal('0'), max_digits=14, decimal_places=2, verbose_name='单位公积金'
    )
    dept = models.ForeignKey(
        to='core.Dept',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payroll_lines',
        verbose_name='部门',
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_payroll_accrual_line'
        ordering = ('id',)
        verbose_name = '薪酬计提明细'
        verbose_name_plural = verbose_name
