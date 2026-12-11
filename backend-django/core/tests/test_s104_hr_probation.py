# -*- coding: utf-8 -*-
"""S104：试用期转正 / 延期 / 不通过。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.hr.employee_model import Employee
from core.hr.probation_service import create_probation_confirm, void_probation_confirm
from core.tests.tenant_test_base import TenantTestBase


class S104HrProbationTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = Employee.objects.create(
            code='S104-E01',
            name='试用员工',
            status='probation',
            hourly_rate=Decimal('50'),
            can_timesheet=True,
        )
        cls.active = Employee.objects.create(
            code='S104-E02',
            name='已转正',
            status='active',
        )

    def _probation(self, code: str, **kwargs) -> Employee:
        return Employee.objects.create(
            code=code,
            name=kwargs.pop('name', code),
            status='probation',
            hourly_rate=kwargs.pop('hourly_rate', Decimal('50')),
            can_timesheet=True,
            **kwargs,
        )

    def test_pass_sets_active_and_rate(self):
        emp = self._probation('S104-P01', name='通过')
        row = create_probation_confirm(
            employee_id=str(emp.id),
            effective_date=date(2026, 11, 22),
            result='pass',
            grade_name_to='P2',
            hourly_rate_to=Decimal('80'),
        )
        self.assertEqual(row.status, 'effective')
        emp.refresh_from_db()
        self.assertEqual(emp.status, 'active')
        self.assertEqual(emp.grade_name, 'P2')
        self.assertEqual(emp.hourly_rate, Decimal('80.00'))

    def test_only_probation_allowed(self):
        with self.assertRaises(BusinessException):
            create_probation_confirm(
                employee_id=str(self.active.id),
                effective_date=date(2026, 11, 22),
                result='pass',
            )

    def test_extend_keeps_probation(self):
        emp = self._probation('S104-P02', name='延期')
        create_probation_confirm(
            employee_id=str(emp.id),
            effective_date=date(2026, 11, 22),
            result='extend',
            extend_months=3,
        )
        emp.refresh_from_db()
        self.assertEqual(emp.status, 'probation')

    def test_fail_sets_left(self):
        emp = self._probation('S104-P03', name='不通过')
        create_probation_confirm(
            employee_id=str(emp.id),
            effective_date=date(2026, 11, 22),
            result='fail',
        )
        emp.refresh_from_db()
        self.assertEqual(emp.status, 'left')
        self.assertEqual(emp.leave_date, date(2026, 11, 22))
        self.assertFalse(emp.can_timesheet)

    def test_void_rollbacks_status(self):
        emp = self._probation('S104-P04', name='回滚')
        row = create_probation_confirm(
            employee_id=str(emp.id),
            effective_date=date(2026, 11, 22),
            result='pass',
        )
        void_probation_confirm(confirm_id=str(row.id))
        emp.refresh_from_db()
        self.assertEqual(emp.status, 'probation')
        row.refresh_from_db()
        self.assertEqual(row.status, 'void')

    def test_extend_requires_months(self):
        emp = self._probation('S104-P05', name='延期校验')
        with self.assertRaises(BusinessException):
            create_probation_confirm(
                employee_id=str(emp.id),
                effective_date=date(2026, 11, 22),
                result='extend',
                extend_months=0,
            )
