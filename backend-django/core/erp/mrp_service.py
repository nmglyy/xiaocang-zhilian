# -*- coding: utf-8 -*-
"""S10：MRP/LRP 运算、建议发放"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Sum

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.bom_service import get_active_bom_for_product
from core.erp.goods_model import Goods, Inventory
from core.erp.manufacture_model import BomItem, WorkOrder
from core.erp.money_utils import to_money
from core.erp.mrp_model import DemandSource, MpsPlan, MpsPlanLine, MrpException, MrpRun, MrpSuggestion
from core.erp.purchase_model import PurchaseOrder, PurchaseOrderItem


def _qty(v) -> Decimal:
    return to_money(v, '0.0001')


def sync_sales_order_demands(*, only_open: bool = True) -> int:
    """从已审核销售订单同步独立需求（幂等按 source_line_id）。

    S32：同时清理孤儿需求——来源行已删除或订单已取消的 open 需求收敛为 closed/cancelled，
    防止拆单/改单后净量重复或超量（§9.2 对策：单一入口重算，禁散点更新）。
    """
    from core.erp.sales_model import SalesOrderItem

    qs = SalesOrderItem.objects.select_related('sales_order', 'goods').filter(
        sales_order__status__in=('approved', 'processing')
    )
    valid_line_ids = {str(i.id) for i in qs}
    created = 0
    for item in qs:
        so = item.sales_order
        existing = DemandSource.objects.filter(
            source_type='sales_order', source_line_id=str(item.id)
        ).first()
        due = so.delivery_date or so.order_date or date.today()
        if existing:
            if only_open and existing.status != 'open':
                continue
            existing.quantity = item.quantity
            existing.due_date = due
            existing.source_number = so.number
            existing.product_id = item.goods_id
            existing.warehouse_id = so.warehouse_id
            existing.save(
                update_fields=[
                    'quantity',
                    'due_date',
                    'source_number',
                    'product_id',
                    'warehouse_id',
                    'sys_update_datetime',
                ]
            )
            continue
        DemandSource.objects.create(
            number=DemandSource.get_number(),
            source_type='sales_order',
            product_id=item.goods_id,
            quantity=item.quantity,
            due_date=due,
            warehouse_id=so.warehouse_id,
            source_id=str(so.id),
            source_number=so.number,
            source_line_id=str(item.id),
            status='open',
        )
        created += 1

    # 孤儿清理：不在有效行集合中的 open 销售需求
    from django.db.models import Q as _Q

    orphan_qs = DemandSource.objects.filter(
        source_type='sales_order', status='open', is_deleted=False
    ).exclude(source_line_id__in=valid_line_ids)[:2000]
    for d in orphan_qs:
        line = SalesOrderItem.objects.filter(id=d.source_line_id).select_related(
            'sales_order'
        ).first()
        if line and line.sales_order.status == 'completed':
            # 履约已完成，交给 close_fulfilled_sales_demands 闭合
            continue
        if line and line.sales_order.status == 'cancelled':
            d.status = 'cancelled'
            d.remark = (f'{d.remark}｜订单 {line.sales_order.number} 已取消')[:256]
        else:
            d.status = 'closed'
            d.remark = (f'{d.remark}｜来源行已不存在，自动关闭')[:256]
        d.save(update_fields=['status', 'remark', 'sys_update_datetime'])
    return created


def close_fulfilled_sales_demands(
    product_id: str | None = None, source_order_id: str | None = None
) -> int:
    """把已足额出库（或订单已完成）的 open 销售需求置 closed。

    供事件总线完工/出库 handler 与拆单流程调用；幂等。
    """
    from core.erp.fulfillment_service import _shipped_maps
    from core.erp.sales_model import SalesOrderItem

    qs = DemandSource.objects.filter(
        source_type='sales_order', status='open', is_deleted=False
    )
    if product_id:
        qs = qs.filter(product_id=product_id)
    if source_order_id:
        qs = qs.filter(source_id=str(source_order_id))

    shipped_cache: dict[str, dict] = {}
    closed = 0
    for d in qs[:2000]:
        line = SalesOrderItem.objects.filter(id=d.source_line_id).select_related(
            'sales_order'
        ).first()
        if not line:
            continue
        order = line.sales_order
        if order.status == 'completed':
            d.status = 'closed'
            d.remark = f'订单 {order.number} 已完成'
            d.save(update_fields=['status', 'remark', 'sys_update_datetime'])
            closed += 1
            continue
        if order.status not in ('approved', 'processing'):
            continue
        oid = str(order.id)
        if oid not in shipped_cache:
            # by_order_item：{sales_order_item_id: shipped_qty}（复用履约口径）
            shipped_cache[oid] = _shipped_maps(oid)[0]
        shipped = float(shipped_cache[oid].get(str(line.id), 0) or 0)
        if shipped >= float(_qty(line.quantity)) - 1e-4:
            d.status = 'closed'
            d.remark = f'订单 {order.number} 已足额出库'
            d.save(update_fields=['status', 'remark', 'sys_update_datetime'])
            closed += 1
    return closed


def _on_hand(product_id: str, warehouse_id: str | None = None) -> Decimal:
    qs = Inventory.objects.filter(goods_id=product_id)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    return _qty(qs.aggregate(s=Sum('total_quantity'))['s'] or 0)


def _wo_supply(product_id: str) -> Decimal:
    """在制供应：已下达/生产中未完工数量。"""
    total = Decimal('0')
    for wo in WorkOrder.objects.filter(
        product_id=product_id, status__in=('released', 'processing')
    ):
        remain = _qty(wo.plan_qty) - _qty(wo.completed_qty)
        if remain > 0:
            total += remain
    return total


def _po_supply(product_id: str) -> Decimal:
    """采购在途：未完成采购订单未入库量（简化=订单量）。"""
    qs = PurchaseOrderItem.objects.filter(
        goods_id=product_id,
        purchase_order__status__in=('draft', 'pending', 'approved', 'processing'),
    )
    return _qty(qs.aggregate(s=Sum('quantity'))['s'] or 0)


def _collect_independent_demands(
    *,
    horizon_start: date | None,
    horizon_end: date | None,
    mps_plan: MpsPlan | None,
) -> list[dict]:
    rows: list[dict] = []
    ds_qs = DemandSource.objects.filter(status='open').select_related('product')
    if horizon_start:
        ds_qs = ds_qs.filter(due_date__gte=horizon_start)
    if horizon_end:
        ds_qs = ds_qs.filter(due_date__lte=horizon_end)
    for d in ds_qs:
        rows.append(
            {
                'product_id': str(d.product_id),
                'quantity': _qty(d.quantity),
                'due_date': d.due_date,
                'warehouse_id': str(d.warehouse_id) if d.warehouse_id else None,
                'demand_source_id': str(d.id),
                'source_sales_order_id': d.source_id if d.source_type == 'sales_order' else None,
                'source_sales_order_number': d.source_number if d.source_type == 'sales_order' else None,
                'level': 0,
            }
        )

    if mps_plan:
        for line in MpsPlanLine.objects.filter(plan=mps_plan).select_related('product'):
            # 锁定行仍作为需求输入；MRP 不覆盖 MPS 本身
            rows.append(
                {
                    'product_id': str(line.product_id),
                    'quantity': _qty(line.quantity),
                    'due_date': line.period_end or line.period_start,
                    'warehouse_id': None,
                    'demand_source_id': f'mps:{line.id}',
                    'source_sales_order_id': None,
                    'source_sales_order_number': None,
                    'level': 0,
                    'is_locked_mps': line.is_locked,
                }
            )
    return rows


def _explode_dependent(product_id: str, qty: Decimal, due_date: date, level: int) -> list[dict]:
    bom = get_active_bom_for_product(product_id)
    if not bom:
        return []
    rows = []
    for item in BomItem.objects.filter(bom=bom).select_related('material'):
        need = _qty(item.qty_per) * (Decimal('1') + _qty(item.loss_rate or 0) / Decimal('100'))
        child_qty = _qty(qty * need)
        if child_qty <= 0:
            continue
        rows.append(
            {
                'product_id': str(item.material_id),
                'quantity': child_qty,
                'due_date': due_date - timedelta(days=1),
                'warehouse_id': None,
                'demand_source_id': None,
                'parent_product_id': product_id,
                'level': level + 1,
            }
        )
    return rows


@transaction.atomic
def run_mrp(
    *,
    run_type: str = 'mrp',
    horizon_start: date | None = None,
    horizon_end: date | None = None,
    mps_plan_id: str | None = None,
    sales_order_id: str | None = None,
    is_simulate: bool = False,
    sync_so: bool = True,
    remark: str | None = None,
) -> MrpRun:
    if run_type not in ('mrp', 'lrp', 'simulate'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '运行类型无效')
    if sync_so and run_type != 'lrp':
        sync_sales_order_demands()

    mps = None
    if mps_plan_id:
        mps = MpsPlan.objects.filter(id=mps_plan_id, is_active=True).first()
        if not mps:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, 'MPS 不存在', status_code=404)

    so_number = None
    demands: list[dict] = []
    if run_type == 'lrp':
        if not sales_order_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'LRP 需指定销售订单')
        from core.erp.sales_model import SalesOrder, SalesOrderItem

        so = SalesOrder.objects.filter(id=sales_order_id).first()
        if not so:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '销售订单不存在', status_code=404)
        so_number = so.number
        for item in SalesOrderItem.objects.filter(sales_order=so).select_related('goods'):
            demands.append(
                {
                    'product_id': str(item.goods_id),
                    'quantity': _qty(item.quantity),
                    'due_date': so.delivery_date or so.order_date or date.today(),
                    'warehouse_id': str(so.warehouse_id) if so.warehouse_id else None,
                    'demand_source_id': f'so_line:{item.id}',
                    'source_sales_order_id': str(so.id),
                    'source_sales_order_number': so.number,
                    'level': 0,
                }
            )
    else:
        demands = _collect_independent_demands(
            horizon_start=horizon_start, horizon_end=horizon_end, mps_plan=mps
        )

    run = MrpRun(
        number=MrpRun.get_number(),
        run_type='simulate' if is_simulate else run_type,
        status='completed',
        run_date=date.today(),
        horizon_start=horizon_start,
        horizon_end=horizon_end,
        mps_plan=mps,
        sales_order_id=sales_order_id,
        sales_order_number=so_number,
        is_simulate=is_simulate,
        demand_count=len(demands),
        remark=remark,
    )
    run.save()

    # 按阶次展开：仅对净需求>0 的自制计划订单爆炸从属需求
    gross_map: dict[str, dict] = {}

    def _add_demand(row: dict):
        pid = row['product_id']
        bucket = gross_map.get(pid)
        if not bucket:
            bucket = {
                'quantity': Decimal('0'),
                'due_date': row['due_date'],
                'warehouse_id': row.get('warehouse_id'),
                'demand_source_ids': [],
                'source_sales_order_id': row.get('source_sales_order_id'),
                'source_sales_order_number': row.get('source_sales_order_number'),
                'level': row.get('level', 0),
                'parent_product_id': row.get('parent_product_id'),
            }
            gross_map[pid] = bucket
        bucket['quantity'] += _qty(row['quantity'])
        if row['due_date'] and (not bucket['due_date'] or row['due_date'] < bucket['due_date']):
            bucket['due_date'] = row['due_date']
        if row.get('demand_source_id'):
            bucket['demand_source_ids'].append(row['demand_source_id'])
        bucket['level'] = min(bucket.get('level', 0), row.get('level', 0))
        if row.get('source_sales_order_id'):
            bucket['source_sales_order_id'] = row['source_sales_order_id']
            bucket['source_sales_order_number'] = row.get('source_sales_order_number')
        if row.get('parent_product_id'):
            bucket['parent_product_id'] = row['parent_product_id']

    for row in demands:
        _add_demand(row)

    exploded: set[str] = set()
    for _ in range(50):
        progressed = False
        for pid, bucket in sorted(gross_map.items(), key=lambda x: (x[1]['level'], x[0])):
            if pid in exploded:
                continue
            goods = Goods.objects.filter(id=pid).first()
            bom = get_active_bom_for_product(pid)
            if not goods:
                exploded.add(pid)
                continue
            supply_type = goods.resolve_supply_type()
            # 采购件：不展开
            if supply_type == Goods.SupplyType.BUY:
                exploded.add(pid)
                continue
            if not bom:
                exploded.add(pid)
                continue
            due = bucket['due_date'] or date.today()
            # 虚拟件：穿透展开（按毛需求，不建本层建议、不计本层库存）
            if supply_type == Goods.SupplyType.PHANTOM:
                exploded.add(pid)
                for child in _explode_dependent(
                    pid, _qty(bucket['quantity']), due, bucket['level']
                ):
                    child['source_sales_order_id'] = bucket.get('source_sales_order_id')
                    child['source_sales_order_number'] = bucket.get(
                        'source_sales_order_number'
                    )
                    _add_demand(child)
                    progressed = True
                continue
            # 自制 / 委外：按净需求展开下层
            on_hand = _on_hand(pid, bucket.get('warehouse_id'))
            supply = _wo_supply(pid) + _po_supply(pid)
            net = max(_qty(bucket['quantity']) - on_hand - supply, Decimal('0'))
            exploded.add(pid)
            if net <= 0:
                continue
            for child in _explode_dependent(pid, net, due, bucket['level']):
                child['source_sales_order_id'] = bucket.get('source_sales_order_id')
                child['source_sales_order_number'] = bucket.get('source_sales_order_number')
                _add_demand(child)
                progressed = True
        if not progressed:
            break

    suggestions = []
    exceptions = []
    for pid, bucket in sorted(gross_map.items(), key=lambda x: (x[1]['level'], x[0])):
        goods = Goods.objects.filter(id=pid).first()
        if not goods:
            continue
        on_hand = _on_hand(pid, bucket.get('warehouse_id'))
        supply = _wo_supply(pid) + _po_supply(pid)
        gross = _qty(bucket['quantity'])
        net = max(gross - on_hand - supply, Decimal('0'))
        due = bucket['due_date'] or date.today()

        if due < date.today() and net > 0:
            exceptions.append(
                MrpException(
                    run=run,
                    product_id=pid,
                    severity='warn',
                    action='expedite',
                    message=f'{goods.number} 需求日已过，净需求 {net}',
                    due_date=due,
                    quantity=net,
                )
            )
        if net <= 0:
            if supply > 0 and due < date.today() + timedelta(days=3):
                exceptions.append(
                    MrpException(
                        run=run,
                        product_id=pid,
                        severity='info',
                        action='defer',
                        message=f'{goods.number} 供应充足但交期临近，可关注',
                        due_date=due,
                        quantity=supply,
                    )
                )
            continue

        supply_type = goods.resolve_supply_type()
        # 虚拟件仅穿透，不生成本层建议
        if supply_type == Goods.SupplyType.PHANTOM:
            continue

        bom = get_active_bom_for_product(pid)
        if supply_type == Goods.SupplyType.MAKE:
            suggest_type = 'work_order'
            if not bom:
                exceptions.append(
                    MrpException(
                        run=run,
                        product_id=pid,
                        severity='error',
                        action='shortage',
                        message=f'{goods.number} 标为自制但无启用 BOM',
                        due_date=due,
                        quantity=net,
                    )
                )
        elif supply_type == Goods.SupplyType.SUBCONTRACT:
            suggest_type = 'subcontract'
        elif supply_type == Goods.SupplyType.BUY:
            suggest_type = 'purchase'
        elif bom:
            suggest_type = 'work_order'
        else:
            suggest_type = 'purchase'
            exceptions.append(
                MrpException(
                    run=run,
                    product_id=pid,
                    severity='error',
                    action='shortage',
                    message=f'{goods.number} 无BOM且未标可采购，按请购建议生成',
                    due_date=due,
                    quantity=net,
                )
            )

        lead = 1 if suggest_type in ('work_order', 'subcontract') else 3
        start = due - timedelta(days=lead)
        suggestions.append(
            MrpSuggestion(
                run=run,
                suggest_type=suggest_type,
                product_id=pid,
                warehouse_id=bucket.get('warehouse_id'),
                quantity=net,
                due_date=due,
                start_date=start,
                gross_qty=gross,
                on_hand_qty=on_hand,
                supply_qty=supply,
                net_qty=net,
                level=bucket['level'],
                parent_product_id=bucket.get('parent_product_id'),
                demand_source_ids=','.join(bucket.get('demand_source_ids') or [])[:500],
                source_sales_order_id=bucket.get('source_sales_order_id'),
                source_sales_order_number=bucket.get('source_sales_order_number'),
                status='open' if not is_simulate else 'cancelled',
                remark='模拟不落单' if is_simulate else None,
            )
        )

    MrpSuggestion.objects.bulk_create(suggestions)
    MrpException.objects.bulk_create(exceptions)
    run.suggestion_count = len(suggestions)
    run.exception_count = len(exceptions)
    run.save(update_fields=['suggestion_count', 'exception_count', 'sys_update_datetime'])
    return run


@transaction.atomic
def release_mrp_suggestions(
    suggestion_ids: list[str],
    *,
    warehouse_id: str | None = None,
    user=None,
) -> dict:
    """部分发放：工单草稿 / 采购订单草稿。"""
    qs = list(
        MrpSuggestion.objects.select_related('product', 'run', 'warehouse').filter(
            id__in=suggestion_ids
        )
    )
    if not qs:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请选择建议')
    released_wo = []
    released_po = []
    released_sc = []
    skipped = []

    for sug in qs:
        if sug.run.is_simulate or sug.run.run_type == 'simulate':
            skipped.append({'id': str(sug.id), 'reason': '模拟运行不可发放'})
            continue
        if sug.status == 'released':
            skipped.append({'id': str(sug.id), 'reason': '已发放'})
            continue
        if sug.status != 'open':
            skipped.append({'id': str(sug.id), 'reason': f'状态 {sug.status}'})
            continue

        wh_id = warehouse_id or (str(sug.warehouse_id) if sug.warehouse_id else None)
        if sug.suggest_type == 'work_order':
            if not wh_id:
                skipped.append({'id': str(sug.id), 'reason': '缺少仓库'})
                continue
            bom = get_active_bom_for_product(str(sug.product_id))
            wo = WorkOrder(
                number=WorkOrder.get_number(),
                bom=bom,
                product_id=sug.product_id,
                warehouse_id=wh_id,
                plan_qty=sug.quantity,
                plan_date=sug.start_date or date.today(),
                status='draft',
                source_type='mrp',
                source_id=str(sug.id),
                source_number=sug.run.number,
                remark=f'MRP发放 {sug.run.number}',
            )
            if user:
                wo.sys_creator = user
            wo.save()
            sug.status = 'released'
            sug.released_doc_type = 'work_order'
            sug.released_doc_id = str(wo.id)
            sug.released_doc_number = wo.number
            sug.save(
                update_fields=[
                    'status',
                    'released_doc_type',
                    'released_doc_id',
                    'released_doc_number',
                    'sys_update_datetime',
                ]
            )
            released_wo.append(wo.number)
        elif sug.suggest_type == 'subcontract':
            from core.erp.base_model import Supplier
            from core.erp.subcontract_service import create_subcontract_order

            supplier = None
            if sug.product.default_supplier_id:
                supplier = Supplier.objects.filter(
                    id=sug.product.default_supplier_id, is_active=True
                ).first()
            if not supplier:
                supplier = Supplier.objects.filter(is_active=True).order_by('number').first()
            if not supplier:
                skipped.append({'id': str(sug.id), 'reason': '无可用加工商'})
                continue
            if not wh_id:
                from core.erp.base_model import Warehouse

                wh = Warehouse.objects.order_by('number').first()
                wh_id = str(wh.id) if wh else None
            if not wh_id:
                skipped.append({'id': str(sug.id), 'reason': '缺少仓库'})
                continue
            order = create_subcontract_order(
                supplier_id=str(supplier.id),
                product_id=str(sug.product_id),
                warehouse_id=wh_id,
                plan_qty=sug.quantity,
                due_date=sug.due_date,
                remark=f'MRP委外发放 {sug.run.number}',
                user=user,
            )
            sug.status = 'released'
            sug.released_doc_type = 'subcontract'
            sug.released_doc_id = str(order.id)
            sug.released_doc_number = order.number
            sug.save(
                update_fields=[
                    'status',
                    'released_doc_type',
                    'released_doc_id',
                    'released_doc_number',
                    'sys_update_datetime',
                ]
            )
            released_sc.append(order.number)
        else:
            # 采购草稿
            from core.erp.base_model import Supplier

            supplier = None
            if sug.product.default_supplier_id:
                supplier = Supplier.objects.filter(
                    id=sug.product.default_supplier_id, is_active=True
                ).first()
            if not supplier:
                supplier = Supplier.objects.filter(is_active=True).order_by('number').first()
            if not supplier:
                skipped.append({'id': str(sug.id), 'reason': '无可用供应商'})
                continue
            if not wh_id:
                from core.erp.base_model import Warehouse

                wh = Warehouse.objects.order_by('number').first()
                wh_id = str(wh.id) if wh else None
            if not wh_id:
                skipped.append({'id': str(sug.id), 'reason': '缺少仓库'})
                continue
            po = PurchaseOrder(
                number=PurchaseOrder.get_number(),
                supplier_id=supplier.id,
                warehouse_id=wh_id,
                order_date=date.today(),
                delivery_date=sug.due_date,
                status='draft',
                remark=f'MRP请购 {sug.run.number}',
            )
            if user:
                po.sys_creator = user
            po.save()
            unit_id = sug.product.unit_id
            PurchaseOrderItem.objects.create(
                purchase_order=po,
                goods_id=sug.product_id,
                unit_id=unit_id,
                quantity=sug.quantity,
                price=Decimal('0'),
                total_amount=Decimal('0'),
            )
            sug.status = 'released'
            sug.released_doc_type = 'purchase_order'
            sug.released_doc_id = str(po.id)
            sug.released_doc_number = po.number
            sug.save(
                update_fields=[
                    'status',
                    'released_doc_type',
                    'released_doc_id',
                    'released_doc_number',
                    'sys_update_datetime',
                ]
            )
            released_po.append(po.number)

    return {
        'released_work_orders': released_wo,
        'released_purchase_orders': released_po,
        'released_subcontracts': released_sc,
        'skipped': skipped,
    }


@transaction.atomic
def batch_handle_exceptions(exception_ids: list[str], *, status: str = 'done') -> int:
    if status not in ('done', 'ignored', 'open'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '状态无效')
    return MrpException.objects.filter(id__in=exception_ids).update(status=status)
