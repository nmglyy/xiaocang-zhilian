# -*- coding: utf-8 -*-
"""税务发票（销项/进项）登记 — 不对接税控开票硬件，登记、勾稽、进项认证"""
from django.db import models

from common.fu_model import RootModel


class TaxInvoice(RootModel):
    DIRECTION_CHOICES = [
        ('output', '销项发票'),
        ('input', '进项发票'),
    ]
    INVOICE_TYPE_CHOICES = [
        ('special', '增值税专用发票'),
        ('normal', '增值税普通发票'),
        ('electronic', '电子发票'),
        ('other', '其他'),
    ]
    # issued 保留兼容旧数据，语义等同 registered
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('registered', '已登记'),
        ('issued', '已开具/已收票'),  # legacy → registered
        ('matched', '已勾稽'),
        ('certified', '已认证'),
        ('red', '红字发票'),
        ('void', '已作废'),
    ]
    MATCH_STATUS_CHOICES = [
        ('none', '未勾稽'),
        ('matched', '勾稽通过'),
        ('diff', '金额差异'),
        ('forced', '强制通过'),
    ]
    # FIN-P0-08：税局查验结果
    VERIFY_STATUS_CHOICES = [
        ('none', '未查验'),
        ('verified', '查验通过'),
        ('mismatch', '查验不符'),
        ('not_found', '查无此票'),
        ('void', '已作废'),
        ('red', '已红冲'),
    ]

    number = models.CharField(max_length=64, verbose_name='内部单号')
    direction = models.CharField(max_length=16, choices=DIRECTION_CHOICES, verbose_name='进销方向')
    invoice_type = models.CharField(
        max_length=16, choices=INVOICE_TYPE_CHOICES, default='normal', verbose_name='发票种类'
    )
    invoice_code = models.CharField(max_length=64, null=True, blank=True, verbose_name='发票代码')
    invoice_no = models.CharField(max_length=64, verbose_name='发票号码')
    invoice_date = models.DateField(verbose_name='开票日期')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')

    buyer_name = models.CharField(max_length=128, verbose_name='购方名称')
    buyer_tax_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='购方税号')
    seller_name = models.CharField(max_length=128, verbose_name='销方名称')
    seller_tax_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='销方税号')

    client = models.ForeignKey(
        'core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoices',
        verbose_name='关联客户',
    )
    supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoices',
        verbose_name='关联供应商',
    )
    sales_out = models.ForeignKey(
        'core.SalesOut',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoices',
        verbose_name='关联销售出库',
    )
    purchase_in = models.ForeignKey(
        'core.PurchaseIn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoices',
        verbose_name='关联采购入库',
    )
    # 与进销存/收付一致：存核算项目 ID，保证四流同号穿透
    project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='核算项目ID')
    project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='核算项目')

    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='不含税金额')
    tax_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='税额')
    total_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='价税合计')
    tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='税率(%)')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    # 勾稽 / 认证
    match_status = models.CharField(
        max_length=16, choices=MATCH_STATUS_CHOICES, default='none', verbose_name='勾稽状态'
    )
    match_diff_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='勾稽差额'
    )
    match_message = models.CharField(max_length=512, null=True, blank=True, verbose_name='勾稽说明')
    deductible = models.BooleanField(default=False, verbose_name='可抵扣')
    certified_at = models.DateTimeField(null=True, blank=True, verbose_name='认证时间')
    certify_period = models.CharField(max_length=7, null=True, blank=True, verbose_name='认证所属期')
    certify_voucher = models.ForeignKey(
        'core.Voucher',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoice_certifies',
        verbose_name='认证结转凭证',
    )

    # 税局查验（FIN-P0-08）：结果回写，避免只调用不落库
    verify_status = models.CharField(
        max_length=16, choices=VERIFY_STATUS_CHOICES, default='none', verbose_name='查验状态'
    )
    verify_message = models.CharField(
        max_length=512, null=True, blank=True, verbose_name='查验说明'
    )
    verified_at = models.DateTimeField(null=True, blank=True, verbose_name='查验时间')

    # S82：红字发票结构化关联 + 防重身份键
    is_red = models.BooleanField(default=False, verbose_name='是否红字发票')
    original_invoice = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='red_invoices',
        verbose_name='原蓝字发票',
    )
    sales_return = models.ForeignKey(
        'core.SalesReturn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoices',
        verbose_name='关联销售退货',
    )
    purchase_return = models.ForeignKey(
        'core.PurchaseReturn',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoices',
        verbose_name='关联采购退货',
    )
    # direction|code|no|seller_tax_no，空字段用 '-'；作废票清空以避免占坑
    identity_key = models.CharField(
        max_length=256, null=True, blank=True, db_index=True, verbose_name='税票防重键'
    )

    class Meta:
        db_table = 'erp_tax_invoice'
        ordering = ('-invoice_date', '-sys_create_datetime')
        verbose_name = '税务发票'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['invoice_no']),
            models.Index(fields=['direction', 'status']),
            models.Index(fields=['invoice_date']),
            models.Index(fields=['certify_period']),
            models.Index(fields=['match_status']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['identity_key'],
                condition=models.Q(is_deleted=False) & ~models.Q(identity_key='') & models.Q(identity_key__isnull=False),
                name='uniq_tax_invoice_identity_key_active',
            ),
        ]

    def __str__(self):
        return f'{self.invoice_no} ({self.get_direction_display()})'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'INV001')

    def normalize_status(self) -> str:
        if self.status == 'issued':
            return 'registered'
        return self.status


class TaxInvoiceItem(RootModel):
    invoice = models.ForeignKey(
        TaxInvoice, on_delete=models.CASCADE, related_name='items', verbose_name='发票'
    )
    goods_name = models.CharField(max_length=128, verbose_name='货物或应税劳务名称')
    goods = models.ForeignKey(
        'core.Goods',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tax_invoice_items',
        verbose_name='关联商品',
    )
    spec = models.CharField(max_length=64, null=True, blank=True, verbose_name='规格型号')
    unit_name = models.CharField(max_length=32, null=True, blank=True, verbose_name='单位')
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='数量')
    price = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单价')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='金额')
    tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='税率(%)')
    tax_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='税额')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_tax_invoice_item'
        ordering = ('sys_create_datetime',)
        verbose_name = '发票明细'
        verbose_name_plural = verbose_name


class TaxInvoiceAttachment(RootModel):
    """税务发票附件（扫描件 / PDF / 图片），file 存 FileManager.id"""

    invoice = models.ForeignKey(
        TaxInvoice,
        on_delete=models.CASCADE,
        related_name='attachments',
        verbose_name='发票',
    )
    file = models.CharField(max_length=36, verbose_name='文件ID', help_text='关联 FileManager.id')
    name = models.CharField(max_length=256, verbose_name='文件名称')
    file_ext = models.CharField(max_length=32, null=True, blank=True, verbose_name='扩展名')
    mime_type = models.CharField(max_length=128, null=True, blank=True, verbose_name='MIME')
    sort = models.IntegerField(default=0, verbose_name='排序')

    class Meta:
        db_table = 'erp_tax_invoice_attachment'
        ordering = ('sort', 'sys_create_datetime')
        verbose_name = '发票附件'
        verbose_name_plural = verbose_name
