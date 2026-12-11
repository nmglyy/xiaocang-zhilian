# -*- coding: utf-8 -*-
"""S84 F3：收付/退款写银行日记账；close_period 强制增强检查。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Account, Client, Supplier, Warehouse
from core.erp.finance_model import Payment, Receipt, ReturnRefund
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_gap import enhanced_period_checks
from core.erp.ledger_model import BankStatementLine, JournalEntry
from core.erp.ledger_service import (
    close_period,
    ensure_default_subjects,
    ensure_year_periods,
    get_or_create_period,
    sync_payment_voucher,
    sync_receipt_voucher,
)
from core.erp.purchase_model import PurchaseReturn
from core.erp.refund_service import change_refund_status
from core.erp.sales_model import SalesReturn
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S84CashCloseTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s84_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.bank = Account.objects.create(
            number='S84-BANK',
            name='S84银行',
            type='bank_account',
            balance_amount=Decimal('50000'),
            initial_balance_amount=Decimal('50000'),
            has_balance=True,
        )
        cls.cash = Account.objects.create(
            number='S84-CASH',
            name='S84现金',
            type='cash',
            balance_amount=Decimal('5000'),
            initial_balance_amount=Decimal('5000'),
            has_balance=True,
        )
        cls.customer = Client.objects.create(number='S84-C', name='S84客户')
        cls.supplier = Supplier.objects.create(number='S84-S', name='S84供应商', is_active=True)
        cls.warehouse = Warehouse.objects.create(number='S84-W', name='S84仓')

    def test_receipt_completed_creates_unique_bank_journal(self):
        receipt = Receipt.objects.create(
            number='S84-REC-1',
            client=self.customer,
            account=self.bank,
            receipt_date=date(2026, 11, 10),
            total_amount=Decimal('200.00'),
            status='approved',
        )
        sync_receipt_voucher(receipt, 'approved', 'completed')
        journals = JournalEntry.objects.filter(
            source_type='receipt', source_id=str(receipt.id), is_deleted=False
        )
        self.assertEqual(journals.count(), 1)
        j = journals.get()
        self.assertEqual(j.journal_type, 'bank')
        self.assertEqual(j.direction, 'in')
        self.assertEqual(j.amount, Decimal('200.00'))
        self.assertEqual(j.counterparty, 'S84客户')
        self.assertTrue(j.voucher_id)

        sync_receipt_voucher(receipt, 'completed', 'completed')
        self.assertEqual(
            JournalEntry.objects.filter(
                source_type='receipt', source_id=str(receipt.id), is_deleted=False
            ).count(),
            1,
        )

        sync_receipt_voucher(receipt, 'completed', 'cancelled')
        self.assertFalse(
            JournalEntry.objects.filter(
                source_type='receipt', source_id=str(receipt.id), is_deleted=False
            ).exists()
        )

    def test_payment_and_refund_journals(self):
        payment = Payment.objects.create(
            number='S84-PAY-1',
            supplier=self.supplier,
            account=self.bank,
            payment_date=date(2026, 11, 11),
            total_amount=Decimal('150.00'),
            status='approved',
        )
        sync_payment_voucher(payment, 'approved', 'completed')
        pj = JournalEntry.objects.get(
            source_type='payment', source_id=str(payment.id), is_deleted=False
        )
        self.assertEqual(pj.direction, 'out')
        self.assertEqual(pj.amount, Decimal('150.00'))

        sales_return = SalesReturn.objects.create(
            number='S84-SRET',
            client=self.customer,
            warehouse=self.warehouse,
            return_date=date(2026, 11, 12),
            total_amount=Decimal('80.00'),
            refund_amount=Decimal('0'),
            status='approved',
            orphan_allowed=True,
            orphan_reason='S84测试无来源',
        )
        refund = ReturnRefund.objects.create(
            number='S84-RFD-C',
            refund_type='customer',
            sales_return=sales_return,
            account=self.bank,
            refund_date=date(2026, 11, 13),
            amount=Decimal('50.00'),
            status='draft',
        )
        change_refund_status(refund, 'completed', operator=self.user)
        rj = JournalEntry.objects.get(
            source_type='return_refund', source_id=str(refund.id), is_deleted=False
        )
        self.assertEqual(rj.direction, 'out')
        self.assertEqual(rj.amount, Decimal('50.00'))

        purchase_return = PurchaseReturn.objects.create(
            number='S84-PRET',
            supplier=self.supplier,
            warehouse=self.warehouse,
            return_date=date(2026, 11, 12),
            total_amount=Decimal('60.00'),
            refund_amount=Decimal('0'),
            status='approved',
            orphan_allowed=True,
            orphan_reason='S84测试无来源',
        )
        s_refund = ReturnRefund.objects.create(
            number='S84-RFD-S',
            refund_type='supplier',
            purchase_return=purchase_return,
            account=self.cash,
            refund_date=date(2026, 11, 14),
            amount=Decimal('40.00'),
            status='draft',
        )
        change_refund_status(s_refund, 'completed', operator=self.user)
        sj = JournalEntry.objects.get(
            source_type='return_refund', source_id=str(s_refund.id), is_deleted=False
        )
        self.assertEqual(sj.journal_type, 'cash')
        self.assertEqual(sj.direction, 'in')

        change_refund_status(refund, 'cancelled', operator=self.user)
        self.assertFalse(
            JournalEntry.objects.filter(
                source_type='return_refund', source_id=str(refund.id), is_deleted=False
            ).exists()
        )

    def test_close_period_blocks_unmatched_bank_statement(self):
        ensure_year_periods(2026, book=self.book)
        period = get_or_create_period(2026, 5, book=self.book)
        period.pl_closed = True
        period.save(update_fields=['pl_closed', 'sys_update_datetime'])

        BankStatementLine.objects.create(
            book=self.book,
            entry_date=date(2026, 5, 8),
            direction='in',
            amount=Decimal('100.00'),
            summary='未勾对流水',
            bank_account_name='S84银行',
            is_matched=False,
        )
        checks = {c['code']: c for c in enhanced_period_checks(self.book, 2026, 5)}
        self.assertEqual(checks['bank_unmatched']['level'], 'error')
        # 仅有银行未达账时调节表仍可平衡；阻断靠 bank_unmatched
        self.assertEqual(checks['bank_recon_diff']['level'], 'ok')

        with self.assertRaises(BusinessException) as ctx:
            close_period(2026, 5, book=self.book, require_pl_closed=False, operator='s84')
        self.assertIn('未勾对', str(ctx.exception))

    def test_close_period_ok_without_bank_statements(self):
        ensure_year_periods(2026, book=self.book)
        period = get_or_create_period(2026, 6, book=self.book)
        period.pl_closed = True
        period.save(update_fields=['pl_closed', 'sys_update_datetime'])
        closed = close_period(2026, 6, book=self.book, require_pl_closed=False, operator='s84')
        self.assertEqual(closed.status, 'closed')
