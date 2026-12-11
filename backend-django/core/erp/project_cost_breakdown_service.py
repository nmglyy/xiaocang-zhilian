# -*- coding: utf-8 -*-
"""料/工/费/外包全要素穿透：项目侧明细 + 汇总。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from django.db.models import Q, Sum

from core.erp.project_model import BusinessProject, ProjectTimesheet
from core.erp.project_service import _allocated_expense_to_project, _money, project_actuals


_OUTSOURCE_KEYS = ('外包', '分包', '外协', 'outsource', 'subcontract')


def _is_outsource_text(*parts: Optional[str]) -> bool:
    blob = ' '.join(str(p or '') for p in parts).lower()
    return any(k.lower() in blob for k in _OUTSOURCE_KEYS)


def _year_range(year: Optional[int]):
    y = year or date.today().year
    return y, date(y, 1, 1), date(y, 12, 31)


def build_cost_breakdown(proj: BusinessProject, *, year: Optional[int] = None) -> dict[str, Any]:
    year, start, end = _year_range(year)
    ap_id = str(proj.accounting_project_id) if proj.accounting_project_id else None

    material_lines: list[dict] = []
    outsource_purchase_lines: list[dict] = []
    material_total = Decimal('0')
    outsource_purchase_total = Decimal('0')

    if ap_id:
        try:
            from core.erp.purchase_model import PurchaseIn

            for row in (
                PurchaseIn.objects.filter(
                    project_id=ap_id,
                    is_deleted=False,
                    in_date__gte=start,
                    in_date__lte=end,
                )
                .exclude(status__in=['draft', 'cancelled', 'void'])
                .select_related('supplier')
                .order_by('-in_date')[:200]
            ):
                amt = _money(row.total_amount)
                item = {
                    'id': str(row.id),
                    'number': row.number,
                    'biz_date': row.in_date.isoformat() if row.in_date else None,
                    'partner': row.supplier.name if row.supplier_id else None,
                    'amount': float(amt),
                    'status': row.status,
                    'remark': row.remark,
                }
                if _is_outsource_text(row.remark, row.project_name, getattr(row.supplier, 'name', None)):
                    outsource_purchase_lines.append(item)
                    outsource_purchase_total += amt
                else:
                    material_lines.append(item)
                    material_total += amt
        except Exception:
            pass

    labor_lines: list[dict] = []
    labor_total = Decimal('0')
    labor_hours = Decimal('0')
    for row in ProjectTimesheet.objects.filter(
        project=proj, is_deleted=False, work_date__gte=start, work_date__lte=end
    ).order_by('-work_date')[:300]:
        cost = _money(row.hours) * _money(row.hourly_rate)
        labor_total += cost
        labor_hours += _money(row.hours)
        labor_lines.append(
            {
                'id': str(row.id),
                'user_name': row.user_name,
                'work_date': row.work_date.isoformat() if row.work_date else None,
                'hours': float(_money(row.hours)),
                'hourly_rate': float(_money(row.hourly_rate)),
                'amount': float(cost),
                'remark': row.remark,
            }
        )

    expense_lines: list[dict] = []
    cost_voucher_lines: list[dict] = []
    outsource_voucher_lines: list[dict] = []
    expense_voucher_total = Decimal('0')
    cost_voucher_total = Decimal('0')
    outsource_voucher_total = Decimal('0')

    if ap_id:
        try:
            from core.erp.ledger_model import VoucherEntry

            qs = (
                VoucherEntry.objects.filter(
                    voucher__book=proj.book,
                    voucher__status='posted',
                    voucher__voucher_date__gte=start,
                    voucher__voucher_date__lte=end,
                    aux_project_id=ap_id,
                    subject__subject_type__in=['expense', 'cost'],
                )
                .select_related('subject', 'voucher')
                .order_by('-voucher__voucher_date')[:400]
            )
            for e in qs:
                debit = _money(e.debit_amount)
                credit = _money(e.credit_amount)
                amt = debit - credit
                if amt == 0:
                    continue
                subj_name = e.subject.name if e.subject_id else ''
                subj_code = e.subject.code if e.subject_id else ''
                item = {
                    'id': str(e.id),
                    'voucher_number': e.voucher.number if e.voucher_id else None,
                    'biz_date': (
                        e.voucher.voucher_date.isoformat()
                        if e.voucher_id and e.voucher.voucher_date
                        else None
                    ),
                    'subject_code': subj_code,
                    'subject_name': subj_name,
                    'amount': float(amt),
                    'summary': getattr(e, 'summary', None) or getattr(e, 'remark', None),
                }
                if e.subject.subject_type == 'expense':
                    expense_lines.append(item)
                    expense_voucher_total += amt
                elif _is_outsource_text(subj_name, item.get('summary')):
                    outsource_voucher_lines.append(item)
                    outsource_voucher_total += amt
                else:
                    cost_voucher_lines.append(item)
                    cost_voucher_total += amt
        except Exception:
            pass

    allocated = _allocated_expense_to_project(proj)
    gl = (
        project_actuals(book=proj.book, accounting_project_id=ap_id, year=year)
        if ap_id
        else {
            'actual_revenue': Decimal('0'),
            'actual_cost': Decimal('0'),
            'actual_expense': Decimal('0'),
        }
    )

    outsource_total = outsource_purchase_total + outsource_voucher_total
    # 材料：入库材料 +（成本凭证中非外包部分，避免重复展示时入库与凭证可能双计，分列说明）
    summary = {
        'material': float(material_total),
        'labor': float(labor_total),
        'expense': float(expense_voucher_total + allocated),
        'outsourcing': float(outsource_total),
        'cost_voucher_other': float(cost_voucher_total),
        'allocated_expense': float(allocated),
        'gl_actual_cost': float(_money(gl['actual_cost'])),
        'gl_actual_expense': float(_money(gl['actual_expense'])),
        'total_elements': float(
            material_total
            + labor_total
            + expense_voucher_total
            + allocated
            + outsource_total
        ),
    }

    return {
        'project_id': str(proj.id),
        'project_code': proj.code,
        'project_name': proj.name,
        'year': year,
        'summary': summary,
        'material': {'total': float(material_total), 'lines': material_lines},
        'labor': {
            'total': float(labor_total),
            'hours': float(labor_hours),
            'lines': labor_lines,
        },
        'expense': {
            'total': float(expense_voucher_total + allocated),
            'voucher_total': float(expense_voucher_total),
            'allocated': float(allocated),
            'lines': expense_lines,
        },
        'outsourcing': {
            'total': float(outsource_total),
            'purchase_total': float(outsource_purchase_total),
            'voucher_total': float(outsource_voucher_total),
            'purchase_lines': outsource_purchase_lines,
            'voucher_lines': outsource_voucher_lines,
        },
        'cost_voucher_other': {
            'total': float(cost_voucher_total),
            'lines': cost_voucher_lines,
            'note': '成本类凭证中未识别为外包的分录（可能与入库重复，仅供穿透）',
        },
    }
