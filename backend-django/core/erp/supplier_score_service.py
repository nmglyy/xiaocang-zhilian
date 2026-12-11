# -*- coding: utf-8 -*-
"""
@Desc: S29 供应商绩效聚合 — 准时率 / 来料合格率 / 退货率 → 综合得分与建议等级
@Ref:  docs/erp-domain-roadmap-2026-11.md §4.3 S24（现编号 S29）

口径（全部复用既有表，零新增采集点）：
- 准时率：PurchaseIn（已审核）的 in_date <= PurchaseOrder.delivery_date 记准时；
          交期为空或入库单无来源采购单的，不计入分母。
- 合格率：QcOrder(qc_type='iqc', status='judged') 的 pass_qty / (pass_qty + fail_qty)；
          数量口径而非单数口径，避免大小批同权。
- 退货率：PurchaseReturnItem.quantity / PurchaseInItem.quantity（同期间同供应商）。

评分：准时率 40% + 合格率 40% + 退货健康度 20%，退货健康度 = 100 - 退货率(%)。
无数据的指标按中性 60 分计，不因为「没交货」就扣成 0。
"""
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import DecimalField, F, Sum, Value
from django.db.models.functions import Coalesce

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.base_model import Supplier
from core.erp.purchase_model import (
    PurchaseIn,
    PurchaseInItem,
    PurchaseReturn,
    PurchaseReturnItem,
)
from core.erp.qc_model import QcOrder
from core.erp.supplier_score_model import SupplierScoreCard

W_ON_TIME = Decimal('0.4')
W_QUALIFIED = Decimal('0.4')
W_RETURN = Decimal('0.2')
NEUTRAL = Decimal('60')

_ZERO = Value(Decimal('0'), output_field=DecimalField(max_digits=18, decimal_places=4))


def _pct(numerator, denominator) -> Decimal:
    if not denominator:
        return Decimal('0')
    return (Decimal(numerator) / Decimal(denominator) * Decimal('100')).quantize(Decimal('0.01'))


def _grade_of(score: Decimal):
    if score >= 90:
        return 'A'
    if score >= 75:
        return 'B'
    if score >= 60:
        return 'C'
    return 'D'


def compute_supplier_score(supplier_id, start: date, end: date) -> dict:
    """计算单供应商单周期三指标 + 综合分，返回含可追溯单据号的明细。"""
    # ---- 准时率 ----
    receipts = (
        PurchaseIn.objects.filter(
            supplier_id=supplier_id,
            is_deleted=False,
            status='approved',
            in_date__gte=start,
            in_date__lte=end,
        )
        .select_related('purchase_order')
        .values('id', 'number', 'in_date', 'purchase_order__delivery_date')
    )
    receipt_count = 0
    on_time_count = 0
    late_receipts = []
    for r in receipts:
        due = r['purchase_order__delivery_date']
        if not due:
            continue
        receipt_count += 1
        if r['in_date'] <= due:
            on_time_count += 1
        else:
            late_receipts.append({'number': r['number'], 'due': str(due), 'in': str(r['in_date'])})

    # ---- 合格率 ----
    iqc = QcOrder.objects.filter(
        supplier_id=supplier_id,
        is_deleted=False,
        qc_type='iqc',
        status='judged',
        judge_date__gte=start,
        judge_date__lte=end,
    ).aggregate(
        qty=Coalesce(Sum(F('pass_qty') + F('fail_qty')), _ZERO),
        pass_qty=Coalesce(Sum('pass_qty'), _ZERO),
    )
    iqc_qty = iqc['qty'] or Decimal('0')
    iqc_pass_qty = iqc['pass_qty'] or Decimal('0')
    reject_iqc = list(
        QcOrder.objects.filter(
            supplier_id=supplier_id,
            is_deleted=False,
            qc_type='iqc',
            status='judged',
            judgment__in=('reject', 'rework', 'scrap'),
            judge_date__gte=start,
            judge_date__lte=end,
        ).values_list('number', flat=True)[:20]
    )

    # ---- 退货率 ----
    receive_qty = (
        PurchaseInItem.objects.filter(
            purchase_in__supplier_id=supplier_id,
            purchase_in__is_deleted=False,
            purchase_in__status='approved',
            purchase_in__in_date__gte=start,
            purchase_in__in_date__lte=end,
            is_deleted=False,
        ).aggregate(total=Coalesce(Sum('quantity'), _ZERO))['total']
        or Decimal('0')
    )
    return_qty = (
        PurchaseReturnItem.objects.filter(
            purchase_return__supplier_id=supplier_id,
            purchase_return__is_deleted=False,
            purchase_return__status='approved',
            purchase_return__return_date__gte=start,
            purchase_return__return_date__lte=end,
            is_deleted=False,
        ).aggregate(total=Coalesce(Sum('quantity'), _ZERO))['total']
        or Decimal('0')
    )
    returns = list(
        PurchaseReturn.objects.filter(
            supplier_id=supplier_id,
            is_deleted=False,
            status='approved',
            return_date__gte=start,
            return_date__lte=end,
        ).values_list('number', flat=True)[:20]
    )

    on_time_rate = _pct(on_time_count, receipt_count)
    qualified_rate = _pct(iqc_pass_qty, iqc_qty)
    return_rate = _pct(return_qty, receive_qty)

    # ---- 综合分（无数据项取中性分）----
    on_time_part = on_time_rate if receipt_count else NEUTRAL
    qualified_part = qualified_rate if iqc_qty else NEUTRAL
    return_part = (
        max(Decimal('0'), Decimal('100') - return_rate) if receive_qty else NEUTRAL
    )
    score = (
        W_ON_TIME * on_time_part + W_QUALIFIED * qualified_part + W_RETURN * return_part
    ).quantize(Decimal('0.01'))

    return {
        'supplier_id': str(supplier_id),
        'period_start': start,
        'period_end': end,
        'receipt_count': receipt_count,
        'on_time_count': on_time_count,
        'on_time_rate': on_time_rate,
        'iqc_qty': iqc_qty,
        'iqc_pass_qty': iqc_pass_qty,
        'qualified_rate': qualified_rate,
        'receive_qty': receive_qty,
        'return_qty': return_qty,
        'return_rate': return_rate,
        'score': score,
        'suggested_grade': _grade_of(score),
        'detail': {
            'late_receipts': late_receipts[:20],
            'reject_iqc': reject_iqc,
            'returns': returns,
        },
    }


def month_range(period: str) -> tuple:
    """'2026-11' → (date(2026,11,1), date(2026,11,30))；空则取上月。"""
    if not period:
        first_this = date.today().replace(day=1)
        end = first_this - timedelta(days=1)
        start = end.replace(day=1)
        return start, end
    try:
        year, month = period.split('-')
        start = date(int(year), int(month), 1)
    except (ValueError, AttributeError):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '期间格式应为 YYYY-MM')
    next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return start, next_month - timedelta(days=1)


@transaction.atomic
def refresh_supplier_scores(period=None, supplier_ids=None, operator=None) -> dict:
    """批量重算并落快照（同期覆盖）。只算有采购往来的供应商，避免空卡片。"""
    start, end = month_range(period)
    qs = Supplier.objects.filter(is_deleted=False, is_active=True)
    if supplier_ids:
        qs = qs.filter(id__in=supplier_ids)
    # 有往来的供应商并集
    active_ids = set(
        PurchaseIn.objects.filter(
            is_deleted=False, status='approved', in_date__gte=start, in_date__lte=end
        ).values_list('supplier_id', flat=True)
    ) | set(
        QcOrder.objects.filter(
            is_deleted=False, qc_type='iqc', status='judged',
            judge_date__gte=start, judge_date__lte=end,
        ).values_list('supplier_id', flat=True)
    )
    created = 0
    cards = []
    for supplier in qs:
        if str(supplier.id) not in {str(i) for i in active_ids}:
            continue
        data = compute_supplier_score(supplier.id, start, end)
        card, _ = SupplierScoreCard.objects.update_or_create(
            supplier=supplier,
            period_start=start,
            is_deleted=False,
            defaults={
                'period_end': data['period_end'],
                'receipt_count': data['receipt_count'],
                'on_time_count': data['on_time_count'],
                'on_time_rate': data['on_time_rate'],
                'iqc_qty': data['iqc_qty'],
                'iqc_pass_qty': data['iqc_pass_qty'],
                'qualified_rate': data['qualified_rate'],
                'receive_qty': data['receive_qty'],
                'return_qty': data['return_qty'],
                'return_rate': data['return_rate'],
                'score': data['score'],
                'suggested_grade': data['suggested_grade'],
                'detail': data['detail'],
                'computed_at': datetime.now(),
                'sys_modifier': operator,
            },
        )
        cards.append(card)
        created += 1
    result = {
        'period': f'{start.isoformat()} ~ {end.isoformat()}',
        'refreshed': created,
        'suppliers': [str(c.supplier_id) for c in cards],
    }
    # S76：环境变量 SRM_SCORE_AUTO_APPLY_GRADE=true 时，刷新后自动回写 grade
    import os

    auto = str(os.environ.get('SRM_SCORE_AUTO_APPLY_GRADE', '')).lower() in (
        '1',
        'true',
        'yes',
    )
    if auto and cards:
        applied = apply_suggested_grades(
            period=f'{start.year:04d}-{start.month:02d}',
            supplier_ids=[str(c.supplier_id) for c in cards],
            operator=operator,
            only_if_changed=True,
        )
        result['auto_applied'] = applied
    return result


@transaction.atomic
def apply_suggested_grades(
    *,
    period: str = None,
    supplier_ids=None,
    operator=None,
    only_if_changed: bool = True,
) -> dict:
    """S76：将指定期间快照的 suggested_grade 回写到 Supplier.grade。

    默认只改「建议等级 ≠ 当前等级」的；冻结/黑名单供应商跳过（档案状态优先）。
    """
    from core.erp.srm_service import set_supplier_grade

    start, end = month_range(period)
    qs = SupplierScoreCard.objects.filter(
        is_deleted=False,
        period_start=start,
        period_end=end,
    ).select_related('supplier')
    if supplier_ids:
        qs = qs.filter(supplier_id__in=supplier_ids)

    applied, skipped = [], []
    for card in qs:
        supplier = card.supplier
        grade = (card.suggested_grade or '').strip().upper()
        if grade not in ('A', 'B', 'C', 'D'):
            skipped.append({'supplier_id': str(supplier.id), 'reason': 'no_suggested_grade'})
            continue
        if supplier.coop_status in ('frozen', 'blacklist'):
            skipped.append({'supplier_id': str(supplier.id), 'reason': f'coop_{supplier.coop_status}'})
            continue
        old_grade = supplier.grade
        if only_if_changed and old_grade == grade:
            skipped.append({'supplier_id': str(supplier.id), 'reason': 'unchanged'})
            continue
        set_supplier_grade(supplier.id, grade, operator=operator)
        applied.append({
            'supplier_id': str(supplier.id),
            'supplier_name': supplier.name,
            'from': old_grade,
            'to': grade,
            'score': str(card.score),
        })
    return {
        'period': f'{start.isoformat()} ~ {end.isoformat()}',
        'applied': applied,
        'skipped': skipped,
        'applied_count': len(applied),
    }


def get_supplier_score(supplier_id, months: int = 3) -> dict:
    """近 N 个月绩效卡片（历史快照）+ 最新一期的实时明细（可追溯单据）。"""
    supplier = Supplier.objects.filter(id=supplier_id, is_deleted=False).first()
    if not supplier:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '供应商不存在', status_code=404)
    cards = list(
        SupplierScoreCard.objects.filter(
            supplier=supplier, is_deleted=False
        ).order_by('-period_start')[: max(1, min(months, 24))]
    )
    latest = cards[0] if cards else None
    live = None
    if latest:
        live = compute_supplier_score(supplier.id, latest.period_start, latest.period_end)
    return {
        'supplier': {
            'id': str(supplier.id),
            'number': supplier.number,
            'name': supplier.name,
            'grade': supplier.grade,
            'coop_status': supplier.coop_status,
        },
        'cards': [
            {
                'period_start': str(c.period_start),
                'period_end': str(c.period_end),
                'on_time_rate': str(c.on_time_rate),
                'qualified_rate': str(c.qualified_rate),
                'return_rate': str(c.return_rate),
                'score': str(c.score),
                'suggested_grade': c.suggested_grade,
                'receipt_count': c.receipt_count,
                'iqc_qty': str(c.iqc_qty),
                'return_qty': str(c.return_qty),
                'computed_at': c.computed_at.strftime('%Y-%m-%d %H:%M') if c.computed_at else None,
            }
            for c in cards
        ],
        'latest_detail': live['detail'] if live else {},
    }


def score_ranking(period=None, limit: int = 50) -> list:
    """按期间绩效排行（无快照时返回空）。"""
    start, _ = month_range(period)
    rows = (
        SupplierScoreCard.objects.filter(
            period_start=start, is_deleted=False
        )
        .select_related('supplier')
        .order_by('-score')[:limit]
    )
    return [
        {
            'supplier_id': str(r.supplier_id),
            'supplier_number': r.supplier.number,
            'supplier_name': r.supplier.name,
            'grade': r.supplier.grade,
            'on_time_rate': str(r.on_time_rate),
            'qualified_rate': str(r.qualified_rate),
            'return_rate': str(r.return_rate),
            'score': str(r.score),
            'suggested_grade': r.suggested_grade,
        }
        for r in rows
    ]
