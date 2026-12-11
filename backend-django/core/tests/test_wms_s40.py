# -*- coding: utf-8 -*-
"""S40：对账快照 —— 差异留痕与趋势。

验收口径：
- 快照数值与实时对账一致（同一查询函数，不另起口径）；
- 快照只存汇总，不存明细；
- 趋势按时间升序返回，并给出相对上一条的 diff_rows 变化（负数=收敛）；
- 非法口径被拒。
"""
from decimal import Decimal
from types import SimpleNamespace

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.reconcile_model import InventoryReconcileSnapshot
from core.erp.reconcile_snapshot_service import (
    capture_snapshot,
    list_snapshots,
    snapshot_trend,
)
from core.erp.wms_api import reconcile_batch_stock, reconcile_location_stock
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ReconcileSnapshotS40TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wms_s40_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S40件')
        cls.goods = Goods.objects.create(
            number='S40-G', name='S40商品', unit=cls.unit, can_purchase=True
        )
        cls.other = Goods.objects.create(
            number='S40-O', name='S40另一商品', unit=cls.unit, can_purchase=True
        )
        cls.wh = Warehouse.objects.create(number='S40-W', name='S40仓')
        cls.loc = StorageLocation.objects.create(
            warehouse=cls.wh, code='A-01', name='A区01'
        )

    def setUp(self):
        InventoryReconcileSnapshot.objects.all().delete()
        Inventory.objects.all().delete()
        Batch.objects.all().delete()
        StockLocationQty.objects.all().delete()

    def _request(self):
        return SimpleNamespace(auth=self.user)

    def _inv(self, goods, qty):
        return Inventory.objects.create(
            warehouse=self.wh, goods=goods, total_quantity=Decimal(str(qty))
        )

    def _loc_qty(self, goods, qty):
        return StockLocationQty.objects.create(
            warehouse=self.wh, goods=goods, location=self.loc, quantity=Decimal(str(qty))
        )

    def _batch(self, goods, number, qty):
        inv = Inventory.objects.filter(warehouse=self.wh, goods=goods).first()
        batch = Batch.objects.create(
            number=number, inventory=inv, warehouse=self.wh, goods=goods,
            total_quantity=Decimal('100'), initial_quantity=Decimal('100'),
        )
        Batch.objects.filter(id=batch.id).update(remain_quantity=Decimal(str(qty)))
        return batch

    # ---------- 采集 ----------

    def test_location_snapshot_matches_realtime(self):
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        self._inv(self.other, 10)
        self._loc_qty(self.other, 10)

        live = reconcile_location_stock(self._request(), only_diff=True)['data']['summary']
        snap = capture_snapshot('location', None, self.user)

        self.assertEqual(snap['scope'], 'location')
        self.assertEqual(snap['total_rows'], live['total_rows'])
        self.assertEqual(snap['diff_rows'], live['diff_rows'])
        self.assertEqual(Decimal(snap['positive_total']), Decimal(live['unassigned_total']))
        self.assertEqual(snap['negative_location_count'], live['negative_location_count'])
        self.assertEqual(snap['captured_by'], self.user.name or self.user.username)

    def test_batch_snapshot_records_gap(self):
        self._inv(self.goods, 50)
        self._batch(self.goods, 'S40-B1', 30)

        live = reconcile_batch_stock(self._request(), only_diff=True)['data']['summary']
        snap = capture_snapshot('batch', None, self.user)

        self.assertEqual(snap['diff_rows'], live['diff_rows'])
        self.assertEqual(Decimal(snap['positive_total']), Decimal(live['gap_total']))
        self.assertEqual(snap['metrics']['gap_total'], live['gap_total'])

    def test_snapshot_stores_summary_only(self):
        """快照不含明细字段（避免表膨胀）。"""
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        capture_snapshot('location', None, self.user)

        row = InventoryReconcileSnapshot.objects.get()
        self.assertEqual(set(row.metrics.keys()), {'unassigned_total', 'over_total'})
        self.assertFalse(hasattr(row, 'items'))

    def test_warehouse_filter(self):
        other_wh = Warehouse.objects.create(number='S40-W2', name='S40二仓')
        Inventory.objects.create(
            warehouse=other_wh, goods=self.goods, total_quantity=Decimal('99')
        )
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)

        snap = capture_snapshot('location', str(self.wh.id), self.user)
        self.assertEqual(snap['warehouse_name'], self.wh.name)
        self.assertEqual(snap['total_rows'], 1)

        all_snap = capture_snapshot('location', None, self.user)
        self.assertEqual(all_snap['total_rows'], 2)
        self.assertEqual(all_snap['warehouse_name'], '全部仓库')

    # ---------- 列表与趋势 ----------

    def test_list_filters_by_scope_and_orders_desc(self):
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        capture_snapshot('location', None, self.user)
        capture_snapshot('batch', None, self.user)

        loc_items = list_snapshots('location')
        self.assertEqual(len(loc_items), 1)
        self.assertEqual(loc_items[0]['scope'], 'location')
        self.assertEqual(len(list_snapshots()), 2)

    def test_trend_delta_marks_convergence(self):
        """差异行数从 2 降到 1 → 后一条 delta = -1（收敛）。"""
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        self._inv(self.other, 10)  # 无库位行 → 第二条差异
        capture_snapshot('location', None, self.user)

        # 把 other 的库存落位，消掉一条差异
        self._loc_qty(self.other, 10)
        capture_snapshot('location', None, self.user)

        trend = snapshot_trend('location')
        self.assertEqual(len(trend['items']), 2)
        first, second = trend['items']
        self.assertLessEqual(second['diff_rows'], first['diff_rows'])
        self.assertEqual(
            second['diff_rows_delta'], second['diff_rows'] - first['diff_rows']
        )
        self.assertIsNone(first['diff_rows_delta'])
        self.assertEqual(trend['latest']['id'], second['id'])

    def test_scheduled_task_captures_both_scopes(self):
        """定时任务一次采集两个口径，且标记为系统采集。"""
        from scheduler.tasks import inventory_reconcile_snapshot

        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        self._batch(self.goods, 'S40-B2', 30)

        result = inventory_reconcile_snapshot()
        self.assertTrue(result['success'])
        self.assertEqual(
            {s['scope'] for s in result['snapshots']}, {'location', 'batch'}
        )
        self.assertEqual(InventoryReconcileSnapshot.objects.count(), 2)
        self.assertTrue(
            InventoryReconcileSnapshot.objects.filter(note='定时快照').exists()
        )

    def test_scheduled_task_dedupes_same_day(self):
        """调度器重试/补跑不应把一天刷成多条快照。"""
        from scheduler.tasks import inventory_reconcile_snapshot

        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)

        inventory_reconcile_snapshot()
        self.assertEqual(InventoryReconcileSnapshot.objects.filter(scope='location').count(), 1)

        # 差异变化后重跑：仍是同一条，但数值被刷新
        Inventory.objects.create(
            warehouse=self.wh, goods=self.other, total_quantity=Decimal('7')
        )
        inventory_reconcile_snapshot()

        loc_snaps = InventoryReconcileSnapshot.objects.filter(scope='location')
        self.assertEqual(loc_snaps.count(), 1)
        self.assertEqual(loc_snaps.get().diff_rows, 2)

    def test_manual_capture_allows_multiple_per_day(self):
        """手工采集不去重：用户想看「刚刚」和「今早」两个点。"""
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        capture_snapshot('location', None, self.user)
        capture_snapshot('location', None, self.user)
        self.assertEqual(InventoryReconcileSnapshot.objects.count(), 2)

    def test_invalid_scope_rejected(self):
        with self.assertRaises(BusinessException):
            capture_snapshot('whatever', None, self.user)
        with self.assertRaises(BusinessException):
            list_snapshots('whatever')
