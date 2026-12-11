# -*- coding: utf-8 -*-
"""云财务总账 Schema"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from ninja import Field, ModelSchema, Schema

from common.fu_schema import FuFilters
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    AccountingPeriod,
    AccountingProject,
    FixedAsset,
    JournalEntry,
    TaxEstimate,
    Voucher,
    VoucherEntry,
)


# ==================== 账套 ====================

class AccountBookFilters(FuFilters):
    name: Optional[str] = Field(None, q='name__icontains')
    status: Optional[str] = None
    is_default: Optional[bool] = None


class AccountBookSchemaIn(Schema):
    name: str
    company_name: Optional[str] = ''
    tax_no: Optional[str] = ''
    standard: str = 'small'
    taxpayer_type: str = 'general'
    industry: Optional[str] = ''
    start_year: Optional[int] = None
    start_month: int = 1
    base_currency: str = 'CNY'
    accountant: Optional[str] = ''
    require_approve: bool = True
    make_default: bool = False
    remark: Optional[str] = None


class AccountBookUpdateSchema(Schema):
    name: Optional[str] = None
    company_name: Optional[str] = None
    tax_no: Optional[str] = None
    taxpayer_type: Optional[str] = None
    industry: Optional[str] = None
    accountant: Optional[str] = None
    require_approve: Optional[bool] = None
    status: Optional[str] = None
    remark: Optional[str] = None


class AccountBookSchemaOut(ModelSchema):
    id: Optional[str] = None
    standard_display: Optional[str] = None
    taxpayer_type_display: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = AccountBook
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_standard_display(obj):
        return dict(AccountBook.STANDARD_CHOICES).get(obj.standard, obj.standard)

    @staticmethod
    def resolve_taxpayer_type_display(obj):
        return dict(AccountBook.TAXPAYER_CHOICES).get(obj.taxpayer_type, obj.taxpayer_type)

    @staticmethod
    def resolve_status_display(obj):
        return dict(AccountBook.STATUS_CHOICES).get(obj.status, obj.status)


# ==================== 科目 ====================

class AccountSubjectFilters(FuFilters):
    code: Optional[str] = Field(None, q='code__icontains')
    name: Optional[str] = Field(None, q='name__icontains')
    subject_type: Optional[str] = None
    is_enabled: Optional[bool] = None
    is_leaf: Optional[bool] = None


class AccountSubjectSchemaIn(Schema):
    code: str
    name: str
    subject_type: str
    balance_direction: str = 'debit'
    parent_id: Optional[str] = None
    is_leaf: bool = True
    is_enabled: bool = True
    aux_customer: bool = False
    aux_supplier: bool = False
    aux_dept: bool = False
    aux_employee: bool = False
    aux_project: bool = False
    aux_inventory: bool = False
    is_cash_journal: bool = False
    is_bank_journal: bool = False
    enable_qty: bool = False
    enable_fx: bool = False
    remark: Optional[str] = None


class AccountSubjectSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None
    parent_id: Optional[str] = None
    subject_type_display: Optional[str] = None
    balance_direction_display: Optional[str] = None

    class Meta:
        model = AccountSubject
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None

    @staticmethod
    def resolve_parent_id(obj):
        return str(obj.parent_id) if obj.parent_id else None

    @staticmethod
    def resolve_subject_type_display(obj):
        return dict(AccountSubject.TYPE_CHOICES).get(obj.subject_type, obj.subject_type)

    @staticmethod
    def resolve_balance_direction_display(obj):
        return dict(AccountSubject.DIRECTION_CHOICES).get(obj.balance_direction, obj.balance_direction)


# ==================== 凭证 ====================

class VoucherFilters(FuFilters):
    number: Optional[str] = None
    status: Optional[str] = None
    source_type: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class VoucherEntrySchemaIn(Schema):
    subject_id: str
    summary: Optional[str] = None
    debit_amount: Decimal = Decimal('0')
    credit_amount: Decimal = Decimal('0')
    quantity: Optional[Decimal] = None
    unit_price: Optional[Decimal] = None
    aux_customer_id: Optional[str] = None
    aux_customer_name: Optional[str] = None
    aux_supplier_id: Optional[str] = None
    aux_supplier_name: Optional[str] = None
    aux_dept_id: Optional[str] = None
    aux_dept_name: Optional[str] = None
    aux_employee_id: Optional[str] = None
    aux_employee_name: Optional[str] = None
    aux_project_id: Optional[str] = None
    aux_project_name: Optional[str] = None
    aux_inventory_id: Optional[str] = None
    aux_inventory_name: Optional[str] = None
    cash_flow_item: Optional[str] = None


class VoucherSchemaIn(Schema):
    number: Optional[str] = None
    voucher_word: str = '记'
    voucher_date: date
    summary: Optional[str] = None
    remark: Optional[str] = None
    attachment_count: int = 0
    auto_post: bool = False
    entries: List[VoucherEntrySchemaIn] = Field(..., min_length=2)


class VoucherEntrySchemaOut(ModelSchema):
    id: Optional[str] = None
    subject_id: Optional[str] = None
    subject_code: Optional[str] = Field(None, alias='subject.code')
    subject_name: Optional[str] = Field(None, alias='subject.name')

    class Meta:
        model = VoucherEntry
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_subject_id(obj):
        return str(obj.subject_id) if obj.subject_id else None


class VoucherSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None
    status_display: Optional[str] = None
    source_type_display: Optional[str] = None
    entries_count: Optional[int] = None

    class Meta:
        model = Voucher
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(Voucher.STATUS_CHOICES).get(obj.status, obj.status)

    @staticmethod
    def resolve_source_type_display(obj):
        return dict(Voucher.SOURCE_CHOICES).get(obj.source_type, obj.source_type)

    @staticmethod
    def resolve_entries_count(obj):
        return obj.entries.count()


class VoucherDetailSchema(VoucherSchemaOut):
    entries: List[VoucherEntrySchemaOut] = []


class VoucherAttachmentIn(Schema):
    file_id: str
    name: Optional[str] = None
    sort: int = 0


class VoucherAttachmentOut(Schema):
    id: str
    file_id: str
    name: str
    file_ext: Optional[str] = None
    mime_type: Optional[str] = None
    sort: int = 0


# ==================== 期间 ====================

class AccountingPeriodSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None
    period_key: Optional[str] = None
    status_display: Optional[str] = None
    voucher_count: Optional[int] = None
    month_debit: Optional[Decimal] = None
    month_credit: Optional[Decimal] = None

    class Meta:
        model = AccountingPeriod
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None

    @staticmethod
    def resolve_period_key(obj):
        return obj.period_key

    @staticmethod
    def resolve_status_display(obj):
        return dict(AccountingPeriod.STATUS_CHOICES).get(obj.status, obj.status)


class PeriodActionSchema(Schema):
    year: int
    month: int
    remark: Optional[str] = None


class OpeningBalanceRowSchema(Schema):
    subject_id: str
    opening_debit: Decimal = Decimal('0')
    opening_credit: Decimal = Decimal('0')
    # S113 审计#10：期初支持按辅助维拆行（与分录同一套维度键，
    # 底层 SubjectBalance/_balance_aux_keys 早已支持，只是入口没暴露）
    aux_customer_id: Optional[str] = None
    aux_supplier_id: Optional[str] = None
    aux_dept_id: Optional[str] = None
    aux_employee_id: Optional[str] = None
    aux_project_id: Optional[str] = None
    aux_inventory_id: Optional[str] = None


class OpeningBalanceSaveSchema(Schema):
    year: Optional[int] = None
    month: Optional[int] = None
    rows: List[OpeningBalanceRowSchema] = []
    # FIN-P0-04：借贷不平衡时是否强制保存（前端需二次确认）
    force: bool = False


class BankStatementSchemaIn(Schema):
    entry_date: date
    direction: str
    amount: Decimal
    summary: Optional[str] = ''
    counterparty: Optional[str] = ''
    bank_account_name: Optional[str] = ''
    remark: Optional[str] = None


class VoucherTemplateSchemaIn(Schema):
    name: str
    voucher_word: str = '记'
    summary: Optional[str] = ''
    entries: list = []


class FixedAssetChangeSchemaIn(Schema):
    asset_id: str
    change_type: str
    change_date: date
    amount: Decimal = Decimal('0')
    dept_name: Optional[str] = ''
    remark: Optional[str] = None


# ==================== 辅助核算项目 ====================

class AccountingProjectSchemaIn(Schema):
    code: str
    name: str
    is_enabled: bool = True
    remark: Optional[str] = None


class AccountingProjectSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None

    class Meta:
        model = AccountingProject
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None


# ==================== 日记账 ====================

class JournalEntrySchemaIn(Schema):
    journal_type: str
    entry_date: date
    direction: str
    amount: Decimal
    counterparty: Optional[str] = ''
    summary: Optional[str] = ''
    subject_id: Optional[str] = None
    bank_account_name: Optional[str] = ''
    remark: Optional[str] = None
    auto_voucher: bool = True


class JournalEntrySchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None
    subject_id: Optional[str] = None
    voucher_id: Optional[str] = None

    class Meta:
        model = JournalEntry
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None

    @staticmethod
    def resolve_subject_id(obj):
        return str(obj.subject_id) if obj.subject_id else None

    @staticmethod
    def resolve_voucher_id(obj):
        return str(obj.voucher_id) if obj.voucher_id else None


# ==================== 固定资产 / 税务 ====================

class FixedAssetSchemaIn(Schema):
    code: str
    name: str
    category: Optional[str] = ''
    entry_date: date
    original_value: Decimal
    residual_rate: Decimal = Decimal('5')
    useful_months: int = 60
    depr_method: str = 'straight_line'
    dept_name: Optional[str] = ''
    # FIN-P0-06：折旧入账费用科目，留空则按类别/部门关键字自动推断
    depr_expense_code: Optional[str] = ''
    remark: Optional[str] = None


class FixedAssetSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None

    class Meta:
        model = FixedAsset
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None


class ExpenseAllocationLineIn(Schema):
    target_id: str
    target_name: str = ''
    weight: Decimal = Decimal('1')


class ExpenseAllocationSchemaIn(Schema):
    subject_id: str
    dim: str = 'dept'
    method: str = 'ratio'
    total_amount: Decimal
    alloc_date: Optional[date] = None
    year: Optional[int] = None
    month: Optional[int] = None
    remark: Optional[str] = None
    lines: List[ExpenseAllocationLineIn] = Field(default_factory=list)


class TaxEstimateSchemaIn(Schema):
    tax_type: str
    year: int
    month: int
    input_amount: Decimal = Decimal('0')
    output_amount: Decimal = Decimal('0')
    tax_rate: Decimal = Decimal('0')
    remark: Optional[str] = None


class TaxEstimateSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None

    class Meta:
        model = TaxEstimate
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None
