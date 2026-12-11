# -*- coding: utf-8 -*-
"""编制档案：部门/岗位编制数。"""
from django.db import models

from common.fu_model import RootModel


class HeadcountQuota(RootModel):
    """
    编制数。
    - post 为空：部门级编制
    - post 非空：部门+岗位编制（优先于部门级匹配）
    """

    dept = models.ForeignKey(
        'core.Dept',
        on_delete=models.CASCADE,
        related_name='hr_headcount_quotas',
        verbose_name='部门',
    )
    post = models.ForeignKey(
        'core.Post',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='hr_headcount_quotas',
        verbose_name='岗位',
    )
    quota = models.PositiveIntegerField(default=0, verbose_name='编制数')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_headcount_quota'
        ordering = ('dept_id', 'post_id')
        verbose_name = '编制'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['dept', 'post'],
                condition=models.Q(is_deleted=False, post__isnull=False),
                name='uniq_hr_headcount_dept_post',
            ),
            models.UniqueConstraint(
                fields=['dept'],
                condition=models.Q(is_deleted=False, post__isnull=True),
                name='uniq_hr_headcount_dept_only',
            ),
        ]


class WageYearCap(RootModel):
    """年度工资总额上限（国资管控位，默认策略关闭）。"""

    year = models.PositiveSmallIntegerField(verbose_name='年度')
    amount = models.DecimalField(max_digits=16, decimal_places=2, default=0, verbose_name='总额上限')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_wage_year_cap'
        ordering = ('-year',)
        verbose_name = '工资总额'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['year'],
                condition=models.Q(is_deleted=False),
                name='uniq_hr_wage_year_cap',
            ),
        ]


class EmployeeChangeLog(RootModel):
    """员工关键字段变更留痕。"""

    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.CASCADE,
        related_name='change_logs',
        verbose_name='员工',
    )
    field = models.CharField(max_length=64, verbose_name='字段')
    old_value = models.CharField(max_length=256, blank=True, default='', verbose_name='旧值')
    new_value = models.CharField(max_length=256, blank=True, default='', verbose_name='新值')
    operator_id = models.CharField(max_length=36, blank=True, default='', verbose_name='操作者ID')
    operator_name = models.CharField(max_length=64, blank=True, default='', verbose_name='操作者')
    remark = models.CharField(max_length=256, blank=True, default='', verbose_name='备注')

    class Meta:
        db_table = 'hr_employee_change_log'
        ordering = ('-sys_create_datetime',)
        verbose_name = '员工变更日志'
        verbose_name_plural = verbose_name
