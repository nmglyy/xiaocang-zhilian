# -*- coding: utf-8 -*-
"""S13：负荷视图 + 正排写回工序计划时间。"""
from datetime import date, timedelta
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import Bom, WorkOrder
from core.erp.routing_model import Routing, RoutingOp, WorkCenter, WorkOrderOp
from core.erp.routing_service import snapshot_ops_from_routing
from core.erp.schedule_service import load_view, run_schedule
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ScheduleS13TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='sch_s13', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-SCH', name='排程仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(
            number='P-SCH', name='排程成品', unit=cls.unit, can_produce=True
        )
        cls.wc = WorkCenter.objects.create(
            number='WC-SCH',
            name='机加中心',
            daily_capacity=Decimal('8'),
            shift_count=1,
            efficiency=Decimal('100'),
            is_active=True,
        )
        cls.bom = Bom.objects.create(
            number='BOM-SCH', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        cls.routing = Routing.objects.create(
            number='RT-SCH', product=cls.product, version='1.0', is_active=True
        )
        RoutingOp.objects.create(
            routing=cls.routing,
            seq=10,
            name='粗加工',
            work_center=cls.wc,
            std_hours=Decimal('1'),
        )
        RoutingOp.objects.create(
            routing=cls.routing,
            seq=20,
            name='精加工',
            work_center=cls.wc,
            std_hours=Decimal('0.5'),
        )

    def test_forward_schedule_and_load(self):
        # 找最近一个工作日作为起点
        start = date.today()
        while start.weekday() >= 5:
            start += timedelta(days=1)

        wo = WorkOrder.objects.create(
            number='WO-SCH-1',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('4'),
            status='released',
            plan_date=start,
            schedule_priority=10,
            sys_creator=self.user,
        )
        snapshot_ops_from_routing(wo)
        self.assertEqual(wo.ops.count(), 2)

        run = run_schedule(mode='forward', start_date=start, work_order_ids=[str(wo.id)])
        self.assertIn(run.status, ('completed', 'partial'))
        self.assertGreaterEqual(run.op_count, 1)

        ops = list(WorkOrderOp.objects.filter(work_order=wo).order_by('seq'))
        self.assertIsNotNone(ops[0].plan_start)
        self.assertIsNotNone(ops[0].plan_end)
        self.assertIsNotNone(ops[1].plan_start)
        # 工序顺序：第二道不早于第一道开工
        self.assertGreaterEqual(ops[1].plan_start.date(), ops[0].plan_start.date())

        view = load_view(start_date=start, end_date=start + timedelta(days=13))
        self.assertTrue(view['centers'])
        center = next(c for c in view['centers'] if c['work_center_id'] == str(self.wc.id))
        planned_any = any(Decimal(str(d['planned_hours'])) > 0 for d in center['days'])
        self.assertTrue(planned_any)

    def test_insert_raises_priority(self):
        start = date.today()
        while start.weekday() >= 5:
            start += timedelta(days=1)
        wo = WorkOrder.objects.create(
            number='WO-SCH-2',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('2'),
            status='released',
            plan_date=start,
            schedule_priority=100,
            sys_creator=self.user,
        )
        snapshot_ops_from_routing(wo)
        run = run_schedule(
            mode='insert',
            start_date=start,
            insert_work_order_id=str(wo.id),
            insert_priority=1,
        )
        wo.refresh_from_db()
        self.assertEqual(wo.schedule_priority, 1)
        self.assertEqual(run.mode, 'insert')
