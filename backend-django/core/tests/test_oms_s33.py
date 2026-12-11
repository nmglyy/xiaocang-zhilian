# -*- coding: utf-8 -*-
"""S33 物流轨迹：发货后通知含运单号、轨迹时间线、客户回传签收、失败降级重放。

验收口径（roadmap §8 S33）：发货后客户企微收到运单号通知；订单/出库详情可见轨迹时间线。
"""
from datetime import date

from django.utils import timezone

from core.crm.crm_model import CrmNotifyLog
from core.erp.base_model import Client, Warehouse
from core.erp.event_bus_service import register_handler
from core.erp.event_model import EventLog
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.sales_model import SalesOrder, SalesOrderItem, SalesOut, SalesOutItem
from core.erp.shipment_model import Shipment, ShipmentTrace
from core.erp.shipment_service import (
    SHIPMENT_CREATED,
    add_trace,
    confirm_customer_received,
    create_shipment,
    list_by_sales_out,
    shipment_detail,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class OmsShipmentS33TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='oms_s33_user', password='secret')
        cls.salesman = User.objects.create(username='s33_salesman', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S33件')
        cls.product = Goods.objects.create(
            number='S33-P', name='S33成品', unit=cls.unit, can_purchase=True
        )
        cls.customer = Client.objects.create(number='S33-C1', name='S33客户')
        cls.warehouse = Warehouse.objects.create(number='S33-W1', name='S33仓')
        cls.out = cls._mk_out()

    @classmethod
    def _mk_out(cls):
        Inventory.objects.create(
            warehouse=cls.warehouse, goods=cls.product, total_quantity=100,
            initial_quantity=100, has_stock=True,
        )
        order = SalesOrder.objects.create(
            number='S33-SO-1',
            client=cls.customer,
            warehouse=cls.warehouse,
            order_date=date(2026, 11, 1),
            status='approved',
        )
        item = SalesOrderItem.objects.create(
            sales_order=order, goods=cls.product, unit=cls.unit,
            quantity=50, price=10, total_amount=500,
        )
        out = SalesOut.objects.create(
            number='S33-SOUT-1',
            sales_order=order,
            client=cls.customer,
            warehouse=cls.warehouse,
            out_date=date(2026, 11, 10),
            status='approved',
        )
        SalesOutItem.objects.create(
            sales_out=out, sales_order_item=item, goods=cls.product,
            unit=cls.unit, quantity=50, price=10, total_amount=500,
        )
        return out

    # ---------- 验收：发货通知含运单号 ----------

    def test_shipment_created_notifies_with_tracking_no(self):
        shipment = create_shipment(
            self.out.id,
            carrier='顺丰',
            tracking_no='SF123456789',
            ship_date=date(2026, 11, 10),
            receiver='张三',
            notify_recipients=[str(self.salesman.id)],
            operator=self.user,
        )
        shipment.refresh_from_db()
        log = EventLog.objects.filter(event_type=SHIPMENT_CREATED).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.status, 'done')
        # 通知落痕：CrmNotifyLog 文本含运单号（客户企微通道由 policy wechat 优先）
        nlog = CrmNotifyLog.objects.filter(
            intent='oms_shipment', recipient_id=str(self.salesman.id)
        ).first()
        self.assertIsNotNone(nlog)
        self.assertIn('SF123456789', nlog.content)
        self.assertIn('顺丰', nlog.content)
        # 运单留痕：通知结果与时间
        self.assertIsNotNone(shipment.notified_at)
        self.assertTrue(shipment.notify_result.get('channel_results'))

    def test_shipment_without_recipients_skips_notify(self):
        shipment = create_shipment(
            self.out.id,
            carrier='中通',
            tracking_no='ZT0001',
            ship_date=date(2026, 11, 10),
        )
        shipment.refresh_from_db()
        self.assertEqual(shipment.notify_result.get('skipped'), 'no_recipients')
        self.assertIsNone(shipment.notified_at)

    def test_draft_out_rejected(self):
        from common.business_exceptions import BusinessException

        out2 = SalesOut.objects.create(
            number='S33-SOUT-2',
            client=self.customer,
            warehouse=self.warehouse,
            out_date=date(2026, 11, 10),
            status='draft',
        )
        with self.assertRaises(BusinessException):
            create_shipment(
                out2.id, carrier='顺丰', tracking_no='SF9', ship_date=date(2026, 11, 10)
            )

    # ---------- 轨迹时间线 ----------

    def test_trace_timeline_and_status_flow(self):
        shipment = create_shipment(
            self.out.id, carrier='京东', tracking_no='JD001',
            ship_date=date(2026, 11, 10),
        )
        self.assertEqual(shipment.status, 'created')
        t1 = add_trace(shipment.id, node='运输中', detail='离开广州分拨', operator=self.user)
        shipment.refresh_from_db()
        self.assertEqual(shipment.status, 'in_transit')
        t2 = add_trace(shipment.id, node='签收', detail='本人签收', operator=self.user)
        shipment.refresh_from_db()
        self.assertEqual(shipment.status, 'delivered')

        detail = shipment_detail(shipment.id)
        nodes = [t['node'] for t in detail['traces']]
        self.assertEqual(nodes, ['揽收', '运输中', '签收'])
        mine = [s for s in list_by_sales_out(self.out.id) if s['tracking_no'] == 'JD001']
        self.assertEqual(len(mine), 1)
        self.assertEqual(mine[0]['status'], 'delivered')

    # ---------- 客户回传 ----------

    def test_customer_confirm_idempotent_guard(self):
        from common.business_exceptions import BusinessException

        shipment = create_shipment(
            self.out.id, carrier='圆通', tracking_no='YT001',
            ship_date=date(2026, 11, 10),
        )
        s = confirm_customer_received(shipment.id, confirmed_by='李四', operator=self.user)
        self.assertIsNotNone(s.customer_confirmed_at)
        self.assertEqual(s.status, 'delivered')
        nodes = [t.node for t in s.traces.all()]
        self.assertIn('客户确认收货', nodes)
        # 重复确认拒绝
        with self.assertRaises(BusinessException):
            confirm_customer_received(shipment.id, confirmed_by='李四')

    # ---------- 失败降级 + 重放 ----------

    def test_notify_failure_degrades_and_replays(self):
        calls = []

        def bad_notify(payload):
            calls.append(payload.get('tracking_no'))
            raise RuntimeError('wecom down')

        register_handler(SHIPMENT_CREATED, bad_notify)
        try:
            shipment = create_shipment(
                self.out.id,
                carrier='邮政',
                tracking_no='YZ001',
                ship_date=date(2026, 11, 10),
                notify_recipients=[str(self.salesman.id)],
            )
            log = EventLog.objects.filter(
                event_type=SHIPMENT_CREATED, payload__shipment_id=str(shipment.id)
            ).first()
            self.assertIsNotNone(log)
            self.assertEqual(log.status, 'failed')
            self.assertIn('wecom down', log.error or '')
            # 主流程不受影响：运单与揽收轨迹已落库
            self.assertTrue(ShipmentTrace.objects.filter(shipment=shipment, node='揽收').exists())
            # 修复后重放成功
            from core.erp.event_bus_service import _HANDLERS, replay_event

            _HANDLERS[SHIPMENT_CREATED] = [
                h for h in _HANDLERS[SHIPMENT_CREATED] if h.__name__ != 'bad_notify'
            ]
            log2 = replay_event(log.id)
            self.assertEqual(log2.status, 'done')
        finally:
            from core.erp.event_bus_service import _HANDLERS

            _HANDLERS[SHIPMENT_CREATED] = [
                h for h in _HANDLERS.get(SHIPMENT_CREATED, [])
                if h.__name__ != 'bad_notify'
            ]
