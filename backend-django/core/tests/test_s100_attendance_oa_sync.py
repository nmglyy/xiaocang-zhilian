# -*- coding: utf-8 -*-
"""S100：企微/钉钉打卡同步为 AttendanceDay。"""
from datetime import date, datetime, timezone as dt_tz
from decimal import Decimal
from unittest.mock import patch

from common.business_exceptions import BusinessException
from core.hr.attendance_model import AttendanceDay
from core.hr.attendance_oa_service import (
    _hours_from_punches,
    sync_attendance_from_oa,
)
from core.hr.employee_model import Employee
from core.system_config.system_config_service import SystemConfigService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S100AttendanceOaSyncTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            username='s100_user',
            password='secret',
            name='打卡员',
            wecom_userid='ww_u1',
            dingtalk_unionid='dd_u1',
            mobile='13800001000',
        )
        cls.emp = Employee.objects.create(
            code='S100-E01',
            name='打卡员工',
            status='active',
            user=cls.user,
            mobile='13800001000',
        )

    def test_hours_from_punches(self):
        d0 = datetime(2026, 11, 20, 1, 0, tzinfo=dt_tz.utc)  # UTC
        d1 = datetime(2026, 11, 20, 10, 0, tzinfo=dt_tz.utc)
        self.assertEqual(_hours_from_punches([d0, d1], Decimal('8')), Decimal('9.00'))
        self.assertEqual(_hours_from_punches([d0], Decimal('8')), Decimal('8'))

    @patch('core.hr.attendance_oa_service._fetch_wecom_checkins')
    def test_sync_wecom_creates_attendance(self, mock_fetch):
        SystemConfigService.set_values('sync_wecom', {
            'corp_id': 'corp',
            'corp_secret': 'secret',
        })
        # 09:00 / 18:00 Asia/Shanghai ≈ 01:00 / 10:00 UTC if +8
        mock_fetch.return_value = [
            {'userid': 'ww_u1', 'checkin_time': int(datetime(2026, 11, 20, 1, 0, tzinfo=dt_tz.utc).timestamp())},
            {'userid': 'ww_u1', 'checkin_time': int(datetime(2026, 11, 20, 10, 0, tzinfo=dt_tz.utc).timestamp())},
        ]
        result = sync_attendance_from_oa(
            provider='wecom',
            date_from=date(2026, 11, 20),
            date_to=date(2026, 11, 20),
            operator=self.user,
        )
        self.assertEqual(result['created'], 1)
        row = AttendanceDay.objects.get(employee=self.emp, work_date=date(2026, 11, 20))
        self.assertEqual(row.available_hours, Decimal('9.00'))
        self.assertIn('oa:wecom', row.remark or '')

    @patch('core.hr.attendance_oa_service._fetch_dingtalk_checkins')
    def test_sync_dingtalk_single_punch_uses_default(self, mock_fetch):
        SystemConfigService.set_values('sync_dingtalk', {
            'app_key': 'k',
            'app_secret': 's',
        })
        SystemConfigService.set_values('hr', {'oa_attendance_default_hours': '7.5'})
        mock_fetch.return_value = [
            {
                'userId': 'dd_u1',
                'userCheckTime': int(datetime(2026, 11, 21, 1, 0, tzinfo=dt_tz.utc).timestamp()) * 1000,
            }
        ]
        result = sync_attendance_from_oa(
            provider='dingtalk',
            date_from=date(2026, 11, 21),
            date_to=date(2026, 11, 21),
            operator=self.user,
        )
        self.assertEqual(result['created'], 1)
        row = AttendanceDay.objects.get(employee=self.emp, work_date=date(2026, 11, 21))
        self.assertEqual(row.available_hours, Decimal('7.50'))

    def test_invalid_provider(self):
        with self.assertRaises(BusinessException):
            sync_attendance_from_oa(
                provider='feishu',
                date_from=date(2026, 11, 1),
                date_to=date(2026, 11, 1),
            )

    def test_range_too_long(self):
        with self.assertRaises(BusinessException):
            sync_attendance_from_oa(
                provider='wecom',
                date_from=date(2026, 1, 1),
                date_to=date(2026, 3, 1),
            )
