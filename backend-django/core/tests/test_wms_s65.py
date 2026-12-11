# -*- coding: utf-8 -*-
"""S65：波次推审核（拣完把成员出库单批量推到 approved）。

口径（继承 S63/S64）：
- **部分成功、逐单回报**：队列里常混着已被别人处理掉的单；
- **每单独立事务**：一单库存不足不连坐；
- **只推 pending**：draft 单业务员还没提交，波次不替他做提交动作；
- 复用 `sales_out_service.transition_sales_out`——与 API 端点同一条
  审核路径（S65 已把副作用从 sales_api 抽出），扣库存/流水/凭证/事件
  只维护一份。
"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.sales_model import SalesOut, SalesOutItem
from core.erp.stock_flow_model import StockFlow
from core.erp.wave_pick_service import (
    create_wave_pick,
    push_wave_orders,
    release_wave_pick,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WavePushS65TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s65_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='S65-W', name='S65仓')
        cls.unit = GoodsUnit.objects.create(name='S65件')
        cls.goods = Goods.objects.create(number='S65-G1', name='商品', unit=cls.unit)
        cls.client_id = Client.objects.create(number='S65-C', name='S65客户').id

    def setUp(self):
        SalesOutItem.objects.all().delete()
        SalesOut.objects.all().delete()
        StockFlow.objects.all().delete()
        Inventory.objects.filter(goods=self.goods).delete()

    # ---------- 夹具 ----------

    def _stock(self, qty):
        Inventory.objects.create(
            warehouse=self.warehouse,
            goods=self.goods,
            initial_quantity=Decimal('0'),
            total_quantity=Decimal(str(qty)),
            has_stock=True,
        )

    def _out(self, number, qty, status='pending'):
        out = SalesOut.objects.create(
            number=number,
            client_id=self.client_id,
            warehouse=self.warehouse,
            out_date=date.today(),
            status=status,
            sys_creator=self.user,
        )
        SalesOutItem.objects.create(
            sales_out=out,
            goods=self.goods,
            unit=self.unit,
            quantity=Decimal(str(qty)),
            price=Decimal('10'),
            total_amount=Decimal(str(qty)) * Decimal('10'),
        )
        return out

    def _wave(self, outs):
        return create_wave_pick(
            warehouse_id=str(self.warehouse.id),
            sales_out_ids=[str(o.id) for o in outs],
        )

    def _result_for(self, result, number):
        return next(r for r in result['results'] if r['number'] == number)

    # ---------- 正常路径 ----------

    def test_push_approves_pending_members_and_deducts_stock(self):
        """推审核走真实扣库存路径：状态+库存+流水三处都到。"""
        self._stock(100)
        o1 = self._out('S65-O1', 6)
        o2 = self._out('S65-O2', 4)
        wave = self._wave([o1, o2])
        release_wave_pick(str(wave.id))

        result = push_wave_orders(str(wave.id), user=self.user)
        self.assertEqual(result['pushed'], 2)
        self.assertEqual(result['failed'], 0)
        o1.refresh_from_db()
        o2.refresh_from_db()
        self.assertEqual(o1.status, 'approved')
        self.assertEqual(o2.status, 'approved')
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('90'))
        self.assertEqual(
            StockFlow.objects.filter(business_type='sales_out').count(), 2
        )

    def test_repush_marks_skipped(self):
        """全推完再推：全部 skipped，不报错、不重复扣库存。"""
        self._stock(100)
        o1 = self._out('S65-O1', 6)
        wave = self._wave([o1])
        release_wave_pick(str(wave.id))
        push_wave_orders(str(wave.id), user=self.user)

        result = push_wave_orders(str(wave.id), user=self.user)
        self.assertEqual(result['skipped'], 1)
        self.assertEqual(result['pushed'], 0)
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('94'))

    # ---------- 部分成功 ----------

    def test_partial_success_on_shortage(self):
        """一单库存不足：它失败待在 pending，其他单照常审核通过。"""
        self._stock(50)
        ok_out = self._out('S65-OK', 20)
        bad_out = self._out('S65-BAD', 999)
        wave = self._wave([ok_out, bad_out])
        release_wave_pick(str(wave.id))

        result = push_wave_orders(str(wave.id), user=self.user)
        self.assertEqual(result['pushed'], 1)
        self.assertEqual(result['failed'], 1)
        ok_out.refresh_from_db()
        bad_out.refresh_from_db()
        self.assertEqual(ok_out.status, 'approved')
        self.assertEqual(bad_out.status, 'pending')
        entry = self._result_for(result, 'S65-BAD')
        self.assertFalse(entry['ok'])
        self.assertIn('库存', entry['message'])

    def test_draft_member_skipped_not_pushed(self):
        """draft 单不替业务员提交：跳过并说明，状态不动。"""
        self._stock(100)
        o1 = self._out('S65-O1', 6, status='draft')
        o2 = self._out('S65-O2', 4)
        wave = self._wave([o1, o2])
        release_wave_pick(str(wave.id))

        result = push_wave_orders(str(wave.id), user=self.user)
        self.assertEqual(result['pushed'], 1)
        self.assertEqual(result['skipped'], 1)
        o1.refresh_from_db()
        self.assertEqual(o1.status, 'draft')
        entry = self._result_for(result, 'S65-O1')
        self.assertEqual(entry['outcome'], 'skipped')

    # ---------- 守卫 ----------

    def test_push_requires_released_wave(self):
        self._stock(100)
        o1 = self._out('S65-O1', 6)
        wave = self._wave([o1])  # draft
        with self.assertRaises(BusinessException):
            push_wave_orders(str(wave.id), user=self.user)
