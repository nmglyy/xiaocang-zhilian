# -*- coding: utf-8 -*-
"""S93：发放按实发 = 应发 − 个人社保/公积金。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Account
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import Voucher
from core.erp.ledger_service import ensure_default_subjects
from core.hr.employee_model import Employee
from core.hr.payroll_service import post_payroll_accrual, save_payroll_draft
from core.hr.payment_service import (
    create_payroll_payment,
    net_payable_base,
    personal_withholding_total,
    remaining_payable,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S93PayrollNetPayTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s93_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.emp = Employee.objects.create(
            code='S93-E01', name='实发员', status='active', hourly_rate=Decimal('100')
        )
        cls.account = Account.objects.create(
            number='S93-BANK',
            name='实发账户',
            type='bank_account',
            balance_amount=Decimal('100000'),
            has_balance=True,
            is_active=True,
        )

    def _posted_accrual(self, *, year, month, amount, sp, hp, sc=0, hc=0):
        accrual = save_payroll_draft(
            year=year,
            month=month,
            lines=[
                {
                    'employee_id': str(self.emp.id),
                    'amount': Decimal(str(amount)),
                    'social_personal': Decimal(str(sp)),
                    'housing_personal': Decimal(str(hp)),
                    'social_company': Decimal(str(sc)),
                    'housing_company': Decimal(str(hc)),
                }
            ],
            creator=self.user,
        )
        return post_payroll_accrual(accrual, operator=self.user)

    def test_net_payable_excludes_personal_withholding(self):
        accrual = self._posted_accrual(
            year=2026, month=1, amount=10000, sp=800, hp=500, sc=2000, hc=500
        )
        self.assertEqual(accrual.total_amount, Decimal('10000.00'))
        self.assertEqual(personal_withholding_total(accrual), Decimal('1300.00'))
        self.assertEqual(net_payable_base(accrual), Decimal('8700.00'))
        self.assertEqual(remaining_payable(accrual), Decimal('8700.00'))
        # 单位社保不进可发余额
        self.assertEqual(accrual.employer_burden, Decimal('12500.00'))

    def test_pay_capped_at_net_not_gross(self):
        accrual = self._posted_accrual(year=2026, month=2, amount=8000, sp=640, hp=400)
        with self.assertRaises(BusinessException):
            create_payroll_payment(
                accrual_id=str(accrual.id),
                account_id=str(self.account.id),
                amount=Decimal('8000'),
                pay_date=date(2026, 2, 28),
                creator=self.user,
            )
        pay = create_payroll_payment(
            accrual_id=str(accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('6960'),
            pay_date=date(2026, 2, 28),
            creator=self.user,
            auto_post=True,
        )
        self.assertEqual(pay.status, 'posted')
        self.assertEqual(remaining_payable(accrual), Decimal('0.00'))
        v = Voucher.objects.get(id=pay.voucher_id)
        self.assertEqual(v.total_debit, Decimal('6960.00'))

    def test_draft_rejects_personal_over_gross(self):
        with self.assertRaises(BusinessException):
            save_payroll_draft(
                year=2026,
                month=3,
                lines=[
                    {
                        'employee_id': str(self.emp.id),
                        'amount': Decimal('1000'),
                        'social_personal': Decimal('800'),
                        'housing_personal': Decimal('300'),
                    }
                ],
                creator=self.user,
            )

    def test_no_withholding_same_as_s88(self):
        accrual = self._posted_accrual(year=2026, month=4, amount=5000, sp=0, hp=0)
        self.assertEqual(remaining_payable(accrual), Decimal('5000.00'))
        pay = create_payroll_payment(
            accrual_id=str(accrual.id),
            account_id=str(self.account.id),
            amount=Decimal('5000'),
            pay_date=date(2026, 4, 28),
            creator=self.user,
            auto_post=True,
        )
        self.assertEqual(pay.status, 'posted')
        self.assertEqual(remaining_payable(accrual), Decimal('0.00'))
