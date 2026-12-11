# -*- coding: utf-8 -*-
"""S54：领料上限速查（前端输入框上限的唯一来源）。

验收口径：
- 上限口径必须和后端校验**逐字一致**，否则界面允许输入、提交被拒，用户只会认为系统坏了；
- 多张已批超领单不累加——消费时只扣一张单，界面不能承诺后端兑现不了的数量；
- 只有 approved 才带来额外额度，draft/pending/rejected/used 都不行。
"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import issue_work_order_materials, release_work_order
from core.erp.mfg_ext_service import update_manufacture_setting
from core.erp.over_issue_service import (
    approve_over_issue_request,
    create_over_issue_request,
    issue_limits,
    reject_over_issue_request,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class IssueLimitsS54TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s54_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S54', name='S54仓')
        cls.unit = GoodsUnit.objects.create(name='S54件')
        cls.product = Goods.objects.create(
            number='P-S54', name='S54成品', unit=cls.unit, can_produce=True
        )
        cls.material = Goods.objects.create(
            number='M-S54', name='S54原料', unit=cls.unit, can_purchase=True
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('1000'),
            initial_quantity=Decimal('1000'),
            has_stock=True,
            unit_cost=Decimal('5'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-S54',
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
            loss_rate=0,
            sort=1,
        )

    def setUp(self):
        update_manufacture_setting(
            over_issue_tolerance_pct=Decimal('0'), require_over_issue_approval=True
        )

    def _wo(self, number, qty='10'):
        wo = WorkOrder.objects.create(
            number=number,
            bom=self.bom,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal(qty),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        return wo

    def _row(self, data):
        return data['rows'][0]

    # ---------- 容差 ----------

    def test_cap_equals_remain_without_tolerance(self):
        wo = self._wo('S54-WO1')
        data = issue_limits(wo)
        row = self._row(data)
        self.assertEqual(row['cap'], Decimal('10.0000'))
        self.assertEqual(row['approved_extra'], Decimal('0'))
        self.assertEqual(data['tolerance_pct'], Decimal('0.00'))

    def test_cap_includes_tolerance(self):
        update_manufacture_setting(over_issue_tolerance_pct=Decimal('10'))
        wo = self._wo('S54-WO2')
        row = self._row(issue_limits(wo))
        # 10 × 1.1 = 11
        self.assertEqual(row['cap'], Decimal('11.0000'))

    def test_cap_after_partial_issue(self):
        wo = self._wo('S54-WO3')
        issue_work_order_materials(
            wo, [{'material_id': str(self.material.id), 'quantity': Decimal('4')}]
        )
        self.assertEqual(self._row(issue_limits(wo))['cap'], Decimal('6.0000'))

    # ---------- 超领单 ----------

    def test_approved_request_extends_cap(self):
        wo = self._wo('S54-WO4')
        req = create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal('2')}],
            reason='损耗补料',
            user=self.user,
        )
        approve_over_issue_request(req, user=self.user)

        data = issue_limits(wo, over_issue_request_id=str(req.id))
        row = self._row(data)
        self.assertEqual(row['approved_extra'], Decimal('2.0000'))
        self.assertEqual(row['cap'], Decimal('12.0000'))
        self.assertEqual(len(data['approved_requests']), 1)
        self.assertEqual(
            data['approved_requests'][0]['lines'][0]['remaining'], Decimal('2.0000')
        )

    def test_cap_not_extended_without_binding_request(self):
        """有已批单但没选：上限仍是容差内——与后端校验一致，避免界面虚高。"""
        wo = self._wo('S54-WO5')
        req = create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal('2')}],
            reason='损耗补料',
            user=self.user,
        )
        approve_over_issue_request(req, user=self.user)

        data = issue_limits(wo)
        self.assertEqual(self._row(data)['cap'], Decimal('10.0000'))
        # 但候选列表里有，前端要能提示「去选一张」
        self.assertEqual(len(data['approved_requests']), 1)

    def test_used_extra_reduces_cap(self):
        wo = self._wo('S54-WO6')
        req = create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal('3')}],
            reason='损耗补料',
            user=self.user,
        )
        approve_over_issue_request(req, user=self.user)
        # 领 12：容差内 10 + 超领 2，超领单剩余 1
        issue_work_order_materials(
            wo,
            [{'material_id': str(self.material.id), 'quantity': Decimal('12')}],
            over_issue_request_id=str(req.id),
        )
        data = issue_limits(wo, over_issue_request_id=str(req.id))
        self.assertEqual(self._row(data)['approved_extra'], Decimal('1.0000'))
        self.assertEqual(self._row(data)['cap'], Decimal('1.0000'))

    def test_pending_request_not_listed(self):
        wo = self._wo('S54-WO7')
        req = create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal('2')}],
            reason='待审中',
            user=self.user,
            submit=True,
        )
        data = issue_limits(wo)
        self.assertEqual(data['approved_requests'], [])
        with self.assertRaises(BusinessException):
            issue_limits(wo, over_issue_request_id=str(req.id))

    def test_rejected_request_not_listed(self):
        wo = self._wo('S54-WO8')
        req = create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal('2')}],
            reason='会被驳回',
            user=self.user,
        )
        reject_over_issue_request(req, reason='不批', user=self.user)
        self.assertEqual(issue_limits(wo)['approved_requests'], [])

    def test_request_of_other_work_order_rejected(self):
        wo = self._wo('S54-WO9')
        other = self._wo('S54-WO9B')
        req = create_over_issue_request(
            other,
            [{'material_id': str(other.materials.first().material_id), 'extra_qty': Decimal('1')}],
            reason='别的工单',
            user=self.user,
        )
        approve_over_issue_request(req, user=self.user)
        with self.assertRaises(BusinessException):
            issue_limits(wo, over_issue_request_id=str(req.id))

    def test_multiple_approved_requests_not_summed(self):
        """两张各 2 的单，绑定其中一张时上限只加 2，不是 4。"""
        wo = self._wo('S54-WO10')
        ids = []
        for i in range(2):
            req = create_over_issue_request(
                wo,
                [{'material_id': str(self.material.id), 'extra_qty': Decimal('2')}],
                reason=f'补料{i}',
                user=self.user,
            )
            approve_over_issue_request(req, user=self.user)
            ids.append(str(req.id))

        data = issue_limits(wo, over_issue_request_id=ids[0])
        self.assertEqual(self._row(data)['cap'], Decimal('12.0000'))
        self.assertEqual(len(data['approved_requests']), 2)

    def test_limits_match_issue_validation(self):
        """上限允许的数量必须真的能领成功——这是这个接口存在的全部意义。"""
        wo = self._wo('S54-WO11')
        req = create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal('2') }],
            reason='损耗补料',
            user=self.user,
        )
        approve_over_issue_request(req, user=self.user)
        cap = self._row(issue_limits(wo, over_issue_request_id=str(req.id)))['cap']

        issue_work_order_materials(
            wo,
            [{'material_id': str(self.material.id), 'quantity': cap}],
            over_issue_request_id=str(req.id),
        )
        line = wo.materials.first()
        line.refresh_from_db()
        self.assertEqual(line.issued_qty, cap)

        with self.assertRaises(BusinessException):
            issue_work_order_materials(
                wo,
                [{'material_id': str(self.material.id), 'quantity': Decimal('1')}],
                over_issue_request_id=str(req.id),
            )
