# -*- coding: utf-8 -*-
"""社保公积金方案与员工基数（H3-05 薄做，非地区多险种引擎）。"""
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel


class SocialContributionScheme(RootModel):
    """参保费率方案（合计口径：社保/公积金各一对个人·单位比例）。"""

    code = models.CharField(max_length=32, verbose_name='方案编码', db_index=True)
    name = models.CharField(max_length=64, verbose_name='方案名称')
    social_personal_rate = models.DecimalField(
        max_digits=8, decimal_places=4, default=Decimal('0'), verbose_name='个人社保比例%'
    )
    social_company_rate = models.DecimalField(
        max_digits=8, decimal_places=4, default=Decimal('0'), verbose_name='单位社保比例%'
    )
    housing_personal_rate = models.DecimalField(
        max_digits=8, decimal_places=4, default=Decimal('0'), verbose_name='个人公积金比例%'
    )
    housing_company_rate = models.DecimalField(
        max_digits=8, decimal_places=4, default=Decimal('0'), verbose_name='单位公积金比例%'
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_social_scheme'
        ordering = ('code',)
        verbose_name = '社保公积金方案'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['code'],
                condition=models.Q(is_deleted=False),
                name='uniq_hr_social_scheme_code',
            ),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'SS001')


class EmployeeSocialProfile(RootModel):
    """员工参保基数档案。"""

    employee = models.OneToOneField(
        'core.Employee',
        on_delete=models.CASCADE,
        related_name='social_profile',
        verbose_name='员工',
    )
    scheme = models.ForeignKey(
        SocialContributionScheme,
        on_delete=models.PROTECT,
        related_name='employee_profiles',
        verbose_name='费率方案',
    )
    social_base = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'), verbose_name='社保基数'
    )
    housing_base = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal('0'), verbose_name='公积金基数'
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_employee_social_profile'
        ordering = ('employee_id',)
        verbose_name = '员工参保档案'
        verbose_name_plural = verbose_name
