# -*- coding: utf-8 -*-
"""S99：社保方案/员工基数测算与计提草稿回填。"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.hr.employee_model import Employee
from core.hr.payroll_service import save_payroll_draft
from core.hr.social_scheme_service import (
    apply_social_to_payroll_draft,
    calc_employee_contribution,
    upsert_employee_social_profile,
    upsert_scheme,
    void_scheme,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S99HrSocialSchemeTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s99_user', password='secret', name='社保员')
        cls.emp = Employee.objects.create(
            code='S99-E01', name='周九', status='active', hourly_rate=Decimal('50')
        )
        cls.scheme = upsert_scheme(
            code='BJ-STD',
            name='标准方案',
            social_personal_rate=Decimal('8'),
            social_company_rate=Decimal('20'),
            housing_personal_rate=Decimal('12'),
            housing_company_rate=Decimal('12'),
            operator=cls.user,
        )

    def test_calc_from_base_and_rate(self):
        upsert_employee_social_profile(
            employee_id=str(self.emp.id),
            scheme_id=str(self.scheme.id),
            social_base=Decimal('10000'),
            housing_base=Decimal('10000'),
            operator=self.user,
        )
        calc = calc_employee_contribution(str(self.emp.id))
        self.assertIsNotNone(calc)
        self.assertEqual(calc['social_personal'], Decimal('800.00'))
        self.assertEqual(calc['social_company'], Decimal('2000.00'))
        self.assertEqual(calc['housing_personal'], Decimal('1200.00'))
        self.assertEqual(calc['housing_company'], Decimal('1200.00'))

    def test_apply_fills_zero_lines_only(self):
        upsert_employee_social_profile(
            employee_id=str(self.emp.id),
            scheme_id=str(self.scheme.id),
            social_base=Decimal('10000'),
            housing_base=Decimal('8000'),
            operator=self.user,
        )
        accrual = save_payroll_draft(
            year=2026,
            month=11,
            lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('15000')}],
            creator=self.user,
        )
        result = apply_social_to_payroll_draft(accrual, overwrite=False, operator=self.user)
        self.assertEqual(result['filled'], 1)
        accrual.refresh_from_db()
        line = accrual.lines.get()
        self.assertEqual(line.social_personal, Decimal('800.00'))
        self.assertEqual(line.housing_personal, Decimal('960.00'))
        self.assertEqual(accrual.total_social_company, Decimal('2000.00'))

        # 非 overwrite 不覆盖已有值
        line.social_personal = Decimal('100.00')
        line.save(update_fields=['social_personal'])
        result2 = apply_social_to_payroll_draft(accrual, overwrite=False, operator=self.user)
        self.assertEqual(result2['skipped'], 1)
        line.refresh_from_db()
        self.assertEqual(line.social_personal, Decimal('100.00'))

    def test_overwrite_replaces(self):
        upsert_employee_social_profile(
            employee_id=str(self.emp.id),
            scheme_id=str(self.scheme.id),
            social_base=Decimal('5000'),
            housing_base=Decimal('5000'),
            operator=self.user,
        )
        accrual = save_payroll_draft(
            year=2026,
            month=10,
            lines=[
                {
                    'employee_id': str(self.emp.id),
                    'amount': Decimal('9000'),
                    'social_personal': Decimal('1'),
                    'social_company': Decimal('1'),
                    'housing_personal': Decimal('1'),
                    'housing_company': Decimal('1'),
                }
            ],
            creator=self.user,
        )
        apply_social_to_payroll_draft(accrual, overwrite=True, operator=self.user)
        line = accrual.lines.get()
        self.assertEqual(line.social_personal, Decimal('400.00'))
        self.assertEqual(line.social_company, Decimal('1000.00'))

    def test_void_scheme_blocked_when_in_use(self):
        upsert_employee_social_profile(
            employee_id=str(self.emp.id),
            scheme_id=str(self.scheme.id),
            social_base=Decimal('1'),
            housing_base=Decimal('1'),
            operator=self.user,
        )
        with self.assertRaises(BusinessException):
            void_scheme(self.scheme, operator=self.user)

    def test_no_profile_returns_none(self):
        emp2 = Employee.objects.create(code='S99-E02', name='吴十', status='active')
        self.assertIsNone(calc_employee_contribution(str(emp2.id)))
