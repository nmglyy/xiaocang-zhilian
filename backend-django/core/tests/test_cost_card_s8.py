# -*- coding: utf-8 -*-
"""S8：人工制费归集与成本卡。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.cost_alloc_model import EquivalentFactor, LaborRate
from core.erp.cost_card_service import (
    build_cost_card,
    create_and_post_alloc,
    preview_labor_collect,
    preview_overhead_alloc,
    void_cost_alloc,
)
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import release_work_order
from core.erp.routing_model import Routing, RoutingOp, WorkCenter, WorkOrderOp, Workshop
from core.erp.shop_report_service import report_work_order_op
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class CostCardS8TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='cost_s8', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S8', name='成本仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S8', name='成本成品', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-S8', name='成本原料', unit=cls.unit)
        cls.bom = Bom.objects.create(
            number='BOM-S8', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )
        cls.workshop = Workshop.objects.create(number='WS-S8', name='成本车间', is_active=True)
        cls.wc = WorkCenter.objects.create(
            number='WC-S8', name='成本中心', workshop=cls.workshop, is_active=True
        )
        cls.routing = Routing.objects.create(
            number='RT-S8', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=10, name='加工', work_center=cls.wc, std_hours=Decimal('1')
        )
        LaborRate.objects.create(
            number='LR-LAB',
            name='默认人工',
            rate_type='labor',
            work_center=None,
            hourly_rate=Decimal('50'),
            is_active=True,
        )
        LaborRate.objects.create(
            number='LR-OH',
            name='默认制费',
            rate_type='overhead',
            work_center=None,
            hourly_rate=Decimal('20'),
            is_active=True,
        )
        EquivalentFactor.objects.create(
            number='EQ-1',
            name='标准约当',
            material_pct=Decimal('100'),
            conversion_pct=Decimal('50'),
            is_default=True,
            is_active=True,
        )

    def _wo_with_report(self, plan='10', hours='2', good='10'):
        wo = WorkOrder.objects.create(
            number=f'WO-S8-{WorkOrder.objects.count() + 1}',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal(plan),
            status='draft',
            total_material_cost=Decimal('1000.00'),
            materials_issued=True,
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        op = WorkOrderOp.objects.filter(work_order=wo).order_by('seq').first()
        report_work_order_op(
            wo,
            str(op.id),
            good_qty=Decimal(good),
            scrap_qty=0,
            labor_hours=Decimal(hours),
            work_center_id=str(self.wc.id),
        )
        return wo

    def test_labor_collect_and_cost_card(self):
        wo = self._wo_with_report('10', '2', '10')
        preview = preview_labor_collect([str(wo.id)])
        self.assertEqual(len(preview), 1)
        self.assertEqual(preview[0]['hours'], Decimal('2.0000'))
        self.assertEqual(preview[0]['amount'], Decimal('100.00'))

        alloc = create_and_post_alloc(
            cost_type='labor',
            work_order_ids=[str(wo.id)],
            auto_post=True,
        )
        self.assertEqual(alloc.status, 'posted')
        self.assertEqual(alloc.total_amount, Decimal('100.00'))
        wo.refresh_from_db()
        self.assertEqual(wo.total_labor_cost, Decimal('100.00'))

        card = build_cost_card(wo)
        self.assertEqual(card['material_cost'], Decimal('1000.00'))
        self.assertEqual(card['labor_cost'], Decimal('100.00'))
        self.assertEqual(card['total_cost'], Decimal('1100.00'))
        self.assertEqual(card['equivalent']['completed_qty'], Decimal('0.0000'))
        self.assertEqual(card['equivalent']['wip_qty'], Decimal('10.0000'))
        # 未完工：材料约当 100% → 在制材料=1000；加工约当 50% → EU=5，工费全在在制
        self.assertEqual(card['equivalent']['wip_material_cost'], Decimal('1000.00'))
        self.assertEqual(len(card['reports']), 1)
        self.assertEqual(len(card['alloc_lines']), 1)

    def test_overhead_alloc_by_hours(self):
        wo1 = self._wo_with_report('4', '1', '4')
        wo2 = self._wo_with_report('6', '3', '6')
        lines = preview_overhead_alloc(
            Decimal('400'),
            [str(wo1.id), str(wo2.id)],
            basis='hours',
        )
        self.assertEqual(len(lines), 2)
        # 1:3 → 100 + 300
        amounts = {l['work_order_id']: l['amount'] for l in lines}
        self.assertEqual(amounts[str(wo1.id)], Decimal('100.00'))
        self.assertEqual(amounts[str(wo2.id)], Decimal('300.00'))

        alloc = create_and_post_alloc(
            cost_type='overhead',
            basis='hours',
            pool_amount=Decimal('400'),
            work_order_ids=[str(wo1.id), str(wo2.id)],
        )
        wo1.refresh_from_db()
        wo2.refresh_from_db()
        self.assertEqual(wo1.total_overhead_cost, Decimal('100.00'))
        self.assertEqual(wo2.total_overhead_cost, Decimal('300.00'))

        void_cost_alloc(alloc)
        wo1.refresh_from_db()
        self.assertEqual(wo1.total_overhead_cost, Decimal('0.00'))

    def test_cost_card_finished_share(self):
        wo = self._wo_with_report('10', '2', '10')
        wo.completed_qty = Decimal('6')
        wo.total_labor_cost = Decimal('100')
        wo.total_overhead_cost = Decimal('50')
        wo.save(update_fields=['completed_qty', 'total_labor_cost', 'total_overhead_cost'])
        card = build_cost_card(wo)
        eq = card['equivalent']
        self.assertEqual(eq['completed_qty'], Decimal('6.0000'))
        self.assertEqual(eq['wip_qty'], Decimal('4.0000'))
        # 材料 EU = 6+4*1 = 10；单位 100；完工材料 600
        self.assertEqual(eq['finished_material_cost'], Decimal('600.00'))
        # 加工 EU = 6+4*0.5 = 8；单位 150/8；完工加工 6*unit
        self.assertEqual(eq['conversion_eu'], Decimal('8.0000'))
        self.assertEqual(eq['unit_conversion_cost'], Decimal('18.75'))
        self.assertEqual(eq['finished_labor_overhead_cost'], Decimal('112.50'))
