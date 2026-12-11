# -*- coding: utf-8 -*-
"""S85 HR P0：员工档案 + 报工默认费率 / rate_source。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_service import ensure_default_subjects
from core.erp.ledger_model import AccountingProject
from core.erp.project_model import BusinessProject, ProjectTimesheet
from core.hr.employee_model import Employee
from core.hr.employee_service import resolve_timesheet_person_and_rate
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S85HrEmployeeTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s85_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.emp = Employee.objects.create(
            code='S85-E01',
            name='张三',
            status='active',
            hourly_rate=Decimal('120.00'),
            can_timesheet=True,
            grade_code='P5',
            grade_name='高级工程师',
        )
        cls.left = Employee.objects.create(
            code='S85-E02',
            name='已离职',
            status='left',
            hourly_rate=Decimal('100.00'),
            can_timesheet=True,
        )
        ap = AccountingProject.objects.create(
            book=cls.book, code='S85-P1', name='S85项目', is_enabled=True
        )
        cls.project = BusinessProject.objects.create(
            book=cls.book,
            code='S85-P1',
            name='S85项目',
            accounting_project=ap,
            status='active',
        )

    def test_resolve_default_rate_from_employee(self):
        r = resolve_timesheet_person_and_rate(employee_id=str(self.emp.id))
        self.assertEqual(r['hourly_rate'], Decimal('120.00'))
        self.assertEqual(r['rate_source'], 'hr_employee')
        self.assertEqual(r['user_name'], '张三')

    def test_manual_override_when_rate_differs(self):
        r = resolve_timesheet_person_and_rate(
            employee_id=str(self.emp.id),
            hourly_rate=Decimal('200.00'),
        )
        self.assertEqual(r['rate_source'], 'manual')
        self.assertEqual(r['hourly_rate'], Decimal('200.00'))

    def test_left_employee_blocked(self):
        with self.assertRaises(BusinessException):
            resolve_timesheet_person_and_rate(employee_id=str(self.left.id))

    def test_timesheet_persists_employee_and_rate_source(self):
        from core.hr.employee_service import resolve_timesheet_person_and_rate as resolve

        resolved = resolve(employee_id=str(self.emp.id))
        row = ProjectTimesheet.objects.create(
            project=self.project,
            user_name=resolved['user_name'],
            employee_id=resolved['employee_id'],
            work_date=date(2026, 11, 18),
            hours=Decimal('8'),
            hourly_rate=resolved['hourly_rate'],
            rate_source=resolved['rate_source'],
        )
        row.refresh_from_db()
        self.assertEqual(str(row.employee_id), str(self.emp.id))
        self.assertEqual(row.rate_source, 'hr_employee')
        self.assertEqual(row.hourly_rate, Decimal('120.00'))
        self.assertEqual(row.labor_cost, Decimal('960.00'))

    def test_employee_code_unique_active(self):
        with self.assertRaises(Exception):
            Employee.objects.create(code='S85-E01', name='重号', status='active')
