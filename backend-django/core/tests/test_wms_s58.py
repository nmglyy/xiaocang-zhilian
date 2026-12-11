# -*- coding: utf-8 -*-
"""S58：批次对账差异 → 盘点单草稿（与 S57 库位口径共用一套逻辑）。

验收口径：
- 明细不带 `batch_id`：差异是「仓级账面 vs 批次余量合计」的加总差，只修账面才闭合；
- 批次余量合计为 0 时不预填 0（多为库存未挂批次），否则一次审核把库存清零；
- 没有批次行的商品不进批次对账，因此也开不出盘点单；
- 与库位口径共用「进行中盘点单跳过」的防护。
"""
from decimal import Decimal

from common.business_exceptions import BusinessException

from core.erp.base_model import Warehouse
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.reconcile_check_service import build_check_draft
from core.erp.stock_operation_model import StockCheckOrder, StockCheckOrderItem
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase


class ReconcileBatchCheckS58TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S58件')
        cls.wh = Warehouse.objects.create(number='S58-W', name='S58仓')
        cls.loc = StorageLocation.objects.create(
            warehouse=cls.wh, code='S58-A1', name='A区'
        )
        cls.g1 = Goods.objects.create(
            number='S58-G1', name='批次商品一', unit=cls.unit, purchase_price=Decimal('4')
        )
        cls.g2 = Goods.objects.create(
            number='S58-G2', name='批次商品二', unit=cls.unit, purchase_price=Decimal('1')
        )

    def setUp(self):
        Inventory.objects.all().delete()
        Batch.objects.all().delete()
        StockLocationQty.objects.all().delete()
        StockCheckOrderItem.objects.all().delete()
        StockCheckOrder.objects.all().delete()

    # ---------- 构造 ----------

    def _inv(self, goods, qty):
        return Inventory.objects.create(
            warehouse=self.wh, goods=goods, total_quantity=Decimal(str(qty))
        )

    def _batch(self, goods, number, qty):
        # Batch.save() 用 total_quantity − quantity_out 反算 remain_quantity，不能直接给 remain
        return Batch.objects.create(
            warehouse=self.wh,
            goods=goods,
            inventory=Inventory.objects.get(warehouse=self.wh, goods=goods),
            number=number,
            total_quantity=Decimal(str(qty)),
            quantity_out=Decimal('0'),
        )

    def _draft(self, goods_list=None, **kwargs):
        ids = [str(g.id) for g in (goods_list or [self.g1])]
        kwargs.setdefault('scope', 'batch')
        return build_check_draft(str(self.wh.id), ids, **kwargs)

    # ---------- 基本生成 ----------

    def test_batch_gap(self):
        self._inv(self.g1, '10')
        self._batch(self.g1, 'B1', '8')
        result = self._draft()

        self.assertEqual(result['scope'], 'batch')
        item = StockCheckOrderItem.objects.get(stock_check_order_id=result['order_id'])
        self.assertEqual(item.book_quantity, Decimal('10.0000'))
        self.assertEqual(item.check_quantity, Decimal('8'))
        self.assertEqual(item.diff_quantity, Decimal('-2'))
        self.assertEqual(item.type, 'loss')
        self.assertEqual(item.amount, Decimal('8'))  # 2 × 4
        self.assertIsNone(item.batch_id)
        self.assertIsNone(item.location_id)
        self.assertIn('批次余量合计 8', item.remark)

    def test_batch_extra(self):
        self._inv(self.g2, '5')
        self._batch(self.g2, 'B2', '9')
        result = self._draft([self.g2])
        item = StockCheckOrderItem.objects.get(stock_check_order_id=result['order_id'])
        self.assertEqual(item.diff_quantity, Decimal('4'))
        self.assertEqual(item.type, 'profit')
        self.assertEqual(result['profit_quantity'], Decimal('4'))

    def test_multiple_batches_summed(self):
        self._inv(self.g1, '10')
        self._batch(self.g1, 'B1', '3')
        self._batch(self.g1, 'B2', '5')
        item = StockCheckOrderItem.objects.get(
            stock_check_order_id=self._draft()['order_id']
        )
        self.assertEqual(item.check_quantity, Decimal('8'))

    # ---------- 零值不能当真 ----------

    def test_zero_batch_sum_falls_back_to_book(self):
        self._inv(self.g1, '10')
        self._batch(self.g1, 'B1', '0')
        item = StockCheckOrderItem.objects.get(
            stock_check_order_id=self._draft()['order_id']
        )
        self.assertEqual(item.check_quantity, Decimal('10.0000'))
        self.assertEqual(item.diff_quantity, Decimal('0'))
        self.assertEqual(item.type, 'normal')
        self.assertIn('未挂批次', item.remark)

    def test_draft_does_not_touch_stock_or_batch(self):
        inv = self._inv(self.g1, '10')
        batch = self._batch(self.g1, 'B1', '8')
        self._draft()
        inv.refresh_from_db()
        batch.refresh_from_db()
        self.assertEqual(inv.total_quantity, Decimal('10.0000'))
        self.assertEqual(batch.remain_quantity, Decimal('8.0000'))

    # ---------- 拒绝场景 ----------

    def test_goods_without_batch_rows_rejected(self):
        """没有批次行 = 不在批次对账口径里，不能凭空开单。"""
        self._inv(self.g1, '10')
        with self.assertRaises(BusinessException):
            self._draft()

    def test_no_diff_rejected(self):
        self._inv(self.g1, '8')
        self._batch(self.g1, 'B1', '8')
        with self.assertRaises(BusinessException):
            self._draft()
        self.assertFalse(StockCheckOrder.objects.exists())

    def test_unknown_scope_rejected(self):
        self._inv(self.g1, '10')
        self._batch(self.g1, 'B1', '8')
        with self.assertRaises(BusinessException):
            build_check_draft(str(self.wh.id), [str(self.g1.id)], scope='whatever')

    # ---------- 与库位口径共用防护 ----------

    def test_skips_goods_in_active_sheet(self):
        self._inv(self.g1, '10')
        self._batch(self.g1, 'B1', '8')
        self._inv(self.g2, '4')
        self._batch(self.g2, 'B2', '2')

        first = self._draft([self.g1])
        result = self._draft([self.g1, self.g2])

        self.assertEqual(result['item_count'], 1)
        self.assertEqual(result['skipped'][0]['sheet_number'], first['order_number'])

    def test_real_batch_rows_still_close_the_gap(self):
        """结构上的闭合证明：建议实盘 = 批次合计，完成后账面即等于批次合计。"""
        self._inv(self.g1, '10')
        self._batch(self.g1, 'B1', '8')
        item = StockCheckOrderItem.objects.get(
            stock_check_order_id=self._draft()['order_id']
        )
        self.assertEqual(item.book_quantity + item.diff_quantity, item.check_quantity)
