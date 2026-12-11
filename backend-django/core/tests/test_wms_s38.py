# -*- coding: utf-8 -*-
"""S38：库存数量口径巡检 —— 批次余量 vs 仓级库存、负库存。

验收口径：
- 只比对存在批次行的「仓库+商品」，无批次行的商品不入清单（避免误报）；
- Σ remain_quantity < 账面 → 批次缺口（gap）；> 账面 → 批次多出（extra）；
- 负库存巡检能分别列出主库存负数与批次负数；
- 只读，不改任何库存与批次数据。
"""
from decimal import Decimal
from types import SimpleNamespace

from core.erp.base_model import Warehouse
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.wms_api import list_negative_stock, reconcile_batch_stock
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class BatchStockReconcileS38TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wms_s38_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S38件')
        cls.goods = Goods.objects.create(
            number='S38-G', name='S38批次商品', unit=cls.unit, can_purchase=True
        )
        cls.plain_goods = Goods.objects.create(
            number='S38-N', name='S38非批次商品', unit=cls.unit, can_purchase=True
        )
        cls.wh = Warehouse.objects.create(number='S38-W', name='S38仓')

    def setUp(self):
        Inventory.objects.all().delete()
        Batch.objects.all().delete()

    def _request(self):
        return SimpleNamespace(auth=self.user)

    def _reconcile(self, **kwargs):
        res = reconcile_batch_stock(self._request(), **kwargs)
        return res['data']

    def _negative(self, **kwargs):
        res = list_negative_stock(self._request(), **kwargs)
        return res['data']

    def _inv(self, goods=None, qty=Decimal('0')):
        inv, _ = Inventory.objects.get_or_create(
            warehouse=self.wh, goods=goods or self.goods,
            defaults={'total_quantity': qty, 'initial_quantity': 0},
        )
        inv.total_quantity = qty
        inv.has_stock = qty > 0
        inv.save()
        return inv

    def _batch(self, number, qty):
        inv, _ = Inventory.objects.get_or_create(
            warehouse=self.wh, goods=self.goods,
            defaults={'total_quantity': 0, 'initial_quantity': 0},
        )
        batch = Batch.objects.create(
            number=number,
            inventory=inv,
            warehouse=self.wh,
            goods=self.goods,
            total_quantity=Decimal('100'),
            initial_quantity=Decimal('100'),
        )
        # Batch.save 会按 total-quantity_out 重算 remain，测试需绕过以构造任意余量
        Batch.objects.filter(id=batch.id).update(remain_quantity=Decimal(str(qty)))
        batch.refresh_from_db()
        return batch

    # ---------- 批次对账 ----------

    def test_batch_gap_detected(self):
        """批次余量合计少于账面 → 批次缺口。"""
        self._inv(qty=Decimal('50'))
        self._batch('B-1', '30')

        data = self._reconcile(only_diff=True)
        self.assertEqual(len(data['items']), 1)
        row = data['items'][0]
        self.assertEqual(Decimal(row['inventory_quantity']), Decimal('50'))
        self.assertEqual(Decimal(row['batch_quantity']), Decimal('30'))
        self.assertEqual(Decimal(row['diff_quantity']), Decimal('20'))
        self.assertEqual(row['status'], 'gap')
        self.assertEqual(Decimal(data['summary']['gap_total']), Decimal('20'))

    def test_batch_extra_detected(self):
        """批次余量合计多于账面 → 批次多出（负数差异）。"""
        self._inv(qty=Decimal('10'))
        self._batch('B-2', '12')

        data = self._reconcile(only_diff=True)
        row = data['items'][0]
        self.assertEqual(row['status'], 'extra')
        self.assertEqual(Decimal(row['diff_quantity']), Decimal('-2'))
        self.assertEqual(Decimal(data['summary']['extra_total']), Decimal('-2'))

    def test_goods_without_batch_excluded(self):
        """无批次行的商品不进入批次对账（避免把非批次商品报成缺口）。"""
        self._inv(qty=Decimal('40'), goods=self.plain_goods)
        self._inv(qty=Decimal('50'))
        self._batch('B-3', '50')

        data = self._reconcile(only_diff=False)
        numbers = {row['goods_number'] for row in data['items']}
        self.assertIn('S38-G', numbers)
        self.assertNotIn('S38-N', numbers)
        self.assertEqual(data['summary']['total_rows'], 1)

    def test_consistent_batch_has_no_diff(self):
        """批次合计与账面一致 → 无差异行。"""
        self._inv(qty=Decimal('30'))
        self._batch('B-4', '20')
        self._batch('B-5', '10')

        data = self._reconcile(only_diff=True)
        self.assertEqual(data['items'], [])
        self.assertEqual(data['summary']['diff_rows'], 0)

    def test_warehouse_filter(self):
        """仓库过滤生效。"""
        other_wh = Warehouse.objects.create(number='S38-W2', name='S38二仓')
        inv2 = Inventory.objects.create(
            warehouse=other_wh, goods=self.goods, total_quantity=Decimal('99')
        )
        Batch.objects.create(
            number='B-6', inventory=inv2, warehouse=other_wh, goods=self.goods,
            total_quantity=Decimal('99'), remain_quantity=Decimal('1'), initial_quantity=Decimal('99'),
        )
        self._inv(qty=Decimal('10'))
        self._batch('B-7', '5')

        data = self._reconcile(warehouse_id=str(self.wh.id), only_diff=True)
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(data['items'][0]['warehouse_id'], str(self.wh.id))

    # ---------- 负库存 ----------

    def test_negative_inventory_and_batch_listed(self):
        """主库存负数与批次负数分别列出，计数正确。"""
        self._inv(qty=Decimal('-3'))
        self._batch('B-8', '-2')

        data = self._negative()
        self.assertEqual(data['summary']['inventory_count'], 1)
        self.assertEqual(data['summary']['batch_count'], 1)
        self.assertEqual(Decimal(data['inventory'][0]['quantity']), Decimal('-3'))
        self.assertEqual(Decimal(data['batches'][0]['quantity']), Decimal('-2'))

    def test_no_negative_is_empty(self):
        """正常库存 → 两张表都为空。"""
        self._inv(qty=Decimal('5'))
        self._batch('B-9', '5')

        data = self._negative()
        self.assertEqual(data['inventory'], [])
        self.assertEqual(data['batches'], [])
        self.assertEqual(data['summary']['inventory_count'], 0)

    def test_reconcile_read_only(self):
        """两次核对不改库存与批次数据。"""
        self._inv(qty=Decimal('50'))
        self._batch('B-10', '30')

        self._reconcile(only_diff=False)
        self._negative()

        self.assertEqual(
            Inventory.objects.get(warehouse=self.wh, goods=self.goods).total_quantity,
            Decimal('50'),
        )
        self.assertEqual(Batch.objects.get(number='B-10').remain_quantity, Decimal('30'))
