# -*- coding: utf-8 -*-
"""S121c：端到端单据链路时间线（审计 #06，方案 A）。

从销售订单出发：订单 → 出库 → 退货/发票/收款 → 凭证（Voucher.source_*）。
从中间单据（出库单）出发也能回溯上游订单（双向 BFS）。
"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Client, Supplier, Warehouse
from core.erp.doc_chain_service import build_doc_chain
from core.erp.base_model import Account
from core.erp.finance_model import Receipt, ReceiptItem
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import Voucher
from core.erp.invoice_model import TaxInvoice
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class DocChainS121TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='chain_s121', password='x')
        cls.warehouse = Warehouse.objects.create(number='W-S121C', name='S121仓C')
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S121链路客户', sys_creator_id=cls.user.id
        )
        cls.supplier = Supplier.objects.create(
            number=Supplier.get_number(), name='S121链路供应商', sys_creator_id=cls.user.id
        )
        cls.order = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=cls.customer,
            warehouse=cls.warehouse, order_date=date.today(),
            total_amount=Decimal('1000'), status='completed',
            sys_creator_id=cls.user.id,
        )
        cls.out1 = SalesOut.objects.create(
            number=f'SO-S121C-{SalesOut.objects.count() + 1}',
            sales_order=cls.order, client=cls.customer,
            warehouse=cls.warehouse, out_date=date.today(),
            total_amount=Decimal('600'), received_amount=Decimal('0'),
            status='completed', sys_creator_id=cls.user.id,
        )
        cls.out2 = SalesOut.objects.create(
            number=f'SO-S121C-{SalesOut.objects.count() + 1}',
            sales_order=cls.order, client=cls.customer,
            warehouse=cls.warehouse, out_date=date.today(),
            total_amount=Decimal('400'), received_amount=Decimal('0'),
            status='completed', sys_creator_id=cls.user.id,
        )
        cls.ret = SalesReturn.objects.create(
            number=f'SR-S121C-1', sales_out=cls.out1, client=cls.customer,
            warehouse=cls.warehouse, return_date=date.today(),
            total_amount=Decimal('100'), refund_amount=Decimal('0'),
            status='approved', sys_creator_id=cls.user.id,
        )
        cls.inv = TaxInvoice.objects.create(
            invoice_no='INV-S121C-1',
            direction='output', invoice_type='normal',
            sales_out=cls.out2,
            invoice_date=date.today(),
            buyer_name='买方', seller_name='卖方',
            amount=Decimal('400'), tax_amount=Decimal('52'),
            total_amount=Decimal('452'),
            status='draft', sys_creator_id=cls.user.id,
        )
        cls.account = Account.objects.create(
            number='A-S121C', name='S121账户', type='bank_account',
            balance_amount=Decimal('1000'), initial_balance_amount=Decimal('1000'),
            has_balance=True, sys_creator_id=cls.user.id,
        )
        cls.receipt = Receipt.objects.create(
            number='REC-S121C-1', client=cls.customer,
            account=cls.account, receipt_date=date.today(),
            total_amount=Decimal('600'), status='completed',
            sys_creator_id=cls.user.id,
        )
        ReceiptItem.objects.create(
            receipt=cls.receipt, sales_out=cls.out1,
            amount=Decimal('600'),
        )
        cls.voucher = Voucher.objects.create(
            book=ensure_default_book(), number='V-S121C-1',
            voucher_word='记', voucher_date=date.today(),
            summary='S121 出库凭证', status='posted',
            source_type='sales_out', source_id=str(cls.out1.id),
            source_number=cls.out1.number,
            sys_creator_id=cls.user.id,
        )

    def test_chain_from_sales_order_full_downstream(self):
        result = build_doc_chain('sales_order', str(self.order.id))
        types = {n['node_type'] for n in result['nodes']}
        self.assertIn('sales_order', types)
        self.assertIn('sales_out', types)
        self.assertIn('sales_return', types)
        self.assertIn('tax_invoice', types)
        self.assertIn('receipt', types)
        self.assertIn('voucher', types)
        # 出库两张都在
        out_nodes = [n for n in result['nodes'] if n['node_type'] == 'sales_out']
        self.assertEqual(len(out_nodes), 2)
        # 边连通：订单 → 每张出库；凭证挂在 out1 下
        order_key = f'sales_order:{self.order.id}'
        targets = {b for a, b in result['edges'] if a == order_key}
        self.assertIn(f'sales_out:{self.out1.id}', targets)
        self.assertIn(f'sales_out:{self.out2.id}', targets)
        out1_targets = {b for a, b in result['edges'] if a == f'sales_out:{self.out1.id}'}
        self.assertIn(f'voucher:{self.voucher.id}', out1_targets)

    def test_chain_from_middle_doc_traces_upstream(self):
        """从出库单出发 → 上游订单 + 下游退货/凭证都可见；
        经订单回溯 out2 及其发票也在全链中（边 out2→发票）。"""
        result = build_doc_chain('sales_out', str(self.out1.id))
        types = {n['node_type'] for n in result['nodes']}
        self.assertIn('sales_order', types)
        self.assertIn('sales_return', types)
        self.assertIn('voucher', types)
        edge_pairs = {tuple(e) for e in result['edges']}
        self.assertIn((f'sales_out:{self.out2.id}', f'tax_invoice:{self.inv.id}'), edge_pairs)

    def test_chain_rejects_unknown_type_and_missing_doc(self):
        from common.business_exceptions import BusinessException

        with self.assertRaises(BusinessException):
            build_doc_chain('alien_type', str(self.order.id))
        with self.assertRaises(BusinessException):
            build_doc_chain('sales_order', '00000000-0000-0000-0000-000000000000')

    def test_chain_nodes_have_display_fields(self):
        result = build_doc_chain('sales_order', str(self.order.id))
        n = next(n for n in result['nodes'] if n['node_type'] == 'sales_order')
        self.assertEqual(n['label'], '销售订单')
        self.assertEqual(n['number'], self.order.number)
        self.assertEqual(n['amount'], '1000.00')
        self.assertTrue(n['date'])
        self.assertTrue(n['status'])
