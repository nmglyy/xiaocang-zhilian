# -*- coding: utf-8 -*-
"""S6：工艺路线 / 工作中心 / 工厂日历。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import release_work_order
from core.erp.routing_model import (
    Routing,
    RoutingOp,
    WorkCalendar,
    WorkCalendarDay,
    WorkCenter,
    WorkOrderOp,
    Workshop,
)
from core.erp.routing_service import is_working_day, next_working_day
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class RoutingS6TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='routing_s6', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-RT', name='工艺仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-RT', name='工艺成品', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-RT', name='工艺原料', unit=cls.unit)
        cls.bom = Bom.objects.create(
            number='BOM-RT', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )
        cls.workshop = Workshop.objects.create(number='WS-1', name='一车间', is_active=True)
        cls.wc = WorkCenter.objects.create(
            number='WC-1',
            name='铣床中心',
            workshop=cls.workshop,
            daily_capacity=Decimal('16'),
            shift_count=2,
            efficiency=Decimal('95'),
            is_active=True,
        )
        cls.routing = Routing.objects.create(
            number='RT-1',
            product=cls.product,
            version='1.0',
            is_active=True,
            sys_creator=cls.user,
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=10, name='下料', work_center=cls.wc, std_hours=Decimal('0.5')
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=20, name='加工', work_center=cls.wc, std_hours=Decimal('1.5')
        )

    def test_release_snapshots_ops(self):
        wo = WorkOrder.objects.create(
            number='WO-RT-001',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('2'),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        self.assertEqual(wo.status, 'released')
        ops = list(WorkOrderOp.objects.filter(work_order=wo).order_by('seq'))
        self.assertEqual(len(ops), 2)
        self.assertEqual(ops[0].name, '下料')
        self.assertEqual(ops[0].status, 'pending')
        self.assertEqual(ops[1].seq, 20)
        self.assertEqual(str(ops[1].work_center_id), str(self.wc.id))

    def test_calendar_working_day(self):
        cal = WorkCalendar.objects.create(
            number='CAL-1', name='标准日历', is_default=True, is_active=True
        )
        # 2026-11-07 是周六
        saturday = date(2026, 11, 7)
        self.assertFalse(is_working_day(cal, saturday))
        WorkCalendarDay.objects.create(
            calendar=cal, day_date=saturday, day_type='work', shift_count=1
        )
        self.assertTrue(is_working_day(cal, saturday))
        WorkCalendarDay.objects.filter(calendar=cal, day_date=saturday).update(day_type='downtime')
        self.assertFalse(is_working_day(cal, saturday))
        # 下一个工作日：周日 8 非工作，周一 9 工作
        nxt = next_working_day(cal, saturday, include_start=False)
        self.assertEqual(nxt, date(2026, 11, 9))
