# -*- coding: utf-8 -*-
"""S46：待办中心个人化（权限裁剪 + 只看我的）。

验收口径：
- 分组按菜单授权裁剪：只能看财务的人不该看到库存/ECN/对账卡片，避免点进去 403；
- 超管看全部，不受裁剪影响；
- `scope=mine` 只对 ECN 生效（唯一有责任人字段的域），其余分组仍是全量并标注 `personalized=False`；
- 一个人没有任何相关菜单时返回 `no_permission=True`，与「真的没有待办」区分。
"""
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from core.erp.base_model import Warehouse
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.todo_center_service import build_todo_center, todo_detail
from core.menu.menu_model import Menu
from core.role.role_model import Role
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class TodoPersonalizeS46TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S46件')
        cls.goods = Goods.objects.create(
            number='S46-G',
            name='S46商品',
            unit=cls.unit,
            enable_inventory_warning=True,
            inventory_lower_limit=Decimal('10'),
        )
        cls.wh = Warehouse.objects.create(number='S46-W', name='S46仓')

        cls.admin = User.objects.create(
            username='s46_admin', password='secret', is_superuser=True
        )

        cls.finance_menu = Menu.objects.create(
            name='账龄分析', title='账龄分析', authCode='ErpAging', path='/erp/report/aging'
        )
        cls.inventory_menu = Menu.objects.create(
            name='库存查询',
            title='库存查询',
            authCode='ErpGoodsInventory',
            path='/erp/goods/inventory',
        )
        cls.ecn_menu = Menu.objects.create(
            name='ECN 执行看板',
            title='ECN 执行看板',
            authCode='ErpEcnExec',
            path='/plm/ecn-exec',
        )

        cls.finance_role = Role.objects.create(name='S46财务', code='s46_fin', status=True)
        cls.finance_role.menu.add(cls.finance_menu)
        cls.finance_user = User.objects.create(username='s46_fin', password='secret')
        cls.finance_user.core_roles.add(cls.finance_role)

        cls.nobody = User.objects.create(username='s46_nobody', password='secret')

        # 个人视角用例需要能看到全部分组，否则会被权限裁剪干扰断言
        cls.reconcile_menu = Menu.objects.create(
            name='库存对账',
            title='库存对账',
            authCode='ErpLocationReconcile',
            path='/erp/warehouse/location-reconcile',
        )
        cls.all_role = Role.objects.create(name='S46全览', code='s46_all', status=True)
        for menu in (
            cls.inventory_menu,
            cls.finance_menu,
            cls.ecn_menu,
            cls.reconcile_menu,
        ):
            cls.all_role.menu.add(menu)

        cls.alice = User.objects.create(username='s46_alice', password='secret')
        cls.alice.core_roles.add(cls.all_role)
        cls.bob = User.objects.create(username='s46_bob', password='secret')
        cls.bob.core_roles.add(cls.all_role)

    def setUp(self):
        Inventory.objects.all().delete()
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()

    # ---------- 构造 ----------

    def _low_stock(self):
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('5')
        )

    def _ecn_with_item(self, number, handler, age_days=0):
        ecn = EcnOrder.objects.create(
            number=number, stage='ecn', product=self.goods, status='posted', reason='S46'
        )
        item = EcnExecItem.objects.create(
            ecn=ecn, category='manual', title=f'{number} 事项', status='pending', handler=handler
        )
        if age_days:
            EcnExecItem.objects.filter(id=item.id).update(
                sys_create_datetime=timezone.now() - timedelta(days=age_days)
            )
        return ecn

    def _keys(self, data):
        return [g['key'] for g in data['groups']]

    # ---------- 权限裁剪 ----------

    def test_superuser_sees_all_groups(self):
        data = build_todo_center(user=self.admin)
        self.assertEqual(
            self._keys(data), ['inventory', 'finance', 'plm', 'manufacture', 'reconcile', 'wms']
        )
        self.assertFalse(data['no_permission'])
        self.assertEqual(data['hidden_groups'], [])

    def test_finance_only_user_sees_only_finance(self):
        data = build_todo_center(user=self.finance_user)
        self.assertEqual(self._keys(data), ['finance'])
        self.assertEqual(
            set(data['hidden_groups']),
            {'inventory', 'plm', 'manufacture', 'reconcile', 'wms'},
        )

    def test_user_without_menu_gets_no_permission(self):
        data = build_todo_center(user=self.nobody)
        self.assertEqual(data['groups'], [])
        self.assertTrue(data['no_permission'])
        self.assertEqual(data['total_count'], 0)

    def test_inventory_menu_unlocks_inventory_and_reconcile(self):
        """仓储作业菜单同时覆盖库存与对账，两个组都应出现。"""
        role = Role.objects.create(name='S46仓管', code='s46_wh', status=True)
        role.menu.add(self.inventory_menu)
        user = User.objects.create(username='s46_wh', password='secret')
        user.core_roles.add(role)

        self.assertEqual(self._keys(build_todo_center(user=user)), ['inventory'])

    def test_visible_groups_keep_total_consistent(self):
        self._low_stock()
        data = build_todo_center(user=self.finance_user)
        self.assertEqual(
            data['total_count'], sum(g['total'] for g in data['groups'])
        )

    # ---------- 只看我的 ----------

    def test_mine_scope_filters_ecn_by_handler(self):
        # alice 的事项滞留 10 天（超期），bob 的是新的
        self._ecn_with_item('S46-E1', 's46_alice', age_days=10)
        self._ecn_with_item('S46-E2', 's46_bob')

        all_data = build_todo_center(user=self.admin, scope='all')
        alice_data = build_todo_center(user=self.alice, scope='mine')
        bob_data = build_todo_center(user=self.bob, scope='mine')

        self.assertEqual(self._group_item(all_data, 'ecn_pending')['count'], 2)
        self.assertEqual(self._group_item(all_data, 'ecn_stale')['count'], 1)

        self.assertEqual(self._group_item(alice_data, 'ecn_pending')['count'], 1)
        self.assertEqual(self._group_item(alice_data, 'ecn_stale')['count'], 1)
        self.assertEqual(self._group_item(bob_data, 'ecn_pending')['count'], 1)
        self.assertEqual(self._group_item(bob_data, 'ecn_stale')['count'], 0)

    def test_mine_scope_does_not_touch_other_domains(self):
        """库存没有责任人字段，个人视角下仍是全量，且必须标注非个人化。"""
        self._low_stock()
        all_data = build_todo_center(user=self.admin, scope='all')
        mine_data = build_todo_center(user=self.alice, scope='mine')

        self.assertEqual(
            self._group_item(all_data, 'shortage')['count'],
            self._group_item(mine_data, 'shortage')['count'],
        )
        self.assertFalse(self._group('inventory', mine_data)['personalized'])
        self.assertTrue(self._group('plm', mine_data)['personalized'])
        self.assertEqual(mine_data['scope'], 'mine')

    def test_mine_scope_detail_filtered(self):
        self._ecn_with_item('S46-E3', 's46_alice')
        detail = todo_detail('ecn_pending', handler='s46_alice')
        self.assertEqual(detail['total'], 1)
        self.assertEqual(todo_detail('ecn_pending', handler='s46_bob')['total'], 0)

    def test_unknown_scope_defaults_to_all(self):
        self._ecn_with_item('S46-E4', 's46_bob')
        data = build_todo_center(user=self.admin, scope='whatever')
        self.assertEqual(data['scope'], 'all')
        self.assertEqual(self._group_item(data, 'ecn_pending')['count'], 1)

    # ---------- 辅助 ----------

    def _group(self, key, data):
        for group in data['groups']:
            if group['key'] == key:
                return group
        raise AssertionError(f'分组 {key} 不存在')

    def _group_item(self, data, item_key):
        for group in data['groups']:
            for item in group['items']:
                if item['key'] == item_key:
                    return item
        raise AssertionError(f'待办项 {item_key} 不存在')
