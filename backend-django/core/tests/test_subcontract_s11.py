# -*- coding: utf-8 -*-
"""S11：整单委外 — 发料不计入工单料费、收货加工费应付。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.subcontract_model import SubcontractOrder, SubcontractReceipt
from core.erp.subcontract_service import (
    confirm_subcontract_order,
    create_subcontract_order,
    issue_subcontract_materials,
    list_payable_statement,
    receive_subcontract,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class SubcontractS11TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='sc_s11', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-SC', name='委外仓')
        cls.supplier = Supplier.objects.create(number='S-SC', name='外协厂', is_active=True)
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(
            number='P-SC', name='委外成品', unit=cls.unit, can_produce=True
        )
        cls.material = Goods.objects.create(
            number='M-SC', name='委外原料', unit=cls.unit, can_produce=False, can_purchase=True
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('50'),
            initial_quantity=Decimal('50'),
            has_stock=True,
            unit_cost=Decimal('5'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-SC', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('2'), loss_rate=0, sort=1
        )
        cls.wo = WorkOrder.objects.create(
            number='WO-SC-1',
            bom=cls.bom,
            product=cls.product,
            warehouse=cls.warehouse,
            plan_qty=Decimal('10'),
            status='released',
            sys_creator=cls.user,
        )

    def test_issue_not_on_wo_material_cost_and_receive_payable(self):
        order = create_subcontract_order(
            supplier_id=str(self.supplier.id),
            product_id=str(self.product.id),
            warehouse_id=str(self.warehouse.id),
            plan_qty=Decimal('10'),
            process_unit_price=Decimal('3'),
            work_order_id=str(self.wo.id),
            user=self.user,
        )
        confirm_subcontract_order(order)
        order.refresh_from_db()
        self.assertEqual(order.status, 'confirmed')

        wo_cost_before = Decimal(str(self.wo.total_material_cost or 0))
        issue = issue_subcontract_materials(
            order,
            [{'material_id': str(self.material.id), 'quantity': Decimal('20')}],
        )
        self.assertGreater(issue.total_amount, 0)

        self.wo.refresh_from_db()
        self.assertEqual(Decimal(str(self.wo.total_material_cost or 0)), wo_cost_before)

        order.refresh_from_db()
        self.assertEqual(order.status, 'issued')
        self.assertEqual(order.material_cost, issue.total_amount)

        inv_mat = Inventory.objects.get(warehouse=self.warehouse, goods=self.material)
        # 库存 50，本次发料 20，剩余 30
        self.assertEqual(Decimal(str(inv_mat.total_quantity)), Decimal('30'))

        receipt = receive_subcontract(
            order,
            good_qty=Decimal('10'),
            scrap_qty=Decimal('0'),
        )
        self.assertEqual(receipt.process_amount, Decimal('30.00'))
        self.assertEqual(receipt.good_qty, Decimal('10.0000'))

        order.refresh_from_db()
        self.assertEqual(order.status, 'received')
        self.assertEqual(order.payable_amount, Decimal('30.00'))
        self.assertEqual(order.received_qty, Decimal('10.0000'))

        inv_fg = Inventory.objects.get(warehouse=self.warehouse, goods=self.product)
        self.assertEqual(Decimal(str(inv_fg.total_quantity)), Decimal('10'))

        self.wo.refresh_from_db()
        self.assertEqual(self.wo.completed_qty, Decimal('10.0000'))
        self.assertEqual(self.wo.status, 'completed')
        self.assertEqual(Decimal(str(self.wo.total_overhead_cost)), Decimal('30.00'))

        stmt = list_payable_statement(str(self.supplier.id))
        self.assertTrue(any(r['process_amount'] == Decimal('30.00') for r in stmt))
        self.assertEqual(SubcontractReceipt.objects.filter(order=order).count(), 1)

    def test_partial_receive_and_scrap(self):
        order = create_subcontract_order(
            supplier_id=str(self.supplier.id),
            product_id=str(self.product.id),
            warehouse_id=str(self.warehouse.id),
            plan_qty=Decimal('5'),
            process_unit_price=Decimal('2'),
            user=self.user,
        )
        confirm_subcontract_order(order)
        issue_subcontract_materials(
            order,
            [{'material_id': str(self.material.id), 'quantity': Decimal('5')}],
        )
        receive_subcontract(order, good_qty=Decimal('3'), scrap_qty=Decimal('1'))
        order.refresh_from_db()
        self.assertEqual(order.status, 'partial_received')
        self.assertEqual(order.received_qty, Decimal('3.0000'))
        self.assertEqual(order.scrap_qty, Decimal('1.0000'))
        self.assertEqual(order.payable_amount, Decimal('6.00'))

        receive_subcontract(order, good_qty=Decimal('1'), scrap_qty=0)
        order.refresh_from_db()
        self.assertEqual(order.status, 'received')
        self.assertEqual(SubcontractOrder.objects.get(id=order.id).payable_amount, Decimal('8.00'))
