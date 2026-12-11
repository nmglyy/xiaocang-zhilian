# -*- coding: utf-8 -*-
"""S89：老板经营看板 Excel 导出（与看板同口径）。"""
from decimal import Decimal

from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_gap import boss_dashboard, boss_dashboard_export_rows
from core.erp.ledger_service import ensure_default_subjects
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S89BossDashboardExportTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s89_user', password='secret')
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)

    def test_dashboard_has_as_of(self):
        data = boss_dashboard(book=self.book)
        self.assertIn('as_of', data)
        self.assertEqual(data['book_id'], str(self.book.id))
        self.assertIn('cash_balance', data)
        self.assertIn('income_lines', data)

    def test_export_rows_include_kpi(self):
        rows = boss_dashboard_export_rows(book=self.book)
        self.assertGreaterEqual(len(rows), 7)
        items = {r['项目'] for r in rows if r.get('区块') == 'KPI'}
        self.assertIn('本年累计利润', items)
        self.assertIn('现金/银行余额', items)
        self.assertIn('应收余额', items)
        self.assertIn('应付余额', items)
        # 金额字段可序列化
        profit = next(r for r in rows if r['项目'] == '本年累计利润')
        self.assertIsInstance(profit['金额'], (int, float, Decimal))

    def test_export_matches_dashboard_cash(self):
        data = boss_dashboard(book=self.book)
        rows = boss_dashboard_export_rows(book=self.book)
        cash_row = next(r for r in rows if r['项目'] == '现金/银行余额')
        self.assertEqual(
            Decimal(str(cash_row['金额'])),
            Decimal(str(data['cash_balance'])),
        )
