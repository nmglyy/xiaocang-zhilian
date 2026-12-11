# -*- coding: utf-8 -*-
"""S75 销售订单合并。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.sales_merge_service import merge_sales_orders
from core.erp.sales_model import SalesOrder, SalesOrderItem, SalesOut
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class OmsMergeS75TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='oms_s75_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S75件')
        cls.product = Goods.objects.create(
            number='S75-P', name='S75成品', unit=cls.unit, can_purchase=True
        )
        cls.customer = Client.objects.create(number='S75-C1', name='S75客户')
        cls.warehouse = Warehouse.objects.create(number='S75-W1', name='S75仓')

    def _mk(self, number, qty):
        order = SalesOrder.objects.create(
            number=number,
            client=self.customer,
            warehouse=self.warehouse,
            order_date=date(2026, 11, 15),
            status='approved',
            total_amount=Decimal('10') * qty,
            sys_creator=self.user,
        )
        SalesOrderItem.objects.create(
            sales_order=order,
            goods=self.product,
            unit=self.unit,
            quantity=qty,
            price=Decimal('10'),
            total_amount=Decimal('10') * qty,
            sys_creator=self.user,
        )
        return order

    def test_merge_same_goods_adds_qty(self):
        target = self._mk('S75-T', Decimal('10'))
        src = self._mk('S75-S1', Decimal('5'))
        result = merge_sales_orders(str(target.id), [str(src.id)], operator=self.user)
        target.refresh_from_db()
        src.refresh_from_db()
        self.assertEqual(src.status, 'cancelled')
        self.assertEqual(target.items.filter(is_deleted=False).count(), 1)
        self.assertEqual(target.items.first().quantity, Decimal('15.0000'))
        self.assertEqual(result['merged'][0]['number'], 'S75-S1')

    def test_merge_blocked_when_source_has_out(self):
        target = self._mk('S75-T2', Decimal('10'))
        src = self._mk('S75-S2', Decimal('5'))
        SalesOut.objects.create(
            number='S75-OUT',
            sales_order=src,
            client=src.client,
            warehouse=src.warehouse,
            out_date=date(2026, 11, 15),
            status='approved',
        )
        with self.assertRaises(BusinessException):
            merge_sales_orders(str(target.id), [str(src.id)], operator=self.user)
