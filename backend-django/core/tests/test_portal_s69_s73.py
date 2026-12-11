# -*- coding: utf-8 -*-
"""S69–S73 供应商门户：账号、RFQ 报价隔离、PO 确认、ASN→入库草稿、进项票。"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from common.business_exceptions import BusinessException
from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.invoice_model import TaxInvoice
from core.erp.portal_model import SupplierAsn
from core.erp.portal_service import (
    accept_asn,
    ack_portal_po,
    create_asn,
    create_portal_account,
    create_portal_invoice,
    get_portal_rfq_detail,
    list_portal_rfqs,
    portal_record_quote,
    submit_asn,
)
from core.erp.purchase_model import PurchaseIn, PurchaseOrder, PurchaseOrderItem
from core.erp.rfq_service import create_rfq, send_rfq
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class PortalS69S73TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = User.objects.create(username='portal_admin', password='secret')
        cls.supplier_a = Supplier.objects.create(
            number='P-SA', name='门户供应商A', is_active=True, coop_status='normal'
        )
        cls.supplier_b = Supplier.objects.create(
            number='P-SB', name='门户供应商B', is_active=True, coop_status='normal'
        )
        cls.warehouse = Warehouse.objects.create(number='P-WH', name='门户仓')
        cls.unit = GoodsUnit.objects.create(name='门户件')
        cls.goods = Goods.objects.create(
            number='P-G', name='门户物料', unit=cls.unit, can_purchase=True
        )
        cls.binding_a = create_portal_account(
            supplier_id=str(cls.supplier_a.id),
            username='portal_a',
            password='secret1',
            name='甲联系人',
            operator=cls.admin,
        )
        cls.binding_b = create_portal_account(
            supplier_id=str(cls.supplier_b.id),
            username='portal_b',
            password='secret2',
            name='乙联系人',
            operator=cls.admin,
        )
        cls.user_a = cls.binding_a.user
        cls.user_b = cls.binding_b.user

    def test_account_user_type_and_unique_binding(self):
        self.assertEqual(self.user_a.user_type, 2)
        self.assertTrue(self.user_a.check_password('secret1'))
        with self.assertRaises(BusinessException):
            create_portal_account(
                supplier_id=str(self.supplier_a.id),
                username='portal_a',
                password='secret9',
            )

    def test_rfq_quote_scoped_and_visible(self):
        rfq = create_rfq(
            name='门户询价',
            lines=[{
                'goods_id': str(self.goods.id),
                'unit_id': str(self.unit.id),
                'quantity': 10,
            }],
            operator=self.admin,
        )
        send_rfq(rfq.id, operator=self.admin)
        line_id = str(rfq.lines.first().id)

        portal_record_quote(
            str(self.supplier_a.id),
            str(rfq.id),
            line_id=line_id,
            price=Decimal('12.5'),
            operator=self.user_a,
        )
        detail_a = get_portal_rfq_detail(str(self.supplier_a.id), str(rfq.id))
        self.assertEqual(Decimal(str(detail_a['lines'][0]['my_quote']['price'])), Decimal('12.5'))

        # B 也可报价，但看不到 A 的报价内容（my_quote 仅本供应商）
        detail_b = get_portal_rfq_detail(str(self.supplier_b.id), str(rfq.id))
        self.assertIsNone(detail_b['lines'][0]['my_quote'])

        ids = {str(r.id) for r in list_portal_rfqs(str(self.supplier_a.id))}
        self.assertIn(str(rfq.id), ids)

    def test_po_ack_and_cross_supplier_denied(self):
        po = PurchaseOrder.objects.create(
            number='P-PO-1',
            supplier=self.supplier_a,
            warehouse=self.warehouse,
            order_date=date(2026, 11, 15),
            status='approved',
            total_amount=Decimal('100'),
        )
        PurchaseOrderItem.objects.create(
            purchase_order=po,
            goods=self.goods,
            unit=self.unit,
            quantity=Decimal('10'),
            price=Decimal('10'),
            total_amount=Decimal('100'),
        )
        ack_portal_po(
            str(self.supplier_a.id),
            str(po.id),
            action='confirmed',
            operator=self.user_a,
        )
        po.refresh_from_db()
        self.assertEqual(po.supplier_ack_status, 'confirmed')
        self.assertIsNotNone(po.supplier_ack_at)

        with self.assertRaises(BusinessException):
            ack_portal_po(
                str(self.supplier_b.id),
                str(po.id),
                action='confirmed',
                operator=self.user_b,
            )

    def test_asn_accept_creates_purchase_in_draft(self):
        po = PurchaseOrder.objects.create(
            number='P-PO-2',
            supplier=self.supplier_a,
            warehouse=self.warehouse,
            order_date=date(2026, 11, 15),
            status='approved',
            total_amount=Decimal('50'),
        )
        item = PurchaseOrderItem.objects.create(
            purchase_order=po,
            goods=self.goods,
            unit=self.unit,
            quantity=Decimal('5'),
            price=Decimal('10'),
            total_amount=Decimal('50'),
        )
        asn = create_asn(
            str(self.supplier_a.id),
            purchase_order_id=str(po.id),
            expected_date=date(2026, 11, 20),
            lines=[{
                'purchase_order_item_id': str(item.id),
                'quantity': Decimal('5'),
            }],
            operator=self.user_a,
        )
        submit_asn(str(self.supplier_a.id), str(asn.id), operator=self.user_a)
        asn = accept_asn(str(asn.id), operator=self.admin)
        self.assertEqual(asn.status, 'accepted')
        self.assertIsNotNone(asn.purchase_in_id)
        pin = PurchaseIn.objects.get(id=asn.purchase_in_id)
        self.assertEqual(pin.status, 'draft')
        self.assertEqual(pin.items.count(), 1)

    def test_portal_invoice_draft_input(self):
        inv = create_portal_invoice(
            str(self.supplier_a.id),
            invoice_no='INV-P-001',
            invoice_date=date(2026, 11, 15),
            amount=Decimal('100'),
            tax_amount=Decimal('13'),
            operator=self.user_a,
        )
        self.assertEqual(inv.direction, 'input')
        self.assertEqual(inv.status, 'draft')
        self.assertEqual(str(inv.supplier_id), str(self.supplier_a.id))
        self.assertTrue(
            TaxInvoice.objects.filter(id=inv.id, supplier=self.supplier_a).exists()
        )
