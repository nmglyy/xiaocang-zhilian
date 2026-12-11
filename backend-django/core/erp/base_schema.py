# -*- coding: utf-8 -*-
"""ERP base schemas."""

from typing import List, Optional

from ninja import Field, ModelSchema, Schema
from pydantic import field_validator

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters
from core.erp.base_model import Warehouse, Client, Supplier, BankAccount, Account, ChargeItem, TaxRate
from core.pos.pos_model import PosSystemConfig


class WarehouseFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__contains', alias='number')
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    manager_id: Optional[str] = Field(None, q='manager_id', alias='manager_id')
    is_active: Optional[bool] = Field(None, q='is_active', alias='is_active')


class WarehouseSchemaIn(ModelSchema):
    manager_id: Optional[str] = Field(None, alias='manager_id')

    class Meta:
        model = Warehouse
        exclude = (*exclude_fields, 'manager')

    @field_validator('phone', check_fields=False)
    @classmethod
    def validate_phone(cls, v):
        if v and not all(c.isdigit() or c in '-+() ' for c in v):
            raise ValueError('invalid phone format')
        return v


class WarehouseSchemaOut(ModelSchema):
    manager_id: Optional[str] = None
    manager_name: Optional[str] = Field(None, alias='manager.name')

    class Meta:
        model = Warehouse
        fields = '__all__'

    @staticmethod
    def resolve_manager_id(obj):
        return str(obj.manager_id) if obj.manager_id else None


class ClientFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__contains', alias='number')
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    level: Optional[str] = Field(None, q='level', alias='level')
    contact: Optional[str] = Field(None, q='contact__contains', alias='contact')
    is_active: Optional[bool] = Field(None, q='is_active', alias='is_active')


class ClientSchemaIn(ModelSchema):
    class Meta:
        model = Client
        exclude = exclude_fields

    @field_validator('phone', check_fields=False)
    @classmethod
    def validate_phone(cls, v):
        if v and not all(c.isdigit() or c in '-+() ' for c in v):
            raise ValueError('invalid phone format')
        return v


class ClientSchemaOut(ModelSchema):
    level_display: Optional[str] = None
    total_points: int = 0
    available_points: int = 0
    coupon_count: int = 0

    class Meta:
        model = Client
        fields = '__all__'

    @staticmethod
    def _resolve_pos_customer(obj):
        pos_customer = getattr(obj, 'pos_customer', None)
        if pos_customer is None:
            return None
        if hasattr(pos_customer, 'all'):
            return pos_customer.first()
        return pos_customer

    @staticmethod
    def _resolve_level_map():
        config = PosSystemConfig.get_solo()
        rules = config.level_points_rules if isinstance(config.level_points_rules, list) else []
        default_labels = {
            'normal': '普通会员',
            'silver': '银卡会员',
            'gold': '金卡会员',
            'platinum': '白金会员',
            'diamond': '钻石会员',
        }
        level_map = {}
        for item in rules:
            if not isinstance(item, dict):
                continue
            level = str(item.get('level') or '').strip()
            if not level:
                continue
            label = str(item.get('label') or '').strip()
            level_map[level] = label or default_labels.get(level, level)
        return level_map

    @staticmethod
    def resolve_level_display(obj):
        pos_customer = ClientSchemaOut._resolve_pos_customer(obj)
        level = getattr(pos_customer, 'level', None) or obj.level
        level_map = ClientSchemaOut._resolve_level_map()
        return level_map.get(level, level or 'UNKNOWN')

    @staticmethod
    def resolve_total_points(obj):
        pos_customer = ClientSchemaOut._resolve_pos_customer(obj)
        return getattr(pos_customer, 'total_points', 0) or 0

    @staticmethod
    def resolve_available_points(obj):
        pos_customer = ClientSchemaOut._resolve_pos_customer(obj)
        return getattr(pos_customer, 'available_points', 0) or 0

    @staticmethod
    def resolve_coupon_count(obj):
        if hasattr(obj, 'pos_coupons'):
            return obj.pos_coupons.filter(is_active=True).count()
        return 0


class SupplierFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__contains', alias='number')
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    contact: Optional[str] = Field(None, q='contact__contains', alias='contact')
    is_active: Optional[bool] = Field(None, q='is_active', alias='is_active')
    # S27 供应商协同筛选
    grade: Optional[str] = Field(None, q='grade', alias='grade')
    coop_status: Optional[str] = Field(None, q='coop_status', alias='coop_status')
    category: Optional[str] = Field(None, q='category__contains', alias='category')


class SupplierSchemaIn(ModelSchema):
    class Meta:
        model = Supplier
        exclude = (*exclude_fields,)

    @field_validator('phone', check_fields=False)
    @classmethod
    def validate_phone(cls, v):
        if v and not all(c.isdigit() or c in '-+() ' for c in v):
            raise ValueError('invalid phone format')
        return v


class SupplierSchemaOut(ModelSchema):
    bank_account_display: Optional[str] = None
    supplier_bank: Optional[List['BankAccountSchemaOut']] = None

    class Meta:
        model = Supplier
        fields = '__all__'

    @staticmethod
    def resolve_bank_account_display(obj):
        if obj.bank_account and obj.bank_name:
            return f'{obj.bank_name} - {obj.bank_account}'
        return obj.bank_account or ''


class BankAccountFilters(FuFilters):
    account: Optional[str] = Field(None, q='account__contains', alias='account')
    title: Optional[str] = Field(None, q='title__contains', alias='title')
    partner_id: Optional[str] = Field(None, q='partner_id', alias='partner_id')


class BankAccountSchemaIn(ModelSchema):
    partner_id: Optional[str] = Field(None, alias='partner_id')

    class Meta:
        model = BankAccount
        exclude = (*exclude_fields, 'partner')


class BankAccountSchemaOut(ModelSchema):
    partner_id: Optional[str] = None
    partner_name: Optional[str] = Field(None, alias='partner.name')

    class Meta:
        model = BankAccount
        fields = '__all__'

    @staticmethod
    def resolve_partner_id(obj):
        return str(obj.partner_id) if obj.partner_id else None


class AccountFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__contains', alias='number')
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    type: Optional[str] = Field(None, q='type', alias='type')
    is_active: Optional[bool] = Field(None, q='is_active', alias='is_active')


class AccountSchemaIn(ModelSchema):
    class Meta:
        model = Account
        exclude = exclude_fields

    @field_validator('type', check_fields=False)
    @classmethod
    def validate_type(cls, v):
        valid_types = ['cash', 'alipay', 'wechat', 'bank_account', 'other']
        if v and v not in valid_types:
            raise ValueError(f'account type must be one of: {", ".join(valid_types)}')
        return v


class AccountSchemaOut(ModelSchema):
    type_display: Optional[str] = None
    has_balance_display: Optional[str] = None

    class Meta:
        model = Account
        fields = '__all__'

    @staticmethod
    def resolve_type_display(obj):
        type_map = dict(Account.TYPE_CHOICES)
        return type_map.get(obj.type, 'UNKNOWN')

    @staticmethod
    def resolve_has_balance_display(obj):
        return '有余额' if obj.has_balance else '无余额'


class ChargeItemFilters(FuFilters):
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    type: Optional[str] = Field(None, q='type', alias='type')


class ChargeItemSchemaIn(ModelSchema):
    class Meta:
        model = ChargeItem
        exclude = exclude_fields

    @field_validator('type', check_fields=False)
    @classmethod
    def validate_type(cls, v):
        valid_types = ['income', 'expenditure']
        if v and v not in valid_types:
            raise ValueError(f'charge item type must be one of: {", ".join(valid_types)}')
        return v


class ChargeItemSchemaOut(ModelSchema):
    type_display: Optional[str] = None

    class Meta:
        model = ChargeItem
        fields = '__all__'

    @staticmethod
    def resolve_type_display(obj):
        type_map = dict(ChargeItem.Type_CHOICES)
        return type_map.get(obj.type, 'UNKNOWN')


class TaxRateFilters(FuFilters):
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    is_active: Optional[bool] = Field(None, q='is_active', alias='is_active')


class TaxRateSchemaIn(ModelSchema):
    class Meta:
        model = TaxRate
        exclude = exclude_fields

    @field_validator('rate', check_fields=False)
    @classmethod
    def validate_rate(cls, v):
        if v is not None and v < 0:
            raise ValueError('税率不能为负数')
        return v


class TaxRateSchemaOut(ModelSchema):
    class Meta:
        model = TaxRate
        fields = '__all__'


class NumberSchemaOut(Schema):
    number: str = Field(..., description='generated number')


