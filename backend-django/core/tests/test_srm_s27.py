# -*- coding: utf-8 -*-
"""S27 SRM：供应商分级留痕、冻结/黑名单下单拦截。

域路线图 erp-domain-roadmap-2026-11.md §4.3 S27 验收口径：
- A–D 分级可查可改（变更留痕：grade_updated_at + sys_modifier）
- 黑名单/冻结/未激活供应商创建采购单被拒，且错误信息可辨识
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from common.business_exceptions import BusinessException
from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.purchase_api import create_purchase_order
from core.erp.purchase_schema import (
    PurchaseOrderItemSchemaIn,
    PurchaseOrderSchemaIn,
)
from core.erp.srm_service import (
    assert_supplier_purchasable,
    set_coop_status,
    set_supplier_grade,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class SrmS27TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='srm_s27_user', password='secret')
        cls.supplier = Supplier.objects.create(number='S27-S1', name='S27供应商', is_active=True)
        cls.warehouse = Warehouse.objects.create(number='S27-WH', name='S27仓')
        cls.unit = GoodsUnit.objects.create(name='S27件')
        cls.goods = Goods.objects.create(
            number='S27-G', name='S27物料', unit=cls.unit, can_purchase=True
        )

    def _order_in(self) -> PurchaseOrderSchemaIn:
        return PurchaseOrderSchemaIn(
            number='S27-PO-1',
            supplier_id=str(self.supplier.id),
            warehouse_id=str(self.warehouse.id),
            order_date=date(2026, 11, 13),
            items=[
                PurchaseOrderItemSchemaIn(
                    goods_id=str(self.goods.id),
                    quantity=10,
                    unit_id=str(self.unit.id),
                    price=Decimal('5'),
                )
            ],
        )

    def _create_order(self):
        return create_purchase_order(SimpleNamespace(auth=self.user), self._order_in())

    # ---------- 分级 ----------

    def test_set_grade_and_audit(self):
        s = set_supplier_grade(self.supplier.id, 'A', operator=self.user)
        self.assertEqual(s.grade, 'A')
        self.assertIsNotNone(s.grade_updated_at)
        self.assertEqual(s.sys_modifier_id, self.user.id)

        s2 = set_supplier_grade(self.supplier.id, 'D', operator=self.user)
        self.assertEqual(s2.grade, 'D')
        # 两次调用可能落在同一微秒，只要求时间不倒退（避免时钟精度导致的偶发失败）
        self.assertGreaterEqual(s2.grade_updated_at, s.grade_updated_at)

    def test_invalid_grade_rejected(self):
        with self.assertRaises(BusinessException):
            set_supplier_grade(self.supplier.id, 'S')

    def test_grade_on_deleted_supplier_rejected(self):
        self.supplier.is_deleted = True
        self.supplier.save(update_fields=['is_deleted'])
        with self.assertRaises(BusinessException):
            set_supplier_grade(self.supplier.id, 'A')

    # ---------- 合作状态与下单准入 ----------

    def test_blacklist_blocks_purchase_order(self):
        set_coop_status(self.supplier.id, 'blacklist', operator=self.user)
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.coop_status, 'blacklist')
        self.assertIsNotNone(self.supplier.coop_status_updated_at)

        with self.assertRaises(BusinessException) as ctx:
            self._create_order()
        self.assertIn('黑名单', str(ctx.exception))

    def test_frozen_blocks_and_restore_allows(self):
        set_coop_status(self.supplier.id, 'frozen')
        with self.assertRaises(BusinessException) as ctx:
            assert_supplier_purchasable(self.supplier.id)
        self.assertIn('冻结', str(ctx.exception))

        set_coop_status(self.supplier.id, 'normal')
        assert_supplier_purchasable(self.supplier.id)  # 不抛即通过

    def test_inactive_supplier_blocked_on_create(self):
        self.supplier.is_active = False
        self.supplier.save(update_fields=['is_active'])
        with self.assertRaises(BusinessException) as ctx:
            self._create_order()
        self.assertIn('未激活', str(ctx.exception))

    def test_normal_supplier_can_order(self):
        order = self._create_order()
        self.assertEqual(order.status, 'draft')
        self.assertEqual(order.total_amount, Decimal('50.00'))

    def test_invalid_coop_status_rejected(self):
        with self.assertRaises(BusinessException):
            set_coop_status(self.supplier.id, 'terminated')
