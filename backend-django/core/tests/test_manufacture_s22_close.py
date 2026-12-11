# -*- coding: utf-8 -*-
"""S22 关单审计 + 余料策略 return/scrap/waive。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import (
    close_work_order,
    complete_work_order,
    issue_work_order_materials,
    release_work_order,
)
from core.erp.stock_operation_model import OtherOut
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS22CloseTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wo_s22_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S22', name='S22仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S22', name='产成品S22', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-S22', name='原料S22', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            initial_quantity=200,
            total_quantity=200,
            has_stock=True,
            unit_cost=Decimal('10.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S22-001',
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
            loss_rate=Decimal('0'),
            sort=1,
        )

    def _released_wo(self, number='WO-S22-001'):
        wo = WorkOrder.objects.create(
            number=number,
            bom=self.bom,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('10'),
            plan_date=date(2026, 11, 6),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        return wo

    def test_close_completed_writes_audit(self):
        wo = self._released_wo()
        issue_work_order_materials(wo)
        complete_work_order(wo)
        wo.refresh_from_db()
        close_work_order(wo, remark='正常关单', remaining_action='return', closed_by='tester')
        wo.refresh_from_db()
        self.assertEqual(wo.status, 'closed')
        self.assertIsNotNone(wo.closed_at)
        self.assertEqual(wo.closed_by, 'tester')
        self.assertEqual(wo.close_remark, '正常关单')
        with self.assertRaises(BusinessException):
            issue_work_order_materials(wo)

    def test_close_return_blocks_when_remain(self):
        wo = self._released_wo(number='WO-S22-002')
        issue_work_order_materials(wo)
        wo.refresh_from_db()
        with self.assertRaises(BusinessException):
            close_work_order(wo, remaining_action='return')

    def test_close_waive_requires_remark(self):
        wo = self._released_wo(number='WO-S22-003')
        issue_work_order_materials(wo)
        wo.refresh_from_db()
        with self.assertRaises(BusinessException):
            close_work_order(wo, remark='短', remaining_action='waive', closed_by='t')
        close_work_order(
            wo,
            remark='放弃余料差异说明足够长',
            remaining_action='waive',
            closed_by='t',
        )
        wo.refresh_from_db()
        self.assertEqual(wo.status, 'closed')
        self.assertEqual(wo.remaining_action, 'waive')
        # 放弃不退库：issued 仍在
        self.assertTrue(wo.materials.filter(issued_qty__gt=0).exists())

    def test_close_scrap_creates_scrap_out(self):
        wo = self._released_wo(number='WO-S22-004')
        issue_work_order_materials(wo)
        wo.refresh_from_db()
        before = Inventory.objects.get(warehouse=self.warehouse, goods=self.material).total_quantity
        close_work_order(
            wo, remark='转损耗关单', remaining_action='scrap', closed_by='t'
        )
        wo.refresh_from_db()
        self.assertEqual(wo.status, 'closed')
        self.assertEqual(wo.remaining_action, 'scrap')
        scrap = OtherOut.objects.filter(type='scrap', remark__contains=wo.number).first()
        self.assertIsNotNone(scrap)
        self.assertEqual(scrap.status, 'approved')
        after = Inventory.objects.get(warehouse=self.warehouse, goods=self.material).total_quantity
        # 退库再报废：净库存与领料后一致（相对领料后 before 不变）
        self.assertEqual(after, before)
