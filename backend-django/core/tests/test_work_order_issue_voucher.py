# -*- coding: utf-8 -*-
"""F-13 余量：工单领料 → OtherOut(material) → 借 4001 成本凭证。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject, Voucher, VoucherEntry
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import issue_work_order_materials, release_work_order
from core.erp.stock_operation_model import OtherOut
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WorkOrderIssueVoucherTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wo_issue_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-WO', name='工单仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-WO', name='产成品', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-WO', name='原料', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            initial_quantity=100,
            total_quantity=100,
            has_stock=True,
            unit_cost=Decimal('15.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-WO-001',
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
        # S110：领料成本凭证的 aux_project_id 需要真实核算项目
        cls.book = ensure_default_book()
        cls.project = AccountingProject.objects.create(
            book=cls.book, code='P-WO-F13', name='自制项目A', is_enabled=True
        )

    def _create_released_wo(
        self,
        *,
        number='WO-F13-001',
        with_project=True,
    ):
        # S110：辅助维度校验生效后，带项目的工单必须挂真实核算项目
        project_id = str(self.project.id) if with_project else None
        project_name = self.project.name if with_project else None
        wo = WorkOrder.objects.create(
            number=number,
            bom=self.bom,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('5'),
            plan_date=date(2026, 3, 24),
            project_id=project_id,
            project_name=project_name,
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        return wo

    def test_issue_creates_other_out_and_cost_voucher(self):
        wo = self._create_released_wo()

        issue_work_order_materials(wo)
        wo.refresh_from_db()

        self.assertTrue(wo.materials_issued)
        self.assertEqual(wo.status, 'processing')
        self.assertIsNotNone(wo.other_out_id)
        self.assertEqual(wo.total_material_cost, Decimal('150.00'))  # 5*2*15

        other_out = OtherOut.objects.get(id=wo.other_out_id)
        self.assertEqual(other_out.type, 'material')
        self.assertEqual(other_out.status, 'approved')
        self.assertEqual(other_out.project_id, str(self.project.id))
        self.assertEqual(other_out.total_quantity, Decimal('10.0000'))

        mat_line = wo.materials.get(material=self.material)
        self.assertEqual(mat_line.issued_qty, Decimal('10.0000'))
        self.assertEqual(mat_line.unit_cost, Decimal('15.0000'))
        self.assertEqual(mat_line.amount, Decimal('150.00'))

        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.material)
        self.assertEqual(Decimal(str(inv.total_quantity)), Decimal('90'))

        voucher = Voucher.objects.filter(source_type='other_out', source_id=str(other_out.id)).first()
        self.assertIsNotNone(voucher)
        self.assertEqual(voucher.status, 'posted')

        entries = list(VoucherEntry.objects.filter(voucher=voucher))
        self.assertEqual(len(entries), 2)
        debit = next(e for e in entries if e.debit_amount > 0)
        credit = next(e for e in entries if e.credit_amount > 0)
        self.assertIn(debit.subject.code, {'4001', '5401'})
        self.assertEqual(debit.debit_amount, Decimal('150.00'))
        self.assertEqual(str(debit.aux_project_id), str(self.project.id))
        self.assertEqual(credit.subject.code, '1405')
        self.assertEqual(credit.credit_amount, Decimal('150.00'))

    def test_issue_without_project_still_posts_voucher(self):
        """require_project 默认关闭时，无项目也可领料入账（借方无 aux_project）。"""
        wo = self._create_released_wo(number='WO-F13-002', with_project=False)

        issue_work_order_materials(wo)
        wo.refresh_from_db()
        other_out = OtherOut.objects.get(id=wo.other_out_id)
        voucher = Voucher.objects.filter(source_type='other_out', source_id=str(other_out.id)).first()
        self.assertIsNotNone(voucher)
        debit = VoucherEntry.objects.filter(voucher=voucher, debit_amount__gt=0).first()
        self.assertTrue(not debit.aux_project_id)
