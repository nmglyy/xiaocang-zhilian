# -*- coding: utf-8 -*-
"""S82 F1：退货来源行绑定、税票防重、勾稽客商硬阻断。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Client, Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.invoice_model import TaxInvoice
from core.erp.invoice_service import create_invoice, match_invoice
from core.erp.purchase_model import PurchaseIn, PurchaseInItem, PurchaseOrder, PurchaseReturn, PurchaseReturnItem
from core.erp.return_source_service import (
    remaining_purchase_in_item_qty,
    validate_purchase_return_payload,
    validate_sales_return_payload,
)
from core.erp.sales_model import SalesOrder, SalesOrderItem, SalesOut, SalesOutItem, SalesReturn, SalesReturnItem
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S82SourceTrustTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s82_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S82件')
        cls.goods = Goods.objects.create(
            number='S82-G', name='S82商品', unit=cls.unit, can_purchase=True
        )
        cls.customer = Client.objects.create(number='S82-C', name='S82客户')
        cls.supplier = Supplier.objects.create(number='S82-S', name='S82供应商', is_active=True)
        cls.warehouse = Warehouse.objects.create(number='S82-W', name='S82仓')
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.goods,
            total_quantity=100,
            initial_quantity=100,
            has_stock=True,
        )
        cls.out, cls.out_item = cls._mk_out()
        cls.pin, cls.pin_item = cls._mk_pin()

    @classmethod
    def _mk_out(cls):
        order = SalesOrder.objects.create(
            number='S82-SO',
            client=cls.customer,
            warehouse=cls.warehouse,
            order_date=date(2026, 11, 1),
            status='approved',
        )
        so_item = SalesOrderItem.objects.create(
            sales_order=order,
            goods=cls.goods,
            unit=cls.unit,
            quantity=10,
            price=Decimal('10'),
            total_amount=Decimal('100'),
        )
        out = SalesOut.objects.create(
            number='S82-SOUT',
            sales_order=order,
            client=cls.customer,
            warehouse=cls.warehouse,
            out_date=date(2026, 11, 2),
            status='approved',
        )
        item = SalesOutItem.objects.create(
            sales_out=out,
            sales_order_item=so_item,
            goods=cls.goods,
            unit=cls.unit,
            quantity=10,
            price=Decimal('10'),
            total_amount=Decimal('100'),
        )
        return out, item

    @classmethod
    def _mk_pin(cls):
        po = PurchaseOrder.objects.create(
            number='S82-PO',
            supplier=cls.supplier,
            warehouse=cls.warehouse,
            order_date=date(2026, 11, 1),
            status='approved',
        )
        pin = PurchaseIn.objects.create(
            number='S82-PIN',
            purchase_order=po,
            supplier=cls.supplier,
            warehouse=cls.warehouse,
            in_date=date(2026, 11, 2),
            status='approved',
        )
        item = PurchaseInItem.objects.create(
            purchase_in=pin,
            goods=cls.goods,
            unit=cls.unit,
            quantity=10,
            price=Decimal('8'),
            total_amount=Decimal('80'),
        )
        return pin, item

    def test_sales_return_requires_source_line(self):
        with self.assertRaises(BusinessException):
            validate_sales_return_payload(
                sales_out_id=str(self.out.id),
                client_id=str(self.customer.id),
                orphan_allowed=False,
                orphan_reason=None,
                items=[{'goods_id': str(self.goods.id), 'quantity': 1}],
            )

    def test_sales_return_blocks_over_qty(self):
        with self.assertRaises(BusinessException):
            validate_sales_return_payload(
                sales_out_id=str(self.out.id),
                client_id=str(self.customer.id),
                orphan_allowed=False,
                orphan_reason=None,
                items=[{
                    'goods_id': str(self.goods.id),
                    'quantity': 11,
                    'sales_out_item_id': str(self.out_item.id),
                }],
            )

    def test_sales_return_orphan_requires_reason(self):
        with self.assertRaises(BusinessException):
            validate_sales_return_payload(
                sales_out_id=None,
                client_id=str(self.customer.id),
                orphan_allowed=True,
                orphan_reason='',
                items=[{'goods_id': str(self.goods.id), 'quantity': 1}],
            )
        validate_sales_return_payload(
            sales_out_id=None,
            client_id=str(self.customer.id),
            orphan_allowed=True,
            orphan_reason='样品无出库单',
            items=[{'goods_id': str(self.goods.id), 'quantity': 1}],
        )

    def test_purchase_return_remaining_after_active(self):
        ret = PurchaseReturn.objects.create(
            number='S82-PR1',
            purchase_in=self.pin,
            supplier=self.supplier,
            warehouse=self.warehouse,
            return_date=date(2026, 11, 3),
            status='pending',
            total_amount=Decimal('24'),
        )
        PurchaseReturnItem.objects.create(
            purchase_return=ret,
            purchase_in_item=self.pin_item,
            goods=self.goods,
            unit=self.unit,
            quantity=3,
            price=Decimal('8'),
            total_amount=Decimal('24'),
        )
        remain = remaining_purchase_in_item_qty(self.pin_item)
        self.assertEqual(remain, Decimal('7'))
        with self.assertRaises(BusinessException):
            validate_purchase_return_payload(
                purchase_in_id=str(self.pin.id),
                supplier_id=str(self.supplier.id),
                orphan_allowed=False,
                orphan_reason=None,
                items=[{
                    'goods_id': str(self.goods.id),
                    'quantity': 8,
                    'purchase_in_item_id': str(self.pin_item.id),
                }],
            )

    def test_invoice_identity_unique(self):
        create_invoice({
            'direction': 'output',
            'invoice_type': 'normal',
            'invoice_code': '110',
            'invoice_no': 'S82-INV-1',
            'invoice_date': date(2026, 11, 5),
            'buyer_name': 'S82客户',
            'seller_name': '我方',
            'seller_tax_no': 'TAX001',
            'client_id': self.customer.id,
            'sales_out_id': self.out.id,
            'amount': 100,
            'tax_amount': 13,
            'total_amount': 113,
        }, creator=self.user)
        with self.assertRaises(BusinessException):
            create_invoice({
                'direction': 'output',
                'invoice_type': 'normal',
                'invoice_code': '110',
                'invoice_no': 'S82-INV-1',
                'invoice_date': date(2026, 11, 6),
                'buyer_name': 'S82客户',
                'seller_name': '我方',
                'seller_tax_no': 'TAX001',
                'client_id': self.customer.id,
                'sales_out_id': self.out.id,
                'amount': 50,
                'tax_amount': 6.5,
                'total_amount': 56.5,
            }, creator=self.user)

    def test_match_blocks_partner_mismatch(self):
        other = Client.objects.create(number='S82-C2', name='别的客户')
        inv = create_invoice({
            'direction': 'output',
            'invoice_type': 'normal',
            'invoice_code': '110',
            'invoice_no': 'S82-INV-2',
            'invoice_date': date(2026, 11, 5),
            'buyer_name': '别的客户',
            'seller_name': '我方',
            'seller_tax_no': 'TAX002',
            'client_id': other.id,
            'sales_out_id': self.out.id,
            'amount': 100,
            'tax_amount': 0,
            'total_amount': 100,
        }, creator=self.user)
        with self.assertRaises(BusinessException):
            match_invoice(inv)

    def test_red_invoice_requires_original(self):
        blue = create_invoice({
            'direction': 'output',
            'invoice_type': 'normal',
            'invoice_no': 'S82-BLUE',
            'invoice_date': date(2026, 11, 5),
            'buyer_name': 'S82客户',
            'seller_name': '我方',
            'seller_tax_no': 'TAX003',
            'client_id': self.customer.id,
            'sales_out_id': self.out.id,
            'amount': 100,
            'tax_amount': 13,
            'total_amount': 113,
        }, creator=self.user)
        with self.assertRaises(BusinessException):
            create_invoice({
                'direction': 'output',
                'invoice_type': 'normal',
                'invoice_no': 'S82-RED',
                'invoice_date': date(2026, 11, 6),
                'buyer_name': 'S82客户',
                'seller_name': '我方',
                'seller_tax_no': 'TAX003',
                'is_red': True,
                'amount': 100,
                'tax_amount': 13,
                'total_amount': 113,
            }, creator=self.user)
        red = create_invoice({
            'direction': 'output',
            'invoice_type': 'normal',
            'invoice_no': 'S82-RED',
            'invoice_date': date(2026, 11, 6),
            'buyer_name': 'S82客户',
            'seller_name': '我方',
            'seller_tax_no': 'TAX003R',
            'is_red': True,
            'original_invoice_id': blue.id,
            'amount': 100,
            'tax_amount': 13,
            'total_amount': 113,
        }, creator=self.user)
        self.assertTrue(red.is_red)
        self.assertEqual(red.status, 'red')
        self.assertEqual(str(red.original_invoice_id), str(blue.id))
