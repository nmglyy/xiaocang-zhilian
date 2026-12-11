# -*- coding: utf-8 -*-
"""招聘薄做：需求 + 候选人（非 ATS 中台）。"""
from django.db import models

from common.fu_model import RootModel


class JobRequisition(RootModel):
    """招聘需求。"""

    STATUS_CHOICES = [
        ('open', '招聘中'),
        ('closed', '已关闭'),
        ('void', '已作废'),
    ]

    number = models.CharField(max_length=32, verbose_name='需求单号')
    title = models.CharField(max_length=128, verbose_name='职位名称')
    dept = models.ForeignKey(
        'core.Dept',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hr_job_requisitions',
        verbose_name='部门',
    )
    post = models.ForeignKey(
        'core.Post',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hr_job_requisitions',
        verbose_name='岗位',
    )
    headcount = models.PositiveIntegerField(default=1, verbose_name='计划人数')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='open', db_index=True, verbose_name='状态'
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_job_requisition'
        ordering = ('-sys_create_datetime',)
        verbose_name = '招聘需求'
        verbose_name_plural = verbose_name

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'JR001')


class Candidate(RootModel):
    """候选人。"""

    STATUS_CHOICES = [
        ('applied', '已投递'),
        ('interview', '面试中'),
        ('offer', '已发 Offer'),
        ('hired', '已入职'),
        ('rejected', '已淘汰'),
        ('withdrawn', '已放弃'),
    ]

    number = models.CharField(max_length=32, verbose_name='候选人编号')
    name = models.CharField(max_length=64, verbose_name='姓名', db_index=True)
    mobile = models.CharField(max_length=32, blank=True, default='', verbose_name='手机')
    requisition = models.ForeignKey(
        JobRequisition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='candidates',
        verbose_name='招聘需求',
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='applied', db_index=True, verbose_name='状态'
    )
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='from_candidates',
        verbose_name='入职员工',
    )
    hire_date = models.DateField(null=True, blank=True, verbose_name='入职日期')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'hr_candidate'
        ordering = ('-sys_create_datetime',)
        verbose_name = '候选人'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['requisition', 'status'], name='hr_cand_req_status_idx'),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number

        return next_number(cls, 'CD001')
