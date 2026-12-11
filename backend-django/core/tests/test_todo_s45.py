# -*- coding: utf-8 -*-
"""S45：待办中心「就地办理」—— 明细抽屉数据 + ECN 直接完成。

验收口径：
- 每个待办项都能下钻出明细行，列名与数值和各域口径一致；
- 只有 ECN 事项声明 `complete` 动作（库存/账款不能就地改动，必须走业务单据）；
- 明细被 limit 截断时 `truncated=True`，`total` 仍是全量；
- 未知 key 抛业务异常而不是 500。
"""
from datetime import date, timedelta
from decimal import Decimal

from common.business_exceptions import BusinessException
from django.utils import timezone

from core.erp.base_model import Client, Warehouse
from core.erp.ecn_exec_service import update_ecn_exec_item
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.sales_model import SalesOut
from core.erp.todo_center_service import todo_detail
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase

TODAY = date.today()


class TodoDetailS45TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S45件')
        cls.goods = Goods.objects.create(
            number='S45-G',
            name='S45商品',
            unit=cls.unit,
            can_purchase=True,
            enable_inventory_warning=True,
            inventory_lower_limit=Decimal('10'),
            inventory_upper_limit=Decimal('100'),
        )
        cls.wh = Warehouse.objects.create(number='S45-W', name='S45仓')
        cls.loc = StorageLocation.objects.create(
            warehouse=cls.wh, code='S45-A1', name='S45A区'
        )
        cls.erp_client = Client.objects.create(number='S45-C', name='S45客户')

    def setUp(self):
        Inventory.objects.all().delete()
        Batch.objects.all().delete()
        StockLocationQty.objects.all().delete()
        SalesOut.objects.all().delete()
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()

    # ---------- 构造 ----------

    def _inv(self, qty):
        return Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal(str(qty))
        )

    def _batch(self, number, qty, expiration=None):
        """Batch.save() 会用 total_quantity-quantity_out 覆盖 remain_quantity，
        所以先建再 update，才能造出负剩余这种异常数据。"""
        inv, _ = Inventory.objects.get_or_create(
            warehouse=self.wh, goods=self.goods
        )
        batch = Batch.objects.create(
            number=number,
            inventory=inv,
            warehouse=self.wh,
            goods=self.goods,
            total_quantity=Decimal('100'),
            initial_quantity=Decimal('100'),
            expiration_date=expiration,
        )
        Batch.objects.filter(id=batch.id).update(remain_quantity=Decimal(str(qty)))
        batch.refresh_from_db()
        return batch

    def _loc_qty(self, qty):
        return StockLocationQty.objects.create(
            warehouse=self.wh,
            goods=self.goods,
            location=self.loc,
            quantity=Decimal(str(qty)),
        )

    def _sales_out(self, days_ago, amount):
        return SalesOut.objects.create(
            number=f'SO45-{days_ago}',
            client=self.erp_client,
            warehouse=self.wh,
            out_date=TODAY - timedelta(days=days_ago),
            total_amount=Decimal(str(amount)),
            received_amount=Decimal('0'),
            status='approved',
        )

    def _ecn(self, number='S45-E1'):
        return EcnOrder.objects.create(
            number=number, stage='ecn', product=self.goods, status='posted', reason='S45'
        )

    def _ecn_item(self, ecn, title='事项', age_days=0, status='pending'):
        item = EcnExecItem.objects.create(
            ecn=ecn, category='manual', title=title, status=status
        )
        if age_days:
            EcnExecItem.objects.filter(id=item.id).update(
                sys_create_datetime=timezone.now() - timedelta(days=age_days)
            )
        return item

    # ---------- 库存明细 ----------

    def test_shortage_detail(self):
        self._inv(5)
        data = todo_detail('shortage')
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['columns'], ['商品', '仓库', '当前库存', '下限'])
        self.assertEqual(data['rows'][0]['cells'][0], 'S45-G / S45商品')
        self.assertEqual(data['rows'][0]['cells'][2], '5.00')
        self.assertEqual(data['rows'][0]['cells'][3], '10.00')
        self.assertEqual(data['actions'], [])

    def test_negative_stock_detail_covers_both_sources(self):
        self._inv(-3)
        self._batch('S45-B1', -2)
        data = todo_detail('negative_stock')
        sources = [r['cells'][3] for r in data['rows']]
        self.assertEqual(len(data['rows']), 2)
        self.assertTrue(any(s == '主库存' for s in sources))
        self.assertTrue(any(s.startswith('批次') for s in sources))

    def test_expiring_detail(self):
        self._batch('S45-B2', 5, expiration=TODAY + timedelta(days=3))
        data = todo_detail('expiring')
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['rows'][0]['cells'][5], '3 天')

    def test_stale_detail_shows_idle_days(self):
        batch = self._batch('S45-B3', 8)
        Batch.objects.filter(id=batch.id).update(
            create_time=timezone.now() - timedelta(days=120)
        )
        data = todo_detail('stale')
        self.assertEqual(data['total'], 1)
        self.assertGreaterEqual(int(data['rows'][0]['cells'][4].split()[0]), 90)

    # ---------- 财务明细 ----------

    def test_finance_detail_lists_partners(self):
        self._sales_out(40, '300')
        data = todo_detail('ar_overdue', overdue_days=30)
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['columns'], ['客商', '逾期金额', '单据数', '最长账龄'])
        self.assertIn('S45客户', data['rows'][0]['cells'][0])
        self.assertEqual(data['rows'][0]['cells'][1], '300.00')
        self.assertEqual(data['rows'][0]['cells'][3], '40 天')

    # ---------- ECN 明细与就地完成 ----------

    def test_ecn_detail_declares_complete_action(self):
        ecn = self._ecn()
        self._ecn_item(ecn, '改工单')
        self._ecn_item(ecn, '已完成的', status='done')

        data = todo_detail('ecn_pending')
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['actions'], ['complete'])
        self.assertEqual(data['rows'][0]['cells'][0], ecn.number)
        self.assertEqual(data['rows'][0]['cells'][2], '改工单')

    def test_ecn_stale_filters_by_days(self):
        ecn = self._ecn()
        self._ecn_item(ecn, '新事项', age_days=1)
        self._ecn_item(ecn, '老事项', age_days=20)

        self.assertEqual(todo_detail('ecn_stale', stale_days=7)['total'], 1)
        self.assertEqual(todo_detail('ecn_stale', stale_days=30)['total'], 0)

    def test_complete_action_closes_item(self):
        """点「完成」后该项必须从明细里消失——否则就地办理是假的。"""
        ecn = self._ecn()
        item = self._ecn_item(ecn, '待办事项')
        self.assertEqual(todo_detail('ecn_pending')['total'], 1)

        update_ecn_exec_item(item, status='done', remark='S45 就地完成', handler='tester')

        data = todo_detail('ecn_pending')
        self.assertEqual(data['total'], 0)
        self.assertEqual(data['rows'], [])

    # ---------- 对账明细 ----------

    def test_reconcile_detail_shows_diff(self):
        self._inv(50)
        self._loc_qty(20)
        data = todo_detail('location_diff')
        self.assertEqual(data['total'], 1)
        self.assertEqual(data['rows'][0]['cells'][2], '50.00')
        self.assertEqual(data['rows'][0]['cells'][3], '30.00')

    # ---------- 边界 ----------

    def test_truncated_flag(self):
        # Inventory 对 (仓库, 商品) 唯一，必须建三个商品才能造出三行
        for i in range(3):
            goods = Goods.objects.create(
                number=f'S45-NEG{i}', name=f'S45负库存{i}', unit=self.unit
            )
            Inventory.objects.create(
                warehouse=self.wh, goods=goods, total_quantity=Decimal('-1')
            )
        data = todo_detail('negative_stock', limit=1)
        self.assertEqual(data['total'], 3)
        self.assertEqual(len(data['rows']), 1)
        self.assertTrue(data['truncated'])

    def test_unknown_key_rejected(self):
        with self.assertRaises(BusinessException):
            todo_detail('not_a_key')
