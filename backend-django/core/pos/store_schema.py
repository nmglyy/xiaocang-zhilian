#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Optional

from ninja import Field, ModelSchema
from pydantic import field_validator

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters

from .store_model import PosStore


class PosStoreFilters(FuFilters):
    """POS store filters."""

    code: Optional[str] = Field(None, q="code__contains", alias="code")
    name: Optional[str] = Field(None, q="name__contains", alias="name")
    is_active: Optional[bool] = Field(None, q="is_active", alias="is_active")
    phone: Optional[str] = Field(None, q="phone__contains", alias="phone")


class PosStoreSchemaIn(ModelSchema):
    """POS store input schema."""

    warehouse_id: Optional[str] = Field(None, alias="warehouse_id")
    cash_account_id: Optional[str] = Field(None, alias="cash_account_id")
    wechat_account_id: Optional[str] = Field(None, alias="wechat_account_id")
    alipay_account_id: Optional[str] = Field(None, alias="alipay_account_id")
    user_ids: Optional[List[str]] = Field([], alias="user_ids")

    class Meta:
        model = PosStore
        exclude = (
            *exclude_fields,
            "warehouse",
            "users",
            "cash_account",
            "wechat_account",
            "alipay_account",
        )

    @field_validator("recharge_suggested_amounts", check_fields=False)
    @classmethod
    def validate_recharge_suggested_amounts(cls, value):
        if value and not isinstance(value, list):
            raise ValueError("充值推荐金额必须是数组")
        return value

    @field_validator("recharge_bonus_rules", check_fields=False)
    @classmethod
    def validate_recharge_bonus_rules(cls, value):
        if value and not isinstance(value, list):
            raise ValueError("充值赠送规则必须是数组")
        return value


class PosStoreSchemaOut(ModelSchema):
    """POS store output schema."""

    warehouse_id: Optional[str] = None
    cash_account_id: Optional[str] = None
    wechat_account_id: Optional[str] = None
    alipay_account_id: Optional[str] = None
    user_ids: Optional[List[str]] = []
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    cash_account_name: Optional[str] = Field(None, alias="cash_account.name")
    wechat_account_name: Optional[str] = Field(None, alias="wechat_account.name")
    alipay_account_name: Optional[str] = Field(None, alias="alipay_account.name")

    class Meta:
        model = PosStore
        fields = "__all__"

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_cash_account_id(obj):
        return str(obj.cash_account_id) if obj.cash_account_id else None

    @staticmethod
    def resolve_wechat_account_id(obj):
        return str(obj.wechat_account_id) if obj.wechat_account_id else None

    @staticmethod
    def resolve_alipay_account_id(obj):
        return str(obj.alipay_account_id) if obj.alipay_account_id else None

    @staticmethod
    def resolve_user_ids(obj):
        return [str(user.id) for user in obj.users.all()]
