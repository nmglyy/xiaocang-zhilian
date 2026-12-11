# -*- coding: utf-8 -*-
"""S19：超领审批"""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from common.business_exceptions import BusinessException, raise_business_error
from common.error_codes import ErrorCode
from core.erp.manufacture_model import WorkOrder, WorkOrderMaterial
from core.erp.mfg_ext_model import OverIssueRequest, OverIssueRequestLine
from core.erp.mfg_ext_service import get_manufacture_setting, over_issue_allowed_qty
from core.erp.money_utils import to_money


def _qty(v) -> Decimal:
    return to_money(v or 0, '0.0001')


def _assert_wo_issueable(wo: WorkOrder):
    if wo.status in ('closed', 'cancelled', 'completed', 'draft'):
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            f'工单状态为{wo.get_status_display()}，不可超领申请',
        )


@transaction.atomic
def create_over_issue_request(
    work_order: WorkOrder,
    lines: list[dict],
    *,
    reason: str,
    remark: str | None = None,
    submit: bool = True,
    user=None,
) -> OverIssueRequest:
    """
    lines: [{material_id, extra_qty}]
    extra_qty = 超出「计划×(1+容差)−已领」之外还要领的数量。
    """
    _assert_wo_issueable(work_order)
    if not reason or not str(reason).strip():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '申请原因必填')
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '超领明细不能为空')

    mats = {
        str(m.material_id): m
        for m in work_order.materials.select_related('material').all()
    }
    req = OverIssueRequest(
        number=OverIssueRequest.get_number(),
        work_order=work_order,
        status='pending' if submit else 'draft',
        reason=reason.strip(),
        remark=remark,
    )
    if user is not None:
        req.sys_creator = user
    req.save()

    seen = set()
    for raw in lines:
        mid = str(raw.get('material_id') or '')
        extra = _qty(raw.get('extra_qty'))
        if not mid or mid in seen:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '物料无效或重复')
        if mid not in mats:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'物料不在工单用料中: {mid}')
        if extra <= 0:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '额外可领数量必须大于 0')
        seen.add(mid)
        OverIssueRequestLine.objects.create(
            request=req, material_id=mid, extra_qty=extra, used_qty=0
        )
    return req


@transaction.atomic
def submit_over_issue_request(req: OverIssueRequest) -> OverIssueRequest:
    if req.status != 'draft':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅草稿可提交')
    req.status = 'pending'
    req.save(update_fields=['status', 'sys_update_datetime'])
    return req


@transaction.atomic
def approve_over_issue_request(req: OverIssueRequest, *, user=None) -> OverIssueRequest:
    if req.status != 'pending':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅待审可批准')
    req.status = 'approved'
    req.approved_at = timezone.now()
    req.approved_by = getattr(user, 'username', None) or str(getattr(user, 'id', '') or '')
    req.save(update_fields=['status', 'approved_at', 'approved_by', 'sys_update_datetime'])
    return req


@transaction.atomic
def reject_over_issue_request(
    req: OverIssueRequest, *, reason: str | None = None, user=None
) -> OverIssueRequest:
    if req.status != 'pending':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅待审可驳回')
    req.status = 'rejected'
    req.reject_reason = reason
    req.approved_at = timezone.now()
    req.approved_by = getattr(user, 'username', None) or str(getattr(user, 'id', '') or '')
    req.save(
        update_fields=[
            'status',
            'reject_reason',
            'approved_at',
            'approved_by',
            'sys_update_datetime',
        ]
    )
    return req


def allowed_issue_qty(
    line: WorkOrderMaterial,
    *,
    over_issue_request: OverIssueRequest | None = None,
) -> Decimal:
    """可领上限 = 容差内可领 + 已批超领剩余。"""
    base = over_issue_allowed_qty(line.planned_qty, line.issued_qty)
    extra = Decimal('0')
    if over_issue_request and over_issue_request.status == 'approved':
        ol = over_issue_request.lines.filter(material_id=line.material_id).first()
        if ol:
            extra = max(_qty(ol.extra_qty) - _qty(ol.used_qty), Decimal('0'))
    return base + extra


@transaction.atomic
def consume_over_issue_on_issue(
    over_issue_request: OverIssueRequest | None,
    issue_rows: list[dict],
    *,
    pre_issued: dict[str, Decimal] | None = None,
) -> None:
    """领料成功后扣减超领单已用数量；全部用完则标 used。"""
    if not over_issue_request or over_issue_request.status != 'approved':
        return
    pre = pre_issued or {}
    for row in issue_rows:
        line: WorkOrderMaterial = row['line']
        mid = str(line.material_id)
        planned_qty = _qty(row['planned_qty'])
        before = pre.get(mid, _qty(line.issued_qty) - planned_qty)
        base_cap = over_issue_allowed_qty(line.planned_qty, before)
        over_part = max(planned_qty - max(base_cap, Decimal('0')), Decimal('0'))
        if over_part <= 0:
            continue
        ol = (
            OverIssueRequestLine.objects.select_for_update()
            .filter(request=over_issue_request, material_id=mid)
            .first()
        )
        if not ol:
            continue
        remain = _qty(ol.extra_qty) - _qty(ol.used_qty)
        use = min(over_part, remain)
        ol.used_qty = _qty(ol.used_qty) + use
        ol.save(update_fields=['used_qty', 'sys_update_datetime'])

    all_used = True
    for ol in over_issue_request.lines.all():
        if _qty(ol.used_qty) < _qty(ol.extra_qty):
            all_used = False
            break
    if all_used:
        over_issue_request.status = 'used'
        over_issue_request.save(update_fields=['status', 'sys_update_datetime'])


def require_approval_for_over() -> bool:
    return bool(get_manufacture_setting().require_over_issue_approval)


def issue_limits(work_order: WorkOrder, *, over_issue_request_id: str | None = None) -> dict:
    """S54：领料上限速查——前端据此设置输入框上限，不再自己算「计划−已领」。

    口径必须与后端校验**完全一致**：容差内可领 + 所选超领单的剩余额度。
    多张已批超领单不累加——消费时只扣一张单，累加会让界面承诺后端兑现不了的数量。
    """
    from core.erp.mfg_ext_service import get_manufacture_setting

    req = None
    if over_issue_request_id:
        req = (
            OverIssueRequest.objects.filter(
                id=over_issue_request_id, work_order=work_order, is_deleted=False
            )
            .prefetch_related('lines')
            .first()
        )
        if not req:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '超领审批单不存在', status_code=404)
        if req.status != 'approved':
            raise_business_error(
                ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅已批准的超领单可用于领料'
            )

    approved = list(
        OverIssueRequest.objects.filter(
            work_order=work_order, status='approved', is_deleted=False
        )
        .prefetch_related('lines__material')
        .order_by('sys_create_datetime')
    )
    cfg = get_manufacture_setting()

    rows = []
    for line in work_order.materials.select_related('material').all():
        base = over_issue_allowed_qty(line.planned_qty, line.issued_qty)
        extra = Decimal('0')
        if req:
            ol = next(
                (x for x in req.lines.all() if str(x.material_id) == str(line.material_id)),
                None,
            )
            if ol:
                extra = max(_qty(ol.extra_qty) - _qty(ol.used_qty), Decimal('0'))
        rows.append(
            {
                'material_id': str(line.material_id),
                'material_number': line.material.number if line.material_id else None,
                'material_name': line.material.name if line.material_id else None,
                'unit_name': line.material.unit.name if line.material_id and line.material.unit_id else None,
                'planned_qty': line.planned_qty,
                'issued_qty': line.issued_qty,
                'tol_remain': base,
                'approved_extra': extra,
                'cap': base + extra,
            }
        )

    return {
        'work_order_id': str(work_order.id),
        'work_order_number': work_order.number,
        'tolerance_pct': cfg.over_issue_tolerance_pct,
        'require_approval': bool(cfg.require_over_issue_approval),
        'over_issue_request_id': str(req.id) if req else None,
        'approved_requests': [
            {
                'id': str(r.id),
                'number': r.number,
                'reason': r.reason,
                'approved_by': r.approved_by,
                'approved_at': r.approved_at,
                'lines': [
                    {
                        'material_id': str(x.material_id),
                        'material_number': x.material.number if x.material_id else None,
                        'material_name': x.material.name if x.material_id else None,
                        'extra_qty': x.extra_qty,
                        'used_qty': x.used_qty,
                        'remaining': max(
                            _qty(x.extra_qty) - _qty(x.used_qty), Decimal('0')
                        ),
                    }
                    for x in r.lines.all()
                ],
            }
            for r in approved
        ],
        'rows': rows,
    }


# ==================== S59：超领审批独立页（分页 / 批量审批 / 导出） ====================

MAX_BATCH = 200


def over_issue_qs(
    *,
    status: str | None = None,
    work_order_id: str | None = None,
    keyword: str | None = None,
):
    qs = (
        OverIssueRequest.objects.filter(is_deleted=False)
        .select_related('work_order')
        .order_by('-sys_create_datetime')
    )
    if status:
        qs = qs.filter(status=status)
    if work_order_id:
        qs = qs.filter(work_order_id=work_order_id)
    if keyword and keyword.strip():
        kw = keyword.strip()
        # 单号和工单号一起搜：审批人从待办跳过来，手里往往只有其中一个
        qs = qs.filter(Q(number__icontains=kw) | Q(work_order__number__icontains=kw))
    return qs


def over_issue_summary(qs) -> dict:
    """待审概览：与待办中心「超领待审」同口径（只数 pending）。"""
    pending = qs.filter(status='pending')
    count = pending.count()
    oldest = (
        pending.order_by('sys_create_datetime')
        .values_list('sys_create_datetime', flat=True)
        .first()
    )
    age = (timezone.now() - oldest).days if oldest else 0
    return {'pending': count, 'oldest_days': age}


def extra_total(req: OverIssueRequest) -> Decimal:
    return sum((_qty(l.extra_qty) for l in req.lines.all()), Decimal('0'))


def pending_days(req: OverIssueRequest) -> int | None:
    if req.status != 'pending':
        return None
    return (timezone.now() - req.sys_create_datetime).days


def _material_text(req: OverIssueRequest) -> str:
    return '；'.join(
        f'{l.material.number if l.material_id else "?"} +{_qty(l.extra_qty)}'
        for l in req.lines.all()
    )


def over_issue_export_rows(
    *,
    status: str | None = None,
    work_order_id: str | None = None,
    keyword: str | None = None,
) -> tuple[list, list]:
    """与分页列表同口径导出（不加 limit，供线下跟进）。"""
    from django.utils import formats

    qs = over_issue_qs(status=status, work_order_id=work_order_id, keyword=keyword)
    header = [
        '单号',
        '工单',
        '状态',
        '物料/额外量',
        '额外量合计',
        '申请原因',
        '滞留天数',
        '审批人',
        '审批/驳回时间',
        '驳回原因',
    ]
    rows = []
    for r in qs.prefetch_related('lines__material'):
        rows.append(
            [
                r.number,
                r.work_order.number if r.work_order_id else '',
                r.get_status_display(),
                _material_text(r),
                str(extra_total(r)),
                r.reason or '',
                str(pending_days(r) or ''),
                r.approved_by or '',
                formats.localize(r.approved_at) if r.approved_at else '',
                r.reject_reason or '',
            ]
        )
    return header, rows


def batch_decide_over_issue(
    req_ids: list[str], *, action: str, reason: str | None = None, user=None
) -> dict:
    """批量批准/驳回：逐单独立处理，一张旧单不挡整批。

    批准队列的现实是「里面混着几张早已被别人处理掉的单」——全有或全无
    会逼用户一张张挑出来再重来。所以部分成功，逐单回报失败原因。
    """
    if action not in ('approve', 'reject'):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR, f'未知的批量操作: {action}'
        )
    if action == 'reject':
        # 驳回是给申请人的一句话反馈，空话不如不回
        if not (reason or '').strip():
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '驳回必须填写原因')
        reason = reason.strip()

    # 去重保序：同一单选两次不该消耗两次处理机会
    seen: set[str] = set()
    ids = [x for x in (str(i) for i in req_ids or []) if x and not (x in seen or seen.add(x))]
    if not ids:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请先勾选要处理的单据')
    if len(ids) > MAX_BATCH:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR, f'一次最多处理 {MAX_BATCH} 张，请分批'
        )

    ok_count = 0
    failed: list[dict] = []
    for rid in ids:
        obj = OverIssueRequest.objects.filter(id=rid, is_deleted=False).first()
        if not obj:
            failed.append({'id': rid, 'number': '', 'error': '单据不存在'})
            continue
        try:
            if action == 'approve':
                approve_over_issue_request(obj, user=user)
            else:
                reject_over_issue_request(obj, reason=reason, user=user)
            ok_count += 1
        except BusinessException as e:
            failed.append({'id': rid, 'number': obj.number, 'error': e.message})

    return {
        'action': action,
        'succeeded': ok_count,
        'failed': failed,
        'total': len(ids),
    }


# ==================== S68：超领统计看板 ====================

from django.db.models import Count, Sum


def over_issue_stats(month: str | None = None) -> dict:
    """超领统计。口径：

    - 月份按**申请创建时间**归属（超领发生时间，不是审批时间）；
    - 「已生效」= approved + used（真正多领了料）；pending 在途、
      rejected 被否、draft/void 未发生——分开列，不混进数量口径；
    - extra_qty 是明细里的「额外可领数量」，used_qty 是实际领走部分；
    - 排名两维：工单 / 物料，按 extra_qty 降序取 top 10。

    month 形如 '2026-11'；非法或缺省都回落到当月（带参契约宁可回落
    也别 500——看板页面月份选择器传脏值不应该炸整个页面）。
    """
    match = re.fullmatch(r'(\d{4})-(\d{2})', month or '')
    now = timezone.now()
    # USE_TZ=False 时 timezone.now() 是 naive，localtime 会炸——
    # 与 todo_center_service._today 同款防御
    today = (
        timezone.localtime(now) if timezone.is_aware(now) else now
    ).date()
    if match:
        year, mon = int(match.group(1)), int(match.group(2))
        if not 1 <= mon <= 12:
            year, mon = today.year, today.month
    else:
        year, mon = today.year, today.month
    start = date(year, mon, 1)
    end = date(year + (mon == 12), (mon % 12) + 1, 1)

    base = OverIssueRequest.objects.filter(
        is_deleted=False,
        sys_create_datetime__gte=datetime.combine(start, datetime.min.time()),
        sys_create_datetime__lt=datetime.combine(end, datetime.min.time()),
    )
    by_status = {
        row['status']: row['cnt']
        for row in base.values('status').annotate(cnt=Count('id'))
    }
    effective = base.filter(status__in=('approved', 'used'))
    lines = OverIssueRequestLine.objects.filter(
        is_deleted=False, request__in=effective
    )
    agg = lines.aggregate(extra=Sum('extra_qty'), used=Sum('used_qty'))
    effective_count = effective.count()

    by_work_order = list(
        lines.values(
            'request__work_order_id',
            'request__work_order__number',
            'request__work_order__product__name',
        )
        .annotate(
            requests=Count('request_id', distinct=True),
            extra_qty=Sum('extra_qty'),
            used_qty=Sum('used_qty'),
        )
        .order_by('-extra_qty')[:10]
    )
    by_material = list(
        lines.values('material_id', 'material__number', 'material__name')
        .annotate(
            requests=Count('request_id', distinct=True),
            extra_qty=Sum('extra_qty'),
            used_qty=Sum('used_qty'),
        )
        .order_by('-extra_qty')[:10]
    )

    def _row_wo(r):
        return {
            'work_order_id': str(r['request__work_order_id']),
            'number': r['request__work_order__number'],
            'product_name': r['request__work_order__product__name'],
            'requests': r['requests'],
            'extra_qty': _qty(r['extra_qty']),
            'used_qty': _qty(r['used_qty']),
        }

    def _row_material(r):
        return {
            'goods_id': str(r['material_id']),
            'number': r['material__number'],
            'name': r['material__name'],
            'requests': r['requests'],
            'extra_qty': _qty(r['extra_qty']),
            'used_qty': _qty(r['used_qty']),
        }

    return {
        'month': f'{year:04d}-{mon:02d}',
        'status_counts': {
            'pending': by_status.get('pending', 0),
            'approved': by_status.get('approved', 0) + by_status.get('used', 0),
            'rejected': by_status.get('rejected', 0),
            'other': by_status.get('draft', 0) + by_status.get('void', 0),
        },
        'effective_requests': effective_count,
        'total_extra_qty': _qty(agg['extra']),
        'total_used_qty': _qty(agg['used']),
        'by_work_order': [_row_wo(r) for r in by_work_order],
        'by_material': [_row_material(r) for r in by_material],
    }
