# -*- coding: utf-8 -*-
"""S20：委外转采购 / 单位换算 / 计划参数物料组 / 标准成本重估凭证。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsCategory, GoodsUnit, Inventory
from core.erp.ledger_model import Voucher
from core.erp.ledger_service import (
    ensure_default_book,
    ensure_default_subjects,
    get_or_create_period,
)
from core.erp.mfg_ext_model import PlanParam
from core.erp.mfg_ext_service import (
    create_standard_cost_reval,
    post_standard_cost_reval,
    resolve_plan_param,
    upsert_standard_cost,
)
from core.erp.purchase_model import PurchaseOrder, PurchaseOrderItem
from core.erp.subcontract_service import (
    convert_subcontract_to_purchase_order,
    create_subcontract_order,
)
from core.erp.uom_model import GoodsUnitConversion
from core.erp.uom_service import convert_qty, convert_to_stock_qty
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS20TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s20_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S20', name='S20仓')
        cls.supplier = Supplier.objects.create(number='S-S20', name='S20外协', is_active=True)
        cls.unit_pcs = GoodsUnit.objects.create(name='件')
        cls.unit_box = GoodsUnit.objects.create(name='箱')
        cls.category = GoodsCategory.objects.create(name='S20物料组')
        cls.product = Goods.objects.create(
            number='P-S20',
            name='S20成品',
            unit=cls.unit_pcs,
            can_produce=True,
            category=cls.category,
        )
        cls.material = Goods.objects.create(
            number='M-S20',
            name='S20原料',
            unit=cls.unit_pcs,
            can_purchase=True,
            category=cls.category,
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('100'),
            initial_quantity=Decimal('100'),
            has_stock=True,
            unit_cost=Decimal('10'),
        )
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        today = date.today()
        get_or_create_period(today.year, today.month, book=cls.book)

    def test_uom_convert(self):
        GoodsUnitConversion.objects.create(
            goods=self.material,
            from_unit=self.unit_box,
            to_unit=self.unit_pcs,
            factor=Decimal('12'),
            is_active=True,
        )
        self.assertEqual(
            convert_to_stock_qty(str(self.material.id), Decimal('2'), str(self.unit_box.id)),
            Decimal('24.0000'),
        )
        self.assertEqual(
            convert_qty(
                str(self.material.id),
                Decimal('24'),
                from_unit_id=str(self.unit_pcs.id),
                to_unit_id=str(self.unit_box.id),
            ),
            Decimal('2.0000'),
        )

    def test_plan_param_category_fallback(self):
        PlanParam.objects.create(
            number='PP-G',
            name='全局',
            lot_size=Decimal('1'),
            lead_time_days=1,
            safety_stock=Decimal('0'),
            is_active=True,
        )
        PlanParam.objects.create(
            number='PP-C',
            name='物料组',
            category=self.category,
            lot_size=Decimal('10'),
            lead_time_days=5,
            safety_stock=Decimal('20'),
            is_active=True,
        )
        p = resolve_plan_param(str(self.product.id))
        self.assertIsNotNone(p)
        self.assertEqual(p.number, 'PP-C')
        self.assertEqual(p.lot_size, Decimal('10.0000'))

        PlanParam.objects.create(
            number='PP-M',
            name='物料级',
            goods=self.product,
            lot_size=Decimal('3'),
            lead_time_days=2,
            safety_stock=Decimal('1'),
            is_active=True,
        )
        p2 = resolve_plan_param(str(self.product.id))
        self.assertEqual(p2.number, 'PP-M')

    def test_subcontract_to_purchase(self):
        order = create_subcontract_order(
            supplier_id=str(self.supplier.id),
            product_id=str(self.product.id),
            warehouse_id=str(self.warehouse.id),
            plan_qty=Decimal('8'),
            process_unit_price=Decimal('5.5'),
            user=self.user,
        )
        po = convert_subcontract_to_purchase_order(order, user=self.user)
        order.refresh_from_db()
        self.assertEqual(str(order.purchase_order_id), str(po.id))
        self.assertIn(order.number, po.remark or '')
        items = list(PurchaseOrderItem.objects.filter(purchase_order=po))
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].quantity, Decimal('8.0000'))
        self.assertEqual(items[0].total_amount, Decimal('44.00'))
        # idempotent
        po2 = convert_subcontract_to_purchase_order(order)
        self.assertEqual(str(po2.id), str(po.id))
        self.assertEqual(PurchaseOrder.objects.filter(id=po.id).count(), 1)

    def test_standard_cost_reval_voucher(self):
        upsert_standard_cost(goods_id=str(self.material.id), material_cost=Decimal('10'))
        reval = create_standard_cost_reval(
            goods_id=str(self.material.id),
            new_unit_cost=Decimal('12'),
            reval_date=date.today(),
        )
        posted = post_standard_cost_reval(reval)
        self.assertEqual(posted.status, 'posted')
        self.assertIsNotNone(posted.voucher_id)
        v = Voucher.objects.get(id=posted.voucher_id)
        self.assertEqual(v.source_type, 'standard_cost_reval')
        self.assertEqual(v.source_number, posted.number)
        self.assertEqual(v.status, 'posted')
        # variance = (12-10)*100 = 200
        self.assertEqual(posted.variance_amount, Decimal('200.00'))
