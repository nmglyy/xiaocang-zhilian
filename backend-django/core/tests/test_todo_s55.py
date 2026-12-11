# -*- coding: utf-8 -*-
"""S55：超领审批接入待办中心。

验收口径：
- 只有 pending 是待办：草稿催不动，已批/已用/已驳回都不是“该去处理的事”；
- 卡片数字与抽屉条数必须一致（同一次查询口径）；
- 等待超过 3 天升为 danger——车间在等料，审批在等人；
- 无工单菜单的人整组不返回，避免点进去 403；
- 抽屉内不给「就地批准」：审批要留审批意见与权限边界，跳到工单页处理。
"""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import release_work_order
from core.erp.mfg_ext_model import OverIssueRequest
from core.erp.over_issue_service import (
    approve_over_issue_request,
    create_over_issue_request,
    reject_over_issue_request,
)
from core.erp.todo_center_service import build_todo_center, todo_detail
from core.menu.menu_model import Menu
from core.role.role_model import Role
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class TodoOverIssueS55TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s55_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S55件')
        cls.product = Goods.objects.create(
            number='P-S55', name='S55成品', unit=cls.unit, can_produce=True
        )
        cls.material = Goods.objects.create(
            number='M-S55', name='S55原料', unit=cls.unit, can_purchase=True
        )
        cls.warehouse = Warehouse.objects.create(number='W-S55', name='S55仓')
        cls.bom = Bom.objects.create(
            number='BOM-S55',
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

        cls.wo_menu = Menu.objects.create(
            name='生产工单', title='生产工单', authCode='ErpWorkOrder', path='/erp/manufacture/work-order'
        )
        cls.wo_role = Role.objects.create(name='S55车间', code='s55_wo', status=True)
        cls.wo_role.menu.add(cls.wo_menu)
        cls.wo_user = User.objects.create(username='s55_wo', password='secret')
        cls.wo_user.core_roles.add(cls.wo_role)

        cls.outsider = User.objects.create(username='s55_out', password='secret')
        cls.out_role = Role.objects.create(name='S55无关', code='s55_out', status=True)
        cls.outsider.core_roles.add(cls.out_role)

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

    def _req(self, number, extra='2', qty='10'):
        wo = self._wo(number, qty)
        return create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal(extra)}],
            reason='首件调试损耗',
            user=self.user,
        )

    def _group(self, user=None):
        data = build_todo_center(user=user)
        return next(g for g in data['groups'] if g['key'] == 'manufacture')

    # ---------- 汇总 ----------

    def test_pending_counted(self):
        self._req('S55-WO1')
        self._req('S55-WO2')
        item = self._group()['items'][0]
        self.assertEqual(item['key'], 'over_issue_pending')
        self.assertEqual(item['count'], 2)
        self.assertEqual(item['link'], '/erp/manufacture/work-order')

    def test_approved_and_rejected_not_counted(self):
        req = self._req('S55-WO3')
        approve_over_issue_request(req, user=self.user)
        req2 = self._req('S55-WO4')
        reject_over_issue_request(req2, reason='不批', user=self.user)
        self.assertEqual(self._group()['items'][0]['count'], 0)

    def test_draft_not_counted(self):
        wo = self._wo('S55-WO5')
        create_over_issue_request(
            wo,
            [{'material_id': str(self.material.id), 'extra_qty': Decimal('1')}],
            reason='还没提交',
            user=self.user,
            submit=False,
        )
        self.assertEqual(self._group()['items'][0]['count'], 0)

    def test_severity_escalates_after_three_days(self):
        req = self._req('S55-WO6')
        self.assertEqual(self._group()['items'][0]['severity'], 'warning')
        OverIssueRequest.objects.filter(id=req.id).update(
            sys_create_datetime=timezone.now() - timedelta(days=4)
        )
        item = self._group()['items'][0]
        self.assertEqual(item['severity'], 'danger')
        self.assertIn('4 天', item['detail'])

    def test_empty_state_is_info(self):
        item = self._group()['items'][0]
        self.assertEqual(item['count'], 0)
        self.assertEqual(item['severity'], 'info')

    # ---------- 明细 ----------

    def test_detail_rows(self):
        self._req('S55-WO7', extra='3')
        detail = todo_detail('over_issue_pending')
        self.assertEqual(detail['columns'], ['单号', '工单', '申请原因', '申请额外量', '滞留天数', '状态'])
        self.assertEqual(detail['total'], 1)
        cells = detail['rows'][0]['cells']
        self.assertTrue(cells[0].startswith('OIR'))
        self.assertEqual(cells[1], 'S55-WO7')
        self.assertEqual(cells[2], '首件调试损耗')
        self.assertEqual(cells[3], '3.00')
        self.assertTrue(cells[4].endswith('天'))
        self.assertEqual(cells[5], '待审')

    def test_detail_total_matches_card(self):
        self._req('S55-WO8')
        self._req('S55-WO9')
        card = self._group()['items'][0]['count']
        self.assertEqual(todo_detail('over_issue_pending', limit=1)['total'], card)
        # limit 只截行数，不截 total
        self.assertEqual(len(todo_detail('over_issue_pending', limit=1)['rows']), 1)

    def test_inline_approve_reject_actions(self):
        """S79：超领待审抽屉可就地批准/驳回（驳回须原因，与 S59 同口径）。"""
        self._req('S55-WO10')
        self.assertEqual(
            todo_detail('over_issue_pending')['actions'],
            ['approve', 'reject'],
        )

    # ---------- 权限 ----------

    def test_group_visible_with_work_order_menu(self):
        self._req('S55-WO11')
        codes = [g['key'] for g in build_todo_center(user=self.wo_user)['groups']]
        self.assertIn('manufacture', codes)

    def test_group_hidden_without_menu(self):
        data = build_todo_center(user=self.outsider)
        keys = [g['key'] for g in data['groups']]
        self.assertNotIn('manufacture', keys)
        self.assertIn('manufacture', data['hidden_groups'])
