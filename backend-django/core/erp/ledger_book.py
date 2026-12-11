# -*- coding: utf-8 -*-
"""账套上下文：默认账套、请求解析、切换。"""
from __future__ import annotations

from datetime import date
from typing import Any, Optional

from django.db import connection, transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ledger_model import AccountBook

ACCOUNT_BOOK_HEADER = 'HTTP_X_ACCOUNT_BOOK_ID'

# 套餐功能默认值（Plan.features 可覆盖）
DEFAULT_FINANCE_FEATURES: dict[str, Any] = {
    'max_account_books': 3,
    'invoice': True,
    'inventory_sync': True,
    'fixed_asset': True,
    'tax_estimate': True,
}


def get_plan_features() -> dict[str, Any]:
    """读取当前租户套餐 features，合并默认值。"""
    feats = dict(DEFAULT_FINANCE_FEATURES)
    try:
        from saas.models import Client

        schema = getattr(connection, 'schema_name', None)
        if not schema or schema == 'public':
            return feats
        client = Client.objects.filter(schema_name=schema).first()
        if not client:
            return feats
        sub = (
            client.subscriptions.filter(status__in=['trial', 'active'])
            .select_related('plan')
            .order_by('-created_at')
            .first()
        )
        if sub and sub.plan and isinstance(sub.plan.features, dict):
            feats.update(sub.plan.features or {})
    except Exception:
        pass
    return feats


def assert_finance_feature(key: str, label: str = ''):
    feats = get_plan_features()
    if not feats.get(key, False):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'当前套餐未开通{label or key}功能，请升级套餐',
        )


def ensure_default_book(
    *,
    name: str = '默认账套',
    company_name: str = '',
    standard: str = 'small',
    start_year: Optional[int] = None,
    start_month: int = 1,
) -> AccountBook:
    """确保租户内存在默认账套；已有则返回默认或首个启用账套。"""
    book = AccountBook.objects.filter(is_default=True, status='active', is_deleted=False).first()
    if book:
        return book
    book = AccountBook.objects.filter(status='active', is_deleted=False).order_by('sys_create_datetime').first()
    if book:
        if not book.is_default:
            AccountBook.objects.filter(is_default=True).update(is_default=False)
            book.is_default = True
            book.save(update_fields=['is_default', 'sys_update_datetime'])
        return book

    today = date.today()
    book = AccountBook.objects.create(
        name=name,
        company_name=company_name or name,
        standard=standard,
        start_year=start_year or today.year,
        start_month=start_month or today.month,
        is_default=True,
        status='active',
        require_approve=True,
    )
    return book


def get_book_by_id(book_id: Optional[str], user=None) -> AccountBook:
    if not book_id:
        book = ensure_default_book()
        _assert_book_access(book, user)
        return book
    book = AccountBook.objects.filter(id=book_id, is_deleted=False).first()
    if not book:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '账套不存在', status_code=404)
    if book.status != 'active':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '账套已停用')
    _assert_book_access(book, user)
    return book


def _assert_book_access(book: AccountBook, user) -> None:
    """S121/审计#35：账套成员校验。

    规则：superuser 恒放行；账套**未配置任何成员**时视为未配置态放行
    （升级零破坏，存量租户不受影响）；一旦配置了成员即强制——
    非成员用户访问该账套 → 403。
    """
    if user is None:
        return
    if getattr(user, 'is_superuser', False):
        return
    from core.erp.ledger_model import BookMember

    if not BookMember.objects.filter(book=book, is_deleted=False).exists():
        return
    if not BookMember.objects.filter(book=book, user=user, is_deleted=False).exists():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '无该账套访问权限：请联系管理员将您加入账套成员',
            status_code=403,
        )


def resolve_book_from_request(request=None, book_id: Optional[str] = None) -> AccountBook:
    """优先显式 book_id，其次请求头 X-Account-Book-Id，否则默认账套。"""
    user = None
    if request is not None:
        user = getattr(request, 'auth', None) or getattr(request, 'user', None)
    if book_id:
        return get_book_by_id(book_id, user=user)
    header_id = None
    if request is not None:
        meta = getattr(request, 'META', {}) or {}
        header_id = meta.get(ACCOUNT_BOOK_HEADER) or meta.get('HTTP_X_ACCOUNT_BOOK_ID')
        if not header_id:
            header_id = request.headers.get('X-Account-Book-Id') if hasattr(request, 'headers') else None
    return get_book_by_id(header_id, user=user)


@transaction.atomic
def set_default_book(book_id: str) -> AccountBook:
    book = get_book_by_id(book_id)
    AccountBook.objects.filter(is_default=True).exclude(id=book.id).update(is_default=False)
    book.is_default = True
    book.status = 'active'
    book.save(update_fields=['is_default', 'status', 'sys_update_datetime'])
    return book


@transaction.atomic
def create_account_book(
    *,
    name: str,
    company_name: str = '',
    tax_no: str = '',
    standard: str = 'small',
    taxpayer_type: str = 'general',
    industry: str = '',
    start_year: Optional[int] = None,
    start_month: int = 1,
    base_currency: str = 'CNY',
    accountant: str = '',
    require_approve: bool = True,
    make_default: bool = False,
    seed_subjects: bool = True,
    creator=None,
) -> AccountBook:
    today = date.today()
    is_first = not AccountBook.objects.filter(is_deleted=False).exists()
    if make_default or is_first:
        AccountBook.objects.filter(is_default=True).update(is_default=False)

    book = AccountBook(
        name=name,
        company_name=company_name or name,
        tax_no=tax_no or '',
        standard=standard or 'small',
        taxpayer_type=taxpayer_type or 'general',
        industry=industry or '',
        start_year=start_year or today.year,
        start_month=start_month or 1,
        base_currency=base_currency or 'CNY',
        accountant=accountant or '',
        require_approve=require_approve,
        is_default=make_default or is_first,
        status='active',
    )
    if creator is not None:
        book.sys_creator = creator
    book.save()

    if seed_subjects:
        from core.erp.ledger_service import ensure_default_subjects

        ensure_default_subjects(book=book)
        from core.erp.ledger_reports import ensure_default_report_maps

        ensure_default_report_maps(book=book)

    return book
