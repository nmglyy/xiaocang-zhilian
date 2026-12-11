# -*- coding: utf-8 -*-
"""S2 完工凭证 / S3 欠料 / S4 关单。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject, Voucher, VoucherEntry
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import (
    close_work_order,
    complete_work_order,
    issue_work_order_materials,
    release_work_order,
    shortage_analysis,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WorkOrderS2S4TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wo_s2s4_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S2', name='S2仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S2', name='产成品S2', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-S2', name='原料S2', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            initial_quantity=100,
            total_quantity=100,
            has_stock=True,
            unit_cost=Decimal('20.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S2-001',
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
            book=cls.book, code='P-S2', name='S2项目', is_enabled=True
        )

    def _released_wo(self, number='WO-S2-001', **extra):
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
            **extra,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        return wo

    def test_production_in_voucher_on_complete(self):
        wo = self._released_wo()
        issue_work_order_materials(wo)
        wo.refresh_from_db()

        complete_work_order(wo, Decimal('5'))
        wo.refresh_from_db()
        self.assertEqual(wo.status, 'completed')
        self.assertEqual(wo.completed_qty, Decimal('5.0000'))

        voucher = Voucher.objects.filter(
            source_type='production_in',
            source_id=f'{wo.id}:{wo.completed_qty}',
        ).first()
        self.assertIsNotNone(voucher)
        self.assertEqual(voucher.status, 'posted')
        # 领料成本 5*2*20=200，全部完工入账 200
        debit = VoucherEntry.objects.filter(voucher=voucher, debit_amount__gt=0).first()
        credit = VoucherEntry.objects.filter(voucher=voucher, credit_amount__gt=0).first()
        self.assertEqual(debit.subject.code, '1405')
        self.assertEqual(debit.debit_amount, Decimal('200.00'))
        self.assertIn(credit.subject.code, {'4001', '5401'})
        self.assertEqual(credit.credit_amount, Decimal('200.00'))
        self.assertEqual(str(credit.aux_project_id), str(self.project.id))

    def test_shortage_analysis(self):
        # 可用 100，计划用料 10 → 下达后无缺口；把库存降到 3 则缺口 7
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.material)
        inv.total_quantity = 3
        inv.save(update_fields=['total_quantity'])

        wo = self._released_wo(number='WO-S2-002', source_type='sales_order', source_number='SO-100')
        analysis = shortage_analysis(wo)
        self.assertTrue(analysis['has_shortage'])
        line = analysis['lines'][0]
        self.assertEqual(line['planned_qty'], Decimal('10.0000'))
        self.assertEqual(line['available_qty'], Decimal('3.0000'))
        self.assertEqual(line['shortage_qty'], Decimal('7.0000'))
        self.assertEqual(wo.source_type, 'sales_order')
        self.assertEqual(wo.source_number, 'SO-100')

    def test_close_requires_return_when_not_completed(self):
        wo = self._released_wo(number='WO-S2-003')
        issue_work_order_materials(wo)
        wo.refresh_from_db()
        with self.assertRaises(BusinessException):
            close_work_order(wo)

        complete_work_order(wo)
        wo.refresh_from_db()
        close_work_order(wo, remark='正常关单')
        wo.refresh_from_db()
        self.assertEqual(wo.status, 'closed')
        self.assertEqual(wo.close_remark, '正常关单')

        with self.assertRaises(BusinessException):
            issue_work_order_materials(wo)
