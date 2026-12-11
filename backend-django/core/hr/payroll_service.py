# -*- coding: utf-8 -*-
"""薪酬计提过账与业人差异清单。"""
from __future__ import annotations

from calendar import monthrange
from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_service import (
    SUBJ_ADMIN_EXPENSE,
    _entry,
    assert_period_open,
    create_voucher,
    find_active_auto_voucher,
    get_subject,
    void_voucher,
)
from core.erp.money_utils import to_money
from core.erp.project_model import ProjectTimesheet
from core.hr.employee_model import Employee
from core.hr.payroll_model import PayrollAccrual, PayrollAccrualLine

SOURCE_TYPE = 'hr_payroll'
SUBJ_PAYROLL = '2211'


@transaction.atomic
def save_payroll_draft(
    *,
    year: int,
    month: int,
    lines: list[dict],
    number: Optional[str] = None,
    remark: Optional[str] = None,
    creator=None,
) -> PayrollAccrual:
    if month < 1 or month > 12:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '月份必须在 1-12')
    if PayrollAccrual.objects.filter(
        year=year, month=month, is_deleted=False
    ).exclude(status='void').exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'{year}-{month:02d} 已有有效计提单')
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '计提明细不能为空')

    preview_total = Decimal('0')
    for row in lines:
        preview_total += to_money(row.get('amount') or 0)
    from core.hr.headcount_service import check_wage_cap

    wage_warn = check_wage_cap(year=year, add_amount=preview_total)
    if wage_warn:
        import logging

        logging.getLogger(__name__).warning('wage_cap: %s', wage_warn)

    accrual = PayrollAccrual(
        number=(number or '').strip() or PayrollAccrual.get_number(),
        year=year,
        month=month,
        status='draft',
        remark=remark,
    )
    if creator is not None:
        accrual.sys_creator = creator
    accrual.save()

    total = Decimal('0')
    total_sc = Decimal('0')
    total_hc = Decimal('0')
    total_sp = Decimal('0')
    total_hp = Decimal('0')
    for row in lines:
        emp_id = row.get('employee_id')
        emp = Employee.objects.filter(id=emp_id, is_deleted=False).first()
        if not emp:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, f'员工不存在: {emp_id}')
        amount = to_money(row.get('amount') or 0)
        if amount <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'员工 {emp.code} 计提金额须大于 0')
        social_personal = to_money(row.get('social_personal') or 0)
        social_company = to_money(row.get('social_company') or 0)
        housing_personal = to_money(row.get('housing_personal') or 0)
        housing_company = to_money(row.get('housing_company') or 0)
        for label, val in (
            ('个人社保', social_personal),
            ('单位社保', social_company),
            ('个人公积金', housing_personal),
            ('单位公积金', housing_company),
        ):
            if val < 0:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'员工 {emp.code} {label}不能为负')
        if social_personal + housing_personal > amount:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'员工 {emp.code} 个人代扣不能超过应发',
            )
        dept_id = row.get('dept_id') or emp.dept_id
        PayrollAccrualLine.objects.create(
            accrual=accrual,
            employee=emp,
            amount=amount,
            social_personal=social_personal,
            social_company=social_company,
            housing_personal=housing_personal,
            housing_company=housing_company,
            dept_id=dept_id,
            remark=row.get('remark'),
        )
        total += amount
        total_sc += social_company
        total_hc += housing_company
        total_sp += social_personal
        total_hp += housing_personal
    accrual.total_amount = to_money(total)
    accrual.total_social_company = to_money(total_sc)
    accrual.total_housing_company = to_money(total_hc)
    accrual.total_social_personal = to_money(total_sp)
    accrual.total_housing_personal = to_money(total_hp)
    accrual.save(
        update_fields=[
            'total_amount',
            'total_social_company',
            'total_housing_company',
            'total_social_personal',
            'total_housing_personal',
            'sys_update_datetime',
        ]
    )
    return accrual


@transaction.atomic
def post_payroll_accrual(accrual: PayrollAccrual, *, operator=None) -> PayrollAccrual:
    accrual = PayrollAccrual.objects.select_for_update().get(id=accrual.id)
    if accrual.status == 'posted':
        return accrual
    if accrual.status == 'void':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '已作废计提单不可过账')
    lines = list(accrual.lines.filter(is_deleted=False).select_related('employee', 'dept'))
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无计提明细')

    book = ensure_default_book()
    last_day = monthrange(accrual.year, accrual.month)[1]
    voucher_date = date(accrual.year, accrual.month, last_day)
    assert_period_open(voucher_date, book=book)

    expense = get_subject(SUBJ_ADMIN_EXPENSE, book=book)
    payable = get_subject(SUBJ_PAYROLL, book=book)
    summary = f'薪酬计提 {accrual.year}-{accrual.month:02d} {accrual.number}'
    # 费用侧 = 应发 + 单位社保 + 单位公积金；个人代扣仅留存明细，发放时再扣
    salary = to_money(sum((to_money(x.amount) for x in lines), Decimal('0')))
    social_c = to_money(sum((to_money(x.social_company) for x in lines), Decimal('0')))
    housing_c = to_money(sum((to_money(x.housing_company) for x in lines), Decimal('0')))
    social_p = to_money(sum((to_money(x.social_personal) for x in lines), Decimal('0')))
    housing_p = to_money(sum((to_money(x.housing_personal) for x in lines), Decimal('0')))
    total = to_money(salary + social_c + housing_c)
    if salary <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '应发合计须大于 0')

    dept = next((x.dept for x in lines if x.dept_id), None)
    debit_kwargs = {}
    if dept is not None:
        debit_kwargs['aux_dept_id'] = str(dept.id)
        debit_kwargs['aux_dept_name'] = dept.name
    entries = [
        _entry(expense, debit=total, summary=summary, **debit_kwargs),
        _entry(payable, credit=total, summary=summary),
    ]
    existing = find_active_auto_voucher(SOURCE_TYPE, str(accrual.id), book=book)
    if existing:
        void_voucher(existing, remark='薪酬计提重过账')
    voucher = create_voucher(
        voucher_date=voucher_date,
        summary=summary,
        entries=entries,
        source_type=SOURCE_TYPE,
        source_id=str(accrual.id),
        source_number=accrual.number,
        status='posted',
        book=book,
        creator=operator,
        auto_post=True,
    )
    accrual.status = 'posted'
    accrual.total_amount = salary
    accrual.total_social_company = social_c
    accrual.total_housing_company = housing_c
    accrual.total_social_personal = social_p
    accrual.total_housing_personal = housing_p
    accrual.voucher_id = str(voucher.id) if voucher else None
    if operator is not None:
        accrual.sys_modifier = operator
    accrual.save(
        update_fields=[
            'status',
            'total_amount',
            'total_social_company',
            'total_housing_company',
            'total_social_personal',
            'total_housing_personal',
            'voucher_id',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    return accrual


@transaction.atomic
def void_payroll_accrual(accrual: PayrollAccrual, *, operator=None, remark: str = '') -> PayrollAccrual:
    accrual = PayrollAccrual.objects.select_for_update().get(id=accrual.id)
    if accrual.status == 'void':
        return accrual
    book = ensure_default_book()
    existing = find_active_auto_voucher(SOURCE_TYPE, str(accrual.id), book=book)
    if existing:
        void_voucher(existing, remark=remark or f'薪酬计提作废 {accrual.number}')
    accrual.status = 'void'
    accrual.voucher_id = None
    if operator is not None:
        accrual.sys_modifier = operator
    accrual.save(update_fields=['status', 'voucher_id', 'sys_modifier', 'sys_update_datetime'])
    return accrual


def labor_payroll_diff(*, year: int, month: int) -> dict:
    """项目报工人工成本 vs 薪酬计提（按员工）。"""
    start = date(year, month, 1)
    end = date(year, month, monthrange(year, month)[1])
    ts_rows = (
        ProjectTimesheet.objects.filter(
            work_date__gte=start,
            work_date__lte=end,
            is_deleted=False,
            employee_id__isnull=False,
        )
        .values('employee_id')
        .annotate(hours=Sum('hours'))
    )
    # labor = hours * rate per row — aggregate in python for accuracy
    labor_map: dict[str, Decimal] = {}
    hours_map: dict[str, Decimal] = {}
    for ts in ProjectTimesheet.objects.filter(
        work_date__gte=start,
        work_date__lte=end,
        is_deleted=False,
        employee_id__isnull=False,
    ).only('employee_id', 'hours', 'hourly_rate'):
        eid = str(ts.employee_id)
        labor_map[eid] = labor_map.get(eid, Decimal('0')) + to_money(
            (ts.hours or 0) * (ts.hourly_rate or 0)
        )
        hours_map[eid] = hours_map.get(eid, Decimal('0')) + to_money(ts.hours or 0)

    payroll_map: dict[str, Decimal] = {}
    accrual = (
        PayrollAccrual.objects.filter(year=year, month=month, status='posted', is_deleted=False)
        .prefetch_related('lines')
        .first()
    )
    if accrual:
        for line in accrual.lines.filter(is_deleted=False):
            eid = str(line.employee_id)
            payroll_map[eid] = payroll_map.get(eid, Decimal('0')) + to_money(line.amount)

    ids = sorted(set(labor_map) | set(payroll_map))
    emps = {
        str(e.id): e
        for e in Employee.objects.filter(id__in=ids)
    }
    rows = []
    for eid in ids:
        labor = to_money(labor_map.get(eid, 0))
        pay = to_money(payroll_map.get(eid, 0))
        emp = emps.get(eid)
        rows.append({
            'employee_id': eid,
            'employee_code': getattr(emp, 'code', None),
            'employee_name': getattr(emp, 'name', None),
            'timesheet_hours': str(to_money(hours_map.get(eid, 0))),
            'timesheet_labor_cost': str(labor),
            'payroll_amount': str(pay),
            'diff': str(to_money(labor - pay)),
        })
    return {
        'year': year,
        'month': month,
        'rows': rows,
        'total_timesheet_labor': str(to_money(sum((Decimal(r['timesheet_labor_cost']) for r in rows), Decimal('0')))),
        'total_payroll': str(to_money(sum((Decimal(r['payroll_amount']) for r in rows), Decimal('0')))),
    }


def labor_payroll_diff_export_rows(*, year: int, month: int) -> list[dict]:
    """与 labor_payroll_diff 同口径 Excel 行。"""
    data = labor_payroll_diff(year=year, month=month)
    rows: list[dict] = [
        {
            '期间': f'{year}-{month:02d}',
            '工号': '',
            '姓名': '合计',
            '报工时': '',
            '报工人工': data['total_timesheet_labor'],
            '薪酬计提': data['total_payroll'],
            '差异(报工-计提)': str(
                to_money(Decimal(data['total_timesheet_labor']) - Decimal(data['total_payroll']))
            ),
        }
    ]
    for r in data.get('rows') or []:
        rows.append({
            '期间': f'{year}-{month:02d}',
            '工号': r.get('employee_code') or '',
            '姓名': r.get('employee_name') or '',
            '报工时': r.get('timesheet_hours') or '0',
            '报工人工': r.get('timesheet_labor_cost') or '0',
            '薪酬计提': r.get('payroll_amount') or '0',
            '差异(报工-计提)': r.get('diff') or '0',
        })
    return rows
