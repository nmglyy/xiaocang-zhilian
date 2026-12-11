# -*- coding: utf-8 -*-
"""S9：条码生成与扫码领料。"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.barcode_service import (
    build_scan_issue_preview,
    match_material_line,
    resolve_barcode,
    scan_issue_materials,
)
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import release_work_order
from core.erp.routing_model import Routing, RoutingOp, WorkCenter, Workshop
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class BarcodeS9TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='bc_s9', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S9', name='条码仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S9', name='条码成品', unit=cls.unit)
        cls.material = Goods.objects.create(
            number='M-S9', name='条码原料', unit=cls.unit, barcode='MAT-S9-001'
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('100'),
            initial_quantity=Decimal('100'),
            has_stock=True,
            unit_cost=Decimal('10.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S9', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('2'), loss_rate=0, sort=1
        )
        cls.workshop = Workshop.objects.create(number='WS-S9', name='条码车间', is_active=True)
        cls.wc = WorkCenter.objects.create(
            number='WC-S9', name='条码中心', workshop=cls.workshop, is_active=True
        )
        cls.routing = Routing.objects.create(
            number='RT-S9', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=10, name='下料', work_center=cls.wc, std_hours=Decimal('0.5')
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=20, name='组装', work_center=cls.wc, std_hours=Decimal('1')
        )

    def test_release_auto_generates_barcodes(self):
        wo = WorkOrder.objects.create(
            number='WO-S9-001',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('5'),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        from core.erp.barcode_model import WorkOrderBarcode as BC

        codes = list(BC.objects.filter(work_order=wo).order_by('object_type', 'work_order_op__seq'))
        self.assertEqual(len(codes), 3)  # 1 WO + 2 OP
        wo_bc = next(c for c in codes if c.object_type == 'work_order')
        self.assertEqual(wo_bc.code, 'WO:WO-S9-001')
        op_codes = [c.code for c in codes if c.object_type == 'work_order_op']
        self.assertIn('OP:WO-S9-001:10', op_codes)
        self.assertIn('OP:WO-S9-001:20', op_codes)

        resolved = resolve_barcode('WO:WO-S9-001')
        self.assertEqual(resolved['kind'], 'work_order')
        self.assertEqual(resolved['work_order_number'], 'WO-S9-001')

        resolved_op = resolve_barcode('OP:WO-S9-001:10')
        self.assertEqual(resolved_op['kind'], 'work_order_op')
        self.assertEqual(resolved_op['op_seq'], 10)

    def test_scan_issue_preview_and_confirm(self):
        wo = WorkOrder.objects.create(
            number='WO-S9-002',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('4'),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        preview = build_scan_issue_preview(wo)
        self.assertTrue(preview['can_issue'])
        self.assertEqual(len(preview['lines']), 1)
        self.assertEqual(preview['lines'][0]['remain_qty'], Decimal('8.0000'))  # 4*2

        matched = match_material_line(preview, 'MAT-S9-001')
        self.assertIsNotNone(matched)
        self.assertEqual(matched['material_id'], str(self.material.id))

        scan_issue_materials(
            wo,
            [{'material_id': str(self.material.id), 'quantity': Decimal('3')}],
        )
        wo.refresh_from_db()
        self.assertTrue(wo.materials_issued)
        mat = wo.materials.get()
        self.assertEqual(mat.issued_qty, Decimal('3.0000'))

        preview2 = build_scan_issue_preview(wo)
        self.assertEqual(preview2['lines'][0]['remain_qty'], Decimal('5.0000'))

    def test_resolve_unknown_raises(self):
        with self.assertRaises(BusinessException):
            resolve_barcode('NO-SUCH-CODE')
