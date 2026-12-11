# -*- coding: utf-8 -*-
"""S24 生产成本动作挂会计期间锁。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.ledger_service import close_period, ensure_year_periods, get_or_create_period
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import (
    complete_work_order,
    issue_work_order_materials,
    release_work_order,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS24PeriodTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wo_s24_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S24', name='S24仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S24', name='产成品S24', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-S24', name='原料S24', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            initial_quantity=200,
            total_quantity=200,
            has_stock=True,
            unit_cost=Decimal('8.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S24-001',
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

    def _released_wo(self, number='WO-S24-001'):
        wo = WorkOrder.objects.create(
            number=number,
            bom=self.bom,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('5'),
            plan_date=date(2026, 11, 6),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        return wo

    def test_issue_blocked_when_period_closed(self):
        ensure_year_periods(2026)
        period = get_or_create_period(2026, 11)
        # 跳过损益结转要求，直接关账
        period.pl_closed = True
        period.save(update_fields=['pl_closed', 'sys_update_datetime'])
        close_period(2026, 11, operator='tester', require_pl_closed=False)
        wo = self._released_wo()
        with self.assertRaises(BusinessException):
            issue_work_order_materials(wo, issue_date=date(2026, 11, 6))

    def test_further_cost_blocked_after_history_in_closed_period(self):
        ensure_year_periods(2026)
        # 先在开放期领料完工（用今天；若今天已结账则开到次月再测逻辑）
        wo = self._released_wo(number='WO-S24-002')
        issue_work_order_materials(wo, issue_date=date.today())
        wo.refresh_from_db()
        complete_work_order(wo)
        wo.refresh_from_db()

        today = date.today()
        period = get_or_create_period(today.year, today.month)
        period.pl_closed = True
        period.save(update_fields=['pl_closed', 'sys_update_datetime'])
        close_period(today.year, today.month, operator='tester', require_pl_closed=False)

        # 同月再领料（需再建一张有余量的工单：本单已完工；改为断言工单成本不可再改）
        from core.erp.manufacture_service import assert_work_order_cost_mutable

        with self.assertRaises(BusinessException):
            assert_work_order_cost_mutable(wo, voucher_date=today)
