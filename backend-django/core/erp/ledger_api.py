# -*- coding: utf-8 -*-
"""云财务总账 API（账套隔离）"""
from datetime import date, timedelta
from decimal import Decimal
from typing import List, Optional

from django.db import transaction
from django.db.models import Count, Sum as DjSum
from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_crud import delete, retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.ledger_book import (
    assert_finance_feature,
    create_account_book,
    get_plan_features,
    resolve_book_from_request,
    set_default_book,
)
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    AccountingPeriod,
    AccountingProject,
    FixedAsset,
    JournalEntry,
    TaxEstimate,
    Voucher,
)
from core.erp.ledger_reports import (
    aux_ledger,
    balance_sheet,
    cash_flow_statement,
    dimension_profit_statement,
    ensure_default_report_maps,
    general_ledger,
    income_statement,
    subsidiary_ledger,
)
from core.erp.ledger_schema import (
    AccountBookFilters,
    AccountBookSchemaIn,
    AccountBookSchemaOut,
    AccountBookUpdateSchema,
    AccountSubjectFilters,
    AccountSubjectSchemaIn,
    AccountSubjectSchemaOut,
    AccountingPeriodSchemaOut,
    AccountingProjectSchemaIn,
    AccountingProjectSchemaOut,
    ExpenseAllocationSchemaIn,
    FixedAssetSchemaIn,
    FixedAssetSchemaOut,
    BankStatementSchemaIn,
    FixedAssetChangeSchemaIn,
    JournalEntrySchemaIn,
    JournalEntrySchemaOut,
    OpeningBalanceSaveSchema,
    PeriodActionSchema,
    TaxEstimateSchemaIn,
    TaxEstimateSchemaOut,
    VoucherAttachmentIn,
    VoucherAttachmentOut,
    VoucherDetailSchema,
    VoucherFilters,
    VoucherSchemaIn,
    VoucherSchemaOut,
    VoucherTemplateSchemaIn,
)
from core.erp.finance_audit_service import record as audit
from core.erp.ledger_service import (
    SUBJ_ADMIN_EXPENSE,
    SUBJ_BANK,
    SUBJ_CASH,
    SUBJ_MANUFACTURE_COST,
    SUBJ_SELLING_EXPENSE,
    _entry,
    approve_voucher,
    close_period,
    close_profit_and_loss,
    create_red_reversal,
    create_voucher,
    ensure_default_subjects,
    ensure_year_periods,
    find_active_auto_voucher,
    get_subject,
    list_opening_balances,
    post_voucher,
    reopen_period,
    save_opening_balances,
    subject_balance_sheet,
    subject_trial_balance,
    unapprove_voucher,
    unpost_voucher,
    update_draft_voucher,
    void_voucher,
)
from core.erp.money_utils import to_money

router = Router()


def _operator(request) -> str:
    auth = getattr(request, 'auth', None)
    if not auth:
        return ''
    return getattr(auth, 'username', None) or getattr(auth, 'name', '') or ''


def _book(request, book_id: Optional[str] = None) -> AccountBook:
    return resolve_book_from_request(request, book_id=book_id)


# ==================== 账套 ====================

@router.get('/ledger/books', response=List[AccountBookSchemaOut], summary='账套列表')
def list_books(request, filters: AccountBookFilters = Query(...)):
    # 确保至少有默认账套
    from core.erp.ledger_book import ensure_default_book

    ensure_default_book()
    qs = AccountBook.objects.filter(is_deleted=False)
    if filters.name:
        qs = qs.filter(name__icontains=filters.name)
    if filters.status is not None:
        qs = qs.filter(status=filters.status)
    if filters.is_default is not None:
        qs = qs.filter(is_default=filters.is_default)
    return qs.order_by('-is_default', 'sys_create_datetime')


@router.post('/ledger/books', response=AccountBookSchemaOut, summary='新建账套')
def create_book(request, data: AccountBookSchemaIn):
    feats = get_plan_features()
    max_books = int(feats.get('max_account_books') or 3)
    active_count = AccountBook.objects.filter(is_deleted=False, status='active').count()
    if active_count >= max_books:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'账套数量已达上限 {max_books}，请升级套餐或停用闲置账套',
        )

    return create_account_book(
        name=data.name,
        company_name=data.company_name or '',
        tax_no=data.tax_no or '',
        standard=data.standard,
        taxpayer_type=data.taxpayer_type,
        industry=data.industry or '',
        start_year=data.start_year,
        start_month=data.start_month,
        base_currency=data.base_currency,
        accountant=data.accountant or '',
        require_approve=data.require_approve,
        make_default=data.make_default,
        seed_subjects=True,
        creator=request.auth,
    )


@router.get('/ledger/books/current', response=AccountBookSchemaOut, summary='当前账套')
def current_book(request):
    return _book(request)


@router.put('/ledger/books/{book_id}', response=AccountBookSchemaOut, summary='更新账套')
def update_book(request, book_id: str, data: AccountBookUpdateSchema):
    book = get_object_or_404(AccountBook, id=book_id, is_deleted=False)
    payload = data.dict(exclude_unset=True)
    for key, value in payload.items():
        setattr(book, key, value)
    book.save()
    return book


@router.post('/ledger/books/{book_id}/set-default', response=AccountBookSchemaOut, summary='设为默认账套')
def api_set_default_book(request, book_id: str):
    return set_default_book(book_id)


# ==================== 账套成员授权（S121/审计#35） ====================

def _require_superuser_for_members(request):
    user = getattr(request, 'auth', None)
    if not user or not getattr(user, 'is_superuser', False):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅管理员可管理账套成员', status_code=403)


@router.get('/ledger/books/{book_id}/members', summary='账套成员列表')
def list_book_members(request, book_id: str):
    _require_superuser_for_members(request)
    from core.erp.ledger_model import BookMember

    rows = BookMember.objects.filter(book_id=book_id, is_deleted=False).select_related('user')
    return [
        {
            'id': str(m.id), 'user_id': str(m.user_id),
            'username': getattr(m.user, 'username', ''),
            'nickname': getattr(m.user, 'nickname', '') or '',
            'role': m.role,
        }
        for m in rows
    ]


@router.post('/ledger/books/{book_id}/members', summary='添加账套成员')
def add_book_member(request, book_id: str, payload: dict):
    _require_superuser_for_members(request)
    from core.erp.ledger_model import BookMember
    from core.user.user_model import User

    user_id = str(payload.get('user_id') or '')
    role = payload.get('role') or 'write'
    if role not in {'read', 'write'}:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '角色仅支持 read/write')
    user = User.objects.filter(id=user_id, is_deleted=False).first()
    if not user:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '用户不存在', status_code=404)
    book = AccountBook.objects.filter(id=book_id, is_deleted=False).first()
    if not book:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '账套不存在', status_code=404)
    member, created = BookMember.objects.get_or_create(
        book=book, user=user,
        defaults=dict(role=role, sys_creator_id=request.auth.id),
    )
    if not created and member.role != role:
        member.role = role
        member.save(update_fields=['role', 'sys_update_datetime'])
    return {'id': str(member.id), 'user_id': str(user.id), 'role': member.role}


@router.delete('/ledger/books/{book_id}/members/{user_id}', summary='移除账套成员')
def remove_book_member(request, book_id: str, user_id: str):
    _require_superuser_for_members(request)
    from core.erp.ledger_model import BookMember

    deleted = BookMember.objects.filter(
        book_id=book_id, user_id=user_id, is_deleted=False
    ).update(is_deleted=True)
    if not deleted:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '成员不存在', status_code=404)
    return {'removed': True}


# ==================== 会计科目 ====================

@router.post('/ledger/subjects/seed', summary='初始化预置会计科目')
def seed_subjects(request):
    book = _book(request)
    created = ensure_default_subjects(book=book)
    ensure_default_report_maps(book=book)
    return response_success(f'预置科目完成，新建 {created} 个')


@router.get('/ledger/subjects', response=List[AccountSubjectSchemaOut], summary='会计科目列表')
@paginate(MyPagination)
def list_subjects(request, filters: AccountSubjectFilters = Query(...)):
    book = _book(request)
    ensure_default_subjects(book=book)
    qs = retrieve(request, AccountSubject, filters)
    return qs.filter(book=book)


@router.get('/ledger/subjects/all', response=List[AccountSubjectSchemaOut], summary='全部启用科目')
def list_all_subjects(request, only_leaf: bool = True):
    book = _book(request)
    ensure_default_subjects(book=book)
    qs = AccountSubject.objects.filter(book=book, is_enabled=True)
    if only_leaf:
        qs = qs.filter(is_leaf=True)
    return qs.order_by('code')


@router.post('/ledger/subjects', response=AccountSubjectSchemaOut, summary='创建会计科目')
def create_subject(request, data: AccountSubjectSchemaIn):
    book = _book(request)
    if AccountSubject.objects.filter(book=book, code=data.code).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'科目编码已存在: {data.code}')
    payload = data.dict()
    parent_id = payload.pop('parent_id', None)
    from core.erp.ledger_service import _subject_level

    subject = AccountSubject(book=book, level=_subject_level(data.code), **payload)
    if parent_id:
        parent = get_object_or_404(AccountSubject, id=parent_id, book=book)
        subject.parent = parent
        subject.level = parent.level + 1
        if parent.is_leaf:
            parent.is_leaf = False
            parent.save(update_fields=['is_leaf', 'sys_update_datetime'])
    subject.sys_creator = request.auth
    subject.save()
    return subject


@router.put('/ledger/subjects/{subject_id}', response=AccountSubjectSchemaOut, summary='更新会计科目')
def update_subject(request, subject_id: str, data: AccountSubjectSchemaIn):
    book = _book(request)
    subject = get_object_or_404(AccountSubject, id=subject_id, book=book)
    if subject.is_system and data.code != subject.code:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '系统预置科目编码不可修改')
    if AccountSubject.objects.filter(book=book, code=data.code).exclude(id=subject_id).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'科目编码已存在: {data.code}')
    payload = data.dict()
    parent_id = payload.pop('parent_id', None)
    for key, value in payload.items():
        setattr(subject, key, value)
    subject.parent_id = parent_id
    from core.erp.ledger_service import _subject_level

    subject.level = _subject_level(subject.code)
    subject.save()
    return subject


@router.delete('/ledger/subjects/{subject_id}', response=AccountSubjectSchemaOut, summary='删除会计科目')
def delete_subject(request, subject_id: str):
    book = _book(request)
    subject = get_object_or_404(AccountSubject, id=subject_id, book=book)
    if subject.is_system:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '系统预置科目不可删除')
    if subject.voucher_entries.exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '科目已有凭证分录，不可删除')
    return delete(subject_id, AccountSubject)


# ==================== 记账凭证 ====================

@router.get('/ledger/vouchers', response=List[VoucherSchemaOut], summary='凭证列表')
@paginate(MyPagination)
def list_vouchers(request, filters: VoucherFilters = Query(...)):
    book = _book(request)
    queryset = Voucher.objects.filter(book=book)
    if filters.number:
        queryset = queryset.filter(number__icontains=filters.number)
    if filters.status:
        queryset = queryset.filter(status=filters.status)
    if filters.source_type:
        queryset = queryset.filter(source_type=filters.source_type)
    if filters.start_date:
        queryset = queryset.filter(voucher_date__gte=filters.start_date)
    if filters.end_date:
        queryset = queryset.filter(voucher_date__lte=filters.end_date)
    return queryset


@router.get('/ledger/vouchers/number/next', summary='获取下一凭证号')
def next_voucher_number_api(request, voucher_date: Optional[date] = None, voucher_word: str = '记'):
    book = _book(request)
    from core.erp.ledger_service import next_voucher_number

    return {
        'number': next_voucher_number(
            book=book, voucher_date=voucher_date or date.today(), voucher_word=voucher_word
        )
    }


@router.get('/ledger/vouchers/{voucher_id}', response=VoucherDetailSchema, summary='凭证详情')
def get_voucher(request, voucher_id: str):
    book = _book(request)
    return get_object_or_404(
        Voucher.objects.prefetch_related('entries__subject'),
        id=voucher_id,
        book=book,
    )


@router.post('/ledger/vouchers', response=VoucherDetailSchema, summary='手工创建凭证')
def create_manual_voucher(request, data: VoucherSchemaIn):
    book = _book(request)
    with transaction.atomic():
        entries = []
        for item in data.entries:
            subject = get_object_or_404(
                AccountSubject, id=item.subject_id, book=book, is_enabled=True
            )
            row = {
                'subject': subject,
                'debit_amount': to_money(item.debit_amount),
                'credit_amount': to_money(item.credit_amount),
                'summary': item.summary,
                'aux_customer_id': item.aux_customer_id,
                'aux_customer_name': item.aux_customer_name,
                'aux_supplier_id': item.aux_supplier_id,
                'aux_supplier_name': item.aux_supplier_name,
                'aux_dept_id': item.aux_dept_id,
                'aux_dept_name': item.aux_dept_name,
                'aux_employee_id': item.aux_employee_id,
                'aux_employee_name': item.aux_employee_name,
                'aux_project_id': item.aux_project_id,
                'aux_project_name': item.aux_project_name,
                'aux_inventory_id': item.aux_inventory_id,
                'aux_inventory_name': item.aux_inventory_name,
                'cash_flow_item': item.cash_flow_item,
                'quantity': item.quantity,
                'unit_price': item.unit_price,
            }
            entries.append(row)

        status = 'posted' if data.auto_post and not book.require_approve else 'draft'
        voucher = create_voucher(
            voucher_date=data.voucher_date,
            summary=data.summary or '手工凭证',
            entries=entries,
            source_type='manual',
            status=status,
            number=data.number,
            remark=data.remark or '',
            creator=request.auth,
            book=book,
            voucher_word=data.voucher_word or '记',
            attachment_count=data.attachment_count or 0,
            request=request,
            auto_post=bool(data.auto_post),
        )
    return Voucher.objects.prefetch_related('entries__subject').get(id=voucher.id)


@router.post('/ledger/vouchers/{voucher_id}/approve', response=VoucherDetailSchema, summary='审核凭证')
def api_approve_voucher(request, voucher_id: str):
    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    return approve_voucher(voucher, operator=_operator(request), request=request)


@router.post('/ledger/vouchers/{voucher_id}/unapprove', response=VoucherDetailSchema, summary='反审核')
def api_unapprove_voucher(request, voucher_id: str):
    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    return unapprove_voucher(voucher, request=request)


@router.post('/ledger/vouchers/{voucher_id}/post', response=VoucherDetailSchema, summary='记账')
def api_post_voucher(request, voucher_id: str):
    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    return post_voucher(voucher, operator=_operator(request), request=request)


@router.post('/ledger/vouchers/{voucher_id}/unpost', response=VoucherDetailSchema, summary='反记账')
def api_unpost_voucher(request, voucher_id: str):
    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    return unpost_voucher(voucher, operator=_operator(request), request=request)


@router.put('/ledger/vouchers/{voucher_id}', response=VoucherDetailSchema, summary='修改草稿凭证')
def api_update_voucher(request, voucher_id: str, data: VoucherSchemaIn):
    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    entries = []
    for item in data.entries:
        subject = get_object_or_404(AccountSubject, id=item.subject_id, book=book, is_enabled=True)
        entries.append({
            'subject': subject,
            'debit_amount': to_money(item.debit_amount),
            'credit_amount': to_money(item.credit_amount),
            'summary': item.summary,
            'aux_customer_id': item.aux_customer_id,
            'aux_customer_name': item.aux_customer_name,
            'aux_supplier_id': item.aux_supplier_id,
            'aux_supplier_name': item.aux_supplier_name,
            'aux_dept_id': item.aux_dept_id,
            'aux_dept_name': item.aux_dept_name,
            'aux_employee_id': item.aux_employee_id,
            'aux_employee_name': item.aux_employee_name,
            'aux_project_id': item.aux_project_id,
            'aux_project_name': item.aux_project_name,
            'aux_inventory_id': item.aux_inventory_id,
            'aux_inventory_name': item.aux_inventory_name,
            'cash_flow_item': item.cash_flow_item,
            'quantity': item.quantity,
            'unit_price': item.unit_price,
        })
    update_draft_voucher(
        voucher,
        voucher_date=data.voucher_date,
        summary=data.summary or '手工凭证',
        entries=entries,
        remark=data.remark or '',
        voucher_word=data.voucher_word or '记',
        number=data.number,
        attachment_count=data.attachment_count or 0,
        request=request,
    )
    return Voucher.objects.prefetch_related('entries__subject').get(id=voucher.id)


@router.post('/ledger/vouchers/{voucher_id}/void', summary='作废凭证')
def void_manual_voucher(request, voucher_id: str):
    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    void_voucher(voucher, remark='手工作废', request=request)
    return response_success(f'凭证 {voucher.number} 已作废')


@router.post('/ledger/vouchers/{voucher_id}/red-reverse', response=VoucherDetailSchema, summary='红字冲销')
def api_red_reverse(request, voucher_id: str):
    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    rev = create_red_reversal(voucher, creator=request.auth, request=request)
    return Voucher.objects.prefetch_related('entries__subject').get(id=rev.id)


@router.get('/ledger/trial-balance', summary='试算平衡表')
def trial_balance(request, as_of_date: Optional[date] = None):
    book = _book(request)
    rows = subject_trial_balance(as_of_date, book=book)
    total_debit = sum((r['debit_amount'] for r in rows), to_money(0))
    total_credit = sum((r['credit_amount'] for r in rows), to_money(0))
    return {
        'as_of_date': as_of_date or date.today(),
        'rows': rows,
        'total_debit': total_debit,
        'total_credit': total_credit,
        'balanced': total_debit == total_credit,
    }


# ==================== 会计期间 / 结账 ====================

@router.get('/ledger/periods', response=List[AccountingPeriodSchemaOut], summary='会计期间列表')
def list_periods(request, year: Optional[int] = None):
    book = _book(request)
    target_year = year or date.today().year
    periods = ensure_year_periods(target_year, book=book)
    result = []
    for period in periods:
        stats = Voucher.objects.filter(
            book=book,
            voucher_date__year=period.year,
            voucher_date__month=period.month,
            status='posted',
        ).aggregate(
            voucher_count=Count('id'),
            month_debit=DjSum('total_debit'),
            month_credit=DjSum('total_credit'),
        )
        period.voucher_count = stats['voucher_count'] or 0
        period.month_debit = to_money(stats['month_debit'] or 0)
        period.month_credit = to_money(stats['month_credit'] or 0)
        result.append(period)
    return result


@router.get('/ledger/periods/check', summary='结账检查')
def period_close_check(request, year: int, month: int):
    book = _book(request)
    period = AccountingPeriod.objects.filter(book=book, year=year, month=month).first()
    checks = []
    unposted = Voucher.objects.filter(
        book=book, voucher_date__year=year, voucher_date__month=month, status__in=['draft', 'approved']
    ).count()
    checks.append({
        'code': 'unposted',
        'level': 'error' if unposted else 'ok',
        'message': f'未记账凭证 {unposted} 张' if unposted else '无未记账凭证',
        'count': unposted,
    })
    pl_closed = bool(period and period.pl_closed)
    checks.append({
        'code': 'pl_closed',
        'level': 'error' if not pl_closed else 'ok',
        'message': '已结转损益' if pl_closed else '尚未结转损益',
    })
    from core.erp.ledger_model import VoucherEntry

    month_agg = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__year=year,
        voucher__voucher_date__month=month,
    ).aggregate(d=DjSum('debit_amount'), c=DjSum('credit_amount'))
    d = to_money(month_agg['d'] or 0)
    c = to_money(month_agg['c'] or 0)
    checks.append({
        'code': 'balanced',
        'level': 'error' if d != c else 'ok',
        'message': f'本月借贷 {"平衡" if d == c else f"不平衡 借{d}/贷{c}"}',
    })
    from core.erp.ledger_gap import enhanced_period_checks

    checks.extend(enhanced_period_checks(book, year, month))
    blocking = any(c['level'] == 'error' for c in checks)
    return {'year': year, 'month': month, 'blocking': blocking, 'checks': checks}


@router.post('/ledger/periods/pl-close', summary='结转损益')
def api_pl_close(request, data: PeriodActionSchema):
    book = _book(request)
    voucher = close_profit_and_loss(
        data.year, data.month, book=book, creator=request.auth, request=request
    )
    if voucher is None:
        return response_success(f'{data.year}-{data.month:02d} 损益结转完成（无发生额）')
    return response_success(f'已生成损益结转凭证 {voucher.number}')


@router.post('/ledger/periods/close', response=AccountingPeriodSchemaOut, summary='结账')
def close_accounting_period(request, data: PeriodActionSchema):
    book = _book(request)
    return close_period(
        data.year,
        data.month,
        operator=_operator(request),
        remark=data.remark or '',
        book=book,
        request=request,
    )


@router.post('/ledger/periods/reopen', response=AccountingPeriodSchemaOut, summary='反结账')
def reopen_accounting_period(request, data: PeriodActionSchema):
    book = _book(request)
    return reopen_period(
        data.year,
        data.month,
        operator=_operator(request),
        remark=data.remark or '',
        book=book,
        request=request,
    )


# ==================== 账簿与报表 ====================

@router.get('/ledger/reports/general-ledger', summary='总账')
def api_general_ledger(
    request, year: Optional[int] = None, month: Optional[int] = None, subject_id: Optional[str] = None
):
    book = _book(request)
    return {'rows': general_ledger(book=book, year=year, month=month, subject_id=subject_id)}


@router.get('/ledger/reports/subsidiary-ledger', summary='明细账')
def api_subsidiary_ledger(
    request,
    subject_id: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    book = _book(request)
    return subsidiary_ledger(
        book=book, subject_id=subject_id, start_date=start_date, end_date=end_date
    )


@router.get('/ledger/reports/balance-sheet', summary='资产负债表')
def api_balance_sheet(request, as_of: Optional[date] = None):
    book = _book(request)
    return balance_sheet(book=book, as_of=as_of)


@router.get('/ledger/reports/income-statement', summary='利润表')
def api_income_statement(request, year: Optional[int] = None, month: Optional[int] = None):
    book = _book(request)
    return income_statement(book=book, year=year, month=month)


@router.get('/ledger/reports/cash-flow', summary='现金流量表')
def api_cash_flow(request, year: Optional[int] = None, month: Optional[int] = None):
    book = _book(request)
    return cash_flow_statement(book=book, year=year, month=month)


@router.get('/ledger/reports/subject-balance', summary='科目余额表')
def api_subject_balance(request, year: Optional[int] = None, month: Optional[int] = None):
    book = _book(request)
    rows = subject_balance_sheet(book=book, year=year, month=month)
    return {'year': year, 'month': month, 'rows': rows}


@router.get('/ledger/reports/aux-ledger', summary='辅助核算余额表')
def api_aux_ledger(
    request,
    aux_type: str = 'customer',
    year: Optional[int] = None,
    month: Optional[int] = None,
):
    book = _book(request)
    return {'rows': aux_ledger(book=book, aux_type=aux_type, year=year, month=month)}


@router.get('/ledger/reports/dimension-profit', summary='部门/项目损益表')
def api_dimension_profit(
    request,
    dim: str = 'project',
    year: Optional[int] = None,
    month: Optional[int] = None,
):
    """
    用友/金蝶风格责任核算损益：
    dim=project 项目利润表；dim=dept 部门利润表。
    打开时顺带同步损益类科目的部门/项目辅助开关。
    """
    book = _book(request)
    ensure_default_subjects(book=book)
    return dimension_profit_statement(book=book, dim=dim or 'project', year=year, month=month)


@router.post('/ledger/reports/seed-maps', summary='刷新标准报表行映射')
def api_seed_report_maps(request):
    book = _book(request)
    n = ensure_default_report_maps(book=book, force_refresh=True)
    return response_success(f'已刷新报表映射，新建 {n} 行')


# ==================== 期初余额 ====================

@router.get('/ledger/opening-balances', summary='期初余额')
def api_list_opening(request, year: Optional[int] = None, month: Optional[int] = None):
    book = _book(request)
    rows = list_opening_balances(book=book, year=year, month=month)
    total_debit = sum((r['opening_debit'] for r in rows), to_money(0))
    total_credit = sum((r['opening_credit'] for r in rows), to_money(0))
    return {
        'rows': rows,
        'total_debit': total_debit,
        'total_credit': total_credit,
        'balanced': total_debit == total_credit,
    }


@router.post('/ledger/opening-balances', summary='保存期初余额')
def api_save_opening(request, data: OpeningBalanceSaveSchema):
    book = _book(request)
    rows = [r.dict() for r in data.rows]
    return save_opening_balances(
        rows,
        book=book,
        year=data.year,
        month=data.month,
        force=data.force,
        request=request,
    )


@router.get('/ledger/export/subject-balance', summary='导出科目余额表')
def api_export_subject_balance(request, year: Optional[int] = None, month: Optional[int] = None):
    from core.erp.ledger_gap import export_rows_excel

    book = _book(request)
    rows = subject_balance_sheet(book=book, year=year, month=month)
    url = export_rows_excel(rows)
    return {'file_url': url}


@router.get('/ledger/export/vouchers', summary='导出凭证列表')
def api_export_vouchers(request, year: Optional[int] = None, month: Optional[int] = None):
    from core.erp.ledger_gap import export_rows_excel

    book = _book(request)
    today = date.today()
    year = year or today.year
    month = month or today.month
    qs = Voucher.objects.filter(
        book=book, voucher_date__year=year, voucher_date__month=month
    ).exclude(status='void')
    rows = [
        {
            '凭证号': v.number,
            '日期': str(v.voucher_date),
            '摘要': v.summary or '',
            '状态': v.status,
            '借方': float(v.total_debit),
            '贷方': float(v.total_credit),
            '来源': v.source_type,
        }
        for v in qs
    ]
    return {'file_url': export_rows_excel(rows)}


# ==================== 辅助核算项目 ====================

@router.get('/ledger/projects', response=List[AccountingProjectSchemaOut], summary='核算项目列表')
def list_projects(request):
    book = _book(request)
    return AccountingProject.objects.filter(book=book, is_deleted=False).order_by('code')


@router.post('/ledger/projects', response=AccountingProjectSchemaOut, summary='新建核算项目')
def create_project(request, data: AccountingProjectSchemaIn):
    book = _book(request)
    if AccountingProject.objects.filter(book=book, code=data.code).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'项目编码已存在: {data.code}')
    obj = AccountingProject(book=book, **data.dict())
    obj.sys_creator = request.auth
    obj.save()
    return obj


# ==================== 费用分摊（部门/项目） ====================

@router.get('/ledger/expense-allocations/unallocated', summary='查询未分配费用发生额')
def api_unallocated_expense(
    request,
    subject_id: str,
    dim: str = 'dept',
    year: Optional[int] = None,
    month: Optional[int] = None,
):
    from core.erp.expense_alloc_service import unallocated_expense_amount

    today = date.today()
    return unallocated_expense_amount(
        book=_book(request),
        subject_id=subject_id,
        dim=dim or 'dept',
        year=year or today.year,
        month=month or today.month,
    )


@router.get('/ledger/expense-allocations', summary='费用分摊单列表')
def api_list_expense_allocations(
    request, year: Optional[int] = None, month: Optional[int] = None
):
    from core.erp.expense_alloc_service import allocation_to_dict
    from core.erp.ledger_model import ExpenseAllocation

    book = _book(request)
    qs = ExpenseAllocation.objects.filter(book=book, is_deleted=False).select_related(
        'subject', 'voucher'
    )
    if year:
        qs = qs.filter(year=year)
    if month:
        qs = qs.filter(month=month)
    return [allocation_to_dict(a) for a in qs[:200]]


@router.post('/ledger/expense-allocations', summary='新建费用分摊单')
def api_create_expense_allocation(request, data: ExpenseAllocationSchemaIn):
    from core.erp.expense_alloc_service import allocation_to_dict, create_allocation

    alloc = create_allocation(
        book=_book(request),
        subject_id=data.subject_id,
        dim=data.dim or 'dept',
        method=data.method or 'ratio',
        total_amount=data.total_amount,
        lines=[x.dict() for x in (data.lines or [])],
        alloc_date=data.alloc_date,
        year=data.year,
        month=data.month,
        remark=data.remark or '',
        creator=request.auth,
    )
    return allocation_to_dict(alloc)


@router.post('/ledger/expense-allocations/{alloc_id}/post', summary='分摊单生成凭证')
def api_post_expense_allocation(request, alloc_id: str):
    from core.erp.expense_alloc_service import allocation_to_dict, post_allocation
    from core.erp.ledger_model import ExpenseAllocation

    book = _book(request)
    alloc = get_object_or_404(
        ExpenseAllocation.objects.select_related('subject', 'voucher'),
        id=alloc_id,
        book=book,
    )
    alloc = post_allocation(alloc, operator=request.auth, request=request)
    return allocation_to_dict(alloc)


@router.post('/ledger/expense-allocations/{alloc_id}/void', summary='作废费用分摊单')
def api_void_expense_allocation(request, alloc_id: str):
    from core.erp.expense_alloc_service import allocation_to_dict, void_allocation
    from core.erp.ledger_model import ExpenseAllocation

    book = _book(request)
    alloc = get_object_or_404(ExpenseAllocation, id=alloc_id, book=book)
    alloc = void_allocation(alloc, operator=request.auth, request=request)
    return allocation_to_dict(alloc)


# ==================== 日记账 ====================

@router.get('/ledger/journals', response=List[JournalEntrySchemaOut], summary='日记账列表')
@paginate(MyPagination)
def list_journals(request, journal_type: Optional[str] = None):
    book = _book(request)
    qs = JournalEntry.objects.filter(book=book, is_deleted=False)
    if journal_type:
        qs = qs.filter(journal_type=journal_type)
    return qs


@router.post('/ledger/journals', response=JournalEntrySchemaOut, summary='登记日记账')
def create_journal(request, data: JournalEntrySchemaIn):
    book = _book(request)
    subject = None
    if data.subject_id:
        subject = get_object_or_404(AccountSubject, id=data.subject_id, book=book)

    with transaction.atomic():
        entry = JournalEntry(
            book=book,
            journal_type=data.journal_type,
            entry_date=data.entry_date,
            direction=data.direction,
            amount=to_money(data.amount),
            counterparty=data.counterparty or '',
            summary=data.summary or '',
            subject=subject,
            bank_account_name=data.bank_account_name or '',
            remark=data.remark,
        )
        entry.sys_creator = request.auth
        entry.save()

        if data.auto_voucher:
            cash_code = SUBJ_CASH if data.journal_type == 'cash' else SUBJ_BANK
            cash_subj = get_subject(cash_code, book=book)
            amount = to_money(data.amount)
            summary = data.summary or f'{"现金" if data.journal_type == "cash" else "银行"}日记账'
            if data.direction == 'in':
                # 借现金/银行 贷对方科目（无对方则贷其他收入）
                other = subject or get_subject('5051', book=book)
                entries = [
                    _entry(cash_subj, debit=amount, summary=summary),
                    _entry(other, credit=amount, summary=summary),
                ]
            else:
                other = subject or get_subject('5602', book=book)
                entries = [
                    _entry(other, debit=amount, summary=summary),
                    _entry(cash_subj, credit=amount, summary=summary),
                ]
            voucher = create_voucher(
                voucher_date=data.entry_date,
                summary=summary,
                entries=entries,
                source_type='cash_journal' if data.journal_type == 'cash' else 'bank_journal',
                source_id=str(entry.id),
                status='posted',
                book=book,
                creator=request.auth,
                voucher_word='收' if data.direction == 'in' else '付',
                auto_post=True,
            )
            entry.voucher = voucher
            entry.save(update_fields=['voucher', 'sys_update_datetime'])
    return entry


# ==================== 固定资产 ====================

@router.get('/ledger/fixed-assets', response=List[FixedAssetSchemaOut], summary='固定资产列表')
@paginate(MyPagination)
def list_fixed_assets(request):
    book = _book(request)
    return FixedAsset.objects.filter(book=book, is_deleted=False)


@router.post('/ledger/fixed-assets', response=FixedAssetSchemaOut, summary='新增固定资产')
def create_fixed_asset(request, data: FixedAssetSchemaIn):
    assert_finance_feature('fixed_asset', '固定资产')
    book = _book(request)
    if FixedAsset.objects.filter(book=book, code=data.code).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'资产编码已存在: {data.code}')
    obj = FixedAsset(book=book, **data.dict())
    obj.sys_creator = request.auth
    obj.save()
    return obj


_PROD_DEPR_KEYWORDS = ('生产', '车间', '制造', '工厂', '加工')
_SELL_DEPR_KEYWORDS = ('销售', '市场', '门店', '营业', '电商')


def _month_end(year: int, month: int) -> date:
    """当月最后一天。"""
    if month == 12:
        return date(year, 12, 31)
    return date(year, month + 1, 1) - timedelta(days=1)


def _resolve_depr_expense_code(asset: FixedAsset) -> str:
    """
    折旧费用科目：优先取资产卡片上的显式配置（FIN-P0-06 新增字段），
    否则按「资产类别 + 使用部门」关键字推断：制造费用 / 销售费用 / 管理费用。
    """
    explicit = (asset.depr_expense_code or '').strip()
    if explicit:
        return explicit
    text = f'{asset.category or ""}{asset.dept_name or ""}'
    if any(k in text for k in _PROD_DEPR_KEYWORDS):
        return SUBJ_MANUFACTURE_COST
    if any(k in text for k in _SELL_DEPR_KEYWORDS):
        return SUBJ_SELLING_EXPENSE
    return SUBJ_ADMIN_EXPENSE


@router.post('/ledger/fixed-assets/depreciate', summary='计提本月折旧')
def depreciate_fixed_assets(request, year: Optional[int] = None, month: Optional[int] = None):
    """
    计提本月折旧（FIN-P0-06）。
    - 幂等：同一账套同一期间只允许一次，重复调用直接拦截
    - 事务：资产累计折旧更新 + 凭证生成原子化，并对资产行加锁防并发
    - 分摊：按资产卡片配置的费用科目（或类别/部门关键字）分别入账，不再一律挤入管理费用
    - 日期：凭证日期取当月最后一天
    """
    assert_finance_feature('fixed_asset', '固定资产')
    book = _book(request)
    today = date.today()
    year = year or today.year
    month = month or today.month
    source_id = f'{book.id}:{year}-{month:02d}'

    existed = find_active_auto_voucher(
        source_type='fixed_asset_depr', source_id=source_id, book=book
    )
    if existed:
        raise_business_error(
            ErrorCode.ERP_DEPRECIATION_DONE,
            f'{year}-{month:02d} 折旧已计提（凭证 {existed.number}），如需重算请先作废该凭证',
            data={'voucher_id': str(existed.id), 'voucher_number': existed.number},
        )

    with transaction.atomic():
        assets = list(
            FixedAsset.objects.select_for_update().filter(
                book=book, status='in_use', is_deleted=False
            )
        )
        # 按「费用科目 + 使用部门」拆分借方分录，便于按部门查看折旧
        by_bucket: dict[tuple[str, str], Decimal] = {}
        by_subject: dict[str, Decimal] = {}
        total_depr = Decimal('0')
        for asset in assets:
            residual = to_money(asset.original_value) * to_money(asset.residual_rate) / Decimal('100')
            depreciable = to_money(asset.original_value) - residual
            if asset.useful_months <= 0:
                continue
            monthly = to_money(depreciable / Decimal(asset.useful_months))
            remaining = depreciable - to_money(asset.accumulated_depr)
            if remaining <= 0:
                continue
            amt = min(monthly, remaining)
            asset.accumulated_depr = to_money(asset.accumulated_depr) + amt
            asset.save(update_fields=['accumulated_depr', 'sys_update_datetime'])
            code = _resolve_depr_expense_code(asset)
            dept = (asset.dept_name or '').strip()
            key = (code, dept)
            by_bucket[key] = to_money(by_bucket.get(key, Decimal('0')) + amt)
            by_subject[code] = to_money(by_subject.get(code, Decimal('0')) + amt)
            total_depr += amt

        if total_depr <= 0:
            return response_success('本月无需计提折旧')

        depr_subj = AccountSubject.objects.filter(book=book, code='1602', is_enabled=True).first()
        if not depr_subj:
            depr_subj = AccountSubject.objects.create(
                book=book,
                code='1602',
                name='累计折旧',
                subject_type='asset',
                balance_direction='credit',
                level=1,
                is_leaf=True,
                is_system=True,
                is_enabled=True,
            )

        base_summary = f'{year}-{month:02d} 固定资产折旧'
        entries = []
        for (code, dept), amt in sorted(by_bucket.items(), key=lambda x: (x[0][0], x[0][1])):
            if amt <= 0:
                continue
            line_summary = f'{base_summary}（{dept}）' if dept else base_summary
            aux = {'aux_dept_name': dept} if dept else {}
            entries.append(
                _entry(get_subject(code, book=book), debit=amt, summary=line_summary, **aux)
            )
        entries.append(_entry(depr_subj, credit=to_money(total_depr), summary=base_summary))

        voucher = create_voucher(
            voucher_date=_month_end(year, month),
            summary=base_summary,
            entries=entries,
            source_type='fixed_asset_depr',
            source_id=source_id,
            status='posted',
            book=book,
            creator=request.auth,
            voucher_word='转',
            auto_post=True,
        )
        # FIN-P1-07：折旧计提留痕（幂等分支走不到这里，不会产生重复日志）
        audit(
            biz_type='fixed_asset',
            action='depreciate',
            biz_id=source_id,
            biz_number=voucher.number,
            book=book,
            period_year=year,
            period_month=month,
            snapshot_after={
                'total_depr': str(to_money(total_depr)),
                'by_subject': {c: str(a) for c, a in by_subject.items() if a > 0},
                'by_dept': {
                    f'{c}|{d or "-"}': str(a)
                    for (c, d), a in by_bucket.items()
                    if a > 0
                },
                'voucher': voucher.number,
            },
            request=request,
            remark=f'计提折旧 {base_summary}',
        )

    detail = '、'.join(
        f'{c}{"/" + d if d else ""} {a}' for (c, d), a in by_bucket.items() if a > 0
    )
    return response_success(
        f'已计提折旧 {to_money(total_depr)}，凭证 {voucher.number}（分摊：{detail}）'
    )


# ==================== 税务测算 ====================

@router.get('/ledger/tax-estimates', response=List[TaxEstimateSchemaOut], summary='税务测算列表')
@paginate(MyPagination)
def list_tax_estimates(request):
    book = _book(request)
    return TaxEstimate.objects.filter(book=book, is_deleted=False)


@router.post('/ledger/tax-estimates', response=TaxEstimateSchemaOut, summary='保存税务测算')
def create_tax_estimate(request, data: TaxEstimateSchemaIn):
    assert_finance_feature('tax_estimate', '税务测算')
    book = _book(request)
    estimated = to_money(
        (to_money(data.output_amount) - to_money(data.input_amount))
        * to_money(data.tax_rate)
        / Decimal('100')
    )
    if estimated < 0:
        estimated = Decimal('0')
    obj = TaxEstimate(
        book=book,
        tax_type=data.tax_type,
        year=data.year,
        month=data.month,
        input_amount=to_money(data.input_amount),
        output_amount=to_money(data.output_amount),
        tax_rate=to_money(data.tax_rate),
        estimated_tax=estimated,
        remark=data.remark,
    )
    obj.sys_creator = request.auth
    obj.save()
    return obj


# ==================== 财务看板 ====================

@router.get('/ledger/features', summary='财务功能开关')
def finance_features(request):
    return get_plan_features()


@router.get('/ledger/dashboard', summary='财务看板')
def finance_dashboard(request):
    book = _book(request)
    today = date.today()
    draft_count = Voucher.objects.filter(book=book, status='draft').count()
    approved_count = Voucher.objects.filter(book=book, status='approved').count()
    month_posted = Voucher.objects.filter(
        book=book,
        status='posted',
        voucher_date__year=today.year,
        voucher_date__month=today.month,
    ).aggregate(cnt=Count('id'), debit=DjSum('total_debit'))
    period = AccountingPeriod.objects.filter(
        book=book, year=today.year, month=today.month
    ).first()
    return {
        'book_id': str(book.id),
        'book_name': book.name,
        'pending_approve': draft_count,
        'pending_post': approved_count,
        'month_voucher_count': month_posted['cnt'] or 0,
        'month_debit': to_money(month_posted['debit'] or 0),
        'current_period': f'{today.year}-{today.month:02d}',
        'period_status': period.status if period else 'open',
        'pl_closed': bool(period and period.pl_closed),
    }


@router.get('/ledger/boss-dashboard', summary='老板经营看板')
def api_boss_dashboard(request):
    from core.erp.ledger_gap import boss_dashboard

    return boss_dashboard(book=_book(request))


@router.get('/ledger/boss-dashboard/export', summary='导出老板经营看板')
def api_boss_dashboard_export(request):
    from core.erp.ledger_gap import boss_dashboard_export_rows, export_rows_excel

    rows = boss_dashboard_export_rows(book=_book(request))
    return {'file_url': export_rows_excel(rows)}


# ==================== 坏账计提（FIN-P1-02） ====================

@router.get('/ledger/bad-debt/preview', summary='坏账计提试算')
def api_bad_debt_preview(
    request,
    year: int,
    month: int,
    opening_rate: Optional[Decimal] = None,
    within_30_rate: Optional[Decimal] = None,
    within_60_rate: Optional[Decimal] = None,
    within_90_rate: Optional[Decimal] = None,
    over_90_rate: Optional[Decimal] = None,
):
    """按账龄区间比例试算，不出凭证。不传比例则用默认值。"""
    from core.erp.bad_debt_service import bad_debt_provision_preview

    rates = _bad_debt_rates(
        opening_rate, within_30_rate, within_60_rate, within_90_rate, over_90_rate
    )
    return bad_debt_provision_preview(book=_book(request), year=year, month=month, rates=rates)


@router.post('/ledger/bad-debt/provision', summary='计提坏账并生成凭证')
def api_bad_debt_provision(
    request,
    year: int,
    month: int,
    opening_rate: Optional[Decimal] = None,
    within_30_rate: Optional[Decimal] = None,
    within_60_rate: Optional[Decimal] = None,
    within_90_rate: Optional[Decimal] = None,
    over_90_rate: Optional[Decimal] = None,
    remark: str = '',
):
    from core.erp.bad_debt_service import create_bad_debt_provision

    rates = _bad_debt_rates(
        opening_rate, within_30_rate, within_60_rate, within_90_rate, over_90_rate
    )
    result = create_bad_debt_provision(
        book=_book(request),
        year=year,
        month=month,
        rates=rates,
        remark=remark,
        creator=request.auth,
        request=request,
    )
    return response_success(f'{year}年{month}月坏账计提完成，凭证 {result["voucher_number"]}', data=result)


@router.post('/ledger/bad-debt/void', summary='作废坏账计提')
def api_bad_debt_void(request, year: int, month: int, remark: str = ''):
    from core.erp.bad_debt_service import void_bad_debt_provision

    result = void_bad_debt_provision(
        book=_book(request), year=year, month=month, remark=remark, request=request
    )
    return response_success(f'{year}年{month}月坏账计提已作废', data=result)


@router.get('/ledger/bad-debt/records', summary='坏账计提台账')
def api_bad_debt_records(request):
    from core.erp.bad_debt_service import list_bad_debt_provisions

    return list_bad_debt_provisions(book=_book(request))


def _bad_debt_rates(opening, within_30, within_60, within_90, over_90) -> dict:
    """Ninja 不支持 dict 查询参数，逐个接收后拼装；未传的项留空以使用默认值。"""
    raw = {
        'opening': opening,
        'within_30': within_30,
        'within_60': within_60,
        'within_90': within_90,
        'over_90': over_90,
    }
    return {k: v for k, v in raw.items() if v is not None}


# ==================== 凭证模板 ====================

@router.get('/ledger/voucher-templates', summary='凭证模板列表')
def list_voucher_templates(request):
    from core.erp.ledger_model import VoucherTemplate

    book = _book(request)
    return list(
        VoucherTemplate.objects.filter(book=book, is_enabled=True, is_deleted=False).values(
            'id', 'name', 'voucher_word', 'summary', 'entries'
        )
    )


@router.post('/ledger/voucher-templates', summary='保存凭证模板')
def create_voucher_template(request, data: VoucherTemplateSchemaIn):
    from core.erp.ledger_gap import save_voucher_template

    book = _book(request)
    obj = save_voucher_template(
        book=book,
        name=data.name,
        voucher_word=data.voucher_word,
        summary=data.summary or '',
        entries=data.entries or [],
        creator=request.auth,
    )
    return {'id': str(obj.id), 'name': obj.name}


# ==================== 发票生凭证 / 税务底稿 ====================

@router.post('/ledger/tax-invoices/{invoice_id}/create-voucher', summary='发票生成凭证')
def api_invoice_create_voucher(request, invoice_id: str):
    from core.erp.invoice_model import TaxInvoice
    from core.erp.ledger_gap import create_voucher_from_tax_invoice

    book = _book(request)
    invoice = get_object_or_404(TaxInvoice, id=invoice_id)
    voucher = create_voucher_from_tax_invoice(invoice, book=book, creator=request.auth)
    return response_success(f'已生成凭证 {voucher.number}')


@router.get('/ledger/tax-worksheet', summary='增值税申报底稿')
def api_tax_worksheet(request, year: int, month: int):
    from core.erp.ledger_gap import build_tax_worksheet

    assert_finance_feature('tax_estimate', '税务测算')
    return build_tax_worksheet(book=_book(request), year=year, month=month)


# ==================== 银行对账 ====================

@router.get('/ledger/bank-statements', summary='银行对账单列表')
def list_bank_statements(request, year: Optional[int] = None, month: Optional[int] = None):
    from core.erp.ledger_model import BankStatementLine

    book = _book(request)
    qs = BankStatementLine.objects.filter(book=book, is_deleted=False)
    if year:
        qs = qs.filter(entry_date__year=year)
    if month:
        qs = qs.filter(entry_date__month=month)
    return [
        {
            'id': str(r.id),
            'entry_date': r.entry_date,
            'direction': r.direction,
            'amount': r.amount,
            'summary': r.summary,
            'counterparty': r.counterparty,
            'bank_account_name': r.bank_account_name,
            'is_matched': r.is_matched,
            'matched_journal_id': str(r.matched_journal_id) if r.matched_journal_id else None,
            'remark': r.remark,
        }
        for r in qs[:500]
    ]


@router.post('/ledger/bank-statements', summary='录入银行对账单')
def create_bank_statement(request, data: BankStatementSchemaIn):
    from core.erp.ledger_model import BankStatementLine

    book = _book(request)
    obj = BankStatementLine(book=book, **data.dict())
    obj.sys_creator = request.auth
    obj.save()
    return {'id': str(obj.id)}


@router.post('/ledger/bank-statements/{line_id}/match', summary='勾对日记账')
def match_bank_line(request, line_id: str, journal_id: str):
    from core.erp.bank_recon_service import match_bank_statement

    match_bank_statement(line_id, journal_id, book=_book(request), request=request)
    return response_success('勾对成功')


@router.post('/ledger/bank-statements/{line_id}/unmatch', summary='取消勾对')
def unmatch_bank_line(request, line_id: str):
    from core.erp.bank_recon_service import unmatch_bank_statement

    unmatch_bank_statement(line_id, book=_book(request), request=request)
    return response_success('已取消勾对')


@router.post('/ledger/bank-statements/auto-match', summary='自动勾对')
def auto_match_bank_line(
    request,
    year: int,
    month: int,
    bank_account_name: Optional[str] = '',
    date_tolerance_days: int = 3,
):
    from core.erp.bank_recon_service import auto_match_bank_statements

    return auto_match_bank_statements(
        book=_book(request),
        year=year,
        month=month,
        bank_account_name=bank_account_name or '',
        date_tolerance_days=date_tolerance_days,
        request=request,
    )


@router.get('/ledger/bank-reconciliation', summary='银行存款余额调节表')
def api_bank_recon(
    request,
    year: int,
    month: int,
    bank_account_name: Optional[str] = '',
    opening_statement_balance: Optional[Decimal] = None,
):
    from core.erp.bank_recon_service import bank_reconciliation_statement

    return bank_reconciliation_statement(
        book=_book(request),
        year=year,
        month=month,
        bank_account_name=bank_account_name or '',
        opening_statement_balance=opening_statement_balance,
    )


# ==================== 固定资产变动 ====================

@router.post('/ledger/fixed-assets/changes', summary='固定资产变动')
def api_fixed_asset_change(request, data: FixedAssetChangeSchemaIn):
    from core.erp.ledger_gap import record_fixed_asset_change

    assert_finance_feature('fixed_asset', '固定资产')
    book = _book(request)
    asset = get_object_or_404(FixedAsset, id=data.asset_id, book=book)
    change = record_fixed_asset_change(
        book=book,
        asset=asset,
        change_type=data.change_type,
        change_date=data.change_date,
        amount=data.amount,
        dept_name=data.dept_name or '',
        remark=data.remark or '',
        creator=request.auth,
    )
    return {'id': str(change.id), 'voucher_id': str(change.voucher_id) if change.voucher_id else None}


@router.get('/ledger/fixed-assets/changes', summary='固定资产变动列表')
def list_fixed_asset_changes(request):
    from core.erp.ledger_model import FixedAssetChange

    book = _book(request)
    rows = FixedAssetChange.objects.filter(book=book, is_deleted=False).select_related('asset')[:200]
    return [
        {
            'id': str(r.id),
            'asset_code': r.asset.code,
            'asset_name': r.asset.name,
            'change_type': r.change_type,
            'change_date': r.change_date,
            'amount': r.amount,
            'dept_name': r.dept_name,
            'voucher_id': str(r.voucher_id) if r.voucher_id else None,
        }
        for r in rows
    ]


# ==================== 凭证附件 ====================

@router.get(
    '/ledger/vouchers/{voucher_id}/attachments',
    response=List[VoucherAttachmentOut],
    summary='凭证附件列表',
)
def api_list_voucher_attachments(request, voucher_id: str):
    from core.erp.ledger_p01_service import list_voucher_attachments

    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    return [VoucherAttachmentOut(**row) for row in list_voucher_attachments(voucher)]


@router.post(
    '/ledger/vouchers/{voucher_id}/attachments',
    response=VoucherAttachmentOut,
    summary='添加凭证附件',
)
def api_add_voucher_attachment(request, voucher_id: str, data: VoucherAttachmentIn):
    from core.erp.ledger_p01_service import add_voucher_attachment

    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    att = add_voucher_attachment(
        voucher,
        file_id=data.file_id,
        name=data.name or '',
        sort=data.sort or 0,
        creator=request.auth,
    )
    return VoucherAttachmentOut(
        id=str(att.id),
        file_id=att.file,
        name=att.name,
        file_ext=att.file_ext,
        mime_type=att.mime_type,
        sort=att.sort or 0,
    )


@router.delete(
    '/ledger/vouchers/{voucher_id}/attachments/{attachment_id}',
    summary='删除凭证附件',
)
def api_delete_voucher_attachment(request, voucher_id: str, attachment_id: str):
    from core.erp.ledger_p01_service import delete_voucher_attachment

    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    delete_voucher_attachment(voucher, attachment_id)
    return response_success('附件已删除')


# ==================== P0/P1 补齐：复制/断号/打印/导入/折旧明细 ====================

@router.post('/ledger/vouchers/{voucher_id}/copy', response=VoucherDetailSchema, summary='复制凭证')
def api_copy_voucher(request, voucher_id: str, voucher_date: Optional[date] = None):
    from core.erp.ledger_p01_service import copy_voucher

    book = _book(request)
    voucher = get_object_or_404(Voucher, id=voucher_id, book=book)
    copied = copy_voucher(
        voucher, creator=request.auth, request=request, voucher_date=voucher_date
    )
    return Voucher.objects.prefetch_related('entries__subject').get(id=copied.id)


@router.post('/ledger/vouchers/renumber', summary='凭证断号整理')
def api_renumber_vouchers(
    request, year: int, month: int, voucher_word: str = '记'
):
    from core.erp.ledger_p01_service import renumber_vouchers

    return renumber_vouchers(
        book=_book(request),
        year=year,
        month=month,
        voucher_word=voucher_word or '记',
        request=request,
    )


@router.get('/ledger/vouchers/{voucher_id}/print', summary='凭证打印数据')
def api_voucher_print(request, voucher_id: str):
    from core.erp.ledger_p01_service import voucher_print_payload

    book = _book(request)
    voucher = get_object_or_404(
        Voucher.objects.prefetch_related('entries__subject'), id=voucher_id, book=book
    )
    return voucher_print_payload(voucher)


@router.get('/ledger/import/template/{kind}', summary='下载财务导入模板')
def api_import_template(request, kind: str):
    from django.http import HttpResponse

    from core.erp.ledger_p01_service import export_import_template

    path = export_import_template(kind)
    with open(path, 'rb') as f:
        content = f.read()
    names = {
        'subjects': 'subjects_template.xlsx',
        'vouchers': 'vouchers_template.xlsx',
        'bank_statements': 'bank_statements_template.xlsx',
    }
    resp = HttpResponse(
        content,
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )
    resp['Content-Disposition'] = f'attachment; filename="{names.get(kind, kind + ".xlsx")}"'
    return resp


@router.post('/ledger/import/subjects', summary='导入会计科目')
def api_import_subjects(request):
    from core.erp.ledger_p01_service import import_subjects_excel

    upload = request.FILES.get('file')
    if not upload:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请上传 Excel 文件')
    return import_subjects_excel(upload.read(), book=_book(request))


@router.post('/ledger/import/vouchers', summary='导入凭证')
def api_import_vouchers(request):
    from core.erp.ledger_p01_service import import_vouchers_excel

    upload = request.FILES.get('file')
    if not upload:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请上传 Excel 文件')
    return import_vouchers_excel(
        upload.read(), book=_book(request), creator=request.auth, request=request
    )


@router.post('/ledger/import/bank-statements', summary='导入银行对账单')
def api_import_bank_statements(request):
    from core.erp.ledger_p01_service import import_bank_statements_excel

    upload = request.FILES.get('file')
    if not upload:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请上传 Excel 文件')
    return import_bank_statements_excel(
        upload.read(), book=_book(request), creator=request.auth
    )


@router.get('/ledger/fixed-assets/depreciation-detail', summary='固定资产折旧明细表')
def api_depreciation_detail(request, year: int, month: int):
    from core.erp.ledger_p01_service import depreciation_detail

    assert_finance_feature('fixed_asset', '固定资产')
    return depreciation_detail(book=_book(request), year=year, month=month)
