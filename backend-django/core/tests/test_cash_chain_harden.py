# -*- coding: utf-8 -*-
"""现金链加固：订单已收回写、退货退款分录、收付款项目继承、收入确认强制合同。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Account, Client, Supplier, Warehouse
from core.erp.finance_api import _inherit_settlement_dimensions
from core.erp.finance_model import Receipt, ReceiptItem, ReturnRefund
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject, Voucher, VoucherEntry
from core.erp.ledger_service import SUBJ_AP, SUBJ_AR, SUBJ_BANK, ensure_default_subjects, get_subject
from core.erp.project_model import BusinessProject, ProjectRevenueConfirm, ProjectSalesContract
from core.erp.purchase_model import PurchaseReturn
from core.erp.refund_service import change_refund_status
from core.erp.revenue_confirm_service import post_revenue_confirm
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn
from core.erp.settle_service import sync_receipt_writeoff_by_status
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class CashChainHardenTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='cash_chain_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.account = Account.objects.create(
            number='CC-ACC',
            name='现金链银行',
            type='bank_account',
            balance_amount=Decimal('10000.00'),
            initial_balance_amount=Decimal('10000.00'),
            has_balance=True,
        )
        cls.customer = Client.objects.create(number='CC-C1', name='现金链客户')
        cls.supplier = Supplier.objects.create(number='CC-S1', name='现金链供应商')
        cls.warehouse = Warehouse.objects.create(number='CC-W1', name='现金链仓')
        cls.ap = AccountingProject.objects.create(book=cls.book, code='CC-AP1', name='现金链项目')
        cls.ap2 = AccountingProject.objects.create(book=cls.book, code='CC-AP2', name='现金链项目二')

    def test_receipt_writeoff_refreshes_sales_order_received_amount(self):
        order = SalesOrder.objects.create(
            number='CC-SO-1',
            client=self.customer,
            warehouse=self.warehouse,
            order_date=date(2026, 4, 1),
            total_amount=Decimal('500.00'),
            received_amount=Decimal('0'),
            status='approved',
            project_id=str(self.ap.id),
            project_name=self.ap.name,
        )
        sales_out = SalesOut.objects.create(
            number='CC-SOUT-1',
            sales_order=order,
            client=self.customer,
            warehouse=self.warehouse,
            out_date=date(2026, 4, 2),
            total_amount=Decimal('500.00'),
            received_amount=Decimal('0'),
            status='completed',
            project_id=str(self.ap.id),
            project_name=self.ap.name,
        )
        receipt = Receipt.objects.create(
            number='CC-REC-1',
            client=self.customer,
            account=self.account,
            handler=str(self.user.id),
            receipt_date=date(2026, 4, 3),
            total_amount=Decimal('200.00'),
            status='approved',
        )
        ReceiptItem.objects.create(
            receipt=receipt,
            sales_order=order,
            sales_out=sales_out,
            settle_type='sales_out',
            amount=Decimal('200.00'),
        )

        sync_receipt_writeoff_by_status(receipt, 'approved', 'completed')
        sales_out.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(sales_out.received_amount, Decimal('200.00'))
        self.assertEqual(order.received_amount, Decimal('200.00'))

        sync_receipt_writeoff_by_status(receipt, 'completed', 'cancelled')
        sales_out.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(sales_out.received_amount, Decimal('0.00'))
        self.assertEqual(order.received_amount, Decimal('0.00'))

    def test_customer_return_refund_posts_ar_debit_and_caps_total(self):
        sales_return = SalesReturn.objects.create(
            number='CC-SRET-1',
            client=self.customer,
            warehouse=self.warehouse,
            return_date=date(2026, 4, 4),
            total_amount=Decimal('100.00'),
            refund_amount=Decimal('0'),
            status='approved',
            project_id=str(self.ap.id),
            project_name=self.ap.name,
        )
        refund = ReturnRefund.objects.create(
            number='CC-RFD-1',
            refund_type='customer',
            sales_return=sales_return,
            account=self.account,
            refund_date=date(2026, 4, 5),
            amount=Decimal('60.00'),
            status='draft',
        )
        change_refund_status(refund, 'completed', operator=self.user)
        refund.refresh_from_db()
        sales_return.refresh_from_db()
        self.assertEqual(refund.status, 'completed')
        self.assertEqual(sales_return.refund_amount, Decimal('60.00'))

        voucher = Voucher.objects.get(id=refund.voucher_id)
        entries = list(VoucherEntry.objects.filter(voucher=voucher))
        ar = get_subject(SUBJ_AR, book=self.book)
        bank = get_subject(SUBJ_BANK, book=self.book)
        debit_ar = next(e for e in entries if e.subject_id == ar.id and e.debit_amount > 0)
        credit_bank = next(e for e in entries if e.subject_id == bank.id and e.credit_amount > 0)
        self.assertEqual(debit_ar.debit_amount, Decimal('60.00'))
        self.assertEqual(credit_bank.credit_amount, Decimal('60.00'))
        self.assertEqual(str(debit_ar.aux_customer_id), str(self.customer.id))
        self.assertEqual(str(debit_ar.aux_project_id), str(self.ap.id))

        over = ReturnRefund.objects.create(
            number='CC-RFD-2',
            refund_type='customer',
            sales_return=sales_return,
            account=self.account,
            refund_date=date(2026, 4, 6),
            amount=Decimal('50.00'),
            status='draft',
        )
        with self.assertRaises(BusinessException):
            change_refund_status(over, 'completed', operator=self.user)

        change_refund_status(refund, 'cancelled', operator=self.user)
        refund.refresh_from_db()
        sales_return.refresh_from_db()
        self.assertEqual(refund.status, 'cancelled')
        self.assertEqual(sales_return.refund_amount, Decimal('0.00'))

    def test_supplier_return_refund_posts_ap_credit(self):
        purchase_return = PurchaseReturn.objects.create(
            number='CC-PRET-1',
            supplier=self.supplier,
            warehouse=self.warehouse,
            return_date=date(2026, 4, 4),
            total_amount=Decimal('80.00'),
            refund_amount=Decimal('0'),
            status='approved',
            project_id=str(self.ap.id),
            project_name=self.ap.name,
        )
        refund = ReturnRefund.objects.create(
            number='CC-RFD-S1',
            refund_type='supplier',
            purchase_return=purchase_return,
            account=self.account,
            refund_date=date(2026, 4, 5),
            amount=Decimal('80.00'),
            status='draft',
        )
        change_refund_status(refund, 'completed', operator=self.user)
        refund.refresh_from_db()
        purchase_return.refresh_from_db()
        self.assertEqual(purchase_return.refund_amount, Decimal('80.00'))

        voucher = Voucher.objects.get(id=refund.voucher_id)
        entries = list(VoucherEntry.objects.filter(voucher=voucher))
        ap = get_subject(SUBJ_AP, book=self.book)
        bank = get_subject(SUBJ_BANK, book=self.book)
        debit_bank = next(e for e in entries if e.subject_id == bank.id and e.debit_amount > 0)
        credit_ap = next(e for e in entries if e.subject_id == ap.id and e.credit_amount > 0)
        self.assertEqual(debit_bank.debit_amount, Decimal('80.00'))
        self.assertEqual(credit_ap.credit_amount, Decimal('80.00'))
        self.assertEqual(str(credit_ap.aux_supplier_id), str(self.supplier.id))

    def test_inherit_settlement_dimensions_from_sales_out(self):
        order = SalesOrder.objects.create(
            number='CC-SO-INH',
            client=self.customer,
            warehouse=self.warehouse,
            order_date=date(2026, 4, 1),
            total_amount=Decimal('100.00'),
            status='approved',
            project_id=str(self.ap.id),
            project_name=self.ap.name,
        )
        sales_out = SalesOut.objects.create(
            number='CC-SOUT-INH',
            sales_order=order,
            client=self.customer,
            warehouse=self.warehouse,
            out_date=date(2026, 4, 2),
            total_amount=Decimal('100.00'),
            status='completed',
            project_id=str(self.ap.id),
            project_name=self.ap.name,
        )
        header = _inherit_settlement_dimensions(
            {},
            [{'sales_out_id': str(sales_out.id), 'amount': Decimal('100')}],
            is_receipt=True,
        )
        self.assertEqual(str(header['project_id']), str(self.ap.id))
        self.assertEqual(header['project_name'], self.ap.name)

        other = SalesOut.objects.create(
            number='CC-SOUT-INH2',
            client=self.customer,
            warehouse=self.warehouse,
            out_date=date(2026, 4, 2),
            total_amount=Decimal('50.00'),
            status='completed',
            project_id=str(self.ap2.id),
            project_name=self.ap2.name,
        )
        with self.assertRaises(BusinessException) as ctx:
            _inherit_settlement_dimensions(
                {},
                [
                    {'sales_out_id': str(sales_out.id), 'amount': Decimal('50')},
                    {'sales_out_id': str(other.id), 'amount': Decimal('50')},
                ],
                is_receipt=True,
            )
        self.assertIn('多个项目', str(ctx.exception))


class RevenueConfirmContractRequiredTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='rev_confirm_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.customer = Client.objects.create(number='RC-C1', name='收入确认客户')
        cls.ap = AccountingProject.objects.create(book=cls.book, code='RC-AP', name='收入确认项目')
        cls.project = BusinessProject.objects.create(
            book=cls.book,
            code='RC-BP',
            name='收入确认业务项目',
            accounting_project=cls.ap,
            client=cls.customer,
            status='active',
        )
        cls.contract = ProjectSalesContract.objects.create(
            project=cls.project,
            number='RC-CT-1',
            name='履约合同',
            client=cls.customer,
            amount=Decimal('1000.00'),
            status='active',
        )

    def test_create_without_contract_rejected(self):
        from types import SimpleNamespace
        from unittest.mock import patch

        from core.erp.project_api import create_revenue_confirm
        from core.erp.project_schema import ProjectRevenueConfirmSchemaIn

        request = SimpleNamespace(auth=self.user)
        with patch('core.erp.project_api._get_project', return_value=self.project), patch(
            'core.erp.project_api.book_from_request', return_value=self.book
        ):
            with self.assertRaises(BusinessException) as ctx:
                create_revenue_confirm(
                    request,
                    str(self.project.id),
                    ProjectRevenueConfirmSchemaIn(
                        method='manual',
                        confirm_date=date(2026, 4, 10),
                        amount=Decimal('100'),
                        auto_post=False,
                    ),
                )
        self.assertIn('合同', str(ctx.exception))

    def test_create_with_contract_and_post(self):
        from core.erp.project_api import create_revenue_confirm
        from core.erp.project_schema import ProjectRevenueConfirmSchemaIn
        from types import SimpleNamespace
        from unittest.mock import patch

        request = SimpleNamespace(auth=self.user)

        # bypass heavy ACL path used by _get_project
        with patch('core.erp.project_api._get_project', return_value=self.project), patch(
            'core.erp.project_api.assert_project_perm'
        ), patch('core.erp.project_api.book_from_request', return_value=self.book):
            row = create_revenue_confirm(
                request,
                str(self.project.id),
                ProjectRevenueConfirmSchemaIn(
                    method='manual',
                    contract_id=str(self.contract.id),
                    confirm_date=date(2026, 4, 10),
                    amount=Decimal('100'),
                    auto_post=True,
                ),
            )
        row.refresh_from_db()
        self.assertEqual(row.status, 'posted')
        self.assertEqual(str(row.contract_id), str(self.contract.id))
        self.assertEqual(row.amount, Decimal('100.00'))

    def test_post_draft_without_contract_rejected(self):
        row = ProjectRevenueConfirm.objects.create(
            project=self.project,
            method='manual',
            confirm_date=date(2026, 4, 11),
            amount=Decimal('50'),
            status='draft',
        )
        with self.assertRaises(BusinessException) as ctx:
            post_revenue_confirm(row, operator=self.user)
        self.assertIn('合同', str(ctx.exception))
