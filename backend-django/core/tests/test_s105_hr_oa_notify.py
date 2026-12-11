# -*- coding: utf-8 -*-
"""S105：人事单据企微/钉钉卡片触达。"""
from datetime import date, timedelta
from unittest.mock import patch

from core.hr.contract_service import create_labor_contract
from core.hr.employee_model import Employee
from core.hr.hr_oa_notify_service import (
    is_hr_oa_notify_enabled,
    notify_contracts_expiring,
    send_hr_oa_card,
)
from core.system_config.system_config_service import SystemConfigService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S105HrOaNotifyTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            username='s105_user',
            password='secret',
            name='通知对象',
        )
        cls.emp = Employee.objects.create(
            code='S105-E01',
            name='合同员工',
            status='active',
            user=cls.user,
        )

    def setUp(self):
        SystemConfigService.set_values(
            'hr_oa_notify',
            {
                'enabled': 'true',
                'channels': 'site',
                'extra_user_ids': '',
                'contract_expiring_days': '30',
            },
        )

    def test_enabled_flag(self):
        self.assertTrue(is_hr_oa_notify_enabled())
        SystemConfigService.set_values('hr_oa_notify', {'enabled': 'false'})
        self.assertFalse(is_hr_oa_notify_enabled())

    @patch('core.message.message_service.NotifyService.send')
    def test_send_card_site_when_enabled(self, mock_send):
        mock_send.return_value = {'site': True}
        result = send_hr_oa_card(
            event='test',
            title='【HR测试】',
            summary='摘要',
            path='/hr/contracts',
            recipient_ids=[str(self.user.id)],
        )
        self.assertTrue(result['enabled'])
        self.assertEqual(result['sent'], 1)
        mock_send.assert_called_once()

    def test_disabled_skips(self):
        SystemConfigService.set_values('hr_oa_notify', {'enabled': 'false'})
        result = send_hr_oa_card(
            event='test',
            title='x',
            summary='y',
            path='/hr/contracts',
            recipient_ids=[str(self.user.id)],
        )
        self.assertFalse(result['enabled'])
        self.assertEqual(result['sent'], 0)

    @patch('core.hr.hr_oa_notify_service.send_hr_oa_card')
    def test_contract_expiring_notifies(self, mock_send):
        mock_send.return_value = {'enabled': True, 'sent': 1, 'skipped': 0, 'failed': 0}
        end = date.today() + timedelta(days=10)
        create_labor_contract(
            employee_id=str(self.emp.id),
            contract_type='fixed',
            start_date=date.today() - timedelta(days=300),
            end_date=end,
            activate=True,
        )
        summary = notify_contracts_expiring(within_days=30)
        self.assertTrue(summary['enabled'])
        self.assertGreaterEqual(summary['contracts'], 1)
        self.assertGreaterEqual(summary['notified'], 1)
        events = [c.kwargs.get('event') for c in mock_send.call_args_list]
        self.assertIn('contract_expiring', events)
