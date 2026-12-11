# -*- coding: utf-8 -*-
"""
@Desc: S32 事件总线（一等能力）——进程内同步分发 + EventLog 留痕 + 失败降级 + 可补发
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S32、§9.2

设计要点：
1. publish() 先落 EventLog(pending) 再逐个执行 handler：handler 异常只记 failed，
   **不阻塞主流程**（§9.2：事件 handler 故障拖垮主流程的对策）。
2. handler 全部幂等（刷新/同步类操作），重放安全。
3. failed 事件可 replay()：用于对账与补发；真异步（celery/队列）可在 publish 落库后
   把分发段移到 worker，本接口签名不变。
"""
import logging
import traceback
from typing import Callable

from django.utils import timezone

from core.erp.event_model import EventLog

logger = logging.getLogger(__name__)

# 事件类型 → handler 列表（进程内注册表；handler 签名 fn(payload: dict) -> str|None）
_HANDLERS: dict[str, list[Callable]] = {}

# 常用事件类型常量
WORK_ORDER_COMPLETED = 'work_order.completed'
SALES_OUT_APPROVED = 'sales_out.approved'


def register_handler(event_type: str, fn: Callable):
    _HANDLERS.setdefault(event_type, []).append(fn)


def publish(event_type: str, payload: dict, *, operator=None) -> EventLog:
    """发布事件：落日志 → 同步分发 → 更新结果。任何 handler 失败不影响其他 handler 与调用方。"""
    log = EventLog.objects.create(
        event_type=event_type,
        payload=payload or {},
        status='pending',
        sys_creator=operator,
    )
    results = []
    failed = False
    for fn in _HANDLERS.get(event_type, []):
        name = f'{fn.__module__}.{fn.__name__}'
        try:
            fn(payload or {})
            results.append({'handler': name, 'ok': True})
        except Exception as exc:  # noqa: BLE001 事件失败必须降级
            failed = True
            logger.warning('event handler failed: %s %s -> %s', event_type, name, exc)
            results.append(
                {'handler': name, 'ok': False, 'error': str(exc)[:200]}
            )
    log.handlers_result = results
    log.status = 'failed' if failed else 'done'
    if failed:
        log.error = ';'.join(
            r['error'] for r in results if not r['ok']
        )[:512]
    log.sys_modifier = operator
    log.save(update_fields=['handlers_result', 'status', 'error', 'sys_modifier', 'sys_update_datetime'])
    return log


def replay_event(log_id, *, operator=None) -> EventLog:
    """重放事件：只重跑失败/未成功的 handler（幂等保证重放安全）。"""
    log = EventLog.objects.filter(id=log_id, is_deleted=False).first()
    if not log:
        raise ValueError('事件日志不存在')
    results = list(log.handlers_result or [])
    failed = False
    done_handlers = {r['handler'] for r in results if r.get('ok')}
    for fn in _HANDLERS.get(log.event_type, []):
        name = f'{fn.__module__}.{fn.__name__}'
        if name in done_handlers:
            continue
        try:
            fn(log.payload or {})
            results.append({'handler': name, 'ok': True, 'replayed': True})
        except Exception as exc:  # noqa: BLE001
            failed = True
            logger.warning('event replay failed: %s %s -> %s', log.event_type, name, exc)
            results.append(
                {'handler': name, 'ok': False, 'error': str(exc)[:200], 'replayed': True}
            )
    log.handlers_result = results
    log.status = 'failed' if failed else 'done'
    log.error = ';'.join(r['error'] for r in results if not r['ok'])[:512] if failed else None
    log.replay_count += 1
    log.sys_modifier = operator
    log.save(
        update_fields=[
            'handlers_result',
            'status',
            'error',
            'replay_count',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    return log


def handler_names(event_type: str) -> list[str]:
    return [f'{fn.__module__}.{fn.__name__}' for fn in _HANDLERS.get(event_type, [])]


# ==================== 默认 handlers 注册 ====================

def _on_work_order_completed(payload: dict):
    """完工 → 履约回流：刷新该产品关联销售订单的履约汇总与需求闭合。

    完工增加可用供应，可能改变订单可发货判定与 MRP 净量；逐单刷新幂等。
    """
    from core.erp.fulfillment_service import sync_sales_order_fulfillment_status
    from core.erp.mrp_service import close_fulfilled_sales_demands

    product_id = payload.get('product_id')
    close_fulfilled_sales_demands(product_id=product_id)
    if product_id:
        from core.erp.sales_model import SalesOrder

        order_ids = list(
            SalesOrder.objects.filter(
                status__in=('approved', 'processing'),
                items__goods_id=product_id,
            )
            .values_list('id', flat=True)
            .distinct()[:200]
        )
        for oid in order_ids:
            sync_sales_order_fulfillment_status(str(oid))


def _on_sales_out_approved(payload: dict):
    """出库审核 → 需求闭合 + 履约汇总（出库 API 已直调刷新，此处兜底幂等）。"""
    from core.erp.fulfillment_service import sync_sales_order_fulfillment_status
    from core.erp.mrp_service import close_fulfilled_sales_demands

    order_id = payload.get('sales_order_id')
    if order_id:
        sync_sales_order_fulfillment_status(str(order_id))
        close_fulfilled_sales_demands(source_order_id=str(order_id))


register_handler(WORK_ORDER_COMPLETED, _on_work_order_completed)
register_handler(SALES_OUT_APPROVED, _on_sales_out_approved)
