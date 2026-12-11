# -*- coding: utf-8 -*-
"""S92：薪酬计提挂社保/公积金（单位进凭证费用侧，个人仅留存）。"""
from decimal import Decimal

from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import Voucher
from core.erp.ledger_service import ensure_default_subjects
from core.hr.employee_model import Employee
from core.hr.payroll_service import post_payroll_accrual, save_payroll_draft
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S92PayrollSocialTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s92_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.emp = Employee.objects.create(
            code='S92-E01', name='社保员', status='active', hourly_rate=Decimal('80')
        )

    def test_draft_stores_social_housing_and_employer_burden(self):
        accrual = save_payroll_draft(
            year=2026,
            month=7,
            lines=[
                {
                    'employee_id': str(self.emp.id),
                    'amount': Decimal('10000'),
                    'social_personal': Decimal('800'),
                    'social_company': Decimal('2000'),
                    'housing_personal': Decimal('500'),
                    'housing_company': Decimal('500'),
                }
            ],
            creator=self.user,
        )
        self.assertEqual(accrual.total_amount, Decimal('10000.00'))
        self.assertEqual(accrual.total_social_company, Decimal('2000.00'))
        self.assertEqual(accrual.total_housing_company, Decimal('500.00'))
        self.assertEqual(accrual.employer_burden, Decimal('12500.00'))
        line = accrual.lines.get()
        self.assertEqual(line.social_personal, Decimal('800.00'))
        self.assertEqual(line.housing_company, Decimal('500.00'))

    def test_post_voucher_includes_employer_si_hf(self):
        accrual = save_payroll_draft(
            year=2026,
            month=8,
            lines=[
                {
                    'employee_id': str(self.emp.id),
                    'amount': Decimal('8000'),
                    'social_personal': Decimal('640'),
                    'social_company': Decimal('1600'),
                    'housing_personal': Decimal('400'),
                    'housing_company': Decimal('400'),
                }
            ],
            creator=self.user,
        )
        posted = post_payroll_accrual(accrual, operator=self.user)
        self.assertEqual(posted.status, 'posted')
        self.assertEqual(posted.total_amount, Decimal('8000.00'))
        self.assertEqual(posted.employer_burden, Decimal('10000.00'))
        v = Voucher.objects.get(id=posted.voucher_id)
        self.assertEqual(v.source_type, 'hr_payroll')
        # 费用侧 = 应发 + 单位社保 + 单位公积金；个人代扣不进凭证
        self.assertEqual(v.total_debit, Decimal('10000.00'))
        codes = set(v.entries.values_list('subject__code', flat=True))
        self.assertIn('2211', codes)
        self.assertIn('5602', codes)

    def test_post_without_si_hf_unchanged(self):
        accrual = save_payroll_draft(
            year=2026,
            month=9,
            lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('5000')}],
            creator=self.user,
        )
        posted = post_payroll_accrual(accrual, operator=self.user)
        v = Voucher.objects.get(id=posted.voucher_id)
        self.assertEqual(v.total_debit, Decimal('5000.00'))
        self.assertEqual(posted.total_social_company, Decimal('0.00'))
        self.assertEqual(posted.total_housing_company, Decimal('0.00'))
