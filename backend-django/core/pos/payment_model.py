# -*- coding: utf-8 -*-
"""POS 支付网关持久化模型（沙箱/真实通道共用）"""
import uuid

from django.db import models

from common.fu_model import RootModel


class PosGatewayPayment(RootModel):
    """支付网关单据（独立于 PosPayment 业务收款明细）"""

    CHANNEL_CHOICES = [
        ('wechat_pay', '微信支付'),
        ('alipay', '支付宝'),
        ('union_pay', '银联'),
        ('cash', '现金'),
        ('balance', '余额'),
    ]
    STATUS_CHOICES = [
        ('pending', '待支付'),
        ('processing', '处理中'),
        ('success', '成功'),
        ('failed', '失败'),
        ('cancelled', '已取消'),
        ('refunded', '已退款'),
    ]

    id = models.CharField(
        primary_key=True, max_length=36, default=uuid.uuid4, editable=False
    )
    payment_no = models.CharField(max_length=64, unique=True, verbose_name='支付单号')
    order_id = models.CharField(max_length=64, verbose_name='业务订单ID')
    order_no = models.CharField(max_length=64, verbose_name='业务订单号')
    pos_order = models.ForeignKey(
        'PosOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='gateway_payments',
        verbose_name='POS订单',
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='支付金额')
    refunded_amount = models.DecimalField(
        default=0, max_digits=12, decimal_places=2, verbose_name='已退金额'
    )
    channel = models.CharField(max_length=32, choices=CHANNEL_CHOICES, verbose_name='支付渠道')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', verbose_name='状态'
    )
    subject = models.CharField(max_length=256, null=True, blank=True, verbose_name='标题')
    transaction_id = models.CharField(
        max_length=128, null=True, blank=True, verbose_name='渠道交易号'
    )
    pay_url = models.CharField(max_length=512, null=True, blank=True, verbose_name='支付链接')
    qr_code = models.CharField(max_length=512, null=True, blank=True, verbose_name='支付二维码')
    pay_params = models.JSONField(default=dict, blank=True, verbose_name='支付参数')
    extra = models.JSONField(default=dict, blank=True, verbose_name='扩展')
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='支付时间')
    cancelled_at = models.DateTimeField(null=True, blank=True, verbose_name='取消时间')
    client_ip = models.CharField(max_length=64, null=True, blank=True, verbose_name='客户端IP')
    sandbox = models.BooleanField(default=True, verbose_name='沙箱模式')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'pos_gateway_payment'
        ordering = ('-sys_create_datetime',)
        verbose_name = 'POS网关支付单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['order_id']),
            models.Index(fields=['order_no']),
            models.Index(fields=['status', 'channel']),
        ]


class PosGatewayRefund(RootModel):
    """网关退款单"""

    STATUS_CHOICES = [
        ('pending', '处理中'),
        ('success', '成功'),
        ('failed', '失败'),
    ]

    id = models.CharField(
        primary_key=True, max_length=36, default=uuid.uuid4, editable=False
    )
    refund_no = models.CharField(max_length=64, unique=True, verbose_name='退款单号')
    payment = models.ForeignKey(
        PosGatewayPayment,
        on_delete=models.CASCADE,
        related_name='refunds',
        verbose_name='原支付单',
    )
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='退款金额')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='success', verbose_name='状态'
    )
    reason = models.CharField(max_length=256, null=True, blank=True, verbose_name='原因')
    refunded_at = models.DateTimeField(null=True, blank=True, verbose_name='退款时间')

    class Meta:
        db_table = 'pos_gateway_refund'
        ordering = ('-sys_create_datetime',)
        verbose_name = 'POS网关退款单'
        verbose_name_plural = verbose_name
