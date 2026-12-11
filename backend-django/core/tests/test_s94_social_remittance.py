# -*- coding: utf-8 -*-
"""S94：社保/公积金缴纳清缴 → 借2211/贷银行 + 日记账。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Account
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import JournalEntry, Voucher
from core.erp.ledger_service import ensure_default_subjects
from core.hr.employee_model import Employee
from core.hr.payroll_service import post_payroll_accrual, save_payroll_draft
from core.hr.payment_service import create_payroll_payment
from core.hr.remittance_service import (
    create_social_remittance,
    remaining_remittance,
    remittance_base,
    void_social_remittance,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S94SocialRemittanceTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s94_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.emp = Employee.objects.create(
            code='S94-E01', name='清缴员', status='active', hourly_rate=Decimal('100')
        )
        cls.account = Account.objects.create(
            number='S94-BANK',
            name='社保缴纳账户',
            type='bank_account',
            balance_amount=Decimal('100000'),
            has_balance=True,
            is_active=True,
        )
        accrual = save_payroll_draft(
            year=2026,
            month=5,
            lines=[
                {
                    'employee_id': str(cls.emp.id),
                    'amount': Decimal('10000'),
                    'social_personal': Decimal('800'),
                    'housing_personal': Decimal('500'),
                    'social_company': Decimal('2000'),
                    'housing_company': Decimal('500'),
                }
            ],
            creator=cls.user,
        )
        cls.accrual = post_payroll_accrual(accrual, operator=cls.user)

    def test_remittance_base_is_si_hf_total(self):
        # 单位 2500 + 个人 1300 = 3800
        self.assertEqual(remittance_base(self.accrual), Decimal('3800.00'))
        self.assertEqual(remaining_remittance(self.accrual), Decimal('3800.00'))

    def test_remit_creates_voucher_and_journal(self):
        remit = create_social_remittance(
            accrual_id=str(self.accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('3800'),
            remit_date=date(2026, 5, 20),
            creator=self.user,
            auto_post=True,
        )
        self.assertEqual(remit.status, 'posted')
        self.assertTrue(remit.voucher_id)
        v = Voucher.objects.get(id=remit.voucher_id)
        self.assertEqual(v.source_type, 'hr_social_remit')
        self.assertEqual(v.total_debit, Decimal('3800.00'))
        codes = set(v.entries.values_list('subject__code', flat=True))
        self.assertIn('2211', codes)
        self.assertIn('1002', codes)
        je = JournalEntry.objects.filter(
            source_type='hr_social_remit', source_id=str(remit.id), is_deleted=False
        ).first()
        self.assertIsNotNone(je)
        self.assertEqual(je.direction, 'out')
        self.assertEqual(je.amount, Decimal('3800.00'))
        self.account.refresh_from_db()
        self.assertEqual(self.account.balance_amount, Decimal('96200.00'))
        self.assertEqual(remaining_remittance(self.accrual), Decimal('0.00'))

    def test_over_remit_blocked_and_void_restores(self):
        create_social_remittance(
            accrual_id=str(self.accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('2000'),
            remit_date=date(2026, 5, 15),
            auto_post=True,
            creator=self.user,
        )
        self.assertEqual(remaining_remittance(self.accrual), Decimal('1800.00'))
        with self.assertRaises(BusinessException):
            create_social_remittance(
                accrual_id=str(self.accrual.id),
                account_id=str(self.account.id),
                amount=Decimal('2000'),
                remit_date=date(2026, 5, 16),
                creator=self.user,
            )
        remit = create_social_remittance(
            accrual_id=str(self.accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('1800'),
            remit_date=date(2026, 5, 17),
            auto_post=True,
            creator=self.user,
        )
        void_social_remittance(remit, operator=self.user)
        self.assertEqual(remaining_remittance(self.accrual), Decimal('1800.00'))

    def test_independent_of_net_pay(self):
        """发放实发与清缴互不影响各自余额。"""
        create_payroll_payment(
            accrual_id=str(self.accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('8700'),
            pay_date=date(2026, 5, 28),
            auto_post=True,
            creator=self.user,
        )
        self.assertEqual(remaining_remittance(self.accrual), Decimal('3800.00'))

    def test_zero_si_hf_blocked(self):
        accrual = save_payroll_draft(
            year=2026,
            month=6,
            lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('3000')}],
            creator=self.user,
        )
        posted = post_payroll_accrual(accrual, operator=self.user)
        with self.assertRaises(BusinessException):
            create_social_remittance(
                accrual_id=str(posted.id),
                account_id=str(self.account.id),
                amount=Decimal('100'),
                remit_date=date(2026, 6, 15),
                creator=self.user,
            )
