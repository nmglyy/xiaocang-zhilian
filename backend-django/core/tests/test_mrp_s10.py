# -*- coding: utf-8 -*-
"""S10：需求来源 / MRP / 发放。"""
from datetime import date, timedelta
from decimal import Decimal

from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.mrp_model import DemandSource, MrpSuggestion
from core.erp.mrp_service import release_mrp_suggestions, run_mrp
from core.erp.purchase_model import PurchaseOrder
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class MrpS10TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='mrp_s10', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-MRP', name='MRP仓')
        cls.supplier = Supplier.objects.create(number='S-MRP', name='MRP供应商', is_active=True)
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(
            number='P-MRP',
            name='MRP成品',
            unit=cls.unit,
            supply_type='make',
            can_produce=True,
            can_purchase=False,
        )
        cls.material = Goods.objects.create(
            number='M-MRP',
            name='MRP原料',
            unit=cls.unit,
            supply_type='buy',
            can_produce=False,
            can_purchase=True,
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('2'),
            initial_quantity=Decimal('2'),
            has_stock=True,
            unit_cost=Decimal('1'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-MRP', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('2'), loss_rate=0, sort=1
        )

    def test_mrp_netting_and_release(self):
        DemandSource.objects.create(
            number='DM-1',
            source_type='manual',
            product=self.product,
            quantity=Decimal('5'),
            due_date=date.today() + timedelta(days=7),
            warehouse=self.warehouse,
            status='open',
        )
        # 成品无库存 → 建议工单 5；原料毛需求 10，现有 2 → 请购 8
        run = run_mrp(run_type='mrp', sync_so=False)
        self.assertEqual(run.status, 'completed')
        sugs = list(MrpSuggestion.objects.filter(run=run).order_by('level', 'suggest_type'))
        self.assertGreaterEqual(len(sugs), 2)
        wo_sug = next(s for s in sugs if s.suggest_type == 'work_order')
        po_sug = next(s for s in sugs if s.suggest_type == 'purchase')
        self.assertEqual(str(wo_sug.product_id), str(self.product.id))
        self.assertEqual(wo_sug.net_qty, Decimal('5.0000'))
        self.assertEqual(str(po_sug.product_id), str(self.material.id))
        self.assertEqual(po_sug.net_qty, Decimal('8.0000'))

        result = release_mrp_suggestions(
            [str(wo_sug.id), str(po_sug.id)],
            warehouse_id=str(self.warehouse.id),
            user=self.user,
        )
        self.assertEqual(len(result['released_work_orders']), 1)
        self.assertEqual(len(result['released_purchase_orders']), 1)
        wo = WorkOrder.objects.get(number=result['released_work_orders'][0])
        self.assertEqual(wo.status, 'draft')
        self.assertEqual(wo.source_type, 'mrp')
        self.assertEqual(wo.plan_qty, Decimal('5.0000'))
        po = PurchaseOrder.objects.get(number=result['released_purchase_orders'][0])
        self.assertEqual(po.status, 'draft')

        # 重复发放拒绝
        again = release_mrp_suggestions([str(wo_sug.id)], warehouse_id=str(self.warehouse.id))
        self.assertEqual(len(again['released_work_orders']), 0)
        self.assertEqual(len(again['skipped']), 1)

    def test_simulate_not_releasable(self):
        DemandSource.objects.create(
            number='DM-2',
            source_type='forecast',
            product=self.product,
            quantity=Decimal('1'),
            due_date=date.today() + timedelta(days=3),
            status='open',
        )
        run = run_mrp(run_type='mrp', is_simulate=True, sync_so=False)
        sug = MrpSuggestion.objects.filter(run=run).first()
        self.assertIsNotNone(sug)
        result = release_mrp_suggestions([str(sug.id)], warehouse_id=str(self.warehouse.id))
        self.assertTrue(result['skipped'])
