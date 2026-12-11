# -*- coding: utf-8 -*-
"""S34 WMS 库位：出入库可指定库位；库存可按库位汇总查询；不指定库位行为等价。

验收口径（roadmap §8 S34）：出入库可指定库位；库存可按库位汇总查询。
"""
from datetime import date, datetime
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.outbound_service import apply_inbound_line, apply_outbound_line
from core.erp.stock_flow_model import StockFlow
from core.erp.stock_flow_service import StockFlowService, _upsert_location_qty
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.system_config.system_config_service import SystemConfigService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WmsLocationS34TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wms_s34_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S34件')
        cls.goods = Goods.objects.create(
            number='S34-G', name='S34商品', unit=cls.unit, can_purchase=True
        )
        cls.wh = Warehouse.objects.create(number='S34-W', name='S34仓')
        cls.loc_a = StorageLocation.objects.create(
            warehouse=cls.wh, code='A-01', location_type='storage'
        )
        cls.loc_b = StorageLocation.objects.create(
            warehouse=cls.wh, code='B-01', location_type='picking'
        )
        Inventory.objects.create(
            warehouse=cls.wh, goods=cls.goods, total_quantity=0, initial_quantity=0
        )

    def _flow_in(self, qty, location=None):
        return apply_inbound_line(
            warehouse_id=self.wh.id,
            goods=self.goods,
            quantity=qty,
            business_type='other_in',
            order_type='other_in',
            order_id='s34-in-1',
            order_number='S34-IN-1',
            flow_date=datetime(2026, 11, 12, 10),
            unit_price=Decimal('5.00'),
            location_id=str(location.id) if location else None,
        )

    def test_inbound_with_location_updates_location_qty(self):
        self._flow_in(100, location=self.loc_a)
        self._flow_in(30, location=self.loc_b)
        q_a = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        )
        q_b = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_b
        )
        self.assertEqual(q_a.quantity, Decimal('100'))
        self.assertEqual(q_b.quantity, Decimal('30'))
        # 主库存不受库位影响：130 = 100 + 30
        inv = Inventory.objects.get(warehouse=self.wh, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('130'))

    def test_outbound_with_location_deducts_location_qty(self):
        self._flow_in(80, location=self.loc_a)
        apply_outbound_line(
            warehouse_id=self.wh.id,
            goods=self.goods,
            quantity=30,
            business_type='other_out',
            order_type='other_out',
            order_id='s34-out-1',
            order_number='S34-OUT-1',
            flow_date=datetime(2026, 11, 12, 11),
            price=Decimal('5.00'),
            use_cost_as_price=False,
            location_id=str(self.loc_a.id),
        )
        q_a = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        )
        self.assertEqual(q_a.quantity, Decimal('50'))
        inv = Inventory.objects.get(warehouse=self.wh, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('50'))
        flow = StockFlow.objects.filter(order_number='S34-OUT-1').first()
        self.assertEqual(str(flow.location_id), str(self.loc_a.id))

    def test_flow_without_location_is_equivalent(self):
        """不指定库位：行为等价，不产生库位存量行。"""
        self._flow_in(20)
        inv = Inventory.objects.get(warehouse=self.wh, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('20'))
        self.assertFalse(
            StockLocationQty.objects.filter(warehouse=self.wh, goods=self.goods).exists()
        )

    def test_location_negative_blocked_then_allowed_with_flag(self):
        """S122/审计#01：库位负数默认拦截；豁免开关开启后放行（预警语义）。"""
        from common.business_exceptions import BusinessException
        from core.system_config.system_config_service import SystemConfigService as _SCS

        self._flow_in(10, location=self.loc_a)
        with self.assertRaises(BusinessException):
            _upsert_location_qty(self.wh.id, self.goods.id, self.loc_a.id, Decimal('-15'))
        _SCS.set_values('erp_stock', {'allow_negative_location': 'true'})
        try:
            _SCS.invalidate('erp_stock')
            _upsert_location_qty(self.wh.id, self.goods.id, self.loc_a.id, Decimal('-15'))
            q = StockLocationQty.objects.get(
                warehouse=self.wh, goods=self.goods, location=self.loc_a
            )
            self.assertEqual(q.quantity, Decimal('-5'))
        finally:
            _SCS.set_values('erp_stock', {'allow_negative_location': 'false'})
            _SCS.invalidate('erp_stock')

    def test_location_code_unique_per_warehouse(self):
        from django.db import IntegrityError, transaction

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StorageLocation.objects.create(warehouse=self.wh, code='A-01')

    def test_transfer_locations_recorded_on_flows(self):
        """调拨场景：from_location 扣、to_location 加（经 create_flow 直测）。

        S122：先给 from 库位入库，保证出库不触发负数拦截。
        """
        StockFlowService.create_flow(
            warehouse_id=self.wh.id,
            goods_id=str(self.goods.id),
            business_type='other_in',
            order_type='other',
            order_id='s34-tf-seed',
            order_number='S34-TF-SEED',
            change_quantity=5,
            flow_date=datetime(2026, 11, 12, 11),
            location_id=str(self.loc_a.id),
        )
        StockFlowService.create_flow(
            warehouse_id=self.wh.id,
            goods_id=str(self.goods.id),
            business_type='transfer_out',
            order_type='transfer_order',
            order_id='s34-tf',
            order_number='S34-TF-1',
            change_quantity=-5,
            flow_date=datetime(2026, 11, 12, 12),
            location_id=str(self.loc_a.id),
        )
        StockFlowService.create_flow(
            warehouse_id=self.wh.id,
            goods_id=str(self.goods.id),
            business_type='transfer_in',
            order_type='transfer_order',
            order_id='s34-tf',
            order_number='S34-TF-1',
            change_quantity=5,
            flow_date=datetime(2026, 11, 12, 12),
            location_id=str(self.loc_b.id),
        )
        self.assertEqual(
            StockLocationQty.objects.get(
                warehouse=self.wh, goods=self.goods, location=self.loc_a
            ).quantity,
            Decimal('0'),
        )
        self.assertEqual(
            StockLocationQty.objects.get(
                warehouse=self.wh, goods=self.goods, location=self.loc_b
            ).quantity,
            Decimal('5'),
        )
