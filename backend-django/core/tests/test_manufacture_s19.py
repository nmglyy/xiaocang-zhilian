# -*- coding: utf-8 -*-
"""S19：ECN / 返工工单 / 超领审批。"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.ecn_service import create_ecn_order, post_ecn_order
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import (
    create_rework_work_order,
    issue_work_order_materials,
    release_work_order,
)
from core.erp.mfg_ext_service import update_manufacture_setting
from core.erp.over_issue_service import (
    approve_over_issue_request,
    create_over_issue_request,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS19TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s19_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S19', name='S19仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(
            number='P-S19', name='S19成品', unit=cls.unit, can_produce=True
        )
        cls.material = Goods.objects.create(
            number='M-S19', name='S19原料', unit=cls.unit, can_purchase=True
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('1000'),
            initial_quantity=Decimal('1000'),
            has_stock=True,
            unit_cost=Decimal('5'),
        )
        cls.bom_v1 = Bom.objects.create(
            number='BOM-S19-V1',
            product=cls.product,
            version='1.0',
            is_active=True,
            sys_creator=cls.user,
        )
        BomItem.objects.create(
            bom=cls.bom_v1,
            material=cls.material,
            unit=cls.unit,
            qty_per=Decimal('1'),
            loss_rate=0,
            sort=1,
        )
        cls.bom_v2 = Bom.objects.create(
            number='BOM-S19-V2',
            product=cls.product,
            version='2.0',
            is_active=False,
            sys_creator=cls.user,
        )
        BomItem.objects.create(
            bom=cls.bom_v2,
            material=cls.material,
            unit=cls.unit,
            qty_per=Decimal('2'),
            loss_rate=0,
            sort=1,
        )

    def _wo(self, number='WO-S19', qty='10'):
        wo = WorkOrder.objects.create(
            number=number,
            bom=self.bom_v1,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal(qty),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        return wo

    def test_ecn_freeze_old_activate_new_wip_keeps_old(self):
        wo = self._wo('WO-S19-ECN', '5')
        self.assertEqual(str(wo.bom_id), str(self.bom_v1.id))
        ecn = create_ecn_order(
            from_bom_id=str(self.bom_v1.id),
            to_bom_id=str(self.bom_v2.id),
            reason='改用量',
            user=self.user,
        )
        post_ecn_order(ecn)
        self.bom_v1.refresh_from_db()
        self.bom_v2.refresh_from_db()
        wo.refresh_from_db()
        self.assertFalse(self.bom_v1.is_active)
        self.assertTrue(self.bom_v2.is_active)
        # 在制仍挂旧版
        self.assertEqual(str(wo.bom_id), str(self.bom_v1.id))
        # 新工单应用新版
        new_wo = WorkOrder.objects.create(
            number='WO-S19-NEW',
            bom=self.bom_v2,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal('1'),
            status='draft',
        )
        self.assertEqual(str(new_wo.bom_id), str(self.bom_v2.id))

    def test_rework_work_order(self):
        parent = self._wo('WO-S19-RW-P', '8')
        parent.project_id = 'proj-1'
        parent.project_name = '项目A'
        parent.save(update_fields=['project_id', 'project_name'])
        child = create_rework_work_order(
            parent, plan_qty=Decimal('2'), remark='返工', user=self.user
        )
        self.assertEqual(child.source_type, 'rework')
        self.assertEqual(str(child.parent_work_order_id), str(parent.id))
        self.assertEqual(child.project_id, 'proj-1')
        self.assertEqual(child.source_number, parent.number)
        self.assertEqual(str(child.product_id), str(parent.product_id))

    def test_over_issue_approval_flow(self):
        update_manufacture_setting(
            over_issue_tolerance_pct=Decimal('0'),
            require_over_issue_approval=True,
        )
        wo = self._wo('WO-S19-OI', '10')
        mat = wo.materials.first()
        # 超计划且无审批 → 拦截并提示审批
        with self.assertRaises(BusinessException) as ctx:
            issue_work_order_materials(
                wo, [{'material_id': str(mat.material_id), 'quantity': Decimal('11')}]
            )
        self.assertIn('超领审批', str(ctx.exception))

        req = create_over_issue_request(
            wo,
            [{'material_id': str(mat.material_id), 'extra_qty': Decimal('2')}],
            reason='损耗补料',
            user=self.user,
        )
        approve_over_issue_request(req, user=self.user)
        issue_work_order_materials(
            wo,
            [{'material_id': str(mat.material_id), 'quantity': Decimal('11')}],
            over_issue_request_id=str(req.id),
        )
        mat.refresh_from_db()
        self.assertEqual(mat.issued_qty, Decimal('11'))
        req.refresh_from_db()
        line = req.lines.first()
        self.assertEqual(line.used_qty, Decimal('1'))
