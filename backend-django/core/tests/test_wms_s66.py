# -*- coding: utf-8 -*-
"""S66：出库单联动波次（列表/详情显示波次归属）+ 索引漂移清理配套。

口径：
- 归属 = 最近一个**未取消**的波次。cancelled 的不算——单据被释放后
  可能进了别的波次，显示旧波次只会误导；
- 列表用 Subquery 一次 SQL 注入，不逐行查询（N+1 会拖垮审核页）。
"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.sales_model import SalesOut, SalesOutItem
from core.erp.wave_pick_service import (
    annotate_wave_number,
    cancel_wave_pick,
    create_wave_pick,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WaveLinkS66TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s66_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='S66-W', name='S66仓')
        cls.unit = GoodsUnit.objects.create(name='S66件')
        cls.goods = Goods.objects.create(number='S66-G1', name='商品', unit=cls.unit)
        cls.client_id = Client.objects.create(number='S66-C', name='S66客户').id

    def setUp(self):
        SalesOutItem.objects.all().delete()
        SalesOut.objects.all().delete()

    def _out(self, number):
        out = SalesOut.objects.create(
            number=number,
            client_id=self.client_id,
            warehouse=self.warehouse,
            out_date=date.today(),
            status='pending',
            sys_creator=self.user,
        )
        SalesOutItem.objects.create(
            sales_out=out,
            goods=self.goods,
            unit=self.unit,
            quantity=Decimal('1'),
            price=Decimal('10'),
            total_amount=Decimal('10'),
        )
        return out

    def _wave_for(self, out):
        return create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )

    def _wave_number_of(self, out):
        row = annotate_wave_number(SalesOut.objects.filter(pk=out.pk)).first()
        return row.wave_number

    def test_active_wave_shown(self):
        out = self._out('S66-O1')
        wave = self._wave_for(out)
        self.assertEqual(self._wave_number_of(out), wave.number)

    def test_cancelled_wave_not_shown(self):
        """取消的波次不算归属：单据回到待分配状态。"""
        out = self._out('S66-O1')
        wave = self._wave_for(out)
        cancel_wave_pick(str(wave.id))
        self.assertIsNone(self._wave_number_of(out))

    def test_latest_wave_wins(self):
        """先后进两个波次（第一个取消后）：显示最近的那个。"""
        out = self._out('S66-O1')
        w1 = self._wave_for(out)
        cancel_wave_pick(str(w1.id))
        w2 = self._wave_for(out)
        self.assertEqual(self._wave_number_of(out), w2.number)

    def test_no_wave_is_none(self):
        out = self._out('S66-O1')
        self.assertIsNone(self._wave_number_of(out))
