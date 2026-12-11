# -*- coding: utf-8 -*-
"""S23 齐套完工门槛。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import (
    complete_work_order,
    issue_work_order_materials,
    release_work_order,
)
from core.erp.mfg_ext_service import get_manufacture_setting, update_manufacture_setting
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS23KitTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wo_s23_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S23', name='S23仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S23', name='产成品S23', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-S23', name='原料S23', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            initial_quantity=100,
            total_quantity=100,
            has_stock=True,
            unit_cost=Decimal('5.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S23-001',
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

    def setUp(self):
        super().setUp()
        get_manufacture_setting()
        update_manufacture_setting(
            kit_complete_ratio=Decimal('1'),
            allow_incomplete_complete=False,
        )

    def _partial_issued_wo(self, number='WO-S23-001'):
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
        # 只领 5 / 计划 10 → 齐套 0.5
        mat = wo.materials.first()
        issue_work_order_materials(
            wo, lines=[{'material_id': str(mat.material_id), 'quantity': Decimal('5')}]
        )
        wo.refresh_from_db()
        return wo

    def test_default_blocks_incomplete(self):
        wo = self._partial_issued_wo()
        with self.assertRaises(BusinessException):
            complete_work_order(wo, Decimal('5'))

    def test_threshold_090_allows(self):
        update_manufacture_setting(kit_complete_ratio=Decimal('0.5'))
        wo = self._partial_issued_wo(number='WO-S23-002')
        complete_work_order(wo, Decimal('5'))
        wo.refresh_from_db()
        self.assertEqual(wo.completed_qty, Decimal('5.0000'))

    def test_special_approve_requires_remark(self):
        update_manufacture_setting(
            kit_complete_ratio=Decimal('1'),
            allow_incomplete_complete=True,
        )
        wo = self._partial_issued_wo(number='WO-S23-003')
        with self.assertRaises(BusinessException):
            complete_work_order(wo, Decimal('5'), incomplete_remark='短')
        complete_work_order(wo, Decimal('5'), incomplete_remark='特批缺料完工说明')
        wo.refresh_from_db()
        self.assertEqual(wo.completed_qty, Decimal('5.0000'))
