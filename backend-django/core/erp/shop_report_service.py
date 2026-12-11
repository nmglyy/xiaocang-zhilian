# -*- coding: utf-8 -*-
"""S7：工序报工、移转、撤销"""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.manufacture_model import WorkOrder
from core.erp.money_utils import to_money
from core.erp.routing_model import OpTransfer, ShopReport, WorkOrderOp


def _qty(value) -> Decimal:
    return to_money(value, '0.0001')


def _assert_wo_reportable(work_order: WorkOrder):
    if work_order.status in ('closed', 'cancelled', 'draft'):
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            f'工单状态为{work_order.get_status_display()}，不可报工/移转',
        )


def _ordered_ops(work_order: WorkOrder) -> list[WorkOrderOp]:
    return list(work_order.ops.order_by('seq', 'sys_create_datetime'))


def _refresh_op_status(op: WorkOrderOp):
    """投入耗尽（合格+不良>=投入）且无剩余可移转合格量 → done。"""
    if op.status == 'skipped':
        return
    input_qty = _qty(op.input_qty)
    consumed = _qty(op.good_qty) + _qty(op.scrap_qty)
    if input_qty > 0 and consumed >= input_qty and _qty(op.transferable_qty) <= 0:
        op.status = 'done'
        if not op.finished_at:
            op.finished_at = timezone.now()
    elif consumed > 0 or _qty(op.input_qty) > 0:
        if op.status == 'pending':
            op.status = 'started'
            if not op.started_at:
                op.started_at = timezone.now()
        if op.status == 'done' and (
            consumed < input_qty or _qty(op.transferable_qty) > 0
        ):
            op.status = 'started'
            op.finished_at = None


def _ensure_first_op_input(op: WorkOrderOp, work_order: WorkOrder):
    """首道工序首次报工/开工时，默认投入=工单计划量。"""
    if _qty(op.input_qty) > 0:
        return
    ops = _ordered_ops(work_order)
    if not ops or str(ops[0].id) != str(op.id):
        return
    op.input_qty = _qty(work_order.plan_qty)


@transaction.atomic
def report_work_order_op(
    work_order: WorkOrder,
    op_id: str,
    *,
    good_qty: Decimal | float | int = 0,
    scrap_qty: Decimal | float | int = 0,
    labor_hours: Decimal | float | int = 0,
    work_center_id: str | None = None,
    operator_name: str | None = None,
    report_date: date | None = None,
    remark: str | None = None,
) -> ShopReport:
    _assert_wo_reportable(work_order)
    op = WorkOrderOp.objects.select_for_update().filter(work_order=work_order, id=op_id).first()
    if not op:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '工单工序不存在', status_code=404)
    if op.status == 'skipped':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已跳过工序不可报工')
    if op.is_outsource:
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            '外协工序不可厂内报工，请先创建工序委外单',
        )
    if op.status == 'done':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '工序已完工，不可再报工')

    from core.erp.qc_service import assert_ipqc_allows_report

    assert_ipqc_allows_report(work_order, str(op.id))

    good = _qty(good_qty)
    scrap = _qty(scrap_qty)
    hours = _qty(labor_hours)
    if good < 0 or scrap < 0 or hours < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '报工数量/工时不能为负')
    if good == 0 and scrap == 0 and hours == 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请填写合格、不良或工时')

    _ensure_first_op_input(op, work_order)

    if _qty(op.input_qty) <= 0:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '本工序尚无投入，请先由上工序移转或确认首道工序计划量',
        )

    remain_wip = _qty(op.wip_qty)
    if good + scrap > remain_wip:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'报工数量超出在制可报 {remain_wip}（投入−合格−不良）',
        )

    report = ShopReport(
        number=ShopReport.get_number(),
        work_order=work_order,
        work_order_op=op,
        work_center_id=work_center_id or op.work_center_id,
        report_date=report_date or date.today(),
        good_qty=good,
        scrap_qty=scrap,
        labor_hours=hours,
        operator_name=operator_name,
        status='posted',
        remark=remark,
    )
    if work_order.sys_creator_id:
        report.sys_creator_id = work_order.sys_creator_id
    report.save()

    if op.status == 'pending':
        op.status = 'started'
        op.started_at = timezone.now()
    op.good_qty = _qty(op.good_qty) + good
    op.scrap_qty = _qty(op.scrap_qty) + scrap
    op.actual_hours = _qty(op.actual_hours) + hours
    _refresh_op_status(op)
    op.save()

    if work_order.status == 'released':
        work_order.status = 'processing'
        if not work_order.start_date:
            work_order.start_date = date.today()
        work_order.save(update_fields=['status', 'start_date', 'sys_update_datetime'])

    return report


@transaction.atomic
def void_shop_report(report_id: str, *, remark: str | None = None) -> ShopReport:
    report = ShopReport.objects.select_for_update().select_related('work_order_op', 'work_order').get(
        id=report_id
    )
    if report.status == 'voided':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '报工单已作废')
    _assert_wo_reportable(report.work_order)

    op = WorkOrderOp.objects.select_for_update().get(id=report.work_order_op_id)
    # 若合格量已移转出去，不允许作废超额部分
    new_good = _qty(op.good_qty) - _qty(report.good_qty)
    if new_good < _qty(op.transferred_qty):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '合格量已移转至下工序，请先撤销移转再作废报工',
        )

    op.good_qty = new_good
    op.scrap_qty = _qty(op.scrap_qty) - _qty(report.scrap_qty)
    op.actual_hours = _qty(op.actual_hours) - _qty(report.labor_hours)
    if op.good_qty < 0 or op.scrap_qty < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '作废后数量异常')
    if op.actual_hours < 0:
        op.actual_hours = Decimal('0')
    _refresh_op_status(op)
    if _qty(op.good_qty) + _qty(op.scrap_qty) <= 0 and _qty(op.input_qty) > 0:
        # 仍保留投入；若无产出回到 started/pending
        if op.status != 'skipped':
            op.status = 'started' if _qty(op.input_qty) > 0 else 'pending'
            op.finished_at = None
    op.save()

    report.status = 'voided'
    report.void_remark = remark
    report.save(update_fields=['status', 'void_remark', 'sys_update_datetime'])
    return report


@transaction.atomic
def transfer_work_order_op(
    work_order: WorkOrder,
    from_op_id: str,
    quantity: Decimal | float | int,
    *,
    to_op_id: str | None = None,
    transfer_date: date | None = None,
    remark: str | None = None,
) -> OpTransfer:
    """工序移转：合格未移转量 → 下工序投入。守恒：投入=合格+不良+在制。"""
    _assert_wo_reportable(work_order)
    qty = _qty(quantity)
    if qty <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '移转数量必须大于 0')

    from_op = (
        WorkOrderOp.objects.select_for_update().filter(work_order=work_order, id=from_op_id).first()
    )
    if not from_op:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '转出工序不存在', status_code=404)
    if from_op.status == 'skipped':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '已跳过工序不可移转')

    transferable = _qty(from_op.transferable_qty)
    if qty > transferable:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'可移转数量不足，当前可移转 {transferable}',
        )

    ops = _ordered_ops(work_order)
    to_op = None
    if to_op_id:
        to_op = WorkOrderOp.objects.select_for_update().filter(
            work_order=work_order, id=to_op_id
        ).first()
        if not to_op:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '转入工序不存在', status_code=404)
    else:
        for op in ops:
            if op.seq > from_op.seq and op.status != 'skipped':
                to_op = WorkOrderOp.objects.select_for_update().get(id=op.id)
                break
    if not to_op:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '没有可转入的下道工序')
    if to_op.seq <= from_op.seq:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '只能移转到后序工序')
    if to_op.status == 'skipped':
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '目标工序已跳过')

    transfer = OpTransfer(
        number=OpTransfer.get_number(),
        work_order=work_order,
        from_op=from_op,
        to_op=to_op,
        quantity=qty,
        transfer_date=transfer_date or date.today(),
        status='posted',
        remark=remark,
    )
    if work_order.sys_creator_id:
        transfer.sys_creator_id = work_order.sys_creator_id
    transfer.save()

    from_op.transferred_qty = _qty(from_op.transferred_qty) + qty
    _refresh_op_status(from_op)
    from_op.save()

    to_op.input_qty = _qty(to_op.input_qty) + qty
    if to_op.status == 'pending':
        to_op.status = 'started'
        to_op.started_at = timezone.now()
    to_op.save()

    return transfer


@transaction.atomic
def void_op_transfer(transfer_id: str, *, remark: str | None = None) -> OpTransfer:
    transfer = (
        OpTransfer.objects.select_for_update()
        .select_related('from_op', 'to_op', 'work_order')
        .get(id=transfer_id)
    )
    if transfer.status == 'voided':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '移转单已作废')
    _assert_wo_reportable(transfer.work_order)

    from_op = WorkOrderOp.objects.select_for_update().get(id=transfer.from_op_id)
    to_op = WorkOrderOp.objects.select_for_update().get(id=transfer.to_op_id)
    qty = _qty(transfer.quantity)

    # 转入工序若已消耗该投入，禁止撤销
    to_consumed = _qty(to_op.good_qty) + _qty(to_op.scrap_qty)
    new_input = _qty(to_op.input_qty) - qty
    if new_input < to_consumed:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '下工序已消耗该投入，不可撤销移转',
        )

    from_op.transferred_qty = _qty(from_op.transferred_qty) - qty
    if from_op.transferred_qty < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '撤销后转出数量异常')
    _refresh_op_status(from_op)
    from_op.save()

    to_op.input_qty = new_input
    _refresh_op_status(to_op)
    to_op.save()

    transfer.status = 'voided'
    if remark:
        transfer.remark = (transfer.remark or '') + f'；撤销:{remark}'
    transfer.save(update_fields=['status', 'remark', 'sys_update_datetime'])
    return transfer


@transaction.atomic
def skip_work_order_op(work_order: WorkOrder, op_id: str, *, remark: str | None = None) -> WorkOrderOp:
    """外协/无需执行工序可跳过。"""
    _assert_wo_reportable(work_order)
    op = WorkOrderOp.objects.select_for_update().filter(work_order=work_order, id=op_id).first()
    if not op:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '工单工序不存在', status_code=404)
    if _qty(op.good_qty) + _qty(op.scrap_qty) + _qty(op.transferred_qty) > 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已有报工/移转记录，不可跳过')
    op.status = 'skipped'
    op.finished_at = timezone.now()
    if remark:
        op.remark = remark
    op.save()
    return op


def list_shop_reports(work_order: WorkOrder):
    return (
        ShopReport.objects.filter(work_order=work_order)
        .select_related('work_order_op', 'work_center')
        .order_by('-sys_create_datetime')
    )


def list_op_transfers(work_order: WorkOrder):
    return (
        OpTransfer.objects.filter(work_order=work_order)
        .select_related('from_op', 'to_op')
        .order_by('-sys_create_datetime')
    )
