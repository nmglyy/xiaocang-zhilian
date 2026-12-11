# -*- coding: utf-8 -*-
"""S21：M1-12 供给类型 + M6-08 成本差异。"""
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_api import create_goods
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.goods_schema import GoodsSchemaIn
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.mfg_ext_service import cost_variance_report, upsert_standard_cost
from core.erp.mrp_model import DemandSource, MrpSuggestion
from core.erp.mrp_service import release_mrp_suggestions, run_mrp
from core.erp.subcontract_model import SubcontractOrder
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS21SupplyTypeTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s21_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S21', name='S21仓')
        cls.supplier = Supplier.objects.create(number='S-S21', name='S21商', is_active=True)
        cls.unit = GoodsUnit.objects.create(name='件')

        cls.fg = Goods.objects.create(
            number='P-S21',
            name='成品',
            unit=cls.unit,
            supply_type='make',
            can_produce=True,
            can_purchase=False,
        )
        cls.phantom = Goods.objects.create(
            number='PH-S21',
            name='虚拟组件',
            unit=cls.unit,
            supply_type='phantom',
            can_produce=False,
            can_purchase=False,
        )
        cls.leaf = Goods.objects.create(
            number='M-S21',
            name='外购件',
            unit=cls.unit,
            supply_type='buy',
            can_produce=False,
            can_purchase=True,
        )
        cls.sc_prod = Goods.objects.create(
            number='SC-S21',
            name='委外件',
            unit=cls.unit,
            supply_type='subcontract',
            can_produce=False,
            can_purchase=True,
            default_supplier=cls.supplier,
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.leaf,
            total_quantity=Decimal('0'),
            initial_quantity=Decimal('0'),
            has_stock=False,
            unit_cost=Decimal('1'),
        )

        cls.bom_fg = Bom.objects.create(
            number='BOM-S21-FG',
            product=cls.fg,
            version='1.0',
            is_active=True,
            sys_creator=cls.user,
        )
        BomItem.objects.create(
            bom=cls.bom_fg,
            material=cls.phantom,
            unit=cls.unit,
            qty_per=Decimal('1'),
            loss_rate=0,
            sort=1,
        )
        cls.bom_ph = Bom.objects.create(
            number='BOM-S21-PH',
            product=cls.phantom,
            version='1.0',
            is_active=True,
            sys_creator=cls.user,
        )
        BomItem.objects.create(
            bom=cls.bom_ph,
            material=cls.leaf,
            unit=cls.unit,
            qty_per=Decimal('3'),
            loss_rate=0,
            sort=1,
        )

    def test_phantom_penetrates_no_self_suggestion(self):
        DemandSource.objects.create(
            number='DM-S21-1',
            source_type='manual',
            product=self.fg,
            quantity=Decimal('2'),
            due_date=date.today() + timedelta(days=5),
            warehouse=self.warehouse,
            status='open',
        )
        run = run_mrp(run_type='mrp', sync_so=False)
        sugs = list(MrpSuggestion.objects.filter(run=run))
        types_by_product = {str(s.product_id): s.suggest_type for s in sugs}
        self.assertEqual(types_by_product.get(str(self.fg.id)), 'work_order')
        self.assertNotIn(str(self.phantom.id), types_by_product)
        leaf = next(s for s in sugs if str(s.product_id) == str(self.leaf.id))
        self.assertEqual(leaf.suggest_type, 'purchase')
        # 2 FG × 1 phantom × 3 leaf = 6
        self.assertEqual(leaf.net_qty, Decimal('6.0000'))

    def test_subcontract_suggest_and_release(self):
        DemandSource.objects.create(
            number='DM-S21-2',
            source_type='manual',
            product=self.sc_prod,
            quantity=Decimal('4'),
            due_date=date.today() + timedelta(days=3),
            warehouse=self.warehouse,
            status='open',
        )
        run = run_mrp(run_type='mrp', sync_so=False)
        sug = MrpSuggestion.objects.filter(run=run, product=self.sc_prod).first()
        self.assertIsNotNone(sug)
        self.assertEqual(sug.suggest_type, 'subcontract')
        self.assertEqual(sug.net_qty, Decimal('4.0000'))

        result = release_mrp_suggestions(
            [str(sug.id)], warehouse_id=str(self.warehouse.id), user=self.user
        )
        self.assertEqual(len(result['released_subcontracts']), 1)
        order = SubcontractOrder.objects.get(number=result['released_subcontracts'][0])
        self.assertEqual(order.status, 'draft')
        self.assertEqual(order.plan_qty, Decimal('4.0000'))
        self.assertEqual(str(order.supplier_id), str(self.supplier.id))

    def test_cost_variance_price_and_total(self):
        upsert_standard_cost(
            goods_id=str(self.fg.id),
            material_cost=Decimal('10'),
            labor_cost=Decimal('2'),
            overhead_cost=Decimal('1'),
        )
        wo = WorkOrder.objects.create(
            number='WO-S21-VAR',
            bom=self.bom_fg,
            product=self.fg,
            warehouse=self.warehouse,
            plan_qty=Decimal('10'),
            completed_qty=Decimal('10'),
            status='completed',
            total_material_cost=Decimal('120'),  # 单价 12 → 价差 +20
            total_labor_cost=Decimal('20'),
            total_overhead_cost=Decimal('10'),
            sys_creator=self.user,
        )
        rows = cost_variance_report(product_id=str(self.fg.id), limit=10)
        row = next(r for r in rows if r['work_order_id'] == str(wo.id))
        self.assertTrue(row['has_standard'])
        self.assertEqual(row['price_variance'], Decimal('20.00'))
        # 标准合计 13×10=130；实际 150；总差异 +20
        self.assertEqual(row['total_variance'], Decimal('20.00'))

    def test_create_goods_without_supply_type_infers_make(self):
        """新建产成品未显式传 supply_type 时按 can_produce 推导为 make，不能落模型默认 buy。"""
        request = SimpleNamespace(auth=self.user)
        payload = GoodsSchemaIn(number='P-NEW-MAKE', name='新产成品', can_produce=True)
        goods = create_goods(request, payload)
        self.assertEqual(goods.supply_type, Goods.SupplyType.MAKE)
        self.assertTrue(goods.can_produce)
