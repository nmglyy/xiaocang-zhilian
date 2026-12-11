# -*- coding: utf-8 -*-
"""S44：待办中心（跨域汇总）。

验收口径：
- 四个分组固定出现、固定顺序，每项都带可跳转的 link；
- 库存、财务、PLM、对账的数字分别与各域权威服务一致（不另起口径）；
- 阈值参数生效（ECN 超期天数、账款逾期天数）；
- 全空时返回 0 而不是报错。
"""
from datetime import date, timedelta
from decimal import Decimal

from django.utils import timezone

from core.erp.base_model import Client, Warehouse
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.reconcile_snapshot_service import capture_snapshot
from core.erp.sales_model import SalesOut
from core.erp.todo_center_service import build_todo_center
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase

TODAY = date.today()


class TodoCenterS44TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S44件')
        cls.goods = Goods.objects.create(
            number='S44-G',
            name='S44商品',
            unit=cls.unit,
            can_purchase=True,
            enable_inventory_warning=True,
            inventory_lower_limit=Decimal('10'),
            inventory_upper_limit=Decimal('100'),
        )
        cls.wh = Warehouse.objects.create(number='S44-W', name='S44仓')
        cls.loc = StorageLocation.objects.create(
            warehouse=cls.wh, code='S44-A1', name='S44A区'
        )
        cls.erp_client = Client.objects.create(number='S44-C', name='S44客户')

    def setUp(self):
        Inventory.objects.all().delete()
        StockLocationQty.objects.all().delete()
        SalesOut.objects.all().delete()
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()
        from core.erp.reconcile_model import InventoryReconcileSnapshot

        InventoryReconcileSnapshot.objects.all().delete()

    # ---------- 构造 ----------

    def _inv(self, qty):
        return Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal(str(qty))
        )

    def _loc_qty(self, qty):
        return StockLocationQty.objects.create(
            warehouse=self.wh,
            goods=self.goods,
            location=self.loc,
            quantity=Decimal(str(qty)),
        )

    def _sales_out(self, days_ago, amount):
        return SalesOut.objects.create(
            number=f'SO44-{days_ago}',
            client=self.erp_client,
            warehouse=self.wh,
            out_date=TODAY - timedelta(days=days_ago),
            total_amount=Decimal(str(amount)),
            received_amount=Decimal('0'),
            status='approved',
        )

    def _ecn_with_pending(self, age_days):
        ecn = EcnOrder.objects.create(
            number='S44-E1',
            stage='ecn',
            product=self.goods,
            status='posted',
            reason='S44',
        )
        item = EcnExecItem.objects.create(
            ecn=ecn, category='manual', title='S44事项', status='pending'
        )
        EcnExecItem.objects.filter(id=item.id).update(
            sys_create_datetime=timezone.now() - timedelta(days=age_days)
        )
        return ecn

    # ---------- 结构 ----------

    def test_groups_and_links(self):
        data = build_todo_center()
        self.assertEqual(
            [g['key'] for g in data['groups']],
            ['inventory', 'finance', 'plm', 'manufacture', 'reconcile', 'wms'],
        )
        for group in data['groups']:
            self.assertTrue(group['items'], f'{group["key"]} 组为空')
            for item in group['items']:
                self.assertTrue(item['link'].startswith('/'))
                self.assertIn(item['severity'], {'danger', 'warning', 'info'})

    def test_empty_returns_zero(self):
        data = build_todo_center()
        self.assertEqual(data['total_count'], 0)

    # ---------- 库存 ----------

    def test_negative_stock_counted(self):
        self._inv(-5)
        data = build_todo_center()
        item = self._item(data, 'negative_stock')
        self.assertEqual(item['count'], 1)
        self.assertEqual(item['severity'], 'danger')

    def test_shortage_and_overstock(self):
        self._inv(5)  # 低于下限 10
        data = build_todo_center()
        self.assertEqual(self._item(data, 'shortage')['count'], 1)
        self.assertEqual(self._item(data, 'overstock')['count'], 0)

        Inventory.objects.filter(goods=self.goods).update(total_quantity=Decimal('200'))
        data = build_todo_center()
        self.assertEqual(self._item(data, 'shortage')['count'], 0)
        self.assertEqual(self._item(data, 'overstock')['count'], 1)

    # ---------- 财务 ----------

    def test_finance_overdue(self):
        self._sales_out(40, '300')
        data = build_todo_center(overdue_days=30)
        item = self._item(data, 'ar_overdue')
        self.assertEqual(item['count'], 1)
        self.assertEqual(Decimal(item['amount']), Decimal('300.00'))
        self.assertIn('最长 40 天', item['detail'])

    def test_finance_threshold(self):
        self._sales_out(40, '300')
        self.assertEqual(
            self._item(build_todo_center(overdue_days=90), 'ar_overdue')['count'], 0
        )

    # ---------- PLM ----------

    def test_ecn_pending_and_stale(self):
        self._ecn_with_pending(10)
        data = build_todo_center(stale_days=7)
        self.assertEqual(self._item(data, 'ecn_pending')['count'], 1)
        self.assertEqual(self._item(data, 'ecn_stale')['count'], 1)

        # 阈值放到 30 天，同一张单不再算超期
        data = build_todo_center(stale_days=30)
        self.assertEqual(self._item(data, 'ecn_stale')['count'], 0)

    # ---------- 对账 ----------

    def test_reconcile_diff_from_latest_snapshot(self):
        self._inv(50)
        self._loc_qty(20)
        capture_snapshot('location', None, None, note='S44')

        data = build_todo_center()
        self.assertEqual(self._item(data, 'location_diff')['count'], 1)
        # 没有采集批次口径 → 0，且提示尚未采集
        batch_item = self._item(data, 'batch_diff')
        self.assertEqual(batch_item['count'], 0)
        self.assertIn('尚未采集', batch_item['detail'])

    # ---------- 汇总 ----------

    def test_total_is_sum_of_groups(self):
        self._inv(-1)
        self._sales_out(40, '100')
        self._ecn_with_pending(20)
        data = build_todo_center()
        self.assertEqual(
            data['total_count'], sum(g['total'] for g in data['groups'])
        )
        self.assertGreater(data['total_count'], 0)

    def _item(self, data, key):
        for group in data['groups']:
            for item in group['items']:
                if item['key'] == key:
                    return item
        raise AssertionError(f'未找到待办项 {key}')
