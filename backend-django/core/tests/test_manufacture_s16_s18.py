# -*- coding: utf-8 -*-
"""S16–S18：计划参数/超领/变更/报表、工序委外、工厂·ATP/CTP·标准成本。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import issue_work_order_materials, release_work_order
from core.erp.mfg_ext_model import Factory, PlanParam, StandardCost
from core.erp.mfg_ext_service import (
    atp_ctp_promise,
    bom_standard_cost_rollup,
    change_work_order,
    create_op_subcontract,
    create_standard_cost_reval,
    post_standard_cost_reval,
    update_manufacture_setting,
    upsert_standard_cost,
)
from core.erp.routing_model import Routing, RoutingOp, WorkCenter, WorkOrderOp, Workshop
from core.erp.shop_report_service import report_work_order_op
from core.erp.subcontract_service import receive_subcontract
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS16S18TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s16_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S16', name='S16仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(
            number='P-S16', name='S16成品', unit=cls.unit, can_produce=True
        )
        cls.material = Goods.objects.create(
            number='M-S16',
            name='S16原料',
            unit=cls.unit,
            can_purchase=True,
            purchase_price=Decimal('10'),
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('500'),
            initial_quantity=Decimal('500'),
            has_stock=True,
            unit_cost=Decimal('10'),
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.product,
            total_quantity=Decimal('5'),
            initial_quantity=Decimal('5'),
            has_stock=True,
            unit_cost=Decimal('50'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S16',
            product=cls.product,
            version='1.0',
            is_active=True,
            sys_creator=cls.user,
        )
        BomItem.objects.create(
            bom=cls.bom,
            material=cls.material,
            unit=cls.unit,
            qty_per=Decimal('1'),
            loss_rate=0,
            sort=1,
        )
        cls.factory = Factory.objects.create(number='FAC-S16', name='S16工厂', is_active=True)
        cls.workshop = Workshop.objects.create(
            number='WS-S16', name='S16车间', factory=cls.factory, is_active=True
        )
        cls.wc = WorkCenter.objects.create(
            number='WC-S16',
            name='S16中心',
            workshop=cls.workshop,
            daily_capacity=Decimal('8'),
            efficiency=Decimal('100'),
            is_active=True,
        )
        cls.routing = Routing.objects.create(
            number='RT-S16',
            product=cls.product,
            version='1.0',
            is_active=True,
            sys_creator=cls.user,
        )
        RoutingOp.objects.create(
            routing=cls.routing,
            seq=10,
            name='外协加工',
            work_center=cls.wc,
            std_hours=Decimal('1'),
            is_outsource=True,
        )
        RoutingOp.objects.create(
            routing=cls.routing,
            seq=20,
            name='装配',
            work_center=cls.wc,
            std_hours=Decimal('1'),
            is_outsource=False,
        )
        cls.supplier = Supplier.objects.create(number='SUP-S16', name='S16外协', is_active=True)
        PlanParam.objects.create(
            number='PP-S16',
            name='全局',
            goods=None,
            lot_size=1,
            lead_time_days=2,
            safety_stock=Decimal('1'),
            scrap_rate=0,
            is_active=True,
        )

    def _released_wo(self, number='WO-S16-1', qty='10'):
        wo = WorkOrder.objects.create(
            number=number,
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal(qty),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        return wo

    def test_over_issue_tolerance(self):
        update_manufacture_setting(over_issue_tolerance_pct=Decimal('10'))
        wo = self._released_wo('WO-S16-ISSUE', '10')
        mat = wo.materials.first()
        # 计划 10，容差 10% → 可领 11
        issue_work_order_materials(
            wo,
            [{'material_id': str(mat.material_id), 'quantity': Decimal('11')}],
        )
        mat.refresh_from_db()
        self.assertEqual(mat.issued_qty, Decimal('11'))

        with self.assertRaises(BusinessException):
            issue_work_order_materials(
                wo,
                [{'material_id': str(mat.material_id), 'quantity': Decimal('1')}],
            )

    def test_work_order_change_log(self):
        wo = self._released_wo('WO-S16-CHG', '8')
        change_work_order(wo, plan_qty=Decimal('12'), remark='加量', user=self.user)
        wo.refresh_from_db()
        self.assertEqual(wo.plan_qty, Decimal('12'))
        self.assertEqual(wo.change_logs.count(), 1)
        self.assertEqual(wo.change_logs.first().field_name, 'plan_qty')

    def test_bom_cost_rollup_and_std_cost(self):
        upsert_standard_cost(
            goods_id=str(self.material.id),
            material_cost=Decimal('8'),
            labor_cost=0,
            overhead_cost=0,
        )
        data = bom_standard_cost_rollup(str(self.product.id), quantity=2)
        self.assertEqual(data['total_material_cost'], Decimal('16.00'))
        self.assertEqual(data['lines'][0]['price_source'], 'standard')

    def test_op_subcontract_skip_and_receive(self):
        wo = self._released_wo('WO-S16-OP', '4')
        op = WorkOrderOp.objects.get(work_order=wo, seq=10)
        self.assertTrue(op.is_outsource)

        with self.assertRaises(BusinessException):
            report_work_order_op(wo, str(op.id), good_qty=1, labor_hours=1)

        order = create_op_subcontract(
            work_order_id=str(wo.id),
            work_order_op_id=str(op.id),
            supplier_id=str(self.supplier.id),
            process_unit_price=Decimal('5'),
            user=self.user,
        )
        op.refresh_from_db()
        self.assertEqual(op.status, 'skipped')
        self.assertEqual(str(order.work_order_op_id), str(op.id))

        receipt = receive_subcontract(order, good_qty=Decimal('4'), scrap_qty=0)
        self.assertEqual(receipt.good_qty, Decimal('4'))
        op.refresh_from_db()
        self.assertEqual(op.status, 'done')
        next_op = WorkOrderOp.objects.get(work_order=wo, seq=20)
        self.assertEqual(next_op.input_qty, Decimal('4'))
        # 工序委外不入成品仓
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.product)
        self.assertEqual(inv.total_quantity, Decimal('5'))

    def test_atp_ctp_and_reval(self):
        # 现有成品 5，安全库存 1 → 可用 4；需求 3 → ATP
        r1 = atp_ctp_promise(str(self.product.id), Decimal('3'))
        self.assertEqual(r1['mode'], 'ATP')
        # 需求 100 → CTP
        r2 = atp_ctp_promise(str(self.product.id), Decimal('100'))
        self.assertEqual(r2['mode'], 'CTP')
        self.assertGreaterEqual(r2['promised_date'], date.today())

        upsert_standard_cost(goods_id=str(self.material.id), material_cost=Decimal('10'))
        reval = create_standard_cost_reval(
            goods_id=str(self.material.id), new_unit_cost=Decimal('12')
        )
        self.assertEqual(reval.status, 'draft')
        posted = post_standard_cost_reval(reval)
        self.assertEqual(posted.status, 'posted')
        std = StandardCost.objects.filter(goods=self.material, is_active=True).first()
        self.assertEqual(std.unit_cost, Decimal('12.0000'))
        self.assertEqual(self.factory.workshops.filter(id=self.workshop.id).count(), 1)
