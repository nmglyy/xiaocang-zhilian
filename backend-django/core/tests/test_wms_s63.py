# -*- coding: utf-8 -*-
"""S63：波次拣货。

口径：
- **零侵入**：波次不扣库存。扣库存只发生在销售出库单 approved
  （apply_outbound_line），波次只产出拣货指引与进度——所以本文件
  会反复断言「库存/流水没动」；
- **建波次全有或全无**：与审批队列的部分成功不同，建波次是用户主动
  勾选的结果，混进一张错仓/错状态单就该整批报错；
- **一张出库单同时只在一个活跃波次**：cancelled/completed 不再占用；
- **批次建议按波次口径 FEFO**：跨单需求合并后一次性分配，不许把
  同一批次重复许诺给多张单。
"""
from datetime import date, timedelta
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.sales_model import SalesOut, SalesOutItem
from core.erp.wave_pick_model import WavePick, WavePickLine
from core.erp.wave_pick_service import (
    cancel_wave_pick,
    create_wave_pick,
    get_wave,
    list_wave_picks,
    pick_wave_line,
    release_wave_pick,
    wave_pick_out,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WavePickS63TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s63_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='S63-W', name='S63仓')
        cls.warehouse2 = Warehouse.objects.create(number='S63-W2', name='S63仓2')
        cls.unit = GoodsUnit.objects.create(name='S63件')
        cls.goods_batch = Goods.objects.create(
            number='S63-G1', name='批次商品', unit=cls.unit, enable_batch_control=True
        )
        cls.goods_plain = Goods.objects.create(
            number='S63-G2', name='普通商品', unit=cls.unit
        )

    def setUp(self):
        WavePickLine.objects.all().delete()
        WavePick.objects.all().delete()
        SalesOutItem.objects.all().delete()
        SalesOut.objects.all().delete()
        Batch.objects.all().delete()

    # ---------- 夹具 ----------

    def _sales_out(self, number, warehouse=None, status='pending', lines=None):
        out = SalesOut.objects.create(
            number=number,
            client_id=self._client_id(),
            warehouse=warehouse or self.warehouse,
            out_date=date.today(),
            status=status,
            sys_creator=self.user,
        )
        for goods, qty in lines or [(self.goods_batch, '5')]:
            q = Decimal(qty)
            SalesOutItem.objects.create(
                sales_out=out,
                goods=goods,
                unit=self.unit,
                quantity=q,
                price=Decimal('10'),
                total_amount=q * Decimal('10'),
            )
        return out

    def _client_id(self):
        if not hasattr(self, '_cid'):
            self._cid = Client.objects.create(number='S63-C', name='S63客户').id
        return self._cid

    def _batch(self, number, qty, days_to_expire):
        b = Batch.objects.create(
            number=number,
            warehouse=self.warehouse,
            inventory=Inventory.objects.get_or_create(
                warehouse=self.warehouse,
                goods=self.goods_batch,
                defaults={'has_stock': True},
            )[0],
            goods=self.goods_batch,
            total_quantity=Decimal(str(qty)),
            quantity_out=Decimal('0'),
            unit_cost=Decimal('1'),
            production_date=date.today() - timedelta(days=30),
            shelf_life_days=180,
            warning_days=7,
        )
        Batch.objects.filter(pk=b.pk).update(
            expiration_date=date.today() + timedelta(days=days_to_expire)
        )
        b.refresh_from_db()
        return b

    def _create_wave(self, statuses=('pending',)):
        outs = [
            self._sales_out(f'S63-O{i}', status=s)
            for i, s in enumerate(statuses, 1)
        ]
        return create_wave_pick(
            warehouse_id=str(self.warehouse.id),
            sales_out_ids=[str(o.id) for o in outs],
        )

    # ---------- 创建 ----------

    def test_create_consolidates_goods_across_orders(self):
        """跨单同商品合并成一拣货行：这就是波次存在的意义。"""
        self._sales_out('S63-O1', lines=[(self.goods_batch, '3')])
        self._sales_out('S63-O2', lines=[(self.goods_batch, '4')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id),
            sales_out_ids=[str(o.id) for o in SalesOut.objects.all()],
        )
        self.assertEqual(wave.lines.count(), 1)
        self.assertEqual(wave.lines.first().quantity, Decimal('7'))
        self.assertEqual(wave.order_count, 2)

    def test_create_rejects_mixed_warehouse(self):
        self._sales_out('S63-O1')
        self._sales_out('S63-O2', warehouse=self.warehouse2)
        with self.assertRaises(BusinessException) as ctx:
            create_wave_pick(
                warehouse_id=str(self.warehouse.id),
                sales_out_ids=[str(o.id) for o in SalesOut.objects.all()],
            )
        # 全有或全无：报错后不留残波次
        self.assertFalse(WavePick.objects.exists())
        self.assertIn('不属于该仓库', ctx.exception.message)

    def test_create_rejects_non_eligible_status(self):
        self._sales_out('S63-O1', status='approved')
        self._sales_out('S63-O2', status='completed')
        with self.assertRaises(BusinessException):
            create_wave_pick(
                warehouse_id=str(self.warehouse.id),
                sales_out_ids=[str(o.id) for o in SalesOut.objects.all()],
            )
        self.assertFalse(WavePick.objects.exists())

    def test_create_rejects_if_already_in_active_wave(self):
        out = self._sales_out('S63-O1')
        create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        with self.assertRaises(BusinessException) as ctx:
            create_wave_pick(
                warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
            )
        self.assertIn('已在波次', ctx.exception.message)

    def test_cancelled_wave_frees_orders(self):
        out = self._sales_out('S63-O1')
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        cancel_wave_pick(str(wave.id))
        wave2 = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        self.assertEqual(wave2.orders.count(), 1)

    def test_create_empty_rejected(self):
        with self.assertRaises(BusinessException):
            create_wave_pick(warehouse_id=str(self.warehouse.id), sales_out_ids=[])

    # ---------- 批次建议 ----------

    def test_fefo_suggestions_wave_level(self):
        """波次口径 FEFO：最早到期先拣，跨单需求合并后一次分配。"""
        self._batch('B-EXP-60', 10, days_to_expire=60)
        early = self._batch('B-EXP-20', 10, days_to_expire=20)
        self._sales_out('S63-O1', lines=[(self.goods_batch, '3')])
        self._sales_out('S63-O2', lines=[(self.goods_batch, '4')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id),
            sales_out_ids=[str(o.id) for o in SalesOut.objects.all()],
        )
        data = wave_pick_out(get_wave(str(wave.id)))
        suggestions = data['lines'][0]['batch_suggestions']
        self.assertEqual(suggestions[0]['batch_number'], early.number)
        self.assertEqual(Decimal(suggestions[0]['quantity']), Decimal('7'))
        self.assertEqual(data['lines'][0]['shortfall'], Decimal('0'))

    def test_shortfall_reported_not_hidden(self):
        """库存不够时建议照给，缺口如实展示——审核时兜底。"""
        self._batch('B-LOW', 2, days_to_expire=30)
        out = self._sales_out('S63-O1', lines=[(self.goods_batch, '5')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        data = wave_pick_out(get_wave(str(wave.id)))
        self.assertEqual(data['lines'][0]['allocated_total'], Decimal('2'))
        self.assertEqual(data['lines'][0]['shortfall'], Decimal('3'))

    def test_non_batch_goods_no_suggestions(self):
        out = self._sales_out('S63-O1', lines=[(self.goods_plain, '5')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        data = wave_pick_out(get_wave(str(wave.id)))
        self.assertEqual(data['lines'][0]['batch_suggestions'], [])

    # ---------- 释放与拣货 ----------

    def test_release_and_pick_progress(self):
        self._sales_out('S63-O1', lines=[(self.goods_batch, '5')])
        self._sales_out('S63-O2', lines=[(self.goods_plain, '2')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id),
            sales_out_ids=[str(o.id) for o in SalesOut.objects.all()],
        )
        line1 = wave.lines.get(goods=self.goods_batch)
        with self.assertRaises(BusinessException):
            pick_wave_line(str(line1.id), picked_quantity=5)  # 草稿不能记拣货
        wave = release_wave_pick(str(wave.id))
        self.assertEqual(wave.status, 'released')

        pick_wave_line(str(line1.id), picked_quantity=5)
        data = wave_pick_out(get_wave(str(wave.id)))
        self.assertEqual(data['picked_lines'], 1)
        self.assertEqual(data['status'], 'released')  # 还没拣完

        line2 = WavePickLine.objects.get(wave=wave, goods=self.goods_plain)
        pick_wave_line(str(line2.id), picked_quantity=2)
        # 最后一行拣完自动完结
        self.assertEqual(get_wave(str(wave.id)).status, 'completed')

    def test_pick_rejects_negative(self):
        out = self._sales_out('S63-O1')
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        release_wave_pick(str(wave.id))
        with self.assertRaises(BusinessException):
            pick_wave_line(str(wave.lines.first().id), picked_quantity=-1)

    def test_cancel_rejects_completed(self):
        out = self._sales_out('S63-O1')
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        release_wave_pick(str(wave.id))
        pick_wave_line(str(wave.lines.first().id), picked_quantity=5)
        with self.assertRaises(BusinessException):
            cancel_wave_pick(str(wave.id))

    def test_pick_zero_quantity_allowed_for_short_pick(self):
        """缺货少拣记 0 也是事实：波次只记录，不做库存动作。"""
        out = self._sales_out('S63-O1')
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        release_wave_pick(str(wave.id))
        line = pick_wave_line(str(wave.lines.first().id), picked_quantity=0)
        self.assertTrue(line.picked)
        self.assertEqual(get_wave(str(wave.id)).status, 'completed')

    # ---------- 零侵入断言 ----------

    def test_wave_touches_no_inventory(self):
        """波次全程不碰库存：这是它区别于「批量审核」的立身之本。"""
        self._batch('B-KEEP', 10, days_to_expire=60)
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods_batch)
        before = inv.total_quantity
        out = self._sales_out('S63-O1', lines=[(self.goods_batch, '5')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        release_wave_pick(str(wave.id))
        pick_wave_line(str(wave.lines.first().id), picked_quantity=5)
        inv.refresh_from_db()
        self.assertEqual(inv.total_quantity, before)
        out.refresh_from_db()
        self.assertEqual(out.status, 'pending')

    # ---------- 列表 ----------

    def test_list_filters(self):
        out = self._sales_out('S63-O1')
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        self.assertEqual(len(list_wave_picks(status='draft')), 1)
        self.assertEqual(list_wave_picks(status='released'), [])
        self.assertEqual(len(list_wave_picks(keyword=wave.number)), 1)
        self.assertEqual(list_wave_picks(keyword='不存在'), [])
        self.assertEqual(
            len(list_wave_picks(warehouse_id=str(self.warehouse2.id))), 0
        )
