# -*- coding: utf-8 -*-
"""组合驾驶舱月度趋势：按月聚合口径、项目作用域、年份过滤与零填充。"""
from datetime import date
from decimal import Decimal

from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountSubject, AccountingProject
from core.erp.ledger_service import (
    SUBJ_BANK,
    SUBJ_REVENUE,
    _entry,
    create_voucher,
    ensure_default_subjects,
    get_or_create_period,
    get_subject,
)
from core.erp.project_model import BusinessProject, ProjectBudgetLine
from core.erp.project_service import portfolio_monthly_trend
from core.tests.tenant_test_base import TenantTestBase

YEAR = 2026


class PortfolioTrendTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        for month in (1, 2, 12):
            get_or_create_period(YEAR, month, book=cls.book)
        get_or_create_period(2025, 12, book=cls.book)

        cls.bank = get_subject(SUBJ_BANK, book=cls.book)
        cls.revenue = get_subject(SUBJ_REVENUE, book=cls.book)
        # 预置 5401 在科目表里是 expense 型，成本腿要单独造一个 cost 型科目来断言
        cls.cost_subject = AccountSubject.objects.create(
            book=cls.book,
            code='TRD-COST',
            name='趋势测试成本',
            subject_type='cost',
            balance_direction='debit',
        )
        cls.ap1 = AccountingProject.objects.create(
            book=cls.book, code='TRD-01', name='趋势项目一'
        )
        cls.ap2 = AccountingProject.objects.create(
            book=cls.book, code='TRD-02', name='趋势项目二'
        )
        cls.project = BusinessProject.objects.create(
            book=cls.book,
            code='TRD-BP1',
            name='趋势业务项目',
            accounting_project=cls.ap1,
        )

    def _post(self, voucher_date, *, subject, amount, direction, project_id=None):
        """direction='in' 收入（贷方）；'out' 成本/费用（借方）。"""
        amount = Decimal(str(amount))
        aux = {'aux_project_id': project_id} if project_id else {}
        if direction == 'in':
            entries = [_entry(self.bank, debit=amount), _entry(subject, credit=amount, **aux)]
        else:
            entries = [_entry(subject, debit=amount, **aux), _entry(self.bank, credit=amount)]
        return create_voucher(
            voucher_date=voucher_date, summary='趋势测试', entries=entries, book=self.book
        )

    @staticmethod
    def _bucket(trend, month):
        return next(row for row in trend['months'] if row['month'] == month)

    def test_monthly_aggregation_by_project(self):
        self._post(date(YEAR, 1, 15), subject=self.revenue, amount='1000', direction='in', project_id=str(self.ap1.id))
        self._post(date(YEAR, 2, 10), subject=self.cost_subject, amount='400', direction='out', project_id=str(self.ap1.id))
        self._post(date(YEAR, 2, 20), subject=self.revenue, amount='300', direction='in', project_id=str(self.ap2.id))

        trend = portfolio_monthly_trend(book=self.book, year=YEAR)

        self.assertEqual(len(trend['months']), 12)
        self.assertEqual(trend['range_start'], '2026-01')
        self.assertEqual(trend['range_end'], '2026-12')

        jan = self._bucket(trend, '2026-01')
        self.assertEqual(jan['revenue'], 1000.0)
        self.assertEqual(jan['cost'], 0.0)

        feb = self._bucket(trend, '2026-02')
        self.assertEqual(feb['revenue'], 300.0)
        self.assertEqual(feb['cost'], 400.0)

        mar = self._bucket(trend, '2026-03')
        self.assertEqual(mar['revenue'], 0.0)

        self.assertEqual(trend['totals']['revenue'], 1300.0)
        self.assertEqual(trend['totals']['cost'], 400.0)
        self.assertEqual(trend['totals']['gross_margin'], 900.0)

    def test_voucher_without_project_excluded(self):
        self._post(date(YEAR, 1, 15), subject=self.revenue, amount='1000', direction='in', project_id=str(self.ap1.id))
        # 无项目凭证（手工费用等非项目支出）不得计入组合趋势
        self._post(date(YEAR, 1, 16), subject=self.revenue, amount='777', direction='in')

        trend = portfolio_monthly_trend(book=self.book, year=YEAR)
        self.assertEqual(trend['totals']['revenue'], 1000.0)

    def test_year_filter_excludes_other_years(self):
        self._post(date(2025, 12, 20), subject=self.revenue, amount='500', direction='in', project_id=str(self.ap1.id))
        self._post(date(YEAR, 3, 5), subject=self.revenue, amount='200', direction='in', project_id=str(self.ap1.id))

        trend_2026 = portfolio_monthly_trend(book=self.book, year=YEAR)
        self.assertEqual(trend_2026['totals']['revenue'], 200.0)
        self.assertEqual(self._bucket(trend_2026, '2026-12')['revenue'], 0.0)

        trend_2025 = portfolio_monthly_trend(book=self.book, year=2025)
        self.assertEqual(trend_2025['range_start'], '2025-01')
        self.assertEqual(trend_2025['totals']['revenue'], 500.0)

    def test_scope_ids_limit_and_empty_returns_zero_fill(self):
        self._post(date(YEAR, 1, 5), subject=self.revenue, amount='600', direction='in', project_id=str(self.ap1.id))
        self._post(date(YEAR, 1, 6), subject=self.revenue, amount='400', direction='in', project_id=str(self.ap2.id))

        only_ap1 = portfolio_monthly_trend(
            book=self.book, year=YEAR, accounting_project_ids=[self.ap1.id]
        )
        self.assertEqual(only_ap1['totals']['revenue'], 600.0)

        none_visible = portfolio_monthly_trend(
            book=self.book, year=YEAR, accounting_project_ids=[]
        )
        self.assertEqual(len(none_visible['months']), 12)
        self.assertEqual(none_visible['totals']['revenue'], 0.0)
        self.assertEqual(none_visible['budget_expenditure_total'], 0.0)
        self.assertEqual(none_visible['spend_rate'], 0.0)

    def test_budget_reference_and_spend_rate(self):
        self._post(date(YEAR, 2, 10), subject=self.cost_subject, amount='400', direction='out', project_id=str(self.ap1.id))
        ProjectBudgetLine.objects.create(
            project=self.project,
            direction='expenditure',
            expense_type='材料费',
            budget_amount=Decimal('1000.00'),
            budget_year=YEAR,
        )

        trend = portfolio_monthly_trend(book=self.book, year=YEAR)
        self.assertEqual(trend['budget_expenditure_total'], 1000.0)
        self.assertEqual(trend['spend_rate'], 40.0)
