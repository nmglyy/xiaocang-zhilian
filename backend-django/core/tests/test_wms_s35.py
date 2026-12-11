# -*- coding: utf-8 -*-
"""S35：盘点按库位维度闭环——账面数量默认口径按库位取数，盘亏超库位存量仅预警。

验收口径：指定库位的盘点行，账面数量默认等于该库位存量（而非仓级总库存）；
盘亏使库位存量转负时主流程不阻断（辅助维度预警），主库存仍强校验。
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from core.erp.base_model import Warehouse
from core.erp.common_schema import StatusUpdateSchema
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.outbound_service import apply_inbound_line
from core.erp.stock_operation_api import create_stock_check, update_stock_check_status
from core.erp.stock_operation_model import StockCheckOrder
from core.erp.stock_operation_schema import (
    StockCheckOrderItemSchemaIn,
    StockCheckOrderSchemaIn,
)
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class WmsStockCheckByLocationS35TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='wms_s35_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S35件')
        cls.goods = Goods.objects.create(
            number='S35-G', name='S35商品', unit=cls.unit, can_purchase=True
        )
        cls.wh = Warehouse.objects.create(number='S35-W', name='S35仓')
        cls.loc_a = StorageLocation.objects.create(warehouse=cls.wh, code='A-01')
        cls.loc_b = StorageLocation.objects.create(warehouse=cls.wh, code='B-01')

    def _request(self):
        return SimpleNamespace(auth=self.user)

    def _stock_in(self, qty, location=None, number='S35-IN'):
        apply_inbound_line(
            warehouse_id=self.wh.id,
            goods=self.goods,
            quantity=qty,
            business_type='other_in',
            order_type='other_in',
            order_id=number,
            order_number=number,
            flow_date=None,
            unit_price=Decimal('2.00'),
            location_id=str(location.id) if location else None,
        )

    def _create_check(self, items, number='S35-CHK'):
        return create_stock_check(
            self._request(),
            StockCheckOrderSchemaIn(
                number=number,
                warehouse_id=str(self.wh.id),
                check_date=date(2026, 11, 13),
                items=items,
            ),
        )

    def _item(self, check_qty, location=None, book_quantity=None):
        return StockCheckOrderItemSchemaIn(
            goods_id=str(self.goods.id),
            book_quantity=book_quantity,
            check_quantity=check_qty,
            unit_id=str(self.unit.id),
            price=Decimal('2.00'),
            location_id=str(location.id) if location else None,
        )

    def test_book_quantity_defaults_to_location_balance(self):
        """带库位不传账面数量 → 取该库位存量（A 位 20，B 位 8）。"""
        self._stock_in(20, location=self.loc_a, number='S35-IN-A')
        self._stock_in(8, location=self.loc_b, number='S35-IN-B')

        check = self._create_check([self._item(25, location=self.loc_a)])
        item = check.items.first()
        self.assertEqual(item.book_quantity, Decimal('20'))
        self.assertEqual(item.diff_quantity, Decimal('5'))
        self.assertEqual(item.type, 'profit')

    def test_book_quantity_defaults_to_warehouse_when_no_location(self):
        """不带库位不传账面数量 → 取仓级总库存（20+8）。"""
        self._stock_in(20, location=self.loc_a, number='S35-IN-A2')
        self._stock_in(8, location=self.loc_b, number='S35-IN-B2')

        check = self._create_check([self._item(30)])
        item = check.items.first()
        self.assertEqual(item.book_quantity, Decimal('28'))
        self.assertEqual(item.diff_quantity, Decimal('2'))

    def test_explicit_book_quantity_wins(self):
        """显式传入账面数量 → 尊重传入值（向后兼容）。"""
        self._stock_in(20, location=self.loc_a, number='S35-IN-A3')
        check = self._create_check([self._item(15, location=self.loc_a, book_quantity=20)])
        item = check.items.first()
        self.assertEqual(item.book_quantity, Decimal('20'))
        self.assertEqual(item.diff_quantity, Decimal('-5'))
        self.assertEqual(item.type, 'loss')

    def test_missing_location_row_defaults_to_zero(self):
        """库位无存量行 → 账面数量按 0，实盘即盘盈。"""
        check = self._create_check([self._item(6, location=self.loc_b)])
        item = check.items.first()
        self.assertEqual(item.book_quantity, Decimal('0'))
        self.assertEqual(item.diff_quantity, Decimal('6'))

    def test_loss_beyond_location_balance_only_warns(self):
        """库位存量 5、盘亏 8：主库存充足 → 审核通过；库位负数经豁免开关放行
        （S122 后默认拦截，此处显式开启以保留「库位维度少记不阻断主库存」语义）。"""
        from core.system_config.system_config_service import SystemConfigService as _SCS

        _SCS.set_values('erp_stock', {'allow_negative_location': 'true'})
        _SCS.invalidate('erp_stock')
        self._stock_in(30, location=self.loc_a, number='S35-IN-C')

        check = self._create_check(
            [self._item(22, location=self.loc_a, book_quantity=30)], number='S35-CHK-LOSS'
        )
        # 人为把库位存量调到 5，模拟账实不符（库位维度少记）
        StockLocationQty.objects.filter(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        ).update(quantity=Decimal('5'))

        for status in ('checking', 'checked', 'approved', 'completed'):
            update_stock_check_status(
                self._request(), str(check.id), StatusUpdateSchema(status=status)
            )

        check.refresh_from_db()
        self.assertEqual(check.status, 'completed')
        loc_qty = StockLocationQty.objects.get(
            warehouse=self.wh, goods=self.goods, location=self.loc_a
        )
        self.assertEqual(loc_qty.quantity, Decimal('-3'))
        inv = Inventory.objects.get(warehouse=self.wh, goods=self.goods)
        self.assertEqual(inv.total_quantity, Decimal('22'))
        _SCS.set_values('erp_stock', {'allow_negative_location': 'false'})
        _SCS.invalidate('erp_stock')
