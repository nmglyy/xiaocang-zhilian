# -*- coding: utf-8 -*-
"""S34 二期：单据行库位透传（其他入库/其他出库/盘点）到流水与库位存量。

验收口径：出入库可指定库位；库存可按库位汇总查询（S34 一期覆盖 API），
二期补齐各单据行 → create_flow 的库位链路。
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from core.erp.base_model import Warehouse
from core.erp.common_schema import StatusUpdateSchema
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.other_out_service import apply_other_out_status_change
from core.erp.outbound_service import apply_inbound_line
from core.erp.stock_flow_model import StockFlow
from core.erp.stock_operation_api import (
    create_other_in,
    update_other_in_status,
    update_stock_check_status,
)
from core.erp.stock_operation_model import (
    OtherOut,
    OtherOutItem,
    StockCheckOrder,
    StockCheckOrderItem,
)
from core.erp.stock_operation_schema import OtherInItemSchemaIn, OtherInSchemaIn
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WmsLineLocationS34bTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wms_s34b_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S34b件')
        cls.goods = Goods.objects.create(
            number='S34B-G', name='S34B商品', unit=cls.unit, can_purchase=True
        )
        cls.wh = Warehouse.objects.create(number='S34B-W', name='S34B仓')
        cls.loc_a = StorageLocation.objects.create(warehouse=cls.wh, code='A-01')
        cls.loc_b = StorageLocation.objects.create(warehouse=cls.wh, code='B-01')
        Inventory.objects.create(
            warehouse=cls.wh, goods=cls.goods, total_quantity=0, initial_quantity=0
        )

    def _request(self, user=None):
        return SimpleNamespace(auth=user or self.user)

    def test_other_in_api_persists_location_on_item_and_flow(self):
        """其他入库单：行带库位 → 行落库 → 审核 → 流水带库位 + 库位存量累加。"""
        data = OtherInSchemaIn(
            number='S34B-IN-1',
            warehouse_id=str(self.wh.id),
            type='other',
            in_date=date(2026, 11, 13),
            items=[
                OtherInItemSchemaIn(
                    goods_id=str(self.goods.id),
                    quantity=40,
                    unit_id=str(self.unit.id),
                    price=Decimal('3.00'),
                    location_id=str(self.loc_a.id),
                )
            ],
        )
        order = create_other_in(self._request(), data)
        item = order.items.first()
        self.assertEqual(str(item.location_id), str(self.loc_a.id))

        for status in ('pending', 'approved', 'completed'):
            update_other_in_status(
                self._request(), str(order.id), StatusUpdateSchema(status=status)
            )

        flow = StockFlow.objects.filter(order_number='S34B-IN-1').first()
        self.assertIsNotNone(flow)
        self.assertEqual(str(flow.location_id), str(self.loc_a.id))
        qty = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        )
        self.assertEqual(qty.quantity, Decimal('40'))

    def test_other_out_service_passes_location_id(self):
        """其他出库：服务层 location_id 透传到流水与库位存量扣减。"""
        apply_inbound_line(
            warehouse_id=self.wh.id,
            goods=self.goods,
            quantity=50,
            business_type='other_in',
            order_type='other_in',
            order_id='s34b-pre',
            order_number='S34B-PRE',
            flow_date=None,
            unit_price=Decimal('3.00'),
            location_id=str(self.loc_a.id),
        )

        out = OtherOut.objects.create(
            number='S34B-OUT-1',
            warehouse=self.wh,
            type='other',
            out_date=date(2026, 11, 13),
            status='draft',
        )
        OtherOutItem.objects.create(
            other_out=out,
            goods=self.goods,
            quantity=Decimal('20'),
            unit=self.unit,
            price=Decimal('3.00'),
            location=self.loc_a,
        )
        out.refresh_from_db()
        apply_other_out_status_change(out, 'pending', modifier=self.user)
        apply_other_out_status_change(out, 'approved', modifier=self.user)

        flow = StockFlow.objects.filter(order_number='S34B-OUT-1').first()
        self.assertIsNotNone(flow)
        self.assertEqual(str(flow.location_id), str(self.loc_a.id))
        qty = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        )
        self.assertEqual(qty.quantity, Decimal('30'))

    def test_stock_check_item_location_syncs_on_complete(self):
        """盘点：行带库位 → 完成审核盘盈写流水带库位、库位存量同步。"""
        check = StockCheckOrder.objects.create(
            number='S34B-CHK-1',
            warehouse=self.wh,
            check_date=date(2026, 11, 13),
            status='checked',
            handler=str(self.user.id),
        )
        StockCheckOrderItem.objects.create(
            stock_check_order=check,
            goods=self.goods,
            batch=None,
            book_quantity=Decimal('0'),
            check_quantity=Decimal('12'),
            diff_quantity=Decimal('12'),
            type='profit',
            unit=self.unit,
            price=Decimal('3.00'),
            amount=Decimal('36.00'),
            location=self.loc_b,
        )

        update_stock_check_status(
            self._request(), str(check.id), StatusUpdateSchema(status='approved')
        )
        update_stock_check_status(
            self._request(), str(check.id), StatusUpdateSchema(status='completed')
        )

        flow = StockFlow.objects.filter(order_number='S34B-CHK-1').first()
        self.assertIsNotNone(flow)
        self.assertEqual(str(flow.location_id), str(self.loc_b.id))
        qty = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_b
        )
        self.assertEqual(qty.quantity, Decimal('12'))
        inv = Inventory.objects.get(warehouse=self.wh, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('12'))

    def test_line_without_location_still_works(self):
        """不带库位的单据行：行为与二期前完全一致，不产生库位存量行。"""
        apply_inbound_line(
            warehouse_id=self.wh.id,
            goods=self.goods,
            quantity=7,
            business_type='other_in',
            order_type='other_in',
            order_id='s34b-noloc',
            order_number='S34B-NOLOC',
            flow_date=None,
            unit_price=Decimal('3.00'),
        )
        flow = StockFlow.objects.filter(order_number='S34B-NOLOC').first()
        self.assertIsNone(flow.location_id)
        self.assertFalse(
            StockLocationQty.objects.filter(warehouse=self.wh, goods=self.goods).exists()
        )
        inv = Inventory.objects.get(warehouse=self.wh, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('7'))
