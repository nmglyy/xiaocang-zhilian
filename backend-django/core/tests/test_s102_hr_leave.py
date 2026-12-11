# -*- coding: utf-8 -*-
"""S102：请假登记/OA 同步 → 扣减 AttendanceDay 可报工时。"""
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from core.hr.attendance_model import AttendanceDay
from core.hr.attendance_service import upsert_attendance_day
from core.hr.employee_model import Employee
from core.hr.leave_model import LeaveRecord
from core.hr.leave_service import create_leave_record, sync_leave_from_oa, void_leave_record
from core.system_config.system_config_service import SystemConfigService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S102HrLeaveTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            username='s102_user',
            password='secret',
            name='请假员',
            wecom_userid='ww_leave1',
            dingtalk_unionid='dd_leave1',
            mobile='13800002000',
        )
        cls.emp = Employee.objects.create(
            code='S102-E01',
            name='请假员工',
            status='active',
            user=cls.user,
            mobile='13800002000',
        )

    def test_manual_leave_deducts_attendance(self):
        upsert_attendance_day(
            employee_id=str(self.emp.id),
            work_date=date(2026, 11, 20),
            available_hours=Decimal('8'),
        )
        row = create_leave_record(
            employee_id=str(self.emp.id),
            leave_date=date(2026, 11, 20),
            hours=Decimal('4'),
            leave_type='personal',
        )
        self.assertEqual(row.status, 'active')
        att = AttendanceDay.objects.get(
            employee=self.emp, work_date=date(2026, 11, 20), is_deleted=False
        )
        self.assertEqual(att.available_hours, Decimal('4.00'))

    def test_void_restores_hours(self):
        upsert_attendance_day(
            employee_id=str(self.emp.id),
            work_date=date(2026, 11, 21),
            available_hours=Decimal('8'),
        )
        row = create_leave_record(
            employee_id=str(self.emp.id),
            leave_date=date(2026, 11, 21),
            hours=Decimal('8'),
        )
        void_leave_record(leave_id=str(row.id))
        att = AttendanceDay.objects.get(
            employee=self.emp, work_date=date(2026, 11, 21), is_deleted=False
        )
        self.assertEqual(att.available_hours, Decimal('8.00'))
        row.refresh_from_db()
        self.assertEqual(row.status, 'void')

    def test_leave_creates_attendance_when_missing(self):
        create_leave_record(
            employee_id=str(self.emp.id),
            leave_date=date(2026, 11, 22),
            hours=Decimal('8'),
        )
        att = AttendanceDay.objects.get(
            employee=self.emp, work_date=date(2026, 11, 22), is_deleted=False
        )
        self.assertEqual(att.available_hours, Decimal('0.00'))

    @patch('core.hr.leave_service._fetch_dingtalk_leaves')
    def test_sync_dingtalk_idempotent(self, mock_fetch):
        SystemConfigService.set_values(
            'sync_dingtalk', {'app_key': 'k', 'app_secret': 's'}
        )
        mock_fetch.return_value = [
            {
                'userid': 'dd_leave1',
                'leave_date': date(2026, 11, 23),
                'hours': Decimal('8'),
                'external_id': 'dd:dd_leave1:2026-11-23:x',
                'leave_type': 'annual',
            }
        ]
        r1 = sync_leave_from_oa(
            provider='dingtalk',
            date_from=date(2026, 11, 23),
            date_to=date(2026, 11, 23),
        )
        self.assertEqual(r1['created'], 1)
        r2 = sync_leave_from_oa(
            provider='dingtalk',
            date_from=date(2026, 11, 23),
            date_to=date(2026, 11, 23),
        )
        self.assertEqual(r2['created'], 0)
        self.assertEqual(r2['skipped'], 1)
        self.assertEqual(
            LeaveRecord.objects.filter(source='dingtalk', status='active').count(), 1
        )

    @patch('core.hr.leave_service._fetch_wecom_leaves')
    def test_sync_wecom(self, mock_fetch):
        SystemConfigService.set_values(
            'sync_wecom', {'corp_id': 'c', 'corp_secret': 's'}
        )
        mock_fetch.return_value = [
            {
                'userid': 'ww_leave1',
                'leave_date': date(2026, 11, 24),
                'hours': Decimal('4'),
                'external_id': 'ww:ww_leave1:2026-11-24:except',
                'leave_type': 'sick',
            }
        ]
        r = sync_leave_from_oa(
            provider='wecom',
            date_from=date(2026, 11, 24),
            date_to=date(2026, 11, 24),
        )
        self.assertEqual(r['created'], 1)
        att = AttendanceDay.objects.get(
            employee=self.emp, work_date=date(2026, 11, 24), is_deleted=False
        )
        self.assertEqual(att.available_hours, Decimal('4.00'))
