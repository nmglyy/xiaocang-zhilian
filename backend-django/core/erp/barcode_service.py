# -*- coding: utf-8 -*-
"""S9：条码生成、解析、扫码领料预览"""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.barcode_model import BarcodeRule, BatchBarcode, WorkOrderBarcode
from core.erp.goods_model import Batch, Goods
from core.erp.manufacture_model import WorkOrder, WorkOrderMaterial
from core.erp.manufacture_service import issue_work_order_materials
from core.erp.money_utils import to_money
from core.erp.routing_model import WorkOrderOp
from core.erp.shop_report_service import report_work_order_op


def _qty(v) -> Decimal:
    return to_money(v, '0.0001')


def ensure_default_barcode_rules():
    """幂等创建默认规则。"""
    defaults = [
        ('work_order', '工单默认', 'WO', 'WO:{number}'),
        ('work_order_op', '工序默认', 'OP', 'OP:{number}:{seq}'),
        ('batch', '批次默认', 'BT', 'BT:{number}'),
    ]
    for object_type, name, prefix, pattern in defaults:
        if not BarcodeRule.objects.filter(object_type=object_type, is_default=True).exists():
            BarcodeRule.objects.create(
                number=BarcodeRule.get_number(),
                name=name,
                object_type=object_type,
                prefix=prefix,
                pattern=pattern,
                is_active=True,
                is_default=True,
            )


def get_default_rule(object_type: str) -> BarcodeRule | None:
    return (
        BarcodeRule.objects.filter(object_type=object_type, is_active=True, is_default=True).first()
        or BarcodeRule.objects.filter(object_type=object_type, is_active=True).order_by('number').first()
    )


def _render_code(rule: BarcodeRule | None, *, number: str, seq: int | None = None, obj_id: str = '') -> str:
    if rule:
        tpl = rule.pattern or '{prefix}{number}'
        code = (
            tpl.replace('{prefix}', rule.prefix or '')
            .replace('{number}', number)
            .replace('{seq}', str(seq if seq is not None else ''))
            .replace('{id}', (obj_id or '')[:8])
        )
    else:
        if seq is not None:
            code = f'OP:{number}:{seq}'
        else:
            code = f'WO:{number}'
    return code.strip()


def _unique_code(base: str) -> str:
    code = base
    n = 1
    while (
        WorkOrderBarcode.objects.filter(code=code).exists()
        or BatchBarcode.objects.filter(code=code).exists()
    ):
        n += 1
        code = f'{base}-{n}'
    return code


@transaction.atomic
def generate_work_order_barcodes(work_order: WorkOrder, *, force: bool = False) -> list[WorkOrderBarcode]:
    """为工单及工序生成条码；已存在则跳过（force 时重建码值）。"""
    ensure_default_barcode_rules()
    created: list[WorkOrderBarcode] = []

    wo_rule = get_default_rule('work_order')
    existing_wo = WorkOrderBarcode.objects.filter(
        work_order=work_order, object_type='work_order'
    ).first()
    if existing_wo and not force:
        created.append(existing_wo)
    else:
        code = _unique_code(
            _render_code(wo_rule, number=work_order.number, obj_id=str(work_order.id))
        )
        if existing_wo:
            existing_wo.code = code
            existing_wo.rule = wo_rule
            existing_wo.is_active = True
            existing_wo.save(update_fields=['code', 'rule', 'is_active', 'sys_update_datetime'])
            created.append(existing_wo)
        else:
            created.append(
                WorkOrderBarcode.objects.create(
                    code=code,
                    object_type='work_order',
                    work_order=work_order,
                    rule=wo_rule,
                    is_active=True,
                )
            )

    op_rule = get_default_rule('work_order_op')
    for op in WorkOrderOp.objects.filter(work_order=work_order).order_by('seq'):
        existing = WorkOrderBarcode.objects.filter(
            work_order=work_order, object_type='work_order_op', work_order_op=op
        ).first()
        if existing and not force:
            created.append(existing)
            continue
        code = _unique_code(
            _render_code(
                op_rule,
                number=work_order.number,
                seq=op.seq,
                obj_id=str(op.id),
            )
        )
        if existing:
            existing.code = code
            existing.rule = op_rule
            existing.is_active = True
            existing.save(update_fields=['code', 'rule', 'is_active', 'sys_update_datetime'])
            created.append(existing)
        else:
            created.append(
                WorkOrderBarcode.objects.create(
                    code=code,
                    object_type='work_order_op',
                    work_order=work_order,
                    work_order_op=op,
                    rule=op_rule,
                    is_active=True,
                )
            )
    return created


def mark_barcodes_printed(barcode_ids: list[str]) -> int:
    qs = WorkOrderBarcode.objects.filter(id__in=barcode_ids, is_active=True)
    count = 0
    now = timezone.now()
    for bc in qs:
        bc.print_count = (bc.print_count or 0) + 1
        bc.last_printed_at = now
        bc.save(update_fields=['print_count', 'last_printed_at', 'sys_update_datetime'])
        count += 1
    return count


def resolve_barcode(code: str) -> dict:
    """扫码解析：工单码 / 工序码 / 物料条码。"""
    raw = (code or '').strip()
    if not raw:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请扫描条码')

    bc = (
        WorkOrderBarcode.objects.select_related(
            'work_order', 'work_order__product', 'work_order_op', 'work_order_op__work_center'
        )
        .filter(code__iexact=raw, is_active=True)
        .first()
    )
    if bc:
        wo = bc.work_order
        payload = {
            'kind': bc.object_type,
            'code': bc.code,
            'barcode_id': str(bc.id),
            'work_order_id': str(wo.id),
            'work_order_number': wo.number,
            'work_order_status': wo.status,
            'product_id': str(wo.product_id),
            'product_number': getattr(wo.product, 'number', None),
            'product_name': getattr(wo.product, 'name', None),
            'warehouse_id': str(wo.warehouse_id),
            'plan_qty': wo.plan_qty,
        }
        if bc.work_order_op_id:
            op = bc.work_order_op
            payload.update(
                {
                    'op_id': str(op.id),
                    'op_seq': op.seq,
                    'op_name': op.name,
                    'work_center_name': getattr(op.work_center, 'name', None),
                    'op_status': op.status,
                }
            )
        return payload

    bbc = (
        BatchBarcode.objects.select_related('batch', 'goods', 'warehouse')
        .filter(code__iexact=raw, is_active=True)
        .first()
    )
    if bbc:
        return {
            'kind': 'batch',
            'code': bbc.code,
            'barcode_id': str(bbc.id),
            'batch_id': str(bbc.batch_id),
            'batch_number': bbc.batch.number,
            'goods_id': str(bbc.goods_id),
            'goods_number': getattr(bbc.goods, 'number', None),
            'goods_name': getattr(bbc.goods, 'name', None),
            'warehouse_id': str(bbc.warehouse_id),
            'remain_quantity': bbc.batch.remain_quantity,
        }

    goods = Goods.objects.filter(barcode__iexact=raw, is_active=True).first()
    if goods:
        return {
            'kind': 'goods',
            'code': raw,
            'goods_id': str(goods.id),
            'goods_number': goods.number,
            'goods_name': goods.name,
            'goods_barcode': goods.barcode,
            'unit_id': str(goods.unit_id) if goods.unit_id else None,
        }

    raise_business_error(
        ErrorCode.COMMON_NOT_FOUND,
        f'未识别条码：{raw}（请确认工单/批次已生成条码，或物料已维护条码）',
        status_code=404,
    )


def build_scan_issue_preview(work_order: WorkOrder) -> dict:
    """扫码领料：带出用料行与应领量。"""
    materials = list(
        work_order.materials.select_related('material', 'unit').order_by('sys_create_datetime')
    )
    lines = []
    for m in materials:
        remain = max(_qty(m.planned_qty) - _qty(m.issued_qty), Decimal('0'))
        lines.append(
            {
                'material_id': str(m.material_id),
                'material_number': getattr(m.material, 'number', None),
                'material_name': getattr(m.material, 'name', None),
                'material_barcode': getattr(m.material, 'barcode', None),
                'unit_id': str(m.unit_id) if m.unit_id else None,
                'unit_name': getattr(m.unit, 'name', None),
                'planned_qty': m.planned_qty,
                'issued_qty': m.issued_qty,
                'remain_qty': remain,
                'suggest_qty': remain,
            }
        )
    return {
        'work_order_id': str(work_order.id),
        'work_order_number': work_order.number,
        'status': work_order.status,
        'status_display': dict(WorkOrder.STATUS_CHOICES).get(work_order.status, work_order.status),
        'product_id': str(work_order.product_id),
        'product_number': getattr(work_order.product, 'number', None),
        'product_name': getattr(work_order.product, 'name', None),
        'warehouse_id': str(work_order.warehouse_id),
        'can_issue': work_order.status in ('released', 'processing'),
        'lines': lines,
    }


def match_material_line(preview: dict, material_code_or_id: str) -> dict | None:
    """按物料条码/编号/ID 匹配应领行。"""
    key = (material_code_or_id or '').strip()
    if not key:
        return None
    for line in preview.get('lines') or []:
        if key in {
            str(line.get('material_id') or ''),
            str(line.get('material_number') or ''),
            str(line.get('material_barcode') or ''),
        }:
            return line
    goods = Goods.objects.filter(barcode__iexact=key).first()
    if not goods:
        goods = Goods.objects.filter(number__iexact=key).first()
    if not goods:
        return None
    gid = str(goods.id)
    for line in preview.get('lines') or []:
        if str(line.get('material_id')) == gid:
            return line
    return None


@transaction.atomic
def scan_issue_materials(
    work_order: WorkOrder,
    lines: list[dict],
    *,
    issue_date=None,
    remark: str | None = None,
) -> WorkOrder:
    """扫码确认领料。"""
    if work_order.status not in ('released', 'processing'):
        raise_business_error(ErrorCode.ERP_WO_STATUS_FORBIDDEN, '当前工单状态不可领料')
    if not lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请扫描或选择领料明细')
    payload = []
    for row in lines:
        mid = str(row.get('material_id') or '')
        qty = _qty(row.get('quantity'))
        if not mid or qty <= 0:
            continue
        payload.append(
            {
                'material_id': mid,
                'quantity': qty,
                'actual_material_id': row.get('actual_material_id'),
            }
        )
    if not payload:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '领料数量无效')
    return issue_work_order_materials(
        work_order,
        payload,
        issue_date=issue_date,
        remark=remark or f'扫码领料 {work_order.number}',
    )


def list_work_order_barcodes(work_order: WorkOrder):
    return (
        WorkOrderBarcode.objects.filter(work_order=work_order, is_active=True)
        .select_related('work_order_op', 'rule')
        .order_by('object_type', 'work_order_op__seq')
    )


@transaction.atomic
def generate_batch_barcode(batch: Batch, *, force: bool = False) -> BatchBarcode:
    """为库存批次生成条码。"""
    ensure_default_barcode_rules()
    rule = get_default_rule('batch')
    existing = BatchBarcode.objects.filter(batch=batch).first()
    if existing and not force:
        return existing
    code = _unique_code(_render_code(rule, number=batch.number, obj_id=str(batch.id)))
    if existing:
        existing.code = code
        existing.rule = rule
        existing.is_active = True
        existing.save(update_fields=['code', 'rule', 'is_active', 'sys_update_datetime'])
        return existing
    return BatchBarcode.objects.create(
        code=code,
        batch=batch,
        goods_id=batch.goods_id,
        warehouse_id=batch.warehouse_id,
        rule=rule,
        is_active=True,
    )


def mark_batch_barcodes_printed(barcode_ids: list[str]) -> int:
    qs = BatchBarcode.objects.filter(id__in=barcode_ids, is_active=True)
    count = 0
    now = timezone.now()
    for bc in qs:
        bc.print_count = (bc.print_count or 0) + 1
        bc.last_printed_at = now
        bc.save(update_fields=['print_count', 'last_printed_at', 'sys_update_datetime'])
        count += 1
    return count


def build_scan_report_preview(work_order: WorkOrder, op_id: str | None = None) -> dict:
    """扫码报工：带出工序与可报量。"""
    ops = list(
        work_order.ops.select_related('work_center').order_by('seq', 'sys_create_datetime')
    )
    lines = []
    for op in ops:
        if op_id and str(op.id) != str(op_id):
            continue
        remain = max(_qty(op.wip_qty), Decimal('0'))
        lines.append(
            {
                'op_id': str(op.id),
                'op_seq': op.seq,
                'op_name': op.name,
                'op_status': op.status,
                'work_center_id': str(op.work_center_id) if op.work_center_id else None,
                'work_center_name': getattr(op.work_center, 'name', None),
                'input_qty': op.input_qty,
                'good_qty': op.good_qty,
                'scrap_qty': op.scrap_qty,
                'wip_qty': op.wip_qty,
                'remain_qty': remain,
                'suggest_good_qty': remain,
                'can_report': op.status not in ('done', 'skipped')
                and work_order.status in ('released', 'processing'),
            }
        )
    return {
        'work_order_id': str(work_order.id),
        'work_order_number': work_order.number,
        'status': work_order.status,
        'status_display': dict(WorkOrder.STATUS_CHOICES).get(work_order.status, work_order.status),
        'product_id': str(work_order.product_id),
        'product_number': getattr(work_order.product, 'number', None),
        'product_name': getattr(work_order.product, 'name', None),
        'plan_qty': work_order.plan_qty,
        'can_report': work_order.status in ('released', 'processing'),
        'ops': lines,
    }


@transaction.atomic
def scan_report_work_order_op(
    work_order: WorkOrder,
    *,
    op_id: str,
    good_qty=0,
    scrap_qty=0,
    labor_hours=0,
    operator_name: str | None = None,
    remark: str | None = None,
):
    """扫码确认报工（一道工序一次）。"""
    return report_work_order_op(
        work_order,
        op_id,
        good_qty=good_qty,
        scrap_qty=scrap_qty,
        labor_hours=labor_hours,
        operator_name=operator_name,
        remark=remark or f'扫码报工 {work_order.number}',
    )
