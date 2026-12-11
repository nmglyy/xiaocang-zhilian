# -*- coding: utf-8 -*-
"""PLM 图纸 / 技术文档版控。"""
from django.db import models

from common.fu_model import RootModel


class DrawingDoc(RootModel):
    """挂产品（可选 BOM/工艺）的图纸或技术文档，支持多版本。

    状态机：draft → pending_review → released；pending_review 可驳回回 draft；任意非作废可 obsolete。
    S31：doc_type 区分文档类型（图纸/规格/指导书/检验标准），同 product+doc_no 发新版即作废旧版（版本互斥），
    保证任一 doc_no 任意时刻至多一个 released 有效版本。
    """

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending_review', '待审签'),
        ('released', '已发放'),
        ('obsolete', '已作废'),
    ]

    DOC_TYPE_CHOICES = [
        ('drawing', '图纸'),
        ('spec', '技术规格'),
        ('work_instruction', '作业指导书'),
        ('inspection_standard', '检验标准'),
        ('other', '其他'),
    ]

    doc_no = models.CharField(max_length=64, verbose_name='图号/文档号')
    doc_type = models.CharField(
        max_length=24,
        choices=DOC_TYPE_CHOICES,
        default='drawing',
        db_index=True,
        verbose_name='文档类型',
        help_text='存量默认 drawing，行为等价',
    )
    title = models.CharField(max_length=128, verbose_name='标题')
    version = models.CharField(max_length=32, default='1.0', verbose_name='版本')
    product = models.ForeignKey(
        'core.Goods',
        on_delete=models.PROTECT,
        related_name='drawing_docs',
        verbose_name='产成品',
    )
    bom = models.ForeignKey(
        'core.Bom',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='drawing_docs',
        verbose_name='关联 BOM',
    )
    routing = models.ForeignKey(
        'core.Routing',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='drawing_docs',
        verbose_name='关联工艺',
    )
    project = models.ForeignKey(
        'core.BusinessProject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='drawing_docs',
        verbose_name='关联项目',
    )
    file_id = models.CharField(
        max_length=36,
        null=True,
        blank=True,
        verbose_name='文件ID',
        help_text='关联 FileManager.id',
    )
    file_name = models.CharField(max_length=256, null=True, blank=True, verbose_name='文件名')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交审签时间')
    submitted_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='提交人')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审签时间')
    approved_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='审签人')
    released_at = models.DateTimeField(null=True, blank=True, verbose_name='发放时间')
    reject_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name='驳回原因')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_drawing_doc'
        ordering = ('-sys_create_datetime',)
        verbose_name = '图纸文档'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'doc_no', 'version'],
                name='uniq_erp_drawing_product_doc_ver',
            ),
        ]
        indexes = [
            models.Index(fields=['product', 'status'], name='erp_drawing_prod_st_idx'),
        ]

    def __str__(self):
        return f'{self.doc_no} v{self.version}'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'DWG001', number_field='doc_no')
