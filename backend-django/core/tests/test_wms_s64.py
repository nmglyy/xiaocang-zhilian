# -*- coding: utf-8 -*-
"""S64：波次拣货单导出。

口径（继承 S63）：
- 一行 = 拣货行 × 批次建议（FEFO 顺序展开），非批次商品/无库存批次
  各收一行并给出缺口数量——打印出来就是拣货员的作业单；
- 数字全部先格式化成字符串（csv_response 只吃字符串）；
- 波次零侵入：导出是只读操作，不碰库存与状态。
"""
from datetime import date, timedelta
from decimal import Decimal

from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.sales_model import SalesOut, SalesOutItem
from core.erp.wave_pick_service import create_wave_pick, wave_pick_export_rows
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WavePickExportS64TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s64_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='S64-W', name='S64仓')
        cls.unit = GoodsUnit.objects.create(name='S64件')
        cls.goods_batch = Goods.objects.create(
            number='S64-G1', name='批次商品', unit=cls.unit, enable_batch_control=True
        )
        cls.goods_plain = Goods.objects.create(
            number='S64-G2', name='普通商品', unit=cls.unit
        )
        cls.client_id = Client.objects.create(number='S64-C', name='S64客户').id

    def setUp(self):
        Batch.objects.all().delete()
        SalesOutItem.objects.all().delete()
        SalesOut.objects.all().delete()

    def _sales_out(self, number, lines):
        out = SalesOut.objects.create(
            number=number,
            client_id=self.client_id,
            warehouse=self.warehouse,
            out_date=date.today(),
            status='pending',
            sys_creator=self.user,
        )
        for goods, qty in lines:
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
            production_date=date.today(),
            shelf_life_days=180,
            warning_days=7,
        )
        Batch.objects.filter(pk=b.pk).update(
            expiration_date=date.today() + timedelta(days=days_to_expire)
        )
        b.refresh_from_db()
        return b

    def test_export_expands_batches_in_fefo_order(self):
        """批次按 FEFO 逐行展开：最早到期在先，需求跨批次拆行。"""
        self._batch('B-LATE', 10, days_to_expire=60)
        self._batch('B-EARLY', 4, days_to_expire=20)
        out = self._sales_out('S64-O1', [(self.goods_batch, '7')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id),
            sales_out_ids=[str(out.id)],
        )
        header, rows = wave_pick_export_rows(wave)
        # S80：多了「建议库位」列；未分位时仍按商品编号兜底排序
        self.assertEqual(len(header), 13)
        self.assertIn('建议库位', header)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][7], 'B-EARLY')  # FEFO：早到期在先
        self.assertEqual(rows[0][8], '4')
        self.assertEqual(rows[0][12], '未拣')
        # 建议覆盖全部需求：缺口列为空
        self.assertEqual(rows[0][11], '')
        self.assertEqual(rows[1][7], 'B-LATE')
        self.assertEqual(rows[1][8], '3')

    def test_export_shortfall_row(self):
        """建议覆盖不足时补一行缺口，缺口数量如实展示。"""
        self._batch('B-LOW', 2, days_to_expire=30)
        out = self._sales_out('S64-O1', [(self.goods_batch, '5')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        _, rows = wave_pick_export_rows(wave)
        # 1 行建议（2 个）+ 1 行缺口（3 个）
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0][8], '2')
        self.assertEqual(rows[1][11], '3')

    def test_export_non_batch_goods(self):
        """非批次商品：单行，批次列空，缺口空（无需分配）。"""
        out = self._sales_out('S64-O1', [(self.goods_plain, '5')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        _, rows = wave_pick_export_rows(wave)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][7], '')
        self.assertEqual(rows[0][11], '')

    def test_export_sorted_by_goods_number(self):
        """无库位时多个商品按编号排序（S80 未分位兜底）。"""
        g2 = Goods.objects.create(number='S64-G0', name='靠前商品', unit=self.unit)
        out = self._sales_out('S64-O1', [(self.goods_batch, '1'), (g2, '1')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        _, rows = wave_pick_export_rows(wave)
        self.assertEqual(rows[0][2], '未分位')
        self.assertEqual(rows[0][3], 'S64-G0')

    def test_export_readonly(self):
        """导出后波次状态与实拣不变：只读操作。"""
        self._batch('B-R', 10, days_to_expire=30)
        out = self._sales_out('S64-O1', [(self.goods_batch, '5')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        wave_pick_export_rows(wave)
        wave.refresh_from_db()
        self.assertEqual(wave.status, 'draft')
        self.assertEqual(wave.lines.first().picked_quantity, Decimal('0'))
