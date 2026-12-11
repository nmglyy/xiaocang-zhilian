#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""POS models."""

import uuid
from decimal import Decimal

from django.db import models

from common.fu_model import RootModel
from .pos_constants import *


class PosCart(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text="POS cart id")

    user = models.ForeignKey(
        to='core.User',
        on_delete=models.CASCADE,
        related_name='pos_carts',
        verbose_name='Cashier',
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.CASCADE,
        related_name='pos_cart_items',
        verbose_name='Goods',
    )
    quantity = models.DecimalField(default=1, max_digits=14, decimal_places=4, verbose_name='Quantity')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Unit price')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Total amount')
    discount_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='Discount rate (%)')
    discount_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Discount amount')
    price_overridden = models.BooleanField(default=False, verbose_name='Manual price override')
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_cart_items',
        verbose_name='Client',
    )
    coupon = models.ForeignKey(
        to='PosCoupon',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cart_items',
        verbose_name='Coupon',
    )
    points_used = models.IntegerField(default=0, verbose_name='Points used')

    class Meta:
        db_table = 'pos_cart'
        verbose_name = 'POS Cart'
        verbose_name_plural = verbose_name

    def calculate_total(self):
        subtotal = self.unit_price * Decimal(str(self.quantity or 0))
        discount_amount = subtotal * (Decimal(str(self.discount_rate or 0)) / Decimal('100'))
        self.discount_amount = discount_amount
        self.total_amount = subtotal - discount_amount
        return self.total_amount


class PosOrder(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS order id')

    number = models.CharField(max_length=64, verbose_name='Order number', unique=True)
    order_type = models.CharField(
        max_length=32,
        choices=ORDER_TYPE_CHOICES,
        default='retail',
        verbose_name='Order type',
    )
    order_status = models.CharField(
        max_length=32,
        choices=ORDER_STATUS_CHOICES,
        default='draft',
        verbose_name='Order status',
    )
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_orders',
        verbose_name='Client',
    )
    cashier = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_orders',
        verbose_name='Cashier',
    )
    store = models.ForeignKey(
        to='PosStore',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
        verbose_name='Store',
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_orders',
        verbose_name='Warehouse',
    )
    client_request_id = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
        db_index=True,
        verbose_name='Client request id',
        help_text='Idempotency key from POS client',
    )
    order_date = models.DateTimeField(verbose_name='Order date')
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Total amount')
    received_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Received amount')
    discount_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Discount amount')
    points_deducted = models.IntegerField(default=0, verbose_name='Points deducted')
    points_earned = models.IntegerField(default=0, verbose_name='Points earned')
    remark = models.TextField(null=True, blank=True, verbose_name='Remark')
    coupon = models.ForeignKey(
        to='PosCoupon',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_orders',
        verbose_name='Coupon',
    )

    class Meta:
        db_table = 'pos_order'
        verbose_name = 'POS Order'
        verbose_name_plural = verbose_name
        ordering = ('-order_date', '-sys_create_datetime')

    @classmethod
    def get_number(cls):
        from datetime import datetime

        now = datetime.now()
        date_str = now.strftime('%Y%m%d')
        last_order = cls.objects.filter(number__startswith=f'POS{date_str}').order_by('-sys_create_datetime').first()
        if last_order:
            suffix = last_order.number.split(date_str)[-1].lstrip('0') or '0'
            next_num = int(suffix) + 1
        else:
            next_num = 1
        return f'POS{date_str}{next_num:04d}'


class PosOrderItem(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS order item id')

    pos_order = models.ForeignKey(
        to='PosOrder',
        on_delete=models.CASCADE,
        related_name='items',
        verbose_name='POS order',
    )
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.SET_NULL,
        null=True,
        related_name='pos_order_items',
        verbose_name='Goods',
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='Quantity')
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Unit price')
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Total amount')
    discount_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='Discount rate (%)')
    discount_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Discount amount')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_order_item'
        verbose_name = 'POS Order Item'
        verbose_name_plural = verbose_name


class PosPayment(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS payment id')

    pos_order = models.ForeignKey(
        to='PosOrder',
        on_delete=models.CASCADE,
        related_name='payments',
        verbose_name='POS order',
    )
    payment_method = models.CharField(
        max_length=32,
        choices=PAYMENT_METHOD_CHOICES,
        verbose_name='Payment method',
    )
    payment_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Payment amount')
    transaction_id = models.CharField(max_length=128, null=True, blank=True, verbose_name='Transaction id')
    payment_status = models.CharField(
        max_length=32,
        choices=PAYMENT_STATUS_CHOICES,
        default='completed',
        verbose_name='Payment status',
    )
    payment_time = models.DateTimeField(verbose_name='Payment time')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_payment'
        verbose_name = 'POS Payment'
        verbose_name_plural = verbose_name
        ordering = ('-payment_time',)


class PosCustomer(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS customer id')

    client = models.OneToOneField(
        to='core.Client',
        on_delete=models.CASCADE,
        related_name='pos_customer',
        verbose_name='ERP client',
    )
    level = models.CharField(
        max_length=32,
        choices=CUSTOMER_LEVEL_CHOICES,
        default='normal',
        verbose_name='Customer level',
    )
    total_consumption = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Total consumption')
    total_orders = models.IntegerField(default=0, verbose_name='Total orders')
    total_points = models.IntegerField(default=0, verbose_name='Total points')
    available_points = models.IntegerField(default=0, verbose_name='Available points')
    balance = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Stored balance')
    last_purchase_date = models.DateTimeField(null=True, blank=True, verbose_name='Last purchase date')
    birthday = models.DateField(null=True, blank=True, verbose_name='Birthday')
    member_since = models.DateField(null=True, blank=True, verbose_name='Member since')

    class Meta:
        db_table = 'pos_customer'
        verbose_name = 'POS Customer'
        verbose_name_plural = verbose_name


class PosBalanceRecord(RootModel):
    """Member stored-value ledger."""

    CHANGE_TYPE_CHOICES = [
        ('recharge', '充值'),
        ('consume', '消费'),
        ('refund', '退款退回'),
        ('adjust', '调整'),
        ('bonus', '充值赠送'),
    ]

    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.CASCADE,
        related_name='pos_balance_records',
        verbose_name='Client',
    )
    change_type = models.CharField(max_length=32, choices=CHANGE_TYPE_CHOICES, verbose_name='Change type')
    change_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Change amount')
    balance_before = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Balance before')
    balance_after = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Balance after')
    reference_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='Reference no')
    order = models.ForeignKey(
        to='PosOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='balance_records',
        verbose_name='POS order',
    )
    operator = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_balance_records',
        verbose_name='Operator',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_balance_record'
        verbose_name = 'POS Balance Record'
        verbose_name_plural = verbose_name
        ordering = ('-sys_create_datetime',)


def default_pos_level_points_rules():
    return [
        {'level': 'normal', 'label': '普通会员', 'ratio': 1},
        {'level': 'silver', 'label': '银卡会员', 'ratio': 1},
        {'level': 'gold', 'label': '金卡会员', 'ratio': 1},
        {'level': 'platinum', 'label': '白金会员', 'ratio': 1},
        {'level': 'diamond', 'label': '钻石会员', 'ratio': 1},
    ]


class PosSystemConfig(RootModel):
    code = models.CharField(max_length=32, unique=True, default='default', verbose_name='Config code')
    name = models.CharField(max_length=128, default='POS Default Config', verbose_name='Config name')
    enable_member_discount = models.BooleanField(default=True, verbose_name='Enable member discount')
    enable_coupon = models.BooleanField(default=True, verbose_name='Enable coupon')
    enable_points = models.BooleanField(default=True, verbose_name='Enable points')
    enable_refund = models.BooleanField(default=True, verbose_name='Enable refund')
    default_tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='Default tax rate')
    enable_inventory_check = models.BooleanField(default=True, verbose_name='Enable inventory check')
    amount_per_point = models.DecimalField(default=1, max_digits=12, decimal_places=2, verbose_name='Amount per point')
    deduction_amount_per_point = models.DecimalField(default=1, max_digits=12, decimal_places=2, verbose_name='Deduction amount per point')
    points_rounding_rule = models.CharField(max_length=16, default='floor', verbose_name='Points rounding rule')
    enable_level_points_ratio = models.BooleanField(default=False, verbose_name='Enable level points ratio')
    level_points_rules = models.JSONField(default=default_pos_level_points_rules, blank=True, verbose_name='Level points rules')
    require_auth_price_change = models.BooleanField(default=True, verbose_name='Require auth for price change')
    price_change_auth_min_diff = models.DecimalField(
        default=0.01, max_digits=12, decimal_places=2, verbose_name='Min price diff requiring auth'
    )
    require_auth_large_refund = models.BooleanField(default=True, verbose_name='Require auth for large refund')
    large_refund_auth_amount = models.DecimalField(
        default=100, max_digits=12, decimal_places=2, verbose_name='Large refund auth threshold'
    )
    walk_in_client = models.ForeignKey(
        to='core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_walk_in_configs',
        verbose_name='Walk-in client',
    )

    class Meta:
        db_table = 'pos_system_config'
        verbose_name = 'POS System Config'
        verbose_name_plural = verbose_name

    @classmethod
    def get_solo(cls):
        config, _ = cls.objects.get_or_create(code='default')
        return config

    @classmethod
    def ensure_walk_in_client(cls):
        """Ensure a system walk-in (散客) client exists and is linked on POS config."""
        from core.erp.base_model import Client

        config = cls.get_solo()
        if config.walk_in_client_id:
            client = Client.objects.filter(id=config.walk_in_client_id, is_deleted=False).first()
            if client:
                return client

        client = (
            Client.objects.filter(is_deleted=False, number='WALKIN').first()
            or Client.objects.filter(is_deleted=False, name='散客').first()
        )
        if not client:
            client = Client.objects.create(
                number='WALKIN',
                name='散客',
                level='normal',
                remark='POS walk-in default client',
                is_active=True,
            )
        if config.walk_in_client_id != client.id:
            config.walk_in_client_id = client.id
            config.save(update_fields=['walk_in_client_id', 'sys_update_datetime'])
        return client


class PosCoupon(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS coupon id')

    name = models.CharField(max_length=128, verbose_name='Coupon name')
    coupon_type = models.CharField(max_length=32, choices=COUPON_TYPE_CHOICES, verbose_name='Coupon type')
    discount_value = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Discount value')
    min_amount = models.DecimalField(default=0, max_digits=10, decimal_places=2, verbose_name='Minimum amount')
    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='pos_coupons',
        verbose_name='Client',
    )
    start_date = models.DateTimeField(verbose_name='Start date')
    end_date = models.DateTimeField(verbose_name='End date')
    usage_count = models.IntegerField(default=0, verbose_name='Usage count')
    max_usage = models.IntegerField(default=1, verbose_name='Max usage')
    is_active = models.BooleanField(default=True, verbose_name='Is active')

    class Meta:
        db_table = 'pos_coupon'
        verbose_name = 'POS Coupon'
        verbose_name_plural = verbose_name

    def is_valid(self):
        from django.utils import timezone as dj_timezone

        now = dj_timezone.now()
        start = self.start_date
        end = self.end_date
        if start is None or end is None:
            return False

        def _as_now_tz(value):
            if value is None:
                return None
            if dj_timezone.is_aware(now) and dj_timezone.is_naive(value):
                return dj_timezone.make_aware(value, dj_timezone.get_current_timezone())
            if dj_timezone.is_naive(now) and dj_timezone.is_aware(value):
                return dj_timezone.make_naive(value, dj_timezone.get_current_timezone())
            return value

        start = _as_now_tz(start)
        end = _as_now_tz(end)
        return bool(self.is_active) and start <= now <= end and int(self.usage_count or 0) < int(self.max_usage or 1)


class PosPointsRecord(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS points record id')

    client = models.ForeignKey(
        to='core.Client',
        on_delete=models.CASCADE,
        related_name='points_records',
        verbose_name='Client',
    )
    pos_order = models.ForeignKey(
        to='PosOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='points_records',
        verbose_name='Related order',
    )
    record_type = models.CharField(max_length=32, choices=POINTS_RECORD_TYPE_CHOICES, verbose_name='Record type')
    points_change = models.IntegerField(verbose_name='Points change')
    points_before = models.IntegerField(verbose_name='Points before')
    points_after = models.IntegerField(verbose_name='Points after')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_points_record'
        verbose_name = 'POS Points Record'
        verbose_name_plural = verbose_name
        ordering = ('-sys_create_datetime',)


class PosRefund(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS refund id')

    pos_order = models.ForeignKey(
        to='PosOrder',
        on_delete=models.CASCADE,
        related_name='refunds',
        verbose_name='Original order',
    )
    refund_number = models.CharField(max_length=64, verbose_name='Refund number', unique=True)
    refund_reason = models.CharField(max_length=512, verbose_name='Refund reason')
    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Refund amount')
    refund_status = models.CharField(
        max_length=32,
        choices=REFUND_STATUS_CHOICES,
        default='pending',
        verbose_name='Refund status',
    )
    refund_time = models.DateTimeField(verbose_name='Refund time')
    refunded_by = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='pos_refunds',
        verbose_name='Refunded by',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_refund'
        verbose_name = 'POS Refund'
        verbose_name_plural = verbose_name

    @classmethod
    def get_refund_number(cls):
        from datetime import datetime

        now = datetime.now()
        date_str = now.strftime('%Y%m%d')
        last_refund = cls.objects.filter(refund_number__startswith=f'RF{date_str}').order_by('-sys_create_datetime').first()
        if last_refund:
            suffix = last_refund.refund_number.split(date_str)[-1].lstrip('0') or '0'
            next_num = int(suffix) + 1
        else:
            next_num = 1
        return f'RF{date_str}{next_num:04d}'


class PosCheckoutRecord(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS checkout record id')

    cashier = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        related_name='checkout_records',
        verbose_name='Cashier',
    )
    start_time = models.DateTimeField(verbose_name='Start time')
    end_time = models.DateTimeField(null=True, blank=True, verbose_name='End time')
    opening_cash = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Opening cash')
    closing_cash = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Closing cash')
    total_revenue = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Total revenue')
    total_orders = models.IntegerField(default=0, verbose_name='Total orders')
    cash_revenue = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Cash revenue')
    non_cash_revenue = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Non-cash revenue')
    expected_cash = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Expected cash')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_checkout_record'
        verbose_name = 'POS Checkout Record'
        verbose_name_plural = verbose_name


class PosInventoryLog(RootModel):
    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False, help_text='POS inventory log id')

    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.CASCADE,
        related_name='pos_inventory_logs',
        verbose_name='Goods',
    )
    warehouse = models.ForeignKey(
        to='core.Warehouse',
        on_delete=models.CASCADE,
        related_name='pos_inventory_logs',
        verbose_name='Warehouse',
    )
    pos_order = models.ForeignKey(
        to='PosOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='inventory_logs',
        verbose_name='POS order',
    )
    change_type = models.CharField(max_length=32, choices=INVENTORY_CHANGE_TYPE_CHOICES, verbose_name='Change type')
    quantity_before = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='Quantity before')
    quantity_change = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='Quantity change')
    quantity_after = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='Quantity after')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_inventory_log'
        verbose_name = 'POS Inventory Log'
        verbose_name_plural = verbose_name
        ordering = ('-sys_create_datetime',)


class PosAuthLog(RootModel):
    """Secondary authorization audit for sensitive POS actions."""

    ACTION_CHOICES = [
        ('price_change', '改价'),
        ('large_refund', '大额退款'),
        ('verify', '授权校验'),
    ]

    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    action = models.CharField(max_length=32, choices=ACTION_CHOICES, verbose_name='Action')
    operator = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_auth_operations',
        verbose_name='Operator',
    )
    authorizer = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_auth_approvals',
        verbose_name='Authorizer',
    )
    reference_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='Reference no')
    amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Amount')
    detail = models.JSONField(default=dict, blank=True, verbose_name='Detail')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_auth_log'
        verbose_name = 'POS Auth Log'
        verbose_name_plural = verbose_name
        ordering = ('-sys_create_datetime',)


class PosGrouponWriteOff(RootModel):
    """第三方团购券核销流水（美团/抖音等）。"""

    CHANNEL_CHOICES = [
        ('meituan', '美团'),
        ('douyin', '抖音'),
        ('internal', '系统订单'),
    ]
    STATUS_CHOICES = [
        ('prepared', '已验券准备'),
        ('success', '已核销'),
        ('failed', '失败'),
        ('cancelled', '已撤销'),
    ]

    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    channel = models.CharField(max_length=32, choices=CHANNEL_CHOICES, default='meituan', verbose_name='Channel')
    status = models.CharField(max_length=32, choices=STATUS_CHOICES, default='prepared', verbose_name='Status')
    coupon_code = models.CharField(max_length=64, verbose_name='Coupon code', db_index=True)
    deal_id = models.CharField(max_length=64, null=True, blank=True, verbose_name='Deal id')
    deal_title = models.CharField(max_length=256, null=True, blank=True, verbose_name='Deal title')
    deal_value = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Deal value')
    buy_price = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='Buy price')
    consume_num = models.IntegerField(default=1, verbose_name='Consume num')
    idempotent = models.CharField(max_length=64, null=True, blank=True, unique=True, verbose_name='Idempotent key')
    poi_id = models.CharField(max_length=64, null=True, blank=True, verbose_name='Poi id')
    sandbox = models.BooleanField(default=False, verbose_name='Sandbox')
    operator = models.ForeignKey(
        to='core.User',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pos_groupon_writeoffs',
        verbose_name='Operator',
    )
    store = models.ForeignKey(
        to='PosStore',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='groupon_writeoffs',
        verbose_name='Store',
    )
    raw_prepare = models.JSONField(default=dict, blank=True, verbose_name='Prepare raw')
    raw_consume = models.JSONField(default=dict, blank=True, verbose_name='Consume raw')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='Remark')
    verified_at = models.DateTimeField(null=True, blank=True, verbose_name='Verified at')
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='groupon_writeoffs',
        verbose_name='Mapped goods',
    )
    goods_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='Goods name snapshot')
    goods_qty = models.DecimalField(default=1, max_digits=14, decimal_places=4, verbose_name='Goods qty')
    pos_order = models.ForeignKey(
        to='PosOrder',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='groupon_writeoffs',
        verbose_name='POS order',
    )
    stock_synced = models.BooleanField(default=False, verbose_name='Stock synced')

    class Meta:
        db_table = 'pos_groupon_writeoff'
        verbose_name = 'POS Groupon WriteOff'
        verbose_name_plural = verbose_name
        ordering = ('-sys_create_datetime',)
        indexes = [
            models.Index(fields=['channel', 'status']),
            models.Index(fields=['coupon_code', 'channel']),
        ]


class PosGrouponDealMap(RootModel):
    """平台团购套餐 ↔ 本系统商品映射。"""

    CHANNEL_CHOICES = [
        ('meituan', '美团'),
        ('douyin', '抖音'),
    ]

    channel = models.CharField(max_length=32, choices=CHANNEL_CHOICES, verbose_name='Channel', db_index=True)
    deal_id = models.CharField(max_length=64, verbose_name='Platform deal/sku id', db_index=True)
    deal_title = models.CharField(max_length=256, null=True, blank=True, verbose_name='Platform deal title')
    goods = models.ForeignKey(
        to='core.Goods',
        on_delete=models.PROTECT,
        related_name='groupon_deal_maps',
        verbose_name='Goods',
    )
    quantity = models.DecimalField(default=1, max_digits=14, decimal_places=4, verbose_name='Quantity per coupon')
    is_active = models.BooleanField(default=True, verbose_name='Active')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='Remark')

    class Meta:
        db_table = 'pos_groupon_deal_map'
        verbose_name = 'POS Groupon Deal Map'
        verbose_name_plural = verbose_name
        ordering = ('channel', 'deal_id')
        constraints = [
            models.UniqueConstraint(fields=['channel', 'deal_id'], name='uniq_groupon_channel_deal'),
        ]
