# -*- coding: utf-8 -*-
"""
FIN-P1-04 银行存款余额调节表回归测试。

重点验证：存在四类未达账项时，对账单侧与账面侧调节后必须仍然勾平。
"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.bank_recon_service import (
    auto_match_bank_statements,
    bank_reconciliation_statement,
    match_bank_statement,
    unmatch_bank_statement,
)
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountSubject, BankStatementLine, JournalEntry
from core.erp.ledger_service import (
    SUBJ_BANK,
    _entry,
    create_voucher,
    ensure_default_subjects,
    get_or_create_period,
    get_subject,
)
from core.tests.tenant_test_base import TenantTestBase

YEAR = 2026
MONTH = 3


class BankReconciliationTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        get_or_create_period(YEAR, MONTH, book=cls.book)
        cls.bank = get_subject(SUBJ_BANK, book=cls.book)
        cls.income = (
            AccountSubject.objects.filter(
                book=cls.book, subject_type='income', is_leaf=True, is_enabled=True
            )
            .order_by('code')
            .first()
        )
        cls.expense = (
            AccountSubject.objects.filter(
                book=cls.book, subject_type='expense', is_leaf=True, is_enabled=True
            )
            .order_by('code')
            .first()
        )

    # ---------- 造数 ----------
    def _day(self, day: int) -> date:
        return date(YEAR, MONTH, day)

    def _journal(self, direction: str, amount, day: int = 10) -> JournalEntry:
        return JournalEntry.objects.create(
            book=self.book,
            journal_type='bank',
            entry_date=self._day(day),
            direction=direction,
            amount=Decimal(str(amount)),
            summary='测试日记账',
        )

    def _statement(self, direction: str, amount, day: int = 10) -> BankStatementLine:
        return BankStatementLine.objects.create(
            book=self.book,
            entry_date=self._day(day),
            direction=direction,
            amount=Decimal(str(amount)),
            summary='测试对账单',
        )

    def _book_in(self, amount, day: int = 10):
        return create_voucher(
            voucher_date=self._day(day),
            summary='银行收款',
            entries=[
                _entry(self.bank, debit=Decimal(str(amount))),
                _entry(self.income, credit=Decimal(str(amount))),
            ],
            source_type='manual',
            status='posted',
            book=self.book,
        )

    def _book_out(self, amount, day: int = 10):
        return create_voucher(
            voucher_date=self._day(day),
            summary='银行付款',
            entries=[
                _entry(self.expense, debit=Decimal(str(amount))),
                _entry(self.bank, credit=Decimal(str(amount))),
            ],
            source_type='manual',
            status='posted',
            book=self.book,
        )

    def _report(self, **kwargs):
        return bank_reconciliation_statement(book=self.book, year=YEAR, month=MONTH, **kwargs)

    def _build_full_scenario(self):
        """
        1) 双方都记 100 并勾对（非未达）
        2) 企业已收银行未收 50
        3) 企业已付银行未付 20
        4) 银行已收企业未收 30
        5) 银行已付企业未付 10
        """
        self._book_in(100)
        journal = self._journal('in', 100)
        matched = self._statement('in', 100)
        match_bank_statement(str(matched.id), str(journal.id), book=self.book)

        self._book_in(50)
        self._journal('in', 50)

        self._book_out(20)
        self._journal('out', 20)

        self._statement('in', 30)
        self._statement('out', 10)

    # ---------- 核心：未达账项下仍勾平 ----------
    def test_adjusted_balances_still_match_with_outstanding_items(self):
        self._build_full_scenario()
        report = self._report()

        self.assertEqual(report['book']['closing'], Decimal('130'))
        self.assertEqual(report['statement']['closing'], Decimal('120'))
        self.assertEqual(report['adjusted_statement'], Decimal('150'))
        self.assertEqual(report['adjusted_book'], Decimal('150'))
        self.assertTrue(report['balanced'])
        self.assertEqual(report['diff'], Decimal('0'))

    def test_outstanding_items_classified(self):
        self._build_full_scenario()
        report = self._report()

        self.assertEqual(report['book_in_bank_not']['count'], 1)
        self.assertEqual(report['book_in_bank_not']['amount'], Decimal('50'))
        self.assertEqual(report['book_out_bank_not']['count'], 1)
        self.assertEqual(report['book_out_bank_not']['amount'], Decimal('20'))
        self.assertEqual(report['bank_in_book_not']['count'], 1)
        self.assertEqual(report['bank_in_book_not']['amount'], Decimal('30'))
        self.assertEqual(report['bank_out_book_not']['count'], 1)
        self.assertEqual(report['bank_out_book_not']['amount'], Decimal('10'))

        # 明细可直接给页面渲染
        self.assertEqual(len(report['book_in_bank_not']['items']), 1)
        self.assertEqual(report['book_in_bank_not']['items'][0]['amount'], '50.00')

    def test_legacy_summary_fields_kept(self):
        self._build_full_scenario()
        report = self._report()
        for key in ('statement_count', 'statement_total', 'matched_count', 'unmatched_statement'):
            self.assertIn(key, report)
        self.assertEqual(report['statement_count'], 3)
        self.assertEqual(report['matched_count'], 1)

    # ---------- 自动勾对 ----------
    def test_auto_match_only_when_unique(self):
        # 同额两条日记账 → 无法唯一确定，必须跳过
        self._journal('in', 30)
        self._journal('in', 30)
        ambiguous = self._statement('in', 30)

        # 同额唯一 → 应自动勾对
        journal = self._journal('out', 10)
        clear = self._statement('out', 10)

        result = auto_match_bank_statements(
            book=self.book, year=YEAR, month=MONTH, date_tolerance_days=3
        )
        self.assertEqual(result['matched'], 1)
        self.assertEqual(result['skipped'], 1)

        clear.refresh_from_db()
        ambiguous.refresh_from_db()
        self.assertTrue(clear.is_matched)
        # 主键在库内以字符串存储，比较时统一转 str
        self.assertEqual(str(clear.matched_journal_id), str(journal.id))
        self.assertFalse(ambiguous.is_matched, '多候选时不能凭猜测勾对')
        self.assertIn('候选', result['skipped_items'][0]['reason'])

    def test_auto_match_respects_date_tolerance(self):
        self._journal('in', 40, day=1)
        line = self._statement('in', 40, day=28)

        result = auto_match_bank_statements(
            book=self.book, year=YEAR, month=MONTH, date_tolerance_days=3
        )
        line.refresh_from_db()
        self.assertEqual(result['matched'], 0)
        self.assertFalse(line.is_matched)

    # ---------- 手工勾对的边界 ----------
    def test_manual_match_guards_and_unmatch(self):
        line = self._statement('in', 100)
        out_journal = self._journal('out', 100)
        with self.assertRaises(BusinessException):
            match_bank_statement(str(line.id), str(out_journal.id), book=self.book)

        wrong_amount = self._journal('in', 90)
        with self.assertRaises(BusinessException):
            match_bank_statement(str(line.id), str(wrong_amount.id), book=self.book)

        journal = self._journal('in', 100)
        match_bank_statement(str(line.id), str(journal.id), book=self.book)

        # 同一条日记账不允许被重复勾对
        another = self._statement('in', 100)
        with self.assertRaises(BusinessException):
            match_bank_statement(str(another.id), str(journal.id), book=self.book)

        # 已勾对的对账单不再允许改挂
        with self.assertRaises(BusinessException):
            match_bank_statement(str(line.id), str(wrong_amount.id), book=self.book)

        unmatch_bank_statement(str(line.id), book=self.book)
        line.refresh_from_db()
        self.assertFalse(line.is_matched)
        self.assertIsNone(line.matched_journal_id)

        report = self._report()
        self.assertEqual(report['bank_in_book_not']['count'], 2)
        self.assertEqual(report['bank_in_book_not']['amount'], Decimal('200'))
