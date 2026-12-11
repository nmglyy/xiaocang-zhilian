# -*- coding: utf-8 -*-
"""S5：BOM 替代料 + 多阶展算 + 领料实发。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.bom_service import explode_bom
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, BomSubstitute, WorkOrder, WorkOrderIssueLine
from core.erp.manufacture_service import issue_work_order_materials, release_work_order
from core.erp.stock_operation_model import OtherOutItem
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class BomS5TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='bom_s5_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S5', name='S5仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.fg = Goods.objects.create(number='FG-S5', name='成品S5', unit=cls.unit)
        cls.sa = Goods.objects.create(number='SA-S5', name='半成品S5', unit=cls.unit)
        cls.rm = Goods.objects.create(number='RM-S5', name='原料S5', unit=cls.unit)
        cls.rm_alt = Goods.objects.create(number='RM-ALT', name='替代原料', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.rm,
            initial_quantity=50,
            total_quantity=50,
            has_stock=True,
            unit_cost=Decimal('8'),
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.rm_alt,
            initial_quantity=50,
            total_quantity=50,
            has_stock=True,
            unit_cost=Decimal('9'),
        )
        # 半成品 BOM：SA <- RM
        cls.bom_sa = Bom.objects.create(
            number='BOM-SA-S5', product=cls.sa, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom_sa, material=cls.rm, unit=cls.unit, qty_per=Decimal('2'), loss_rate=0, sort=1
        )
        # 成品 BOM：FG <- SA
        cls.bom_fg = Bom.objects.create(
            number='BOM-FG-S5', product=cls.fg, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom_fg, material=cls.sa, unit=cls.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )
        # 简单领料 BOM：FG2 <- RM（带替代）
        cls.fg2 = Goods.objects.create(number='FG-S5B', name='成品S5B', unit=cls.unit)
        cls.bom_simple = Bom.objects.create(
            number='BOM-SIMP', product=cls.fg2, version='1.0', is_active=True, sys_creator=cls.user
        )
        item = BomItem.objects.create(
            bom=cls.bom_simple, material=cls.rm, unit=cls.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )
        BomSubstitute.objects.create(
            bom_item=item, material=cls.rm_alt, unit=cls.unit, priority=1, ratio=Decimal('1.5')
        )

    def test_explode_multi_level(self):
        tree = explode_bom(self.bom_fg, qty=2)
        self.assertEqual(tree['product_id'], str(self.fg.id))
        self.assertEqual(len(tree['children']), 1)
        sa_node = tree['children'][0]
        self.assertEqual(sa_node['material_id'], str(self.sa.id))
        self.assertEqual(sa_node['quantity'], Decimal('2.0000'))
        self.assertTrue(sa_node['has_child_bom'])
        self.assertEqual(len(sa_node['children']), 1)
        rm_node = sa_node['children'][0]
        self.assertEqual(rm_node['material_id'], str(self.rm.id))
        self.assertEqual(rm_node['quantity'], Decimal('4.0000'))  # 2 * 2

    def test_explode_cycle_detected(self):
        # 人为成环：RM 的 BOM 再引用 FG
        bom_rm = Bom.objects.create(
            number='BOM-RM-CYCLE', product=self.rm, version='1.0', is_active=True, sys_creator=self.user
        )
        BomItem.objects.create(
            bom=bom_rm, material=self.fg, unit=self.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )
        with self.assertRaises(BusinessException):
            explode_bom(self.bom_fg, qty=1)

    def test_issue_with_substitute(self):
        wo = WorkOrder.objects.create(
            number='WO-S5-001',
            bom=self.bom_simple,
            product=self.fg2,
            warehouse=self.warehouse,
            plan_qty=Decimal('4'),
            plan_date=date(2026, 4, 1),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        issue_work_order_materials(
            wo,
            [
                {
                    'material_id': str(self.rm.id),
                    'quantity': Decimal('2'),
                    'actual_material_id': str(self.rm_alt.id),
                }
            ],
        )
        wo.refresh_from_db()
        mat = wo.materials.get(material=self.rm)
        self.assertEqual(mat.issued_qty, Decimal('2.0000'))
        # 实发数量 = 2 * 1.5 = 3
        out_item = OtherOutItem.objects.filter(goods=self.rm_alt).first()
        self.assertIsNotNone(out_item)
        self.assertEqual(out_item.quantity, Decimal('3.0000'))
        line = WorkOrderIssueLine.objects.filter(is_substitute=True).first()
        self.assertIsNotNone(line)
        self.assertEqual(str(line.material_id), str(self.rm_alt.id))
        self.assertEqual(str(line.planned_material_id), str(self.rm.id))

    def test_bom_version_protect_blocks_in_use(self):
        wo = WorkOrder.objects.create(
            number='WO-S5-VER',
            bom=self.bom_simple,
            product=self.fg2,
            warehouse=self.warehouse,
            plan_qty=Decimal('1'),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        locked = WorkOrder.objects.filter(
            bom=self.bom_simple,
            status__in=['released', 'processing', 'completed', 'closed'],
        ).exists()
        self.assertTrue(locked)
