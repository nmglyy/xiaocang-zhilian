# -*- coding: utf-8 -*-
"""S96：绩效结果薄做。"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.hr.employee_model import Employee
from core.hr.performance_model import PerformanceResult
from core.hr.performance_service import (
    create_performance_result,
    list_employee_performance,
    void_performance_result,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S96HrPerformanceTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s96_user', password='secret')
        cls.emp = Employee.objects.create(
            code='S96-E01', name='绩效员', status='active', hourly_rate=Decimal('100')
        )

    def test_create_and_list(self):
        row = create_performance_result(
            employee_id=str(self.emp.id),
            period_year=2026,
            period_type='year',
            grade='A',
            score=Decimal('92.5'),
            creator=self.user,
        )
        self.assertEqual(row.status, 'effective')
        self.assertEqual(row.grade, 'A')
        rows = list_employee_performance(str(self.emp.id), year=2026)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].score, Decimal('92.50'))

    def test_unique_period_blocked(self):
        create_performance_result(
            employee_id=str(self.emp.id),
            period_year=2026,
            period_type='quarter',
            period_index=1,
            grade='B',
            creator=self.user,
        )
        with self.assertRaises(BusinessException):
            create_performance_result(
                employee_id=str(self.emp.id),
                period_year=2026,
                period_type='quarter',
                period_index=1,
                grade='A',
                creator=self.user,
            )

    def test_void_allows_recreate(self):
        row = create_performance_result(
            employee_id=str(self.emp.id),
            period_year=2025,
            grade='C',
            creator=self.user,
        )
        void_performance_result(row, operator=self.user)
        again = create_performance_result(
            employee_id=str(self.emp.id),
            period_year=2025,
            grade='B',
            creator=self.user,
        )
        self.assertEqual(again.grade, 'B')

    def test_invalid_period_index(self):
        with self.assertRaises(BusinessException):
            create_performance_result(
                employee_id=str(self.emp.id),
                period_year=2026,
                period_type='month',
                period_index=13,
                grade='A',
                creator=self.user,
            )

    def test_table(self):
        self.assertEqual(PerformanceResult._meta.db_table, 'hr_performance_result')
