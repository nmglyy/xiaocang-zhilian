# -*- coding: utf-8 -*-
"""S122b：库位账准权威（审计 #01，方案 A）。

①出库致库位负数默认拦截（豁免开关 erp_stock.allow_negative_location 可放行）；
②库位账 vs 流水聚合对账自检（一致 drifted=0，篡改后 drifted>0）。
"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods
from core.erp.stock_flow_service import (
    StockFlowService,
    reconcile_location_qty,
)
from core.erp.wms_model import StorageLocation, StockLocationQty
from core.system_config.system_config_service import SystemConfigService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class LocationAuthS122TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='loc_s122', password='x')
        cls.warehouse = Warehouse.objects.create(number='W-S122', name='S122仓')
        cls.goods = Goods.objects.create(
            number='S122-G', name='S122商品', sys_creator_id=cls.user.id
        )
        cls.location = StorageLocation.objects.create(
            warehouse=cls.warehouse, code='L-S122', name='S122库位',
            sys_creator_id=cls.user.id,
        )

    def _flow(self, qty, biz='other_in'):
        """qty 为正入库/负出库（create_flow 语义：符号由调用方负责）。"""
        return StockFlowService.create_flow(
            warehouse_id=str(self.warehouse.id),
            goods_id=str(self.goods.id),
            business_type=biz,
            order_type='other',
            order_id='test-s122',
            order_number='T-S122',
            change_quantity=float(qty),
            location_id=str(self.location.id),
        )

    def test_location_negative_blocked(self):
        self._flow(Decimal('10'))
        with self.assertRaises(BusinessException) as ctx:
            self._flow(Decimal('-20'))  # 出库 20 > 库位 10
        self.assertIn('库位库存不足', str(ctx.exception))

    def test_location_exact_out_allowed(self):
        self._flow(Decimal('10'))
        self._flow(Decimal('-10'))  # 恰好清零——放行
        row = StockLocationQty.objects.get(
            warehouse=self.warehouse, goods=self.goods, location=self.location
        )
        self.assertEqual(row.quantity, Decimal('0'))

    def test_location_negative_allowed_with_flag(self):
        self._flow(Decimal('10'))
        SystemConfigService.set_values('erp_stock', {'allow_negative_location': 'true'})
        try:
            SystemConfigService.invalidate('erp_stock')
            self._flow(Decimal('-20'))  # 豁免开关放行
            row = StockLocationQty.objects.get(
                warehouse=self.warehouse, goods=self.goods, location=self.location
            )
            self.assertEqual(row.quantity, Decimal('-10'))
        finally:
            SystemConfigService.set_values('erp_stock', {'allow_negative_location': 'false'})
            SystemConfigService.invalidate('erp_stock')

    def test_reconcile_consistent_then_drift(self):
        self._flow(Decimal('10'))
        self._flow(Decimal('-4'))
        # 账实一致
        res = reconcile_location_qty(str(self.warehouse.id))
        self.assertEqual(res['drifted_count'], 0)
        # 篡改库位账制造漂移
        StockLocationQty.objects.filter(
            warehouse=self.warehouse, goods=self.goods, location=self.location
        ).update(quantity=Decimal('8'))
        res = reconcile_location_qty(str(self.warehouse.id))
        self.assertEqual(res['drifted_count'], 1)
        row = res['rows'][0]
        self.assertEqual(row['book_quantity'], '8.0000')
        self.assertEqual(row['flow_quantity'], '6.0000')
        self.assertEqual(row['diff'], '2.0000')
