# -*- coding: utf-8 -*-
"""
FIN-P1-04 银行存款余额调节表。

原来的 `ledger_gap.bank_reconciliation_summary` 只做了「对账单金额求和 vs 日记账金额求和」，
既没区分收/支方向，也没有未达账项概念，差额永远对不上，实际不可用。

真正的银行余额调节表遵循两条独立路径，调节后必须相等：

    对账单侧：银行对账单余额 + 企业已收银行未收 - 企业已付银行未付
    账面侧  ：企业银行存款账面余额 + 银行已收企业未收 - 银行已付企业未付

其中：
- 「企业已收/已付、银行未收/未付」= 银行日记账中截至月末仍未勾对的记录
- 「银行已收/已付、企业未收/未付」= 对账单中截至月末仍未勾对的记录
"""
import calendar
from collections import defaultdict
from datetime import date
from typing import Optional

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.finance_audit_service import record as audit
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    BankStatementLine,
    JournalEntry,
    SubjectBalance,
)
from core.erp.ledger_service import SUBJ_BANK
from core.erp.money_utils import to_money

# 调节表未达账项明细最多返回多少条，防止页面被几千条明细拖垮
_MAX_ITEMS = 200


def _month_bounds(year: int, month: int) -> tuple[date, date]:
    start = date(year, month, 1)
    return start, date(year, month, calendar.monthrange(year, month)[1])


def _dir_sum(qs, direction: str):
    return to_money(qs.filter(direction=direction).aggregate(s=Sum('amount'))['s'] or 0)


def _balance(debit, credit):
    """资产类科目余额 = 借 - 贷。"""
    return to_money(to_money(debit or 0) - to_money(credit or 0))


def _item_rows(qs):
    rows = list(qs.order_by('entry_date', 'sys_create_datetime')[:_MAX_ITEMS])
    return [
        {
            'id': str(r.id),
            'entry_date': r.entry_date.isoformat(),
            'direction': r.direction,
            'amount': str(to_money(r.amount)),
            'summary': r.summary or '',
            'counterparty': getattr(r, 'counterparty', '') or '',
            'bank_account_name': getattr(r, 'bank_account_name', '') or '',
        }
        for r in rows
    ]


def _side(qs, direction: str):
    """
    一组未达账项。金额一律走数据库聚合，明细列表另有条数上限，
    避免明细被截断时金额跟着算错。
    """
    return {
        'count': qs.count(),
        'amount': _dir_sum(qs, direction),
        'items': _item_rows(qs),
    }


def _scope_qs(model, book, bank_account_name: str, end: date, *, journal_type: Optional[str] = None):
    qs = model.objects.filter(book=book, is_deleted=False, entry_date__lte=end)
    if journal_type:
        qs = qs.filter(journal_type=journal_type)
    if bank_account_name:
        qs = qs.filter(bank_account_name=bank_account_name)
    return qs


def bank_reconciliation_statement(
    *,
    book: Optional[AccountBook] = None,
    year: int,
    month: int,
    bank_account_name: str = '',
    opening_statement_balance=None,
) -> dict:
    """
    生成银行存款余额调节表。

    opening_statement_balance：首次建账或对账单只录入本期发生额时，
    可显式指定对账单期初余额；不传则按历史对账单累计推算。
    """
    book = book or ensure_default_book()
    start, end = _month_bounds(year, month)
    name = (bank_account_name or '').strip()

    statements = _scope_qs(BankStatementLine, book, name, end)
    journals = _scope_qs(JournalEntry, book, name, end, journal_type='bank')

    # ---------- 对账单侧 ----------
    if opening_statement_balance is None:
        opening_statement = to_money(_dir_sum(statements.filter(entry_date__lt=start), 'in') -
                                     _dir_sum(statements.filter(entry_date__lt=start), 'out'))
    else:
        opening_statement = to_money(opening_statement_balance)

    period_stmt = statements.filter(entry_date__gte=start)
    statement_in = _dir_sum(period_stmt, 'in')
    statement_out = _dir_sum(period_stmt, 'out')
    closing_statement = to_money(opening_statement + statement_in - statement_out)

    # ---------- 账面侧 ----------
    bank_subject = AccountSubject.objects.filter(
        book=book, code=SUBJ_BANK, is_deleted=False
    ).first()
    opening_book = book_in = book_out = closing_book = to_money(0)
    if bank_subject:
        bal = SubjectBalance.objects.filter(
            book=book, subject=bank_subject, year=year, month=month
        ).first()
        if bal:
            opening_book = _balance(bal.opening_debit, bal.opening_credit)
            book_in = to_money(bal.period_debit)
            book_out = to_money(bal.period_credit)
            closing_book = _balance(bal.closing_debit, bal.closing_credit)

    # ---------- 未达账项 ----------
    # 已被（截至月末的）对账单勾对的日记账不算未达
    matched_journal_ids = (
        BankStatementLine.objects.filter(
            book=book, is_matched=True, matched_journal__isnull=False, entry_date__lte=end
        )
        .values_list('matched_journal_id', flat=True)
    )
    pending_journals = journals.exclude(id__in=matched_journal_ids)
    pending_statements = statements.filter(is_matched=False)

    book_in_bank_not = _side(pending_journals.filter(direction='in'), 'in')
    book_out_bank_not = _side(pending_journals.filter(direction='out'), 'out')
    bank_in_book_not = _side(pending_statements.filter(direction='in'), 'in')
    bank_out_book_not = _side(pending_statements.filter(direction='out'), 'out')

    # ---------- 调节 ----------
    adjusted_statement = to_money(
        closing_statement + book_in_bank_not['amount'] - book_out_bank_not['amount']
    )
    adjusted_book = to_money(
        closing_book + bank_in_book_not['amount'] - bank_out_book_not['amount']
    )
    diff = to_money(adjusted_statement - adjusted_book)

    if diff == 0:
        hint = ''
    elif to_money(adjusted_statement) == 0 and to_money(adjusted_book) == 0:
        hint = '本期尚未录入银行对账单或银行日记账，请先录入后再对账'
    else:
        hint = (
            f'调节后仍相差 {diff}，常见原因：①对账单期初余额未录入（可显式传入期初）；'
            '②存在跨期勾对；③日记账金额与对账单不一致或漏记'
        )

    return {
        'year': year,
        'month': month,
        'bank_account_name': name,
        'bank_subject_code': SUBJ_BANK,
        'statement': {
            'opening': opening_statement,
            'inflow': statement_in,
            'outflow': statement_out,
            'closing': closing_statement,
        },
        'book': {
            'opening': opening_book,
            'inflow': book_in,
            'outflow': book_out,
            'closing': closing_book,
        },
        # 企业已记、银行未记
        'book_in_bank_not': book_in_bank_not,
        'book_out_bank_not': book_out_bank_not,
        # 银行已记、企业未记
        'bank_in_book_not': bank_in_book_not,
        'bank_out_book_not': bank_out_book_not,
        'adjusted_statement': adjusted_statement,
        'adjusted_book': adjusted_book,
        'diff': diff,
        'balanced': diff == 0,
        'hint': hint,
        # 兼容旧前端的字段（改为按本期口径，原来跨期累计会对不上）
        'statement_count': period_stmt.count(),
        'statement_total': to_money(statement_in - statement_out),
        'matched_count': period_stmt.filter(is_matched=True).count(),
        'unmatched_statement': pending_statements.count(),
        'journal_count': journals.count(),
        'journal_total': to_money(book_in - book_out),
    }


@transaction.atomic
def match_bank_statement(line_id: str, journal_id: str, *, book: Optional[AccountBook] = None, request=None):
    """
    手工勾对：金额必须一致，且日记账不能被重复勾对。

    原实现允许把同一条日记账反复勾到多张对账单上，会让未达账项凭空消失，
    这里补上反向唯一性校验。
    """
    book = book or ensure_default_book()
    line = BankStatementLine.objects.select_for_update().filter(
        id=line_id, book=book, is_deleted=False
    ).first()
    if not line:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '对账单行不存在')
    if line.is_matched:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该对账单行已勾对，请先取消勾对')

    journal = JournalEntry.objects.filter(id=journal_id, book=book, is_deleted=False).first()
    if not journal:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '日记账不存在')
    if journal.direction != line.direction:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '收支方向不一致，无法勾对')
    if to_money(line.amount) != to_money(journal.amount):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '金额不一致，无法勾对')
    if BankStatementLine.objects.filter(
        book=book, matched_journal=journal, is_matched=True, is_deleted=False
    ).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该日记账已被其他对账单勾对')

    line.is_matched = True
    line.matched_journal = journal
    line.save(update_fields=['is_matched', 'matched_journal', 'sys_update_datetime'])
    audit(
        biz_type='bank_recon',
        action='match',
        biz_id=str(line.id),
        biz_number=line.entry_date.isoformat(),
        book=book,
        period_year=line.entry_date.year,
        period_month=line.entry_date.month,
        snapshot_after={
            'journal_id': str(journal.id),
            'direction': line.direction,
            'amount': str(to_money(line.amount)),
        },
        request=request,
        remark='手工勾对银行对账单',
    )
    return line


@transaction.atomic
def unmatch_bank_statement(line_id: str, *, book: Optional[AccountBook] = None, request=None):
    """取消勾对：勾错了必须能退回，否则未达账项会长期错位。"""
    book = book or ensure_default_book()
    line = BankStatementLine.objects.select_for_update().filter(
        id=line_id, book=book, is_deleted=False
    ).first()
    if not line:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '对账单行不存在')
    if not line.is_matched:
        return line
    before = {'journal_id': str(line.matched_journal_id or ''), 'amount': str(to_money(line.amount))}
    line.is_matched = False
    line.matched_journal = None
    line.save(update_fields=['is_matched', 'matched_journal', 'sys_update_datetime'])
    audit(
        biz_type='bank_recon',
        action='unmatch',
        biz_id=str(line.id),
        biz_number=line.entry_date.isoformat(),
        book=book,
        period_year=line.entry_date.year,
        period_month=line.entry_date.month,
        snapshot_before=before,
        request=request,
        remark='取消勾对银行对账单',
    )
    return line


@transaction.atomic
def auto_match_bank_statements(
    *,
    book: Optional[AccountBook] = None,
    year: int,
    month: int,
    bank_account_name: str = '',
    date_tolerance_days: int = 3,
    request=None,
) -> dict:
    """
    自动勾对：只处理「方向 + 金额 + 日期容差」内**唯一**的匹配。

    同一金额有多条候选时一律跳过并回报原因——宁可让出纳手工勾，
    也不能凭猜测勾错，那会直接污染未达账项和调节表。
    """
    book = book or ensure_default_book()
    start, end = _month_bounds(year, month)
    name = (bank_account_name or '').strip()
    tolerance = max(int(date_tolerance_days or 0), 0)

    matched_journal_ids = (
        BankStatementLine.objects.filter(
            book=book, is_matched=True, matched_journal__isnull=False, is_deleted=False
        ).values_list('matched_journal_id', flat=True)
    )
    journals = list(
        _scope_qs(JournalEntry, book, name, end, journal_type='bank')
        .filter(entry_date__gte=start)
        .exclude(id__in=matched_journal_ids)
    )
    statements = list(
        _scope_qs(BankStatementLine, book, name, end)
        .filter(entry_date__gte=start, is_matched=False)
    )

    matched, skipped = [], []
    for direction in ('in', 'out'):
        bucket = defaultdict(list)
        for journal in journals:
            if journal.direction == direction:
                bucket[to_money(journal.amount)].append(journal)

        for line in [s for s in statements if s.direction == direction]:
            candidates = [
                j
                for j in bucket.get(to_money(line.amount), [])
                if abs((j.entry_date - line.entry_date).days) <= tolerance
            ]
            if len(candidates) != 1:
                skipped.append(
                    {
                        'line_id': str(line.id),
                        'entry_date': line.entry_date.isoformat(),
                        'direction': line.direction,
                        'amount': str(to_money(line.amount)),
                        'reason': '无金额相符的日记账' if not candidates else f'存在 {len(candidates)} 条候选，无法唯一确定',
                    }
                )
                continue

            journal = candidates[0]
            line.is_matched = True
            line.matched_journal = journal
            line.save(update_fields=['is_matched', 'matched_journal', 'sys_update_datetime'])
            bucket[to_money(journal.amount)].remove(journal)
            matched.append(
                {
                    'line_id': str(line.id),
                    'journal_id': str(journal.id),
                    'entry_date': line.entry_date.isoformat(),
                    'direction': line.direction,
                    'amount': str(to_money(line.amount)),
                }
            )

    if matched:
        audit(
            biz_type='bank_recon',
            action='auto_match',
            biz_id=f'{year}-{month:02d}',
            biz_number=f'自动勾对 {year}-{month:02d}',
            book=book,
            period_year=year,
            period_month=month,
            snapshot_after={
                'matched': len(matched),
                'skipped': len(skipped),
                'amount': str(
                    sum((to_money(m['amount']) for m in matched), to_money(0))
                ),
            },
            request=request,
            remark=f'银行对账自动勾对 {len(matched)} 笔',
        )

    return {
        'year': year,
        'month': month,
        'date_tolerance_days': tolerance,
        'matched': len(matched),
        'skipped': len(skipped),
        'matched_items': matched,
        'skipped_items': skipped,
        'message': (
            f'成功勾对 {len(matched)} 笔'
            + (f'，{len(skipped)} 笔需人工处理' if skipped else '')
        ),
    }
