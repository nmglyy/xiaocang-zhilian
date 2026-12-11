# -*- coding: utf-8 -*-
"""
@Desc: S33 物流轨迹服务 —— 运单录入 / 轨迹追加 / 客户回传 / 发货通知
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S33

通知链路：录入运单 → publish('shipment.created') → handler 走 CRM 通知编排
（intent=oms_shipment，通道 wechat→site 优先级，限流与静默期由 CrmNotifyPolicy 控制），
通知文本含运单号；失败降级由事件总线兜底（EventLog failed 可重放）。
"""
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.event_bus_service import register_handler
from core.erp.shipment_model import Shipment, ShipmentTrace

SHIPMENT_CREATED = 'shipment.created'

# 客户回传/轨迹的合法节点（自由文本兜底，仅枚举常用项）
NODE_DELIVERED = '签收'


def _load_out(sales_out_id):
    from core.erp.sales_model import SalesOut

    out = SalesOut.objects.filter(id=sales_out_id, is_deleted=False).first()
    if not out:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '出库单不存在', status_code=404)
    return out


def create_shipment(
    sales_out_id,
    *,
    carrier: str,
    tracking_no: str,
    ship_date,
    receiver: str | None = None,
    receiver_phone: str | None = None,
    remark: str | None = None,
    notify_recipients: list[str] | None = None,
    operator=None,
) -> Shipment:
    """录入运单：仅已审核/已完成出库单可录；同单可多运单（分箱/部分发货）。

    notify_recipients：通知对象（系统用户 ID 列表，如销售员账号）；空则不通知。
    """
    out = _load_out(sales_out_id)
    if out.status not in ('approved', 'completed'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅已审核/已完成出库单可录入运单')
    if not carrier or not tracking_no:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '承运商与物流单号必填')
    shipment = Shipment.objects.create(
        number=Shipment.get_number(),
        sales_out=out,
        carrier=carrier,
        tracking_no=tracking_no,
        ship_date=ship_date,
        receiver=receiver,
        receiver_phone=receiver_phone,
        status='created',
        remark=remark,
        sys_creator=operator,
    )
    ShipmentTrace.objects.create(
        shipment=shipment,
        happened_at=timezone.now(),
        node='揽收',
        detail=f'{carrier} 单号 {tracking_no}',
        operator=_operator_name(operator),
        sys_creator=operator,
    )

    from core.erp.event_bus_service import publish

    publish(
        SHIPMENT_CREATED,
        {
            'shipment_id': str(shipment.id),
            'sales_out_id': str(out.id),
            'sales_order_id': str(out.sales_order_id) if out.sales_order_id else None,
            'tracking_no': tracking_no,
            'carrier': carrier,
            'notify_recipients': [str(r) for r in (notify_recipients or []) if r],
        },
        operator=operator,
    )
    return shipment


def _operator_name(operator) -> str | None:
    return getattr(operator, 'username', None) or str(operator or '') or None


def sync_traces_from_carrier(shipment_id, *, operator=None, adapter=None) -> dict:
    """S77：从承运商适配器拉取轨迹并幂等写入（同 node+detail 去重）。"""
    from core.erp.carrier_adapter import carrier_provider_info, get_carrier_adapter

    shipment = Shipment.objects.filter(id=shipment_id, is_deleted=False).first()
    if not shipment:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '运单不存在', status_code=404)
    if shipment.status == 'cancelled':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已取消运单不可同步轨迹')

    adp = adapter or get_carrier_adapter()
    try:
        nodes = adp.fetch_traces(carrier=shipment.carrier, tracking_no=shipment.tracking_no)
    except Exception as exc:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'承运商轨迹拉取失败：{exc}',
        )
    created = 0
    for n in nodes:
        exists = ShipmentTrace.objects.filter(
            shipment=shipment,
            is_deleted=False,
            node=n.node,
            detail=n.detail or '',
        ).exists()
        if exists:
            continue
        add_trace(
            str(shipment.id),
            node=n.node,
            detail=n.detail,
            happened_at=n.happened_at,
            operator=operator,
        )
        created += 1
    shipment.refresh_from_db()
    return {
        'shipment_id': str(shipment.id),
        'fetched': len(nodes),
        'created': created,
        'status': shipment.status,
        'provider': carrier_provider_info().get('provider'),
        'traces': shipment_detail(str(shipment.id)).get('traces') or [],
    }


def sync_open_shipments(*, limit: int = 50, operator=None, adapter=None) -> dict:
    """S81：批量同步未签收运单（created/in_transit），逐单独立、部分成功。

    定时任务与手工批量共用；limit 上限 200，避免一次打爆外部 API。
    """
    from core.erp.carrier_adapter import carrier_provider_info

    limit = max(1, min(int(limit or 50), 200))
    qs = (
        Shipment.objects.filter(is_deleted=False, status__in=('created', 'in_transit'))
        .exclude(tracking_no='')
        .order_by('sys_create_datetime')[:limit]
    )
    results = []
    synced = failed = skipped = created_total = 0
    for s in qs:
        entry = {
            'shipment_id': str(s.id),
            'number': s.number,
            'tracking_no': s.tracking_no,
            'carrier': s.carrier,
        }
        try:
            r = sync_traces_from_carrier(str(s.id), operator=operator, adapter=adapter)
            entry.update(
                ok=True,
                outcome='synced',
                fetched=r['fetched'],
                created=r['created'],
                status=r['status'],
            )
            synced += 1
            created_total += int(r['created'] or 0)
        except Exception as exc:
            msg = getattr(exc, 'message', None) or str(exc)
            entry.update(ok=False, outcome='failed', message=str(msg))
            failed += 1
        results.append(entry)
    return {
        'provider': carrier_provider_info(),
        'limit': limit,
        'synced': synced,
        'failed': failed,
        'skipped': skipped,
        'created_total': created_total,
        'results': results,
    }


def add_trace(
    shipment_id,
    *,
    node: str,
    detail: str | None = None,
    happened_at=None,
    operator=None,
) -> ShipmentTrace:
    """追加轨迹节点；录「签收」自动置 delivered。"""
    shipment = Shipment.objects.filter(id=shipment_id, is_deleted=False).first()
    if not shipment:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '运单不存在', status_code=404)
    if shipment.status == 'cancelled':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已取消运单不可追加轨迹')
    trace = ShipmentTrace.objects.create(
        shipment=shipment,
        happened_at=happened_at or timezone.now(),
        node=node,
        detail=detail,
        operator=_operator_name(operator),
        sys_creator=operator,
    )
    if node == NODE_DELIVERED and shipment.status != 'delivered':
        shipment.status = 'delivered'
        shipment.sys_modifier = operator
        shipment.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    elif shipment.status == 'created':
        shipment.status = 'in_transit'
        shipment.sys_modifier = operator
        shipment.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return trace


def confirm_customer_received(shipment_id, *, confirmed_by: str, operator=None) -> Shipment:
    """客户回传确认收货（手工/客户侧回传），只留痕不改履约汇总。"""
    shipment = Shipment.objects.filter(id=shipment_id, is_deleted=False).first()
    if not shipment:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '运单不存在', status_code=404)
    if shipment.customer_confirmed_at:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该运单客户已确认收货')
    shipment.customer_confirmed_at = timezone.now()
    shipment.customer_confirmed_by = confirmed_by
    if shipment.status not in ('delivered', 'cancelled'):
        shipment.status = 'delivered'
    shipment.sys_modifier = operator
    shipment.save(
        update_fields=[
            'customer_confirmed_at',
            'customer_confirmed_by',
            'status',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    ShipmentTrace.objects.create(
        shipment=shipment,
        happened_at=shipment.customer_confirmed_at,
        node='客户确认收货',
        detail=f'确认人：{confirmed_by}',
        operator=_operator_name(operator),
        sys_creator=operator,
    )
    return shipment


def shipment_detail(shipment_id) -> dict:
    shipment = (
        Shipment.objects.filter(id=shipment_id, is_deleted=False)
        .select_related('sales_out')
        .first()
    )
    if not shipment:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '运单不存在', status_code=404)
    return _serialize(shipment, with_traces=True)


def list_by_sales_out(sales_out_id) -> list[dict]:
    qs = Shipment.objects.filter(
        sales_out_id=sales_out_id, is_deleted=False
    ).order_by('-sys_create_datetime')
    return [_serialize(s) for s in qs]


def _serialize(s: Shipment, *, with_traces: bool = False) -> dict:
    data = {
        'id': str(s.id),
        'number': s.number,
        'sales_out_id': str(s.sales_out_id),
        'sales_out_number': s.sales_out.number if s.sales_out else None,
        'carrier': s.carrier,
        'tracking_no': s.tracking_no,
        'ship_date': s.ship_date.isoformat() if s.ship_date else None,
        'receiver': s.receiver,
        'receiver_phone': s.receiver_phone,
        'status': s.status,
        'status_display': s.get_status_display(),
        'notified_at': s.notified_at.isoformat() if s.notified_at else None,
        'notify_result': s.notify_result,
        'customer_confirmed_at': s.customer_confirmed_at.isoformat()
        if s.customer_confirmed_at
        else None,
        'customer_confirmed_by': s.customer_confirmed_by,
        'remark': s.remark,
    }
    if with_traces:
        data['traces'] = [
            {
                'id': str(t.id),
                'happened_at': t.happened_at.isoformat() if t.happened_at else None,
                'node': t.node,
                'detail': t.detail,
                'operator': t.operator,
            }
            for t in s.traces.filter(is_deleted=False)
        ]
    return data


# ==================== 事件 handler ====================

def _on_shipment_created(payload: dict):
    """运单录入 → 客户通知（含运单号）。走 CRM 通知编排，留痕 CrmNotifyLog。

    通知对象 = 录入时显式指定的 notify_recipients（销售员/客服账号，企微通道送达）。
    """
    from core.crm.crm_notify_service import notify_by_intent

    shipment = Shipment.objects.filter(id=payload.get('shipment_id')).select_related(
        'sales_out', 'sales_out__client'
    ).first()
    if not shipment:
        return
    out = shipment.sales_out
    recipients = [str(r) for r in (payload.get('notify_recipients') or []) if r]
    if not recipients:
        # 未指定通知对象：不做投递（不算失败），运单留痕即可
        shipment.notify_result = {'skipped': 'no_recipients'}
        shipment.save(update_fields=['notify_result', 'sys_update_datetime'])
        return

    content = (
        f'您的订单已发货。物流公司：{shipment.carrier}，运单号：{shipment.tracking_no}，'
        f'发货日期：{shipment.ship_date}。'
        + (f'收货人：{shipment.receiver}。' if shipment.receiver else '')
    )
    result = notify_by_intent(
        'oms_shipment',
        recipient_ids=recipients,
        title=f'发货通知：{out.number}',
        content=content,
        link_type='sales_out',
        link_id=str(out.id),
        context={'tracking_no': shipment.tracking_no, 'carrier': shipment.carrier},
    )
    shipment.notified_at = timezone.now()
    shipment.notify_result = {
        'success': result.get('success'),
        'channel_results': result.get('channel_results', {}),
        'channels': result.get('channels', []),
    }
    shipment.save(update_fields=['notified_at', 'notify_result', 'sys_update_datetime'])


register_handler(SHIPMENT_CREATED, _on_shipment_created)
