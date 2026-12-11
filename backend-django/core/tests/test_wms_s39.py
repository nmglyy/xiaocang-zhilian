# -*- coding: utf-8 -*-
"""S39：库存对账结果导出 CSV。

验收口径：
- 导出与列表同口径（同一查询函数），行数与列表一致；
- CSV 带 UTF-8 BOM，Excel 直接打开不乱码；
- 状态列输出中文标签（未分位/超分位、批次缺口/批次多出）；
- 负库存导出把主库存与批次合并为一张表，用「类型」区分。
"""
import csv
import io
from decimal import Decimal
from types import SimpleNamespace

from core.erp.base_model import Warehouse
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.wms_api import (
    export_batch_reconcile,
    export_location_reconcile,
    export_negative_stock,
    reconcile_batch_stock,
    reconcile_location_stock,
)
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ReconcileExportS39TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wms_s39_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S39件')
        cls.goods = Goods.objects.create(
            number='S39-G', name='S39商品', unit=cls.unit, can_purchase=True
        )
        cls.other = Goods.objects.create(
            number='S39-O', name='S39另一商品', unit=cls.unit, can_purchase=True
        )
        cls.wh = Warehouse.objects.create(number='S39-W', name='S39仓')
        cls.loc = StorageLocation.objects.create(
            warehouse=cls.wh, code='A-01', name='A区01'
        )

    def setUp(self):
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

    @staticmethod
    def _read_csv(resp):
        text = resp.content.decode('utf-8-sig')
        return list(csv.reader(io.StringIO(text)))

    # ---------- 库位对账导出 ----------

    def test_location_export_has_bom_and_header(self):
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)

        resp = export_location_reconcile(self._request())
        self.assertTrue(resp.content.startswith(b'\xef\xbb\xbf'))

        rows = self._read_csv(resp)
        self.assertEqual(rows[0], ['仓库', '商品编号', '商品名称', '账面库存', '库位合计', '差异', '状态', '负库存库位'])
        self.assertEqual(rows[1][1], 'S39-G')
        self.assertEqual(rows[1][5], '30')
        self.assertEqual(rows[1][6], '未分位')

    def test_location_export_only_diff_skips_consistent(self):
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        self._inv(self.other, 10)
        self._loc_qty(self.other, 10)

        only_diff = self._read_csv(export_location_reconcile(self._request(), only_diff=True))
        self.assertEqual(len(only_diff), 2)  # 表头 + 1 条差异

        full = self._read_csv(export_location_reconcile(self._request(), only_diff=False))
        self.assertEqual(len(full), 3)  # 表头 + 2 条

    def test_location_export_matches_list_count(self):
        self._inv(self.goods, 50)
        self._loc_qty(self.goods, 20)
        self._inv(self.other, 5)

        data = reconcile_location_stock(self._request(), only_diff=True)['data']
        rows = self._read_csv(export_location_reconcile(self._request(), only_diff=True))
        self.assertEqual(len(rows) - 1, len(data['items']))
        self.assertEqual(rows[1][1], data['items'][0]['goods_number'])

    # ---------- 批次对账导出 ----------

    def test_batch_export_status_label(self):
        self._inv(self.goods, 50)
        self._batch(self.goods, 'S39-B1', 30)

        rows = self._read_csv(export_batch_reconcile(self._request()))
        self.assertEqual(rows[0][0], '仓库')
        self.assertEqual(rows[1][4], '30')
        self.assertEqual(rows[1][6], '批次缺口')

        data = reconcile_batch_stock(self._request(), only_diff=True)['data']
        self.assertEqual(len(rows) - 1, len(data['items']))

    def test_batch_export_extra_status_label(self):
        self._inv(self.goods, 10)
        self._batch(self.goods, 'S39-B2', 12)

        rows = self._read_csv(export_batch_reconcile(self._request()))
        self.assertEqual(rows[1][6], '批次多出')

    # ---------- 负库存导出 ----------

    def test_negative_export_merges_two_tables(self):
        self._inv(self.goods, -3)
        self._batch(self.goods, 'S39-B3', -2)

        rows = self._read_csv(export_negative_stock(self._request()))
        self.assertEqual(rows[0], ['类型', '仓库', '商品编号', '商品名称', '批次', '数量'])
        kinds = [r[0] for r in rows[1:]]
        self.assertEqual(kinds, ['主库存', '批次'])
        self.assertEqual(rows[1][5], '-3')
        self.assertEqual(rows[2][4], 'S39-B3')

    def test_negative_export_empty_has_header_only(self):
        self._inv(self.goods, 5)
        rows = self._read_csv(export_negative_stock(self._request()))
        self.assertEqual(len(rows), 1)
