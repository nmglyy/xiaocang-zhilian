# -*- coding: utf-8 -*-
"""S1：分批领料 + 退料。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject, Voucher, VoucherEntry
from core.erp.manufacture_model import Bom, BomItem, WorkOrderIssue
from core.erp.manufacture_service import (
    issue_work_order_materials,
    release_work_order,
    return_work_order_materials,
)
from core.erp.stock_operation_model import OtherIn, OtherOut
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WorkOrderPartialIssueTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wo_partial_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-WO-P', name='分批仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-WO-P', name='产成品P', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-WO-P', name='原料P', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            initial_quantity=100,
            total_quantity=100,
            has_stock=True,
            unit_cost=Decimal('10.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-WO-P-001',
            product=cls.product,
            version='1.0',
            is_active=True,
            sys_creator=cls.user,
        )
        BomItem.objects.create(
            bom=cls.bom,
            material=cls.material,
            unit=cls.unit,
            qty_per=Decimal('2'),
            loss_rate=Decimal('0'),
            sort=1,
        )
        # S110：生产完工凭证的 aux_project_id 需要真实核算项目
        cls.book = ensure_default_book()
        cls.project = AccountingProject.objects.create(
            book=cls.book, code='P-WO-PARTIAL', name='分批项目', is_enabled=True
        )

    def _released_wo(self, number='WO-P-001'):
        from core.erp.manufacture_model import WorkOrder

        # S110：辅助维度校验生效后，工单项目必须是真实核算项目——
        # 生产凭证会把 project_id 透传为 aux_project_id，假 ID 直接被拦
        wo = WorkOrder.objects.create(
            number=number,
            bom=self.bom,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('5'),
            plan_date=date(2026, 3, 24),
            project_id=str(self.project.id),
            project_name=self.project.name,
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        return wo

    def test_partial_issue_then_second_issue(self):
        wo = self._released_wo()
        material_id = str(self.material.id)

        issue_work_order_materials(
            wo, [{'material_id': material_id, 'quantity': Decimal('4')}]
        )
        wo.refresh_from_db()
        mat = wo.materials.get(material=self.material)
        self.assertEqual(mat.issued_qty, Decimal('4.0000'))
        self.assertTrue(wo.materials_issued)
        self.assertEqual(wo.status, 'processing')
        self.assertEqual(WorkOrderIssue.objects.filter(work_order=wo, issue_type='issue').count(), 1)

        # 第二次领剩余 6（计划 10）
        issue_work_order_materials(
            wo, [{'material_id': material_id, 'quantity': Decimal('6')}]
        )
        wo.refresh_from_db()
        mat.refresh_from_db()
        self.assertEqual(mat.issued_qty, Decimal('10.0000'))
        self.assertEqual(wo.total_material_cost, Decimal('100.00'))  # 10*10
        self.assertEqual(WorkOrderIssue.objects.filter(work_order=wo, issue_type='issue').count(), 2)
        self.assertEqual(OtherOut.objects.filter(type='material').count(), 2)

        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.material)
        self.assertEqual(Decimal(str(inv.total_quantity)), Decimal('90'))

    def test_return_materials_and_voucher(self):
        wo = self._released_wo(number='WO-P-002')
        material_id = str(self.material.id)
        issue_work_order_materials(
            wo, [{'material_id': material_id, 'quantity': Decimal('6')}]
        )
        wo.refresh_from_db()

        return_work_order_materials(
            wo, [{'material_id': material_id, 'quantity': Decimal('2')}]
        )
        wo.refresh_from_db()
        mat = wo.materials.get(material=self.material)
        self.assertEqual(mat.issued_qty, Decimal('4.0000'))
        self.assertEqual(wo.total_material_cost, Decimal('40.00'))
        self.assertTrue(wo.materials_issued)

        ret = WorkOrderIssue.objects.filter(work_order=wo, issue_type='return').first()
        self.assertIsNotNone(ret)
        self.assertIsNotNone(ret.other_in_id)
        other_in = OtherIn.objects.get(id=ret.other_in_id)
        self.assertEqual(other_in.status, 'approved')

        voucher = Voucher.objects.filter(
            source_type='work_order_return', source_id=str(ret.id)
        ).first()
        self.assertIsNotNone(voucher)
        self.assertEqual(voucher.status, 'posted')
        debit = VoucherEntry.objects.filter(voucher=voucher, debit_amount__gt=0).first()
        credit = VoucherEntry.objects.filter(voucher=voucher, credit_amount__gt=0).first()
        self.assertEqual(debit.subject.code, '1405')
        self.assertEqual(debit.debit_amount, Decimal('20.00'))
        self.assertIn(credit.subject.code, {'4001', '5401'})
        self.assertEqual(credit.credit_amount, Decimal('20.00'))

        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.material)
        # 100 - 6 + 2
        self.assertEqual(Decimal(str(inv.total_quantity)), Decimal('96'))

    def test_over_issue_blocked(self):
        wo = self._released_wo(number='WO-P-003')
        material_id = str(self.material.id)
        from common.business_exceptions import BusinessException

        with self.assertRaises(BusinessException):
            issue_work_order_materials(
                wo, [{'material_id': material_id, 'quantity': Decimal('11')}]
            )
