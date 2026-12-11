# -*- coding: utf-8 -*-
"""S32 拆单 + 事件总线：一单按量拆两子单独立履约；事件留痕/失败降级/可重放；需求净量不重不漏。

验收口径（roadmap §8 S32）：
- 一单按可用量拆两子单独立履约
- 完工事件可刷新履约汇总
"""
from datetime import date
from decimal import Decimal

from core.erp.event_bus_service import (
    SALES_OUT_APPROVED,
    WORK_ORDER_COMPLETED,
    publish,
    register_handler,
    replay_event,
)
from core.erp.event_model import EventLog
from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.mrp_service import sync_sales_order_demands
from core.erp.mrp_model import DemandSource
from core.erp.sales_model import SalesOrder, SalesOrderItem, SalesOut
from core.erp.sales_split_service import child_orders_tree, split_sales_order
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class OmsSplitEventsS32TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='oms_s32_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S32件')
        cls.product = Goods.objects.create(
            number='S32-P', name='S32成品', unit=cls.unit, can_purchase=True
        )
        cls.customer = Client.objects.create(number='S32-C1', name='S32客户')
        cls.warehouse = Warehouse.objects.create(number='S32-W1', name='S32仓')

    def _mk_order(self, number, qty):
        order = SalesOrder.objects.create(
            number=number,
            client=self.customer,
            warehouse=self.warehouse,
            order_date=date(2026, 11, 1),
            status='approved',
            sys_creator=self.user,
        )
        SalesOrderItem.objects.create(
            sales_order=order,
            goods=self.product,
            unit=self.unit,
            quantity=qty,
            price=Decimal('10.00'),
            total_amount=Decimal('10.00') * qty,
            sys_creator=self.user,
        )
        return order

    def _mk_out(self, order, number, qty):
        out = SalesOut.objects.create(
            number=number,
            sales_order=order,
            client=order.client,
            warehouse=order.warehouse,
            out_date=date(2026, 11, 2),
            status='approved',
            sys_creator=self.user,
        )
        from core.erp.sales_model import SalesOutItem

        SalesOutItem.objects.create(
            sales_out=out,
            sales_order_item=order.items.first(),
            goods=self.product,
            unit=self.unit,
            quantity=qty,
            price=Decimal('10.00'),
            total_amount=Decimal('10.00') * qty,
            sys_creator=self.user,
        )
        return out

    # ---------- 拆单 ----------

    def test_split_two_children_independent_fulfillment(self):
        """验收：一单按可用量拆两子单独立履约。"""
        Inventory.objects.create(
            warehouse=self.warehouse, goods=self.product, total_quantity=200,
            initial_quantity=200, has_stock=True,
        )
        parent = self._mk_order('S32-SO-1', 100)
        item = parent.items.first()

        # 第一次拆出 60，第二次拆出 40
        r1 = split_sales_order(
            parent.id, [{'item_id': str(item.id), 'quantity': 60}], operator=self.user
        )
        child1 = SalesOrder.objects.get(id=r1['child_id'])
        r2 = split_sales_order(
            parent.id, [{'item_id': str(item.id), 'quantity': 40}], operator=self.user
        )
        child2 = SalesOrder.objects.get(id=r2['child_id'])

        parent.refresh_from_db()
        item.refresh_from_db()
        self.assertEqual(r1['child_number'], child1.number)
        self.assertEqual(float(item.quantity), 0)
        self.assertEqual(parent.status, 'cancelled')  # 全部拆出
        self.assertEqual(child1.parent_order_id, parent.id)
        self.assertEqual(child2.parent_order_id, parent.id)
        self.assertEqual(child1.status, 'approved')
        self.assertEqual(child2.status, 'approved')
        self.assertEqual(child1.total_amount, Decimal('600.00'))
        self.assertEqual(child2.total_amount, Decimal('400.00'))

        tree = child_orders_tree(parent.id)
        self.assertEqual(len(tree['children']), 2)

        # 两子单独立履约：各自出库各自汇总
        self._mk_out(child1, 'S32-SOUT-1', 60)
        self._mk_out(child2, 'S32-SOUT-2', 40)
        from core.erp.fulfillment_service import get_sales_order_fulfillment

        f1 = get_sales_order_fulfillment(str(child1.id))
        f2 = get_sales_order_fulfillment(str(child2.id))
        self.assertTrue(f1['fully_shipped'])
        self.assertTrue(f2['fully_shipped'])
        self.assertEqual(f1['items'][0]['shipped_quantity'], 60)
        self.assertEqual(f2['items'][0]['shipped_quantity'], 40)

    def test_demand_net_qty_no_dup_no_miss(self):
        """净量不重不漏：拆后 open 需求 = 60 + 40，母单需求关闭。"""
        parent = self._mk_order('S32-SO-2', 100)
        item = parent.items.first()
        sync_sales_order_demands()
        self.assertTrue(
            DemandSource.objects.filter(source_line_id=str(item.id), status='open').exists()
        )

        r = split_sales_order(
            parent.id, [{'item_id': str(item.id), 'quantity': 60}], operator=self.user
        )
        child = SalesOrder.objects.get(id=r['child_id'])

        open_ds = DemandSource.objects.filter(status='open', source_type='sales_order')
        total_open = sum(d.quantity for d in open_ds)
        self.assertEqual(total_open, 100)  # 母单剩余 40 + 子单 60
        mother_ds = DemandSource.objects.get(source_line_id=str(item.id))
        mother_ds.refresh_from_db()
        self.assertEqual(mother_ds.quantity, 40)

        # 再拆 40 → 母单需求归 0 并关闭；子单需求 40
        r2 = split_sales_order(
            parent.id, [{'item_id': str(item.id), 'quantity': 40}], operator=self.user
        )
        mother_ds.refresh_from_db()
        self.assertIn(mother_ds.status, ('closed', 'cancelled'))
        child_ds = DemandSource.objects.filter(source_id=r2['child_id'], status='open')
        self.assertEqual(sum(d.quantity for d in child_ds), 40)

        open_ds = DemandSource.objects.filter(status='open', source_type='sales_order')
        total_open = sum(d.quantity for d in open_ds)
        self.assertEqual(total_open, 100)  # 子单1(60) + 子单2(40)

    def test_split_rejects_over_quantity(self):
        parent = self._mk_order('S32-SO-3', 10)
        item = parent.items.first()
        from common.business_exceptions import BusinessException

        with self.assertRaises(BusinessException):
            split_sales_order(
                parent.id, [{'item_id': str(item.id), 'quantity': 11}], operator=self.user
            )
        with self.assertRaises(BusinessException):
            split_sales_order(
                parent.id, [{'item_id': str(item.id), 'quantity': 0}], operator=self.user
            )

    # ---------- 事件总线 ----------

    def test_publish_logs_and_handlers_run(self):
        """完工事件可刷新履约汇总（验收二）：出库后事件幂等刷新，订单保持 full。"""
        order = self._mk_order('S32-SO-4', 50)
        Inventory.objects.create(
            warehouse=self.warehouse, goods=self.product, total_quantity=100,
            initial_quantity=100, has_stock=True,
        )
        self._mk_out(order, 'S32-SOUT-4', 50)

        log = publish(
            WORK_ORDER_COMPLETED,
            {'product_id': str(self.product.id), 'work_order_number': 'WO-X'},
            operator=self.user,
        )
        log.refresh_from_db()
        self.assertEqual(log.status, 'done')
        self.assertTrue(log.handlers_result)
        # 履约汇总仍为 full（handler 幂等）
        from core.erp.fulfillment_service import get_sales_order_fulfillment

        self.assertTrue(get_sales_order_fulfillment(str(order.id))['fully_shipped'])

    def test_handler_failure_degrades_and_replays(self):
        calls = []

        def bad_handler(payload):
            raise RuntimeError('boom')

        def good_handler(payload):
            calls.append(payload.get('k'))

        register_handler('test.degrade', good_handler)
        register_handler('test.degrade', bad_handler)
        try:
            log = publish('test.degrade', {'k': 1})
            log.refresh_from_db()
            self.assertEqual(log.status, 'failed')
            self.assertEqual(calls, [1])  # 好 handler 已执行
            self.assertIn('boom', log.error)

            # 修复（移除坏 handler）后重放成功
            from core.erp.event_bus_service import _HANDLERS

            _HANDLERS['test.degrade'] = [good_handler]
            log2 = replay_event(log.id, operator=self.user)
            log2.refresh_from_db()
            self.assertEqual(log2.status, 'done')
            self.assertEqual(log2.replay_count, 1)
            self.assertEqual(calls, [1])  # 重放只跑失败的 handler，好的不重复
        finally:
            from core.erp.event_bus_service import _HANDLERS

            _HANDLERS.pop('test.degrade', None)

    def test_sales_out_event_closes_demand(self):
        """出库审核事件 → 足额需求闭合。"""
        order = self._mk_order('S32-SO-5', 20)
        sync_sales_order_demands()
        item = order.items.first()
        ds = DemandSource.objects.get(source_line_id=str(item.id))
        self.assertEqual(ds.status, 'open')

        Inventory.objects.create(
            warehouse=self.warehouse, goods=self.product, total_quantity=50,
            initial_quantity=50, has_stock=True,
        )
        self._mk_out(order, 'S32-SOUT-5', 20)
        log = publish(
            SALES_OUT_APPROVED,
            {'sales_order_id': str(order.id), 'sales_out_number': 'S32-SOUT-5'},
        )
        log.refresh_from_db()
        self.assertEqual(log.status, 'done')
        ds.refresh_from_db()
        self.assertEqual(ds.status, 'closed')
        # 足额出库 → 履约同步把订单置 completed → demand 按订单完成闭合
        self.assertIn('S32-SO-5', ds.remark)
