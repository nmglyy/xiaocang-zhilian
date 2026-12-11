# -*- coding: utf-8 -*-
"""F-02/F-07：关闭禁过账；报工入账开启时占用不双计人工。"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from common.business_exceptions import BusinessException
from core.erp.base_model import Client
from core.erp.budget_control import project_spent_amount
from core.erp.ledger_book import ensure_default_book
from core.erp.project_model import (
    BusinessProject,
    ProjectRevenueConfirm,
    ProjectSalesContract,
)
from core.erp.project_policy import assert_project_accepts_cost
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ProjectAcceptsCostTestCase(SimpleTestCase):
    def test_archived_blocks(self):
        proj = SimpleNamespace(id='p1', is_archived=True, status='active')
        with self.assertRaises(BusinessException) as ctx:
            assert_project_accepts_cost(proj, doc_label='收入确认入账')
        self.assertIn('归档', str(ctx.exception))

    @patch('core.erp.project_policy.block_cost_on_closed', return_value=True)
    def test_closed_blocks_when_configured(self, _mock):
        proj = SimpleNamespace(id='p1', is_archived=False, status='closed')
        with self.assertRaises(BusinessException) as ctx:
            assert_project_accepts_cost(proj, doc_label='收入确认入账')
        self.assertIn('关闭', str(ctx.exception))

    @patch('core.erp.project_policy.block_cost_on_closed', return_value=False)
    def test_closed_allowed_when_config_off(self, _mock):
        proj = SimpleNamespace(id='p1', is_archived=False, status='closed')
        assert_project_accepts_cost(proj, doc_label='收入确认入账')


class RevenueConfirmGateTestCase(TenantTestBase):
    """F-07：收入确认入账必须经过关闭校验，而不能只校验行可写。

    post_revenue_confirm 现按 confirm.project_id 重查项目（select_for_update），
    因此用真实模型数据构造关闭项目场景，不再用 SimpleNamespace mock。
    """

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='pm_gate_user', password='secret')
        cls.book = ensure_default_book()
        cls.customer = Client.objects.create(number='PM-GATE-C', name='关闭项目客户')
        cls.project = BusinessProject.objects.create(
            book=cls.book,
            code='PM-GATE-BP',
            name='已关闭项目',
            client=cls.customer,
            status='closed',
        )
        cls.contract = ProjectSalesContract.objects.create(
            project=cls.project,
            number='PM-GATE-CT',
            name='关闭项目合同',
            client=cls.customer,
            amount=Decimal('1000.00'),
            status='closed',
        )
        cls.confirm = ProjectRevenueConfirm.objects.create(
            project=cls.project,
            contract=cls.contract,
            method='manual',
            confirm_date=date(2026, 11, 13),
            amount=Decimal('100'),
            status='draft',
        )

    @patch('core.erp.project_policy.block_cost_on_closed', return_value=True)
    def test_post_revenue_confirm_blocked_when_project_closed(self, _mock):
        from core.erp.revenue_confirm_service import post_revenue_confirm

        with self.assertRaises(BusinessException) as ctx:
            post_revenue_confirm(self.confirm, operator=self.user)
        self.assertIn('关闭', str(ctx.exception))


class ProjectSpentLaborDedupTestCase(SimpleTestCase):
    @patch('core.erp.timesheet_voucher_service.timesheet_post_enabled', return_value=True)
    @patch('core.erp.budget_control.project_actuals')
    @patch('core.erp.budget_control.ProjectTimesheet')
    def test_labor_skipped_when_posted_to_gl(self, mock_ts, mock_actuals, _post):
        mock_actuals.return_value = {
            'actual_cost': Decimal('100'),
            'actual_expense': Decimal('20'),
        }
        # 若误加报工会变成更大数字
        mock_ts.objects.filter.return_value.only.return_value = [
            SimpleNamespace(hours=Decimal('10'), hourly_rate=Decimal('50')),
        ]
        proj = SimpleNamespace(
            accounting_project_id='ap1',
            book=SimpleNamespace(),
        )
        spent = project_spent_amount(proj)
        self.assertEqual(spent, Decimal('120'))
        mock_ts.objects.filter.assert_not_called()

    @patch('core.erp.timesheet_voucher_service.timesheet_post_enabled', return_value=False)
    @patch('core.erp.budget_control.project_actuals')
    @patch('core.erp.budget_control.ProjectTimesheet')
    def test_labor_added_when_not_in_gl(self, mock_ts, mock_actuals, _post):
        mock_actuals.return_value = {
            'actual_cost': Decimal('100'),
            'actual_expense': Decimal('20'),
        }
        mock_ts.objects.filter.return_value.only.return_value = [
            SimpleNamespace(hours=Decimal('10'), hourly_rate=Decimal('50')),
        ]
        proj = SimpleNamespace(
            accounting_project_id='ap1',
            book=SimpleNamespace(),
        )
        spent = project_spent_amount(proj)
        self.assertEqual(spent, Decimal('620'))
