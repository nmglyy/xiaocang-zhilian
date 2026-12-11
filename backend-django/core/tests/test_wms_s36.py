# -*- coding: utf-8 -*-
"""S36：库位库存对账（Σ 库位存量 vs 仓级 Inventory）。

验收口径：能查出未分位（有货未落位）、超分位（明细多于账面）、负库存库位；
只读核对不改任何库存数据。
"""
from datetime import datetime
from decimal import Decimal
from types import SimpleNamespace

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.outbound_service import apply_inbound_line
from core.erp.wms_api import reconcile_location_stock
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WmsReconcileS36TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wms_s36_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S36件')
        cls.goods = Goods.objects.create(
            number='S36-G', name='S36商品', unit=cls.unit, can_purchase=True
        )
        cls.wh = Warehouse.objects.create(number='S36-W', name='S36仓')
        cls.wh2 = Warehouse.objects.create(number='S36-W2', name='S36二仓')
        cls.loc_a = StorageLocation.objects.create(warehouse=cls.wh, code='A-01')
        cls.loc_b = StorageLocation.objects.create(warehouse=cls.wh, code='B-01')

    def setUp(self):
        Inventory.objects.all().delete()
        StockLocationQty.objects.all().delete()

    def _request(self):
        return SimpleNamespace(auth=self.user)

    def _inbound(self, qty, location=None, warehouse=None, number='S36-IN'):
        target_wh = warehouse or self.wh
        Inventory.objects.get_or_create(
            warehouse=target_wh, goods=self.goods,
            defaults={'total_quantity': 0, 'initial_quantity': 0},
        )
        apply_inbound_line(
            warehouse_id=target_wh.id,
            goods=self.goods,
            quantity=qty,
            business_type='other_in',
            order_type='other_in',
            order_id=number,
            order_number=number,
            flow_date=datetime(2026, 11, 13, 9),
            unit_price=Decimal('2.00'),
            location_id=str(location.id) if location else None,
        )

    def _reconcile(self, **kwargs):
        res = reconcile_location_stock(self._request(), **kwargs)
        return res['data']

    def test_all_assigned_has_no_diff_rows(self):
        """全部入库带库位 → 无差异行。"""
        self._inbound(20, location=self.loc_a, number='S36-IN-1')
        self._inbound(8, location=self.loc_b, number='S36-IN-2')

        data = self._reconcile(only_diff=True)
        self.assertEqual(data['items'], [])
        self.assertEqual(data['summary']['diff_rows'], 0)
        self.assertEqual(Decimal(data['summary']['unassigned_total']), Decimal('0'))

    def test_unassigned_stock_is_reported(self):
        """部分入库不带库位 → 未分位出现在差异清单。"""
        self._inbound(30, number='S36-IN-3')  # 未分位
        self._inbound(20, location=self.loc_a, number='S36-IN-4')

        data = self._reconcile(only_diff=True)
        self.assertEqual(len(data['items']), 1)
        row = data['items'][0]
        self.assertEqual(Decimal(row['inventory_quantity']), Decimal('50'))
        self.assertEqual(Decimal(row['location_quantity']), Decimal('20'))
        self.assertEqual(Decimal(row['diff_quantity']), Decimal('30'))
        self.assertEqual(row['status'], 'unassigned')
        self.assertEqual(Decimal(data['summary']['unassigned_total']), Decimal('30'))

    def test_over_assigned_is_reported(self):
        """库位合计多于账面 → 超分位（diff 为负）。"""
        self._inbound(10, location=self.loc_a, number='S36-IN-5')
        StockLocationQty.objects.filter(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        ).update(quantity=Decimal('12'))

        data = self._reconcile(only_diff=True)
        row = data['items'][0]
        self.assertEqual(Decimal(row['diff_quantity']), Decimal('-2'))
        self.assertEqual(row['status'], 'over')
        self.assertEqual(Decimal(data['summary']['over_total']), Decimal('-2'))

    def test_negative_location_flagged(self):
        """库位负库存出现在行标记与汇总计数里。"""
        self._inbound(5, location=self.loc_a, number='S36-IN-6')
        StockLocationQty.objects.filter(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        ).update(quantity=Decimal('-3'))

        data = self._reconcile(only_diff=True)
        row = data['items'][0]
        self.assertTrue(any(tag.startswith('A-01:') for tag in row['negative_locations']))
        self.assertGreaterEqual(data['summary']['negative_location_count'], 1)

    def test_warehouse_filter_isolation(self):
        """仓库过滤：另一仓的差异不影响本仓结果。"""
        self._inbound(30, number='S36-IN-7')  # 本仓未分位
        self._inbound(40, location=self.loc_a, warehouse=self.wh2, number='S36-IN-8')

        data = self._reconcile(warehouse_id=str(self.wh.id), only_diff=True)
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(data['items'][0]['warehouse_id'], str(self.wh.id))
        self.assertEqual(data['summary']['diff_rows'], 1)

    def test_reconcile_is_read_only(self):
        """对账不改任何库存数据（账面与库位存量原样）。"""
        self._inbound(30, number='S36-IN-9')
        self._inbound(20, location=self.loc_a, number='S36-IN-10')

        self._reconcile(only_diff=False)
        self._reconcile(only_diff=True)

        inv = Inventory.objects.get(warehouse=self.wh, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('50'))
        loc = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        )
        self.assertEqual(loc.quantity, Decimal('20'))
