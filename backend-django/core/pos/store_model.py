#!/usr/bin/env python
# -*- coding: utf-8 -*-

import uuid

from django.db import models

from common.fu_model import RootModel


class PosStore(RootModel):
    """POS store configuration."""

    id = models.CharField(primary_key=True, max_length=36, default=uuid.uuid4, editable=False)
    code = models.CharField(max_length=32, unique=True, verbose_name="门店编码")
    name = models.CharField(max_length=128, verbose_name="门店名称")
    logo = models.CharField(max_length=512, null=True, blank=True, verbose_name="门店 Logo")
    phone = models.CharField(max_length=32, null=True, blank=True, verbose_name="联系电话")
    address = models.CharField(max_length=256, null=True, blank=True, verbose_name="地址")
    currency = models.CharField(max_length=16, default="CNY", verbose_name="币种")
    is_active = models.BooleanField(default=True, verbose_name="启用状态")

    warehouse = models.ForeignKey(
        to="core.Warehouse",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pos_stores",
        verbose_name="关联仓库",
    )
    users = models.ManyToManyField(
        to="core.User",
        blank=True,
        related_name="pos_stores",
        verbose_name="关联用户",
    )

    cash_account = models.ForeignKey(
        to="core.Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pos_store_cash_accounts",
        verbose_name="默认现金账户",
    )
    wechat_account = models.ForeignKey(
        to="core.Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pos_store_wechat_accounts",
        verbose_name="默认微信账户",
    )
    alipay_account = models.ForeignKey(
        to="core.Account",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pos_store_alipay_accounts",
        verbose_name="默认支付宝账户",
    )

    recharge_enabled = models.BooleanField(default=True, verbose_name="允许充值")
    recharge_min_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name="充值最小金额")
    recharge_suggested_amounts = models.JSONField(default=list, blank=True, verbose_name="充值推荐金额")
    recharge_bonus_rules = models.JSONField(default=list, blank=True, verbose_name="充值赠送规则")

    class Meta:
        db_table = "pos_store"
        verbose_name = "POS门店"
        verbose_name_plural = verbose_name
        ordering = ("name", "-sys_create_datetime")
