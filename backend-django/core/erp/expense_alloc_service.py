# -*- coding: utf-8 -*-
"""费用分摊：公共费用按部门/项目比例生成转账凭证（用友/金蝶风格）。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.finance_audit_service import record as audit
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    ExpenseAllocation,
    ExpenseAllocationLine,
    Voucher,
    VoucherEntry,
)
from core.erp.ledger_service import _entry, void_voucher
from core.erp.money_utils import to_money


def _next_alloc_number(book: AccountBook, d: date) -> str:
    prefix = f'FT-{d.year}{d.month:02d}-'
    last = (
        ExpenseAllocation.objects.filter(book=book, number__startswith=prefix)
        .order_by('-number')
        .values_list('number', flat=True)
        .first()
    )
    seq = 1
    if last:
        tail = str(last).rsplit('-', 1)[-1]
        if tail.isdigit():
            seq = int(tail) + 1
    return f'{prefix}{seq:04d}'


def unallocated_expense_amount(
    *,
    book: AccountBook,
    subject_id: str,
    dim: str,
    year: int,
    month: int,
) -> dict:
    """
    查询指定费用科目在期间内「未挂部门/项目」的净发生额（借-贷）。
    正数表示可摊公共费用。
    """
    if dim not in ('dept', 'project'):
        dim = 'dept'
    subject = AccountSubject.objects.filter(book=book, id=subject_id, is_enabled=True).first()
    if not subject:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '费用科目不存在', status_code=404)
    start = date(year, 1, 1)
    end = date(year, 12, 31) if month == 12 else date(year, month + 1, 1)
    # end exclusive for month+1 day 1; for Dec use inclusive end-of-year via < next year
    if month == 12:
        end_exclusive = date(year + 1, 1, 1)
    else:
        end_exclusive = end

    field_id = f'aux_{dim}_id'
    qs = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__status='posted',
        voucher__voucher_date__gte=start,
        voucher__voucher_date__lt=end_exclusive,
        subject_id=subject.id,
    )
    from django.db.models import Q

    bare = qs.filter(Q(**{f'{field_id}__isnull': True}) | Q(**{field_id: ''}))
    agg = bare.aggregate(d=Sum('debit_amount'), c=Sum('credit_amount'))
    amount = to_money((agg['d'] or 0) - (agg['c'] or 0))
    return {
        'subject_id': str(subject.id),
        'subject_code': subject.code,
        'subject_name': subject.name,
        'dim': dim,
        'year': year,
        'month': month,
        'unallocated_amount': amount,
    }


def _calc_line_amounts(
    total: Decimal, method: str, lines: list[dict]
) -> list[dict]:
    total = to_money(total)
    if total <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分摊总额必须大于 0')
    if len(lines) < 1:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请至少选择一个分摊对象')

    cleaned = []
    for i, row in enumerate(lines, start=1):
        tid = str(row.get('target_id') or '').strip()
        tname = str(row.get('target_name') or '').strip()
        if not tid:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'第 {i} 行缺少部门/项目')
        w = to_money(row.get('weight') if row.get('weight') is not None else 1)
        if method == 'equal':
            w = Decimal('1')
        if w < 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '权重不能为负')
        cleaned.append(
            {
                'target_id': tid,
                'target_name': tname or tid,
                'weight': w,
                'line_no': i,
            }
        )

    if method == 'equal':
        n = len(cleaned)
        base = to_money(total / Decimal(n))
        allocated = Decimal('0')
        for i, row in enumerate(cleaned):
            if i == n - 1:
                row['amount'] = to_money(total - allocated)
            else:
                row['amount'] = base
                allocated += base
        return cleaned

    # ratio
    weight_sum = sum((r['weight'] for r in cleaned), Decimal('0'))
    if weight_sum <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '比例合计必须大于 0')
    allocated = Decimal('0')
    for i, row in enumerate(cleaned):
        if i == len(cleaned) - 1:
            row['amount'] = to_money(total - allocated)
        else:
            amt = to_money(total * row['weight'] / weight_sum)
            row['amount'] = amt
            allocated += amt
    return cleaned


@transaction.atomic
def create_allocation(
    *,
    book: AccountBook,
    subject_id: str,
    dim: str,
    method: str,
    total_amount,
    lines: list[dict],
    alloc_date: Optional[date] = None,
    year: Optional[int] = None,
    month: Optional[int] = None,
    remark: str = '',
    creator=None,
) -> ExpenseAllocation:
    d = alloc_date or date.today()
    year = year or d.year
    month = month or d.month
    dim = dim if dim in ('dept', 'project') else 'dept'
    method = method if method in ('ratio', 'equal') else 'ratio'
    subject = AccountSubject.objects.filter(
        book=book, id=subject_id, is_enabled=True, is_leaf=True
    ).first()
    if not subject:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '费用科目不存在或非末级', status_code=404)
    if subject.subject_type not in ('expense', 'cost'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅支持费用/成本科目分摊')

    total = to_money(total_amount)
    calc_lines = _calc_line_amounts(total, method, lines)
    alloc = ExpenseAllocation(
        book=book,
        number=_next_alloc_number(book, d),
        alloc_date=d,
        year=year,
        month=month,
        dim=dim,
        method=method,
        subject=subject,
        total_amount=total,
        status='draft',
        remark=remark or '',
    )
    if creator is not None:
        alloc.sys_creator = creator
    alloc.save()
    for row in calc_lines:
        ExpenseAllocationLine.objects.create(
            allocation=alloc,
            target_id=row['target_id'],
            target_name=row['target_name'],
            weight=row['weight'],
            amount=row['amount'],
            line_no=row['line_no'],
            sys_creator=creator,
        )
    return alloc


@transaction.atomic
def post_allocation(alloc: ExpenseAllocation, *, operator=None, request=None) -> ExpenseAllocation:
    if alloc.status == 'posted' and alloc.voucher_id:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'分摊单已生成凭证 {alloc.voucher.number}',
        )
    if alloc.status == 'void':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废分摊单不能记账')

    lines = list(alloc.lines.filter(is_deleted=False).order_by('line_no'))
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分摊明细为空')

    subject = alloc.subject
    dim = alloc.dim
    # 分摊到项目：关闭/归档项目禁止继续挂成本（F-11）
    if dim == 'project':
        from core.erp.budget_control import resolve_business_project_by_accounting_id
        from core.erp.project_policy import assert_project_accepts_cost

        for line in lines:
            if to_money(line.amount) <= 0:
                continue
            proj = resolve_business_project_by_accounting_id(line.target_id)
            if proj:
                assert_project_accepts_cost(proj, doc_label='费用分摊')

    summary = f'{alloc.year}-{alloc.month:02d} {subject.name}分摊到{"项目" if dim == "project" else "部门"}'
    entries = []
    for line in lines:
        if to_money(line.amount) <= 0:
            continue
        aux = {}
        if dim == 'dept':
            aux = {'aux_dept_id': line.target_id, 'aux_dept_name': line.target_name}
        else:
            aux = {'aux_project_id': line.target_id, 'aux_project_name': line.target_name}
        entries.append(
            _entry(
                subject,
                debit=to_money(line.amount),
                summary=f'{summary}-{line.target_name}',
                **aux,
            )
        )
    if not entries:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '没有可入账的分摊金额')
    # 贷：无辅助的费用科目，转出公共费用
    entries.append(
        _entry(subject, credit=to_money(alloc.total_amount), summary=summary)
    )

    # 分摊凭证：目标行带辅助，贷方无辅助 → 校验会因科目启用辅助而要求贷方也选辅助
    # 处理：临时跳过贷方辅助校验 —— 通过 create_voucher 前对贷方写入占位？更好做法：
    # 用 validate 时允许「贷方转出公共池」—— 这里贷方 aux 留空但科目强制辅助。
    # 解决：贷方也写入特殊标记不合适。改为：对 create 使用 entries 时，
    # 若科目启用辅助，贷方公共转出用 target_id='__pool__' 名称='公共未分配' —— 仍污染辅助账。
    #
    # 用友常见做法：分摊凭证借贷都是同一科目，借方有辅助、贷方无辅助；
    # 系统需允许「转出」侧不填辅助。此处在 validate 之外单独建凭证分录。
    voucher = _create_allocation_voucher(
        book=alloc.book,
        voucher_date=alloc.alloc_date,
        summary=summary,
        entries=entries,
        source_id=str(alloc.id),
        creator=operator,
        request=request,
    )
    alloc.voucher = voucher
    alloc.status = 'posted'
    alloc.save(update_fields=['voucher', 'status', 'sys_update_datetime'])
    op_name = (
        getattr(operator, 'name', None)
        or getattr(operator, 'username', '')
        or ''
    )
    audit(
        biz_type='expense_allocation',
        action='post',
        biz_id=str(alloc.id),
        biz_number=alloc.number,
        book=alloc.book,
        period_year=alloc.year,
        period_month=alloc.month,
        snapshot_after={
            'total': str(alloc.total_amount),
            'voucher': voucher.number,
            'dim': alloc.dim,
        },
        request=request,
        operator=op_name,
        remark=f'费用分摊 {alloc.number}',
    )
    return alloc


def _create_allocation_voucher(
    *,
    book,
    voucher_date,
    summary,
    entries,
    source_id,
    creator=None,
    request=None,
) -> Voucher:
    """
    分摊专用制证：允许贷方不填辅助（公共费用转出），借方必须有辅助。
    不走 validate_balanced_entries 的辅助强制，但保持借贷平衡与金额校验。
    """
    from core.erp.ledger_service import next_voucher_number

    total_debit = Decimal('0')
    total_credit = Decimal('0')
    if len(entries) < 2:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分摊凭证至少两行')
    for row in entries:
        d = to_money(row.get('debit_amount') or 0)
        c = to_money(row.get('credit_amount') or 0)
        if d < 0 or c < 0 or (d == 0 and c == 0) or (d > 0 and c > 0):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '分录金额不合法')
        # 借方必须有辅助
        if d > 0:
            has_aux = any(
                row.get(k)
                for k in (
                    'aux_dept_id',
                    'aux_project_id',
                    'aux_customer_id',
                    'aux_supplier_id',
                )
            )
            if not has_aux:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR, '分摊借方必须指定部门或项目'
                )
        total_debit += d
        total_credit += c
    if total_debit != total_credit:
        raise_business_error(
            ErrorCode.ERP_VOUCHER_UNBALANCED,
            f'借贷不平衡：借 {total_debit} / 贷 {total_credit}',
        )

    number = next_voucher_number(book=book, voucher_date=voucher_date, voucher_word='转')
    voucher = Voucher(
        book=book,
        number=number,
        voucher_word='转',
        voucher_date=voucher_date,
        summary=summary,
        status='posted',
        source_type='expense_alloc',
        source_id=source_id,
        total_debit=total_debit,
        total_credit=total_credit,
        posted_by=getattr(creator, 'name', None)
        or getattr(creator, 'username', '')
        or 'system',
    )
    if creator is not None:
        voucher.sys_creator = creator
    voucher.save()
    for i, row in enumerate(entries, start=1):
        VoucherEntry.objects.create(
            voucher=voucher,
            subject=row['subject'],
            summary=row.get('summary'),
            debit_amount=to_money(row.get('debit_amount') or 0),
            credit_amount=to_money(row.get('credit_amount') or 0),
            line_no=i,
            aux_dept_id=row.get('aux_dept_id'),
            aux_dept_name=row.get('aux_dept_name'),
            aux_project_id=row.get('aux_project_id'),
            aux_project_name=row.get('aux_project_name'),
            sys_creator=creator,
        )
    # 过账更新余额（含辅助维）
    from core.erp.ledger_service import _apply_balance_delta

    _apply_balance_delta(voucher, sign=1)
    return voucher


@transaction.atomic
def void_allocation(alloc: ExpenseAllocation, *, operator=None, request=None) -> ExpenseAllocation:
    if alloc.status == 'void':
        return alloc
    if alloc.voucher_id and alloc.voucher.status != 'void':
        void_voucher(
            alloc.voucher,
            remark=f'作废分摊单 {alloc.number}',
            request=request,
        )
    alloc.status = 'void'
    alloc.save(update_fields=['status', 'sys_update_datetime'])
    op_name = (
        getattr(operator, 'name', None)
        or getattr(operator, 'username', '')
        or ''
    )
    audit(
        biz_type='expense_allocation',
        action='void',
        biz_id=str(alloc.id),
        biz_number=alloc.number,
        book=alloc.book,
        period_year=alloc.year,
        period_month=alloc.month,
        request=request,
        operator=op_name,
        remark=f'作废费用分摊 {alloc.number}',
    )
    return alloc


def allocation_to_dict(alloc: ExpenseAllocation) -> dict:
    return {
        'id': str(alloc.id),
        'number': alloc.number,
        'alloc_date': alloc.alloc_date.isoformat() if alloc.alloc_date else '',
        'year': alloc.year,
        'month': alloc.month,
        'dim': alloc.dim,
        'dim_display': dict(ExpenseAllocation.DIM_CHOICES).get(alloc.dim, alloc.dim),
        'method': alloc.method,
        'method_display': dict(ExpenseAllocation.METHOD_CHOICES).get(alloc.method, alloc.method),
        'subject_id': str(alloc.subject_id),
        'subject_code': alloc.subject.code if alloc.subject_id else '',
        'subject_name': alloc.subject.name if alloc.subject_id else '',
        'total_amount': str(to_money(alloc.total_amount)),
        'status': alloc.status,
        'status_display': dict(ExpenseAllocation.STATUS_CHOICES).get(alloc.status, alloc.status),
        'voucher_id': str(alloc.voucher_id) if alloc.voucher_id else None,
        'voucher_number': alloc.voucher.number if alloc.voucher_id else None,
        'remark': alloc.remark or '',
        'lines': [
            {
                'id': str(ln.id),
                'target_id': ln.target_id,
                'target_name': ln.target_name,
                'weight': str(to_money(ln.weight)),
                'amount': str(to_money(ln.amount)),
                'line_no': ln.line_no,
            }
            for ln in alloc.lines.filter(is_deleted=False).order_by('line_no')
        ],
    }
