# -*- coding: utf-8 -*-
"""S83 F2：退货纳入 AR/AP、付款上限扣贷项、认证后退货冲进项税额。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.arap_service import (
    list_open_items,
    partner_summaries,
    purchase_in_open_amount,
    purchase_in_return_credit,
)
from core.erp.base_model import Client, Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.invoice_model import TaxInvoice
from core.erp.ledger_service import SUBJ_VAT_INPUT, SUBJ_VAT_INPUT_PENDING, _purchase_return_input_vat_subject
from core.erp.purchase_model import PurchaseIn, PurchaseInItem, PurchaseOrder, PurchaseReturn
from core.erp.sales_model import SalesOrder, SalesOrderItem, SalesOut, SalesOutItem, SalesReturn
from core.erp.settle_service import validate_payment_writeoff_items, validate_receipt_writeoff_items
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S83ArapReturnsTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s83_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S83件')
        cls.goods = Goods.objects.create(
            number='S83-G', name='S83商品', unit=cls.unit, can_purchase=True
        )
        cls.customer = Client.objects.create(number='S83-C', name='S83客户')
        cls.supplier = Supplier.objects.create(number='S83-S', name='S83供应商', is_active=True)
        cls.warehouse = Warehouse.objects.create(number='S83-W', name='S83仓')
        Inventory.objects.create(
            warehouse=cls.warehouse, goods=cls.goods,
            total_quantity=100, initial_quantity=100, has_stock=True,
        )
        cls.pin = cls._mk_pin()
        cls.out = cls._mk_out()

    @classmethod
    def _mk_pin(cls):
        po = PurchaseOrder.objects.create(
            number='S83-PO', supplier=cls.supplier, warehouse=cls.warehouse,
            order_date=date(2026, 11, 1), status='approved',
        )
        pin = PurchaseIn.objects.create(
            number='S83-PIN', purchase_order=po, supplier=cls.supplier,
            warehouse=cls.warehouse, in_date=date(2026, 11, 2),
            status='approved', total_amount=Decimal('100'), paid_amount=Decimal('0'),
        )
        PurchaseInItem.objects.create(
            purchase_in=pin, goods=cls.goods, unit=cls.unit,
            quantity=10, price=Decimal('10'), total_amount=Decimal('100'),
        )
        return pin

    @classmethod
    def _mk_out(cls):
        order = SalesOrder.objects.create(
            number='S83-SO', client=cls.customer, warehouse=cls.warehouse,
            order_date=date(2026, 11, 1), status='approved',
        )
        so_item = SalesOrderItem.objects.create(
            sales_order=order, goods=cls.goods, unit=cls.unit,
            quantity=10, price=Decimal('20'), total_amount=Decimal('200'),
        )
        out = SalesOut.objects.create(
            number='S83-SOUT', sales_order=order, client=cls.customer,
            warehouse=cls.warehouse, out_date=date(2026, 11, 2),
            status='approved', total_amount=Decimal('200'), received_amount=Decimal('0'),
        )
        SalesOutItem.objects.create(
            sales_out=out, sales_order_item=so_item, goods=cls.goods,
            unit=cls.unit, quantity=10, price=Decimal('20'), total_amount=Decimal('200'),
        )
        return out

    def test_purchase_in_open_deducts_return_credit(self):
        PurchaseReturn.objects.create(
            number='S83-PR1', purchase_in=self.pin, supplier=self.supplier,
            warehouse=self.warehouse, return_date=date(2026, 11, 3),
            status='approved', total_amount=Decimal('30'), refund_amount=Decimal('0'),
        )
        self.assertEqual(purchase_in_return_credit(str(self.pin.id)), Decimal('30'))
        self.assertEqual(purchase_in_open_amount(self.pin), Decimal('70'))

    def test_payment_blocked_over_net_open(self):
        PurchaseReturn.objects.create(
            number='S83-PR2', purchase_in=self.pin, supplier=self.supplier,
            warehouse=self.warehouse, return_date=date(2026, 11, 3),
            status='approved', total_amount=Decimal('40'), refund_amount=Decimal('0'),
        )
        with self.assertRaises(BusinessException):
            validate_payment_writeoff_items([{
                'settle_type': 'purchase_in',
                'purchase_in_id': str(self.pin.id),
                'amount': Decimal('80'),
            }])
        validate_payment_writeoff_items([{
            'settle_type': 'purchase_in',
            'purchase_in_id': str(self.pin.id),
            'amount': Decimal('60'),
        }])

    def test_partner_summary_includes_return_credit(self):
        PurchaseReturn.objects.create(
            number='S83-PR3', purchase_in=self.pin, supplier=self.supplier,
            warehouse=self.warehouse, return_date=date(2026, 11, 3),
            status='approved', total_amount=Decimal('25'), refund_amount=Decimal('0'),
        )
        rows = partner_summaries(direction='payable', partner_id=str(self.supplier.id))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['return_credit_amount'], Decimal('25'))
        self.assertEqual(rows[0]['document_open_amount'], Decimal('75'))
        self.assertEqual(rows[0]['arrears_amount'], Decimal('75'))

    def test_sales_return_reduces_open_items(self):
        SalesReturn.objects.create(
            number='S83-SR1', sales_out=self.out, client=self.customer,
            warehouse=self.warehouse, return_date=date(2026, 11, 3),
            status='approved', total_amount=Decimal('50'), refund_amount=Decimal('0'),
        )
        items = list_open_items(direction='receivable', client_id=str(self.customer.id), include_advance=False)
        outs = [r for r in items if r['item_type'] == 'sales_out']
        self.assertEqual(len(outs), 1)
        self.assertEqual(outs[0]['open_amount'], Decimal('150'))
        with self.assertRaises(BusinessException):
            validate_receipt_writeoff_items([{
                'settle_type': 'sales_out',
                'sales_out_id': str(self.out.id),
                'amount': Decimal('180'),
            }])

    def test_vat_subject_switches_after_certify(self):
        ret = PurchaseReturn(
            number='S83-PR4', purchase_in=self.pin, supplier=self.supplier,
            warehouse=self.warehouse, return_date=date(2026, 11, 4),
            status='approved', total_amount=Decimal('10'),
        )
        # unsaved with id link
        ret.purchase_in_id = self.pin.id
        subj = _purchase_return_input_vat_subject(ret)
        self.assertEqual(subj.code, SUBJ_VAT_INPUT_PENDING)

        TaxInvoice.objects.create(
            number='S83-INV', direction='input', invoice_type='special',
            invoice_no='S83N1', invoice_date=date(2026, 11, 2),
            buyer_name='我方', seller_name='S83供应商', seller_tax_no='T83',
            supplier=self.supplier, purchase_in=self.pin,
            status='certified', amount=Decimal('100'), tax_amount=Decimal('13'),
            total_amount=Decimal('113'),
        )
        subj2 = _purchase_return_input_vat_subject(ret)
        self.assertEqual(subj2.code, SUBJ_VAT_INPUT)
