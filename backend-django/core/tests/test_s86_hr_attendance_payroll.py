# -*- coding: utf-8 -*-
"""S86 HR P1：出勤可报工时 + 薪酬计提→2211。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject, Voucher
from core.erp.ledger_service import ensure_default_subjects
from core.erp.project_model import BusinessProject, ProjectTimesheet
from core.hr.attendance_model import AttendanceDay
from core.hr.attendance_service import check_timesheet_against_attendance
from core.hr.employee_model import Employee
from core.hr.payroll_model import PayrollAccrual
from core.hr.payroll_service import (
    labor_payroll_diff,
    post_payroll_accrual,
    save_payroll_draft,
    void_payroll_accrual,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S86HrAttendancePayrollTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s86_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.emp = Employee.objects.create(
            code='S86-E01',
            name='李四',
            status='active',
            hourly_rate=Decimal('100.00'),
            can_timesheet=True,
        )
        cls.emp2 = Employee.objects.create(
            code='S86-E02',
            name='王五',
            status='active',
            hourly_rate=Decimal('80.00'),
            can_timesheet=True,
        )
        ap = AccountingProject.objects.create(
            book=cls.book, code='S86-P1', name='S86项目', is_enabled=True
        )
        cls.project = BusinessProject.objects.create(
            book=cls.book,
            code='S86-P1',
            name='S86项目',
            accounting_project=ap,
            status='active',
        )
        AttendanceDay.objects.create(
            employee=cls.emp,
            work_date=date(2026, 11, 10),
            available_hours=Decimal('8'),
        )

    def test_attendance_warn_when_over_hours(self):
        msg = check_timesheet_against_attendance(
            employee_id=str(self.emp.id),
            work_date=date(2026, 11, 10),
            hours=Decimal('9'),
            mode='warn',
        )
        self.assertIsNotNone(msg)
        self.assertIn('超过', msg)

    def test_attendance_block_raises(self):
        with self.assertRaises(BusinessException):
            check_timesheet_against_attendance(
                employee_id=str(self.emp.id),
                work_date=date(2026, 11, 10),
                hours=Decimal('9'),
                mode='block',
            )

    def test_no_attendance_row_skips_check(self):
        msg = check_timesheet_against_attendance(
            employee_id=str(self.emp2.id),
            work_date=date(2026, 11, 10),
            hours=Decimal('20'),
            mode='block',
        )
        self.assertIsNone(msg)

    def test_payroll_post_creates_2211_voucher(self):
        accrual = save_payroll_draft(
            year=2026,
            month=11,
            lines=[
                {'employee_id': str(self.emp.id), 'amount': Decimal('5000')},
                {'employee_id': str(self.emp2.id), 'amount': Decimal('3000')},
            ],
            creator=self.user,
        )
        self.assertEqual(accrual.status, 'draft')
        self.assertEqual(accrual.total_amount, Decimal('8000.00'))

        posted = post_payroll_accrual(accrual, operator=self.user)
        self.assertEqual(posted.status, 'posted')
        self.assertTrue(posted.voucher_id)
        v = Voucher.objects.get(id=posted.voucher_id)
        self.assertEqual(v.source_type, 'hr_payroll')
        self.assertEqual(v.status, 'posted')
        self.assertEqual(v.total_debit, Decimal('8000.00'))
        codes = set(v.entries.values_list('subject__code', flat=True))
        self.assertIn('2211', codes)
        self.assertIn('5602', codes)

    def test_payroll_unique_period(self):
        save_payroll_draft(
            year=2026,
            month=10,
            lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('1000')}],
        )
        with self.assertRaises(BusinessException):
            save_payroll_draft(
                year=2026,
                month=10,
                lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('2000')}],
            )

    def test_void_payroll_voids_voucher(self):
        accrual = save_payroll_draft(
            year=2026,
            month=9,
            lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('1200')}],
        )
        post_payroll_accrual(accrual, operator=self.user)
        accrual.refresh_from_db()
        void_payroll_accrual(accrual, operator=self.user)
        accrual.refresh_from_db()
        self.assertEqual(accrual.status, 'void')
        active = Voucher.objects.filter(
            source_type='hr_payroll', source_id=str(accrual.id), status='posted'
        )
        self.assertFalse(active.exists())

    def test_labor_payroll_diff(self):
        ProjectTimesheet.objects.create(
            project=self.project,
            user_name='李四',
            employee_id=self.emp.id,
            work_date=date(2026, 8, 5),
            hours=Decimal('8'),
            hourly_rate=Decimal('100'),
            rate_source='hr_employee',
        )
        accrual = save_payroll_draft(
            year=2026,
            month=8,
            lines=[{'employee_id': str(self.emp.id), 'amount': Decimal('1000')}],
        )
        post_payroll_accrual(accrual, operator=self.user)
        diff = labor_payroll_diff(year=2026, month=8)
        self.assertEqual(diff['total_timesheet_labor'], '800.00')
        self.assertEqual(diff['total_payroll'], '1000.00')
        row = next(r for r in diff['rows'] if r['employee_id'] == str(self.emp.id))
        self.assertEqual(row['diff'], '-200.00')

    def test_hr_payroll_in_source_choices(self):
        values = {c[0] for c in Voucher.SOURCE_CHOICES}
        self.assertIn('hr_payroll', values)
        self.assertTrue(PayrollAccrual.objects.model._meta.db_table == 'hr_payroll_accrual')
