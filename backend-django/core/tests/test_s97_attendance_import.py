# -*- coding: utf-8 -*-
"""S97：出勤汇总 Excel 导入（硬件中立）。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.hr.attendance_model import AttendanceDay
from core.hr.attendance_service import (
    build_attendance_template,
    import_attendance_excel,
    upsert_attendance_day,
)
from core.hr.employee_model import Employee
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S97AttendanceImportTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s97_user', password='secret')
        cls.emp = Employee.objects.create(
            code='S97-E01', name='出勤员', status='active', hourly_rate=Decimal('80')
        )

    def test_template_has_headers(self):
        raw = build_attendance_template()
        self.assertTrue(raw.startswith(b'PK'))  # xlsx zip

    def test_import_creates_and_updates(self):
        content = build_attendance_template()
        # rewrite with our employee code
        from io import BytesIO

        from openpyxl import Workbook, load_workbook

        wb = load_workbook(BytesIO(content))
        ws = wb.active
        ws.delete_rows(2, ws.max_row)
        ws.append(['S97-E01', '2026-11-10', 8, '首导'])
        ws.append(['S97-E01', '2026-11-11', 6, ''])
        buf = BytesIO()
        wb.save(buf)
        result = import_attendance_excel(buf.getvalue(), operator=self.user)
        self.assertEqual(result['created'], 2)
        self.assertEqual(result['failed'], 0)
        self.assertEqual(
            AttendanceDay.objects.filter(employee=self.emp, is_deleted=False).count(), 2
        )

        buf2 = BytesIO()
        wb2 = Workbook()
        ws2 = wb2.active
        ws2.append(['工号', '日期', '可报工时', '备注'])
        ws2.append(['S97-E01', '2026-11-10', 7, '覆盖'])
        wb2.save(buf2)
        result2 = import_attendance_excel(buf2.getvalue(), operator=self.user)
        self.assertEqual(result2['updated'], 1)
        row = AttendanceDay.objects.get(
            employee=self.emp, work_date=date(2026, 11, 10), is_deleted=False
        )
        self.assertEqual(row.available_hours, Decimal('7.00'))
        self.assertEqual(row.remark, '覆盖')

    def test_unknown_code_collected_as_error(self):
        from io import BytesIO

        from openpyxl import Workbook

        buf = BytesIO()
        wb = Workbook()
        ws = wb.active
        ws.append(['工号', '日期', '可报工时', '备注'])
        ws.append(['NO-SUCH', '2026-11-12', 8, ''])
        wb.save(buf)
        result = import_attendance_excel(buf.getvalue(), operator=self.user)
        self.assertEqual(result['failed'], 1)
        self.assertEqual(result['created'], 0)
        self.assertEqual(result['updated'], 0)
        self.assertIn('不存在', result['errors'][0]['error'])

    def test_upsert_by_code(self):
        row = upsert_attendance_day(
            employee_code='S97-E01',
            work_date=date(2026, 11, 20),
            available_hours=Decimal('4'),
            operator=self.user,
        )
        self.assertEqual(row.available_hours, Decimal('4.00'))
        self.assertEqual(str(row.employee_id), str(self.emp.id))
