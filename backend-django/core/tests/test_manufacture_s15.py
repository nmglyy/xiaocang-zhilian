# -*- coding: utf-8 -*-
"""S15：批次条码 / 扫码报工 / 委外损耗·副料 / AQL 抽检。"""
from datetime import date
from decimal import Decimal

from core.erp.barcode_service import (
    build_scan_report_preview,
    generate_batch_barcode,
    resolve_barcode,
    scan_report_work_order_op,
)
from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import release_work_order
from core.erp.qc_model import QcAqlPlan
from core.erp.qc_service import create_qc_order, judge_qc_order
from core.erp.routing_model import Routing, RoutingOp, WorkCenter, Workshop
from core.erp.subcontract_service import (
    confirm_subcontract_order,
    create_subcontract_order,
    register_subcontract_byproduct,
    register_subcontract_loss,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS15TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s15_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S15', name='S15仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(
            number='P-S15', name='S15成品', unit=cls.unit, can_produce=True
        )
        cls.material = Goods.objects.create(
            number='M-S15', name='S15原料', unit=cls.unit, can_purchase=True
        )
        cls.byproduct = Goods.objects.create(
            number='B-S15', name='S15副料', unit=cls.unit, can_purchase=True
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('200'),
            initial_quantity=Decimal('200'),
            has_stock=True,
            unit_cost=Decimal('5'),
        )
        inv = Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.product,
            total_quantity=Decimal('10'),
            initial_quantity=Decimal('10'),
            has_stock=True,
            unit_cost=Decimal('20'),
        )
        cls.batch = Batch.objects.create(
            number='BT-S15-01',
            inventory=inv,
            warehouse=cls.warehouse,
            goods=cls.product,
            total_quantity=Decimal('10'),
            remain_quantity=Decimal('10'),
            initial_quantity=Decimal('10'),
            unit_cost=Decimal('20'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S15', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )
        cls.workshop = Workshop.objects.create(number='WS-S15', name='S15车间', is_active=True)
        cls.wc = WorkCenter.objects.create(
            number='WC-S15', name='S15中心', workshop=cls.workshop, is_active=True
        )
        cls.routing = Routing.objects.create(
            number='RT-S15', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=10, name='加工', work_center=cls.wc, std_hours=Decimal('1')
        )
        cls.supplier = Supplier.objects.create(number='SUP-S15', name='S15外协', is_active=True)

    def test_batch_barcode_generate_and_resolve(self):
        bc = generate_batch_barcode(self.batch)
        self.assertTrue(bc.code.startswith('BT:'))
        payload = resolve_barcode(bc.code)
        self.assertEqual(payload['kind'], 'batch')
        self.assertEqual(payload['batch_number'], 'BT-S15-01')
        self.assertEqual(str(payload['goods_id']), str(self.product.id))

    def test_scan_report_op(self):
        wo = WorkOrder.objects.create(
            number='WO-S15-R1',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('4'),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        preview = build_scan_report_preview(wo)
        self.assertTrue(preview['can_report'])
        self.assertGreaterEqual(len(preview['ops']), 1)
        op = preview['ops'][0]
        report = scan_report_work_order_op(
            wo, op_id=op['op_id'], good_qty=Decimal('2'), scrap_qty=0, labor_hours=Decimal('1')
        )
        self.assertEqual(report.good_qty, Decimal('2'))

    def test_subcontract_loss_and_byproduct(self):
        order = create_subcontract_order(
            supplier_id=str(self.supplier.id),
            product_id=str(self.product.id),
            warehouse_id=str(self.warehouse.id),
            plan_qty=Decimal('10'),
            process_unit_price=Decimal('3'),
            user=self.user,
        )
        confirm_subcontract_order(order)
        loss = register_subcontract_loss(
            order, loss_qty=Decimal('1'), threshold_rate=5, remark='损耗试算'
        )
        self.assertEqual(loss.loss_qty, Decimal('1'))
        self.assertTrue(loss.over_threshold)  # 10% > 5%
        bp = register_subcontract_byproduct(
            order,
            goods_id=str(self.byproduct.id),
            quantity=Decimal('2'),
            unit_cost=Decimal('1'),
        )
        self.assertEqual(bp.quantity, Decimal('2'))
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.byproduct)
        self.assertEqual(inv.total_quantity, Decimal('2'))

    def test_aql_sample_qty(self):
        QcAqlPlan.objects.create(
            number='AQL-S15',
            name='常规',
            lot_size_min=Decimal('1'),
            lot_size_max=Decimal('100'),
            sample_size=Decimal('8'),
            accept_number=0,
            reject_number=1,
            aql_value=Decimal('1'),
            is_active=True,
        )
        qc = create_qc_order(
            qc_type='iqc',
            product_id=str(self.material.id),
            inspect_qty=Decimal('50'),
            scheme='sample',
            supplier_id=str(self.supplier.id),
            user=self.user,
        )
        self.assertEqual(qc.sample_qty, Decimal('8'))
        self.assertIsNotNone(qc.aql_plan_id)
        judged = judge_qc_order(qc, judgment='pass', pass_qty=Decimal('50'), fail_qty=0)
        self.assertEqual(judged.judgment, 'pass')
