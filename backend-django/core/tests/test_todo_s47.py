# -*- coding: utf-8 -*-
"""S47：待办趋势快照。

验收口径：
- 一天一个点，重复采集覆盖当天（否则趋势线出现同一天锯齿）；
- 快照恒为全公司口径，与触发人权限无关（否则历史会出现假跳水）；
- 缺数据的日期不补零（补零会被误读成「问题已解决」）；
- 方向语义按积压变化而非数值大小（变少 = down = 好事）。
"""
from datetime import date, timedelta
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.todo_model import TodoCenterSnapshot
from core.erp.todo_trend_service import capture_todo_snapshot, todo_trend
from core.menu.menu_model import Menu
from core.role.role_model import Role
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User

TODAY = date.today()


class TodoTrendS47TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S47件')
        cls.goods = Goods.objects.create(
            number='S47-G',
            name='S47商品',
            unit=cls.unit,
            enable_inventory_warning=True,
            inventory_lower_limit=Decimal('10'),
        )
        cls.wh = Warehouse.objects.create(number='S47-W', name='S47仓')

        # 只有财务菜单的用户：用来验证「采集不受触发人权限影响」
        menu = Menu.objects.create(
            name='账龄分析', title='账龄分析', authCode='ErpAging', path='/erp/report/aging'
        )
        role = Role.objects.create(name='S47财务', code='s47_fin', status=True)
        role.menu.add(menu)
        cls.finance_user = User.objects.create(username='s47_fin', password='secret')
        cls.finance_user.core_roles.add(role)

    def setUp(self):
        Inventory.objects.all().delete()
        TodoCenterSnapshot.objects.all().delete()

    # ---------- 采集 ----------

    def test_capture_creates_one_point(self):
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('-2')
        )
        result = capture_todo_snapshot()

        self.assertTrue(result['created'])
        self.assertGreaterEqual(result['total_count'], 1)
        self.assertEqual(TodoCenterSnapshot.objects.count(), 1)

        row = TodoCenterSnapshot.objects.get()
        self.assertEqual(row.snapshot_date, TODAY)
        self.assertEqual(row.total_count, result['total_count'])

    def test_capture_same_day_overwrites(self):
        capture_todo_snapshot()
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('-2')
        )
        second = capture_todo_snapshot()

        self.assertFalse(second['created'])
        self.assertEqual(TodoCenterSnapshot.objects.count(), 1)
        self.assertEqual(
            TodoCenterSnapshot.objects.get().total_count, second['total_count']
        )

    def test_capture_is_global_regardless_of_caller(self):
        """财务权限用户采集，也必须记下库存/PLM/对账的分组数字。"""
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('-2')
        )
        result = capture_todo_snapshot(user=self.finance_user)

        self.assertEqual(
            set(result['group_totals'].keys()),
            {'inventory', 'finance', 'plm', 'manufacture', 'reconcile', 'wms'},
        )
        self.assertGreaterEqual(result['group_totals']['inventory'], 1)

    def test_capture_flattens_item_counts(self):
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('5')
        )
        result = capture_todo_snapshot()
        self.assertEqual(result['group_totals'].get('inventory'), 1)
        self.assertTrue(
            TodoCenterSnapshot.objects.get().item_counts.get('shortage', 0) >= 1
        )

    def test_capture_specific_date(self):
        capture_todo_snapshot(as_of=TODAY - timedelta(days=3))
        self.assertEqual(
            TodoCenterSnapshot.objects.get().snapshot_date, TODAY - timedelta(days=3)
        )

    # ---------- 趋势 ----------

    def test_trend_points_ascending(self):
        for offset in (5, 1, 3):
            capture_todo_snapshot(as_of=TODAY - timedelta(days=offset))
        points = todo_trend(days=14)['points']

        dates = [p['date'] for p in points]
        self.assertEqual(dates, sorted(dates))
        self.assertEqual(len(points), 3)

    def test_trend_delta_and_direction(self):
        capture_todo_snapshot(as_of=TODAY - timedelta(days=1))
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('-2')
        )
        capture_todo_snapshot(as_of=TODAY)

        summary = todo_trend(days=14)['summary']
        self.assertGreaterEqual(summary['delta_day'], 1)
        # 待办变多 = 积压扩大 = up
        self.assertEqual(summary['direction'], 'up')

    def test_trend_direction_down_when_backlog_shrinks(self):
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('-2')
        )
        capture_todo_snapshot(as_of=TODAY - timedelta(days=1))
        Inventory.objects.all().delete()
        capture_todo_snapshot(as_of=TODAY)

        summary = todo_trend(days=14)['summary']
        self.assertLess(summary['delta_day'], 0)
        self.assertEqual(summary['direction'], 'down')

    def test_trend_delta_week_uses_point_on_or_before(self):
        capture_todo_snapshot(as_of=TODAY - timedelta(days=9))
        capture_todo_snapshot(as_of=TODAY - timedelta(days=2))
        Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal('-2')
        )
        capture_todo_snapshot(as_of=TODAY)

        summary = todo_trend(days=14)['summary']
        # 一周对比取 7 天前「或之前最近」的点，即 9 天前那次
        self.assertIsNotNone(summary['delta_week'])
        self.assertGreaterEqual(summary['delta_week'], 1)

    def test_trend_missing_days_not_filled(self):
        """14 天窗口只采了 2 天 → 只返回 2 个点，不补 0。"""
        capture_todo_snapshot(as_of=TODAY - timedelta(days=6))
        capture_todo_snapshot(as_of=TODAY)
        data = todo_trend(days=14)

        self.assertEqual(len(data['points']), 2)
        self.assertEqual(data['summary']['point_count'], 2)
        self.assertTrue(all(p['total'] >= 0 for p in data['points']))

    def test_trend_out_of_window_excluded(self):
        capture_todo_snapshot(as_of=TODAY - timedelta(days=40))
        capture_todo_snapshot(as_of=TODAY)
        self.assertEqual(len(todo_trend(days=7)['points']), 1)

    def test_trend_single_point_has_no_delta(self):
        capture_todo_snapshot(as_of=TODAY)
        summary = todo_trend(days=7)['summary']
        self.assertEqual(summary['point_count'], 1)
        self.assertIsNone(summary['delta_day'])
        self.assertIsNone(summary['delta_week'])
        self.assertEqual(summary['direction'], 'unknown')

    def test_trend_empty(self):
        data = todo_trend(days=7)
        self.assertEqual(data['points'], [])
        self.assertIsNone(data['summary']['latest'])
        self.assertIn(data['summary']['direction'], {'unknown'})

    def test_trend_days_clamped(self):
        capture_todo_snapshot(as_of=TODAY)
        self.assertEqual(todo_trend(days=0)['days'], 1)
        self.assertEqual(todo_trend(days=9999)['days'], 180)
