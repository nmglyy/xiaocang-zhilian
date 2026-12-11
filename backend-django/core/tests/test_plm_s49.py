# -*- coding: utf-8 -*-
"""S49：ECN 执行项指派。

验收口径：
- 整单指派只改 pending 项，已完成/不适用的原处理人是「谁做的」记录，不能被改派覆盖；
- 候选人只含「能打开 ECN 页面的人」（菜单授权 + 启用 + 超管）；
- 指派给没有权限的账号要被拒绝——否则事项会派给一个打不开页面的人，谁都不知道；
- 指派后看板行内要立刻能看到「谁在做、还有多少没人认领」。
"""
from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.ecn_exec_service import (
    assign_exec_items,
    ecn_exec_overview,
    resolve_ecn_handlers,
)
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit
from core.menu.menu_model import Menu
from core.role.role_model import Role
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class EcnAssignS49TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S49件')
        cls.goods = Goods.objects.create(
            number='S49-G', name='S49商品', unit=cls.unit
        )
        cls.wh = Warehouse.objects.create(number='S49-W', name='S49仓')

        cls.ecn_menu = Menu.objects.create(
            name='ECN 执行看板',
            title='ECN 执行看板',
            authCode='ErpEcnExec',
            path='/plm/ecn-exec',
        )
        cls.role = Role.objects.create(name='S49工程', code='s49_eng', status=True)
        cls.role.menu.add(cls.ecn_menu)

        cls.alice = User.objects.create(username='s49_alice', password='secret')
        cls.alice.core_roles.add(cls.role)
        cls.bob = User.objects.create(username='s49_bob', password='secret')
        cls.bob.core_roles.add(cls.role)

        cls.outsider = User.objects.create(username='s49_outsider', password='secret')
        cls.admin = User.objects.create(
            username='s49_admin', password='secret', is_superuser=True
        )

    def setUp(self):
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()

    # ---------- 构造 ----------

    def _ecn(self, number):
        return EcnOrder.objects.create(
            number=number, stage='ecn', product=self.goods, status='posted', reason='S49'
        )

    def _item(self, ecn, title, handler=None, status='pending'):
        return EcnExecItem.objects.create(
            ecn=ecn, category='manual', title=title, status=status, handler=handler
        )

    # ---------- 候选人 ----------

    def test_candidates_need_ecn_menu(self):
        names = {c['username'] for c in resolve_ecn_handlers()}
        self.assertIn('s49_alice', names)
        self.assertIn('s49_bob', names)
        # 超管总在候选里，否则新环境无人可派
        self.assertIn('s49_admin', names)
        self.assertNotIn('s49_outsider', names)

    def test_candidates_fallback_to_superuser(self):
        self.role.is_deleted = True
        self.role.save(update_fields=['is_deleted'])
        try:
            names = {c['username'] for c in resolve_ecn_handlers()}
            self.assertEqual(names, {'s49_admin'})
        finally:
            self.role.is_deleted = False
            self.role.save(update_fields=['is_deleted'])

    def test_candidate_shape(self):
        row = resolve_ecn_handlers()[0]
        self.assertEqual(set(row.keys()), {'username', 'name'})
        self.assertTrue(row['name'])

    # ---------- 指派 ----------

    def test_assign_only_pending(self):
        ecn = self._ecn('S49-E1')
        self._item(ecn, 'p1')
        self._item(ecn, 'p2')
        self._item(ecn, 'done one', handler='s49_alice', status='done')

        result = assign_exec_items(ecn, 's49_bob')
        self.assertEqual(result['updated'], 2)

        pending = EcnExecItem.objects.filter(ecn=ecn, status='pending')
        self.assertTrue(all(i.handler == 's49_bob' for i in pending))
        # 已完成项的「谁做的」不能被改派覆盖
        done = EcnExecItem.objects.get(ecn=ecn, status='done')
        self.assertEqual(done.handler, 's49_alice')

    def test_assign_clear_handler(self):
        ecn = self._ecn('S49-E2')
        self._item(ecn, 'p1', handler='s49_bob')
        result = assign_exec_items(ecn, '')
        self.assertEqual(result['updated'], 1)
        self.assertIsNone(EcnExecItem.objects.get(ecn=ecn).handler)

    def test_assign_rejects_outsider(self):
        ecn = self._ecn('S49-E3')
        self._item(ecn, 'p1')
        with self.assertRaises(BusinessException):
            assign_exec_items(ecn, 's49_outsider')
        # 被拒绝时不能留下半成品
        self.assertIsNone(EcnExecItem.objects.get(ecn=ecn).handler)

    def test_assign_unknown_user(self):
        ecn = self._ecn('S49-E4')
        self._item(ecn, 'p1')
        with self.assertRaises(BusinessException):
            assign_exec_items(ecn, 'not-exist-user')

    def test_assign_empty_ecn(self):
        ecn = self._ecn('S49-E5')
        result = assign_exec_items(ecn, 's49_bob')
        self.assertEqual(result['updated'], 0)
        self.assertEqual(result['pending'], 0)

    def test_assign_updates_timestamp(self):
        """queryset.update 不触发 auto_now，必须显式写时间，否则审计看不出改过。"""
        ecn = self._ecn('S49-E6')
        item = self._item(ecn, 'p1')
        before = EcnExecItem.objects.get(id=item.id).sys_update_datetime
        import time

        time.sleep(0.01)
        assign_exec_items(ecn, 's49_bob')
        after = EcnExecItem.objects.get(id=item.id).sys_update_datetime
        self.assertGreater(after, before)

    # ---------- 看板联动 ----------

    def test_rows_show_handler_chips(self):
        ecn = self._ecn('S49-E7')
        self._item(ecn, 'p1')
        self._item(ecn, 'p2')
        assign_exec_items(ecn, 's49_bob')

        row = ecn_exec_overview()['rows'][0]
        self.assertEqual(len(row['handlers']), 1)
        self.assertEqual(row['handlers'][0]['handler'], 's49_bob')
        self.assertEqual(row['handlers'][0]['pending'], 2)
        self.assertFalse(row['handlers'][0]['unassigned'])

    def test_rows_show_unassigned_chip(self):
        ecn = self._ecn('S49-E8')
        self._item(ecn, 'p1')
        row = ecn_exec_overview()['rows'][0]
        self.assertTrue(row['handlers'][0]['unassigned'])
        self.assertEqual(row['handlers'][0]['handler_display'], '未指派')

    def test_chips_sorted_by_pending(self):
        ecn = self._ecn('S49-E9')
        self._item(ecn, 'a1', handler='s49_alice')
        self._item(ecn, 'b1', handler='s49_bob')
        self._item(ecn, 'b2', handler='s49_bob')
        chips = ecn_exec_overview()['rows'][0]['handlers']
        self.assertEqual([c['handler'] for c in chips], ['s49_bob', 's49_alice'])

    def test_handler_board_reflects_assignment(self):
        """指派后 S48 的处理人榜要立刻变化，否则两处数字对不上。"""
        ecn = self._ecn('S49-E10')
        self._item(ecn, 'p1')
        self._item(ecn, 'p2')
        assign_exec_items(ecn, 's49_alice')

        data = ecn_exec_overview()
        alice = next(h for h in data['by_handler'] if h['handler'] == 's49_alice')
        self.assertEqual(alice['pending'], 2)
        self.assertEqual(data['summary']['unassigned_pending'], 0)
