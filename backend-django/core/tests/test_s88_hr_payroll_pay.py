# -*- coding: utf-8 -*-
"""S88：薪酬发放 → 借2211/贷银行 + 日记账。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Account
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import JournalEntry, Voucher
from core.erp.ledger_service import ensure_default_subjects
from core.hr.employee_model import Employee
from core.hr.payroll_service import post_payroll_accrual, save_payroll_draft
from core.hr.payment_service import (
    create_payroll_payment,
    post_payroll_payment,
    remaining_payable,
    void_payroll_payment,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S88HrPayrollPayTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s88_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.emp = Employee.objects.create(
            code='S88-E01', name='发放员', status='active', hourly_rate=Decimal('100')
        )
        cls.account = Account.objects.create(
            number='S88-BANK',
            name='薪酬发放账户',
            type='bank_account',
            balance_amount=Decimal('100000'),
            has_balance=True,
            is_active=True,
        )
        accrual = save_payroll_draft(
            year=2026,
            month=4,
            lines=[{'employee_id': str(cls.emp.id), 'amount': Decimal('8000')}],
            creator=cls.user,
        )
        cls.accrual = post_payroll_accrual(accrual, operator=cls.user)

    def test_pay_creates_voucher_and_journal(self):
        pay = create_payroll_payment(
            accrual_id=str(self.accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('5000'),
            pay_date=date(2026, 4, 28),
            creator=self.user,
            auto_post=True,
        )
        self.assertEqual(pay.status, 'posted')
        self.assertTrue(pay.voucher_id)
        v = Voucher.objects.get(id=pay.voucher_id)
        self.assertEqual(v.source_type, 'hr_payroll_pay')
        self.assertEqual(v.status, 'posted')
        codes = set(v.entries.values_list('subject__code', flat=True))
        self.assertIn('2211', codes)
        self.assertIn('1002', codes)
        je = JournalEntry.objects.filter(
            source_type='hr_payroll_pay', source_id=str(pay.id), is_deleted=False
        ).first()
        self.assertIsNotNone(je)
        self.assertEqual(je.direction, 'out')
        self.assertEqual(je.amount, Decimal('5000.00'))
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance_amount, Decimal('95000.00'))

    def test_partial_then_overpay_blocked(self):
        create_payroll_payment(
            accrual_id=str(self.accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('6000'),
            pay_date=date(2026, 4, 20),
            auto_post=True,
            creator=self.user,
        )
        self.assertEqual(remaining_payable(self.accrual), Decimal('2000.00'))
        with self.assertRaises(BusinessException):
            create_payroll_payment(
                accrual_id=str(self.accrual.id),
                account_id=str(self.account.id),
                amount=Decimal('3000'),
                pay_date=date(2026, 4, 21),
                creator=self.user,
            )

    def test_void_restores_balance_and_journal(self):
        pay = create_payroll_payment(
            accrual_id=str(self.accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('1000'),
            pay_date=date(2026, 4, 15),
            auto_post=True,
            creator=self.user,
        )
        before = Account.objects.get(id=self.account.id).balance_amount
        void_payroll_payment(pay, operator=self.user)
        pay.refresh_from_db()
        self.assertEqual(pay.status, 'void')
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance_amount, before + Decimal('1000.00'))
        self.assertFalse(
            JournalEntry.objects.filter(
                source_type='hr_payroll_pay', source_id=str(pay.id), is_deleted=False
            ).exists()
        )
        self.assertFalse(
            Voucher.objects.filter(
                source_type='hr_payroll_pay', source_id=str(pay.id), status='posted'
            ).exists()
        )

    def test_draft_only_accrual_blocked(self):
        from core.hr.payroll_service import save_payroll_draft as draft

        d = draft(
            year=2026,
            month=5,
            lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('100')}],
        )
        with self.assertRaises(BusinessException):
            create_payroll_payment(
                accrual_id=str(d.id),
                account_id=str(self.account.id),
                amount=Decimal('100'),
                creator=self.user,
            )

    def test_source_choice(self):
        self.assertIn('hr_payroll_pay', dict(Voucher.SOURCE_CHOICES))
