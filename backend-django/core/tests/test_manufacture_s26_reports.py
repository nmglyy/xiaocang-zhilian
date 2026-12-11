# -*- coding: utf-8 -*-
"""S26 在制/完工报表。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import (
    complete_work_order,
    issue_work_order_materials,
    release_work_order,
)
from core.erp.mfg_ext_service import wip_complete_report
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS26ReportsTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='rpt_s26_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S26', name='S26仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S26', name='产成品S26', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-S26', name='原料S26', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            initial_quantity=100,
            total_quantity=100,
            has_stock=True,
            unit_cost=Decimal('3.0000'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S26-001',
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

    def test_wip_complete_filters(self):
        # S110：工单项目须为真实核算项目（完工凭证 aux_project_id 校验）
        from core.erp.ledger_book import ensure_default_book
        from core.erp.ledger_model import AccountingProject

        project = AccountingProject.objects.create(
            book=ensure_default_book(), code='P-S26', name='S26项目', is_enabled=True
        )
        wo = WorkOrder.objects.create(
            number='WO-S26-001',
            bom=self.bom,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('4'),
            plan_date=date(2026, 11, 6),
            project_id=str(project.id),
            project_name=project.name,
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        issue_work_order_materials(wo)
        complete_work_order(wo)
        wo.refresh_from_db()

        rows = wip_complete_report(product_id=str(self.product.id))
        self.assertTrue(any(r['work_order_number'] == 'WO-S26-001' for r in rows))
        rows2 = wip_complete_report(project_id=str(project.id), status='completed')
        self.assertEqual(len(rows2), 1)
        self.assertEqual(rows2[0]['completed_qty'], Decimal('4.0000'))
        rows3 = wip_complete_report(project_id='no-such')
        self.assertEqual(rows3, [])
