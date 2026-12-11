# -*- coding: utf-8 -*-
"""S12：质检服务 — 报检 / 判定 / 门禁 / 追溯"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Count, Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.money_utils import to_money
from core.erp.qc_model import QcDefectStat, QcGateConfig, QcOrder, QcOrderLine


def _qty(value) -> Decimal:
    return to_money(value or 0, '0.0001')


def get_gate_config() -> QcGateConfig:
    cfg = QcGateConfig.objects.filter(is_deleted=False).order_by('sys_create_datetime').first()
    if cfg:
        return cfg
    return QcGateConfig.objects.create()


@transaction.atomic
def update_gate_config(
    *,
    block_complete_on_fail: bool | None = None,
    require_ipqc_before_report: bool | None = None,
    require_fqc_before_complete: bool | None = None,
    remark: str | None = None,
) -> QcGateConfig:
    cfg = get_gate_config()
    if block_complete_on_fail is not None:
        cfg.block_complete_on_fail = block_complete_on_fail
    if require_ipqc_before_report is not None:
        cfg.require_ipqc_before_report = require_ipqc_before_report
    if require_fqc_before_complete is not None:
        cfg.require_fqc_before_complete = require_fqc_before_complete
    if remark is not None:
        cfg.remark = remark
    cfg.save()
    return cfg


def resolve_aql_plan(inspect_qty: Decimal, aql_plan_id: str | None = None):
    """按批量匹配 AQL 方案；显式 ID 优先。"""
    from core.erp.qc_model import QcAqlPlan

    if aql_plan_id:
        return QcAqlPlan.objects.filter(id=aql_plan_id, is_active=True).first()
    qty = _qty(inspect_qty)
    return (
        QcAqlPlan.objects.filter(
            is_active=True, lot_size_min__lte=qty, lot_size_max__gte=qty
        )
        .order_by('lot_size_min')
        .first()
    )


def _sample_qty(
    scheme: str,
    inspect_qty: Decimal,
    sample_qty: Decimal | None,
    aql_plan=None,
) -> Decimal:
    if scheme == 'exempt':
        return Decimal('0')
    if scheme == 'full':
        return inspect_qty
    # sample：优先 AQL 方案样本量，其次显式 sample_qty，否则 10%
    if aql_plan is not None:
        return min(_qty(aql_plan.sample_size), inspect_qty) if inspect_qty > 0 else Decimal('0')
    if sample_qty is not None and _qty(sample_qty) > 0:
        return min(_qty(sample_qty), inspect_qty)
    if inspect_qty <= 0:
        return Decimal('0')
    ratio = to_money(inspect_qty * Decimal('0.1'), '0.0001')
    return max(ratio, Decimal('1')) if inspect_qty >= 1 else inspect_qty


@transaction.atomic
def create_qc_order(
    *,
    qc_type: str,
    product_id: str,
    inspect_qty,
    scheme: str = 'full',
    sample_qty=None,
    supplier_id: str | None = None,
    work_order_id: str | None = None,
    work_order_op_id: str | None = None,
    purchase_in_id: str | None = None,
    purchase_in_number: str | None = None,
    batch_no: str | None = None,
    aql_plan_id: str | None = None,
    remark: str | None = None,
    number: str | None = None,
    lines: list[dict] | None = None,
    user=None,
) -> QcOrder:
    if qc_type not in ('iqc', 'ipqc', 'fqc'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '检验类型无效')
    if scheme not in ('full', 'sample', 'exempt'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '抽样方案无效')
    qty = _qty(inspect_qty)
    if qty < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '送检数量无效')
    if qc_type == 'fqc' and not work_order_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'FQC 必须关联工单')
    if qc_type == 'ipqc' and not work_order_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'IPQC 必须关联工单')

    aql = resolve_aql_plan(qty, aql_plan_id) if scheme == 'sample' else None
    sampled = _sample_qty(scheme, qty, sample_qty, aql_plan=aql)
    order = QcOrder(
        number=number or QcOrder.get_number(),
        qc_type=qc_type,
        scheme=scheme,
        sample_qty=sampled,
        inspect_qty=qty,
        product_id=product_id,
        supplier_id=supplier_id,
        work_order_id=work_order_id,
        work_order_op_id=work_order_op_id,
        purchase_in_id=purchase_in_id,
        purchase_in_number=purchase_in_number,
        batch_no=batch_no,
        aql_plan=aql,
        status='inspecting' if scheme != 'exempt' else 'judged',
        judgment='pass' if scheme == 'exempt' else 'pending',
        inspect_date=date.today(),
        judge_date=date.today() if scheme == 'exempt' else None,
        pass_qty=qty if scheme == 'exempt' else Decimal('0'),
        remark=remark,
    )
    if user is not None:
        order.sys_creator = user
    order.save()
    if lines:
        _replace_qc_lines(order, lines)
    return order


def _replace_qc_lines(order: QcOrder, lines: list[dict]) -> None:
    """整体替换检验项明细；空名称的行忽略。"""
    order.lines.all().delete()
    for idx, raw in enumerate(lines, start=1):
        name = (raw.get('item_name') or '').strip()
        if not name:
            continue
        result = raw.get('result') or 'pass'
        if result not in ('pass', 'fail', 'na'):
            result = 'pass'
        QcOrderLine.objects.create(
            qc_order=order,
            seq=raw.get('seq') or idx,
            item_name=name[:64],
            standard_value=(raw.get('standard_value') or None),
            actual_value=(raw.get('actual_value') or None),
            result=result,
            defect_qty=_qty(raw.get('defect_qty') or 0),
            remark=(raw.get('remark') or None),
        )


@transaction.atomic
def judge_qc_order(
    order: QcOrder,
    *,
    judgment: str,
    pass_qty=None,
    fail_qty=None,
    defect_code: str | None = None,
    defect_reason: str | None = None,
    defects: list[dict] | None = None,
    lines: list[dict] | None = None,
    remark: str | None = None,
) -> QcOrder:
    if order.status == 'cancelled':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '检验单已取消')
    if judgment not in ('pass', 'concession', 'reject', 'rework', 'scrap'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '判定结果无效')

    p_qty = _qty(pass_qty) if pass_qty is not None else (
        order.inspect_qty if judgment in ('pass', 'concession') else Decimal('0')
    )
    f_qty = _qty(fail_qty) if fail_qty is not None else (
        Decimal('0') if judgment in ('pass', 'concession') else order.inspect_qty
    )
    if judgment == 'pass' and f_qty > 0 and p_qty <= 0:
        p_qty = max(order.inspect_qty - f_qty, Decimal('0'))

    order.judgment = judgment
    order.pass_qty = p_qty
    order.fail_qty = f_qty
    order.defect_code = defect_code
    order.defect_reason = defect_reason
    order.status = 'judged'
    order.judge_date = date.today()
    if remark:
        order.remark = remark
    order.save()

    if lines is not None:
        _replace_qc_lines(order, lines)
    if judgment in ('pass', 'concession') and order.lines.filter(result='fail').exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '存在不合格检验项，不能判合格')

    if defects:
        order.defects.all().delete()
        for d in defects:
            code = d.get('defect_code') or defect_code or 'OTHER'
            reason = d.get('defect_reason') or defect_reason or code
            QcDefectStat.objects.create(
                qc_order=order,
                defect_code=code,
                defect_reason=reason,
                quantity=_qty(d.get('quantity') or f_qty or 0),
            )
    elif defect_code or defect_reason:
        order.defects.all().delete()
        QcDefectStat.objects.create(
            qc_order=order,
            defect_code=defect_code or 'OTHER',
            defect_reason=defect_reason or defect_code or 'OTHER',
            quantity=f_qty or order.inspect_qty,
        )

    # IQC 拒收：尝试生成采购退货草稿（M5-01）
    if order.qc_type == 'iqc' and judgment == 'reject':
        _try_create_purchase_return(order, fail_qty=f_qty)
    return order


def _try_create_purchase_return(order: QcOrder, *, fail_qty: Decimal) -> None:
    """IQC 不合格触发采购退货草稿；无采购入库关联则跳过。"""
    if order.purchase_return_id:
        return
    if not order.purchase_in_id and not order.supplier_id:
        return
    try:
        from core.erp.purchase_model import PurchaseIn, PurchaseReturn, PurchaseReturnItem

        pin = None
        if order.purchase_in_id:
            pin = PurchaseIn.objects.filter(id=order.purchase_in_id).first()
        supplier_id = order.supplier_id or (pin.supplier_id if pin else None)
        warehouse_id = pin.warehouse_id if pin else None
        if not supplier_id or not warehouse_id:
            return
        goods = order.product
        if not goods or not goods.unit_id:
            return
        qty = _qty(fail_qty) or _qty(order.inspect_qty)
        if qty <= 0:
            return
        pr = PurchaseReturn(
            number=PurchaseReturn.get_number(),
            purchase_in=pin,
            supplier_id=supplier_id,
            warehouse_id=warehouse_id,
            return_date=date.today(),
            status='draft',
            remark=f'IQC 拒收触发 {order.number}',
        )
        # 兼容不同字段名
        for field, value in [
            ('total_quantity', qty),
            ('total_amount', Decimal('0')),
        ]:
            if hasattr(pr, field):
                setattr(pr, field, value)
        pr.save()
        PurchaseReturnItem.objects.create(
            purchase_return=pr,
            goods_id=order.product_id,
            unit_id=goods.unit_id,
            quantity=qty,
            price=Decimal('0'),
        )
        order.purchase_return_id = str(pr.id)
        order.purchase_return_number = pr.number
        order.save(
            update_fields=['purchase_return_id', 'purchase_return_number', 'sys_update_datetime']
        )
    except Exception:
        # 不因退货草稿失败阻断质检判定
        return


@transaction.atomic
def cancel_qc_order(order: QcOrder) -> QcOrder:
    if order.status == 'judged':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已判定不可取消')
    order.status = 'cancelled'
    order.save(update_fields=['status', 'sys_update_datetime'])
    return order


def assert_fqc_allows_complete(work_order) -> None:
    """完工缴库门禁：默认放行；开启后须有合格/让步 FQC，且不合格阻断。"""
    cfg = get_gate_config()
    wo_id = str(work_order.id)
    fqc_qs = QcOrder.objects.filter(
        work_order_id=wo_id, qc_type='fqc', status='judged', is_deleted=False
    )
    if cfg.require_fqc_before_complete and not fqc_qs.exists():
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            '已开启 FQC 门禁，请先完成完工检验再缴库',
        )
    if not cfg.block_complete_on_fail:
        return
    bad = fqc_qs.filter(judgment__in=('reject', 'rework', 'scrap')).exists()
    if bad:
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            'FQC 判定不合格，已阻断缴库（可改为让步或关闭门禁）',
        )
    # 若有 FQC 且全部非合格/让步也不行；有 FQC 但无 pass/concession
    if fqc_qs.exists() and not fqc_qs.filter(judgment__in=('pass', 'concession')).exists():
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            'FQC 未合格，不可缴库',
        )


def assert_ipqc_allows_report(work_order, work_order_op_id: str | None = None) -> None:
    cfg = get_gate_config()
    if not cfg.require_ipqc_before_report:
        return
    qs = QcOrder.objects.filter(
        work_order_id=str(work_order.id),
        qc_type='ipqc',
        status='judged',
        judgment__in=('pass', 'concession'),
        is_deleted=False,
    )
    if work_order_op_id:
        qs = qs.filter(work_order_op_id=work_order_op_id)
    if not qs.exists():
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            '已开启 IPQC 门禁，请先完成过程检验再报工',
        )


def defect_rate_stats(
    *,
    group_by: str = 'product',
    qc_type: str | None = None,
) -> list[dict]:
    """不良率统计：按产品 / 供应商 / 工序。"""
    qs = QcOrder.objects.filter(status='judged', is_deleted=False)
    if qc_type:
        qs = qs.filter(qc_type=qc_type)

    if group_by == 'supplier':
        rows = (
            qs.exclude(supplier_id=None)
            .values('supplier_id', 'supplier__number', 'supplier__name')
            .annotate(
                order_count=Count('id'),
                inspect_total=Sum('inspect_qty'),
                fail_total=Sum('fail_qty'),
            )
        )
        result = []
        for r in rows:
            inspect = _qty(r['inspect_total'])
            fail = _qty(r['fail_total'])
            rate = to_money(fail / inspect, '0.0001') if inspect > 0 else Decimal('0')
            result.append(
                {
                    'group_id': str(r['supplier_id']),
                    'group_number': r['supplier__number'],
                    'group_name': r['supplier__name'],
                    'order_count': r['order_count'],
                    'inspect_qty': inspect,
                    'fail_qty': fail,
                    'defect_rate': rate,
                }
            )
        return result

    if group_by == 'op':
        rows = (
            qs.exclude(work_order_op_id=None)
            .values('work_order_op_id', 'work_order_op__name', 'work_order_op__seq')
            .annotate(
                order_count=Count('id'),
                inspect_total=Sum('inspect_qty'),
                fail_total=Sum('fail_qty'),
            )
        )
        result = []
        for r in rows:
            inspect = _qty(r['inspect_total'])
            fail = _qty(r['fail_total'])
            rate = to_money(fail / inspect, '0.0001') if inspect > 0 else Decimal('0')
            result.append(
                {
                    'group_id': str(r['work_order_op_id']),
                    'group_number': str(r.get('work_order_op__seq') or ''),
                    'group_name': r.get('work_order_op__name'),
                    'order_count': r['order_count'],
                    'inspect_qty': inspect,
                    'fail_qty': fail,
                    'defect_rate': rate,
                }
            )
        return result

    # product default
    rows = qs.values('product_id', 'product__number', 'product__name').annotate(
        order_count=Count('id'),
        inspect_total=Sum('inspect_qty'),
        fail_total=Sum('fail_qty'),
    )
    result = []
    for r in rows:
        inspect = _qty(r['inspect_total'])
        fail = _qty(r['fail_total'])
        rate = to_money(fail / inspect, '0.0001') if inspect > 0 else Decimal('0')
        result.append(
            {
                'group_id': str(r['product_id']),
                'group_number': r['product__number'],
                'group_name': r['product__name'],
                'order_count': r['order_count'],
                'inspect_qty': inspect,
                'fail_qty': fail,
                'defect_rate': rate,
            }
        )
    return result


def trace_quality(
    *,
    batch_no: str | None = None,
    work_order_id: str | None = None,
    work_order_number: str | None = None,
    supplier_id: str | None = None,
) -> dict:
    """质量追溯：批次 / 工单 / 供应商任一点反查检验单。"""
    from core.erp.manufacture_model import WorkOrder

    qs = QcOrder.objects.select_related(
        'product', 'supplier', 'work_order', 'work_order_op'
    ).filter(is_deleted=False)
    wo = None
    if work_order_id:
        qs = qs.filter(work_order_id=work_order_id)
        wo = WorkOrder.objects.filter(id=work_order_id).first()
    elif work_order_number:
        wo = WorkOrder.objects.filter(number=work_order_number).first()
        if wo:
            qs = qs.filter(work_order_id=wo.id)
    if batch_no:
        qs = qs.filter(batch_no=batch_no)
    if supplier_id:
        qs = qs.filter(supplier_id=supplier_id)

    orders = list(qs.order_by('-sys_create_datetime')[:100])
    # 同工单扩展
    if wo and not batch_no and not supplier_id:
        pass
    elif wo is None and orders:
        wo_ids = {str(o.work_order_id) for o in orders if o.work_order_id}
        if len(wo_ids) == 1:
            wo = WorkOrder.objects.filter(id=next(iter(wo_ids))).first()

    return {
        'work_order': (
            {
                'id': str(wo.id),
                'number': wo.number,
                'product_id': str(wo.product_id),
                'status': wo.status,
                'plan_qty': wo.plan_qty,
                'completed_qty': wo.completed_qty,
            }
            if wo
            else None
        ),
        'qc_orders': [
            {
                'id': str(o.id),
                'number': o.number,
                'qc_type': o.qc_type,
                'qc_type_display': o.get_qc_type_display(),
                'product_number': o.product.number if o.product_id else None,
                'product_name': o.product.name if o.product_id else None,
                'supplier_id': str(o.supplier_id) if o.supplier_id else None,
                'supplier_name': o.supplier.name if o.supplier_id else None,
                'work_order_id': str(o.work_order_id) if o.work_order_id else None,
                'work_order_number': o.work_order.number if o.work_order_id else None,
                'op_id': str(o.work_order_op_id) if o.work_order_op_id else None,
                'op_name': getattr(o.work_order_op, 'name', None) if o.work_order_op_id else None,
                'batch_no': o.batch_no,
                'purchase_return_id': o.purchase_return_id,
                'purchase_return_number': o.purchase_return_number,
                'judgment': o.judgment,
                'judgment_display': o.get_judgment_display(),
                'inspect_qty': o.inspect_qty,
                'fail_qty': o.fail_qty,
                'defect_reason': o.defect_reason,
            }
            for o in orders
        ],
        'links': {
            'batch_no': batch_no,
            'supplier_id': supplier_id,
            'work_order_id': str(wo.id) if wo else work_order_id,
            'upstream': 'batch→qc→work_order→supplier',
        },
    }
