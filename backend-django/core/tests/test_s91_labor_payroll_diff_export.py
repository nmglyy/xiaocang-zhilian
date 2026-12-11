# -*- coding: utf-8 -*-
"""S91：业人差异清单 Excel 导出（与查询同口径）。"""
from datetime import date
from decimal import Decimal

from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject
from core.erp.ledger_service import ensure_default_subjects
from core.erp.project_model import BusinessProject, ProjectTimesheet
from core.hr.employee_model import Employee
from core.hr.payroll_service import (
    labor_payroll_diff,
    labor_payroll_diff_export_rows,
    post_payroll_accrual,
    save_payroll_draft,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S91LaborPayrollDiffExportTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s91_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.emp = Employee.objects.create(
            code='S91-E01', name='差异员', status='active', hourly_rate=Decimal('100')
        )
        ap = AccountingProject.objects.create(
            book=cls.book, code='S91-P1', name='S91项目', is_enabled=True
        )
        cls.project = BusinessProject.objects.create(
            book=cls.book,
            code='S91-P1',
            name='S91项目',
            accounting_project=ap,
            status='active',
        )
        ProjectTimesheet.objects.create(
            project=cls.project,
            user_name='差异员',
            employee_id=cls.emp.id,
            work_date=date(2026, 6, 10),
            hours=Decimal('8'),
            hourly_rate=Decimal('100'),
            rate_source='hr_employee',
        )
        accrual = save_payroll_draft(
            year=2026,
            month=6,
            lines=[{'employee_id': str(cls.emp.id), 'amount': Decimal('1000')}],
            creator=cls.user,
        )
        post_payroll_accrual(accrual, operator=cls.user)

    def test_export_matches_query_totals(self):
        data = labor_payroll_diff(year=2026, month=6)
        rows = labor_payroll_diff_export_rows(year=2026, month=6)
        self.assertGreaterEqual(len(rows), 2)
        total_row = rows[0]
        self.assertEqual(total_row['姓名'], '合计')
        self.assertEqual(total_row['报工人工'], data['total_timesheet_labor'])
        self.assertEqual(total_row['薪酬计提'], data['total_payroll'])
        detail = next(r for r in rows if r['工号'] == 'S91-E01')
        self.assertEqual(detail['报工人工'], '800.00')
        self.assertEqual(detail['薪酬计提'], '1000.00')
        self.assertEqual(detail['差异(报工-计提)'], '-200.00')
