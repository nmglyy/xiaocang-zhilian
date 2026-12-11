# -*- coding: utf-8 -*-
"""S80：波次拣货按库位编码排序 + 建议库位提示。

口径：
- 库位来自 StockLocationQty 实时存量（仓+商品+库位），与批次无绑定；
- 有库位按 code 升序走货，未分位排最后；
- 导出「建议库位」列；详情 lines 带 locations / primary_location_code。
不做路径优化算法（§9.1 仍保留）。
"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.sales_model import SalesOut, SalesOutItem
from core.erp.wave_pick_service import create_wave_pick, wave_pick_export_rows, wave_pick_out
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WavePickLocationSortS80TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s80_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='S80-W', name='S80仓')
        cls.unit = GoodsUnit.objects.create(name='S80件')
        cls.g_a = Goods.objects.create(number='S80-GA', name='货位靠后商品', unit=cls.unit)
        cls.g_b = Goods.objects.create(number='S80-GB', name='货位靠前商品', unit=cls.unit)
        cls.g_none = Goods.objects.create(number='S80-GZ', name='未分位商品', unit=cls.unit)
        cls.client_id = Client.objects.create(number='S80-C', name='S80客户').id
        cls.loc_b = StorageLocation.objects.create(
            warehouse=cls.warehouse, code='B-02', name='B区02'
        )
        cls.loc_a = StorageLocation.objects.create(
            warehouse=cls.warehouse, code='A-01', name='A区01'
        )

    def setUp(self):
        SalesOutItem.objects.all().delete()
        SalesOut.objects.all().delete()
        StockLocationQty.objects.all().delete()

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

    def _loc_qty(self, goods, location, qty):
        return StockLocationQty.objects.create(
            warehouse=self.warehouse,
            goods=goods,
            location=location,
            quantity=Decimal(str(qty)),
        )

    def test_detail_sorted_by_location_code(self):
        """A-01 在 B-02 前；未分位最后。商品编号本身 GA < GB，但库位优先。"""
        self._loc_qty(self.g_a, self.loc_b, 10)  # B-02
        self._loc_qty(self.g_b, self.loc_a, 10)  # A-01
        out = self._sales_out(
            'S80-O1',
            [(self.g_a, '1'), (self.g_b, '1'), (self.g_none, '1')],
        )
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        data = wave_pick_out(wave)
        self.assertEqual(data['sort_by'], 'location')
        numbers = [l['goods_number'] for l in data['lines']]
        self.assertEqual(numbers, ['S80-GB', 'S80-GA', 'S80-GZ'])
        self.assertEqual(data['lines'][0]['primary_location_code'], 'A-01')
        self.assertEqual(data['lines'][1]['primary_location_code'], 'B-02')
        self.assertIsNone(data['lines'][2]['primary_location_code'])
        self.assertEqual(data['lines'][2]['locations'], [])

    def test_export_location_column_and_order(self):
        self._loc_qty(self.g_a, self.loc_b, 5)
        self._loc_qty(self.g_b, self.loc_a, 5)
        out = self._sales_out('S80-O2', [(self.g_a, '1'), (self.g_b, '1')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        header, rows = wave_pick_export_rows(wave)
        self.assertEqual(header[2], '建议库位')
        self.assertEqual(rows[0][2], 'A-01')
        self.assertEqual(rows[0][3], 'S80-GB')
        self.assertEqual(rows[1][2], 'B-02')
        self.assertEqual(rows[1][3], 'S80-GA')

    def test_multi_location_joined(self):
        """同一商品多个库位：编码按升序拼进建议库位。"""
        self._loc_qty(self.g_a, self.loc_b, 3)
        self._loc_qty(self.g_a, self.loc_a, 7)
        out = self._sales_out('S80-O3', [(self.g_a, '2')])
        wave = create_wave_pick(
            warehouse_id=str(self.warehouse.id), sales_out_ids=[str(out.id)]
        )
        data = wave_pick_out(wave)
        codes = [x['location_code'] for x in data['lines'][0]['locations']]
        self.assertEqual(codes, ['A-01', 'B-02'])
        _, rows = wave_pick_export_rows(wave)
        self.assertEqual(rows[0][2], 'A-01;B-02')
