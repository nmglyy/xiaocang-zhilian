# -*- coding: utf-8 -*-
"""S57：库位对账差异 → 盘点单草稿。

验收口径：
- 只生成草稿，不动库存：状态 draft、库存与库位存量在生成前后完全一致；
- `check_quantity` 建议值 = 库位合计，**前提是该商品确实有库位记录**；
  一条库位记录都没有时不能用 0 当实盘（等于直接盘成零库存），预填账面数；
- 明细不带 location_id：差异是仓级账面与库位合计的加总差，带库位会二次改动库位存量；
- 已有进行中盘点单的商品跳过并回报，全部被跳过时不留空单；
- 已取消/已完成的旧单不阻塞新建。
"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.reconcile_check_service import build_check_draft
from core.erp.stock_operation_model import StockCheckOrder, StockCheckOrderItem
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase


class ReconcileCheckDraftS57TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S57件')
        cls.wh = Warehouse.objects.create(number='S57-W', name='S57仓')
        cls.other_wh = Warehouse.objects.create(number='S57-W2', name='S57仓2')
        cls.loc_a = StorageLocation.objects.create(
            warehouse=cls.wh, code='S57-A1', name='A区'
        )
        cls.loc_b = StorageLocation.objects.create(
            warehouse=cls.wh, code='S57-B1', name='B区'
        )
        cls.g1 = Goods.objects.create(
            number='S57-G1', name='商品一', unit=cls.unit, purchase_price=Decimal('2.50')
        )
        cls.g2 = Goods.objects.create(
            number='S57-G2', name='商品二', unit=cls.unit, purchase_price=Decimal('10')
        )

    def setUp(self):
        Inventory.objects.all().delete()
        StockLocationQty.objects.all().delete()
        StockCheckOrderItem.objects.all().delete()
        StockCheckOrder.objects.all().delete()

    # ---------- 构造 ----------

    def _inv(self, goods, qty, wh=None):
        return Inventory.objects.create(
            warehouse=wh or self.wh, goods=goods, total_quantity=Decimal(str(qty))
        )

    def _loc(self, goods, loc, qty):
        return StockLocationQty.objects.create(
            warehouse=self.wh, goods=goods, location=loc, quantity=Decimal(str(qty))
        )

    def _draft(self, goods_list=None, **kwargs):
        ids = [str(g.id) for g in (goods_list or [self.g1])]
        return build_check_draft(str(self.wh.id), ids, **kwargs)

    # ---------- 基本生成 ----------

    def test_loss_direction(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        result = self._draft()

        self.assertEqual(result['status'], 'draft')
        self.assertEqual(result['item_count'], 1)
        item = StockCheckOrderItem.objects.get(stock_check_order_id=result['order_id'])
        self.assertEqual(item.book_quantity, Decimal('10.0000'))
        self.assertEqual(item.check_quantity, Decimal('8'))
        self.assertEqual(item.diff_quantity, Decimal('-2'))
        self.assertEqual(item.type, 'loss')
        self.assertEqual(item.amount, Decimal('5'))  # 2 × 2.50
        self.assertIsNone(item.location_id)
        self.assertIn('库位合计 8', item.remark)
        self.assertIn('请按实盘确认', item.remark)

    def test_profit_direction(self):
        self._inv(self.g1, '5')
        self._loc(self.g1, self.loc_a, '8')
        result = self._draft()
        item = StockCheckOrderItem.objects.get(stock_check_order_id=result['order_id'])
        self.assertEqual(item.diff_quantity, Decimal('3'))
        self.assertEqual(item.type, 'profit')
        self.assertEqual(result['profit_quantity'], Decimal('3'))

    def test_draft_does_not_touch_stock(self):
        inv = self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        self._draft()

        inv.refresh_from_db()
        self.assertEqual(inv.total_quantity, Decimal('10.0000'))
        self.assertEqual(
            StockLocationQty.objects.get(goods=self.g1).quantity, Decimal('8')
        )

    # ---------- 预填口径 ----------

    def test_no_location_record_falls_back_to_book(self):
        """库位合计 0 但没有任何库位记录：不能预填 0，否则等于盘成零库存。"""
        self._inv(self.g1, '10')
        result = self._draft()
        item = StockCheckOrderItem.objects.get(stock_check_order_id=result['order_id'])
        self.assertEqual(item.check_quantity, Decimal('10.0000'))
        self.assertEqual(item.diff_quantity, Decimal('0'))
        self.assertEqual(item.type, 'normal')
        self.assertIn('无库位记录', item.remark)

    def test_location_rows_sum_to_zero(self):
        """真的有库位记录、只是加总为 0（串位）：此时 0 才是可信实盘。"""
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '5')
        self._loc(self.g1, self.loc_b, '-5')
        result = self._draft()
        item = StockCheckOrderItem.objects.get(stock_check_order_id=result['order_id'])
        self.assertEqual(item.check_quantity, Decimal('0'))
        self.assertEqual(item.diff_quantity, Decimal('-10'))
        self.assertEqual(item.type, 'loss')

    def test_multi_goods_totals(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        self._inv(self.g2, '4')
        self._loc(self.g2, self.loc_b, '9')
        result = self._draft([self.g1, self.g2])
        self.assertEqual(result['item_count'], 2)
        order = StockCheckOrder.objects.get(id=result['order_id'])
        self.assertEqual(order.loss_quantity, Decimal('2.0000'))
        self.assertEqual(order.profit_quantity, Decimal('5'))
        self.assertEqual(order.loss_amount, Decimal('5.00'))

    # ---------- 拒绝场景 ----------

    def test_no_diff_rejected(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '10')
        with self.assertRaises(BusinessException):
            self._draft()
        self.assertFalse(StockCheckOrder.objects.exists())

    def test_empty_selection_rejected(self):
        with self.assertRaises(BusinessException):
            build_check_draft(str(self.wh.id), [])

    def test_too_many_rejected(self):
        with self.assertRaises(BusinessException):
            build_check_draft(str(self.wh.id), [str(self.g1.id)] * 201)

    def test_unknown_goods_rejected(self):
        with self.assertRaises(BusinessException):
            build_check_draft(str(self.wh.id), ['00000000-0000-0000-0000-000000000000'])

    # ---------- 重复单防护 ----------

    def test_skips_goods_in_active_sheet(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        self._inv(self.g2, '3')
        self._loc(self.g2, self.loc_b, '5')

        first = self._draft([self.g1])
        result = self._draft([self.g1, self.g2])

        self.assertEqual(result['item_count'], 1)
        self.assertEqual(len(result['skipped']), 1)
        self.assertEqual(result['skipped'][0]['sheet_number'], first['order_number'])

    def test_all_active_leaves_no_empty_sheet(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        self._draft([self.g1])
        before = StockCheckOrder.objects.count()

        with self.assertRaises(BusinessException):
            self._draft([self.g1])
        self.assertEqual(StockCheckOrder.objects.count(), before)

    def test_cancelled_sheet_does_not_block(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        first = self._draft([self.g1])
        StockCheckOrder.objects.filter(id=first['order_id']).update(status='cancelled')

        result = self._draft([self.g1])
        self.assertEqual(result['item_count'], 1)
        self.assertEqual(result['skipped'], [])

    def test_numbers_differ(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        self._inv(self.g2, '3')
        self._loc(self.g2, self.loc_b, '5')
        a = self._draft([self.g1])
        b = self._draft([self.g2])
        self.assertNotEqual(a['order_number'], b['order_number'])

    def test_check_date_and_handler(self):
        self._inv(self.g1, '10')
        self._loc(self.g1, self.loc_a, '8')
        order = StockCheckOrder.objects.get(id=self._draft()['order_id'])
        self.assertEqual(order.check_date, date.today())
        self.assertEqual(order.status, 'draft')
