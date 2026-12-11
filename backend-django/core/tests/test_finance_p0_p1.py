# -*- coding: utf-8 -*-
"""
财务域 P0 / P1 整改项回归测试。

覆盖：
- FIN-P0-01 凭证取号（序列不重复）
- FIN-P0-02 借贷不平凭证被拒绝
- FIN-P0-03 期末结账拦截未记账凭证 / 反结账
- FIN-P0-04 期初余额不平衡默认阻断，force 才能保存
- FIN-P0-05 资产负债表给出平衡标识与差额
- FIN-P1-05 利润表完整行次与净利润
- FIN-P1-07 财务操作审计日志（写入字段 + 查询过滤）
"""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from common.business_exceptions import BusinessException
from core.erp.finance_audit_service import list_logs
from core.erp.finance_audit_service import record as audit
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountSubject
from core.erp.ledger_reports import balance_sheet, income_statement
from core.erp.ledger_service import (
    SUBJ_CASH,
    _entry,
    close_period,
    create_voucher,
    ensure_default_subjects,
    get_or_create_period,
    get_subject,
    next_voucher_number,
    reopen_period,
    save_opening_balances,
    void_voucher,
)
from core.tests.tenant_test_base import TenantTestBase

YEAR = 2026
MONTH = 3


class FinanceRegressionTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        get_or_create_period(YEAR, MONTH, book=cls.book)
        cls.cash = get_subject(SUBJ_CASH, book=cls.book)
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

    def _voucher_date(self, day: int = 10) -> date:
        return date(YEAR, MONTH, day)

    def _post(self, entries, *, status='posted', number=None, summary='回归测试'):
        return create_voucher(
            voucher_date=self._voucher_date(),
            summary=summary,
            entries=entries,
            source_type='manual',
            status=status,
            number=number,
            book=self.book,
        )

    # ---------- FIN-P0-01 凭证取号 ----------
    def test_voucher_number_is_unique(self):
        numbers = {
            next_voucher_number(book=self.book, voucher_date=self._voucher_date(), voucher_word='记')
            for _ in range(5)
        }
        self.assertEqual(len(numbers), 5, '凭证号出现重复，取号失序')

    # ---------- FIN-P0-02 借贷平衡校验 ----------
    def test_create_voucher_rejects_unbalanced_entries(self):
        entries = [
            _entry(self.cash, debit=Decimal('100')),
            _entry(self.income, credit=Decimal('90')),
        ]
        with self.assertRaises(BusinessException):
            self._post(entries)

    # ---------- FIN-P0-04 期初 + FIN-P1-07 审计 ----------
    def test_opening_balance_requires_force_and_audits(self):
        rows = [
            {
                'subject_id': str(self.cash.id),
                'opening_debit': Decimal('100'),
                'opening_credit': Decimal('0'),
            }
        ]
        with self.assertRaises(BusinessException):
            save_opening_balances(rows, book=self.book, year=YEAR, month=MONTH)
        self.assertFalse(
            list_logs(biz_type='opening').exists(), '不平衡被拒绝时不应留下成功日志'
        )

        result = save_opening_balances(
            rows, book=self.book, year=YEAR, month=MONTH, force=True
        )
        self.assertTrue(result['forced'])
        self.assertTrue(
            list_logs(biz_type='opening', action='force_save').exists(),
            '强制保存期初必须留痕',
        )

    # ---------- FIN-P0-03 结账 / 反结账 + FIN-P1-07 审计 ----------
    def test_close_period_blocks_unposted_voucher_then_reopen(self):
        voucher = self._post(
            [
                _entry(self.cash, debit=Decimal('50')),
                _entry(self.income, credit=Decimal('50')),
            ],
            status='draft',
        )

        with self.assertRaises(BusinessException):
            close_period(YEAR, MONTH, book=self.book, require_pl_closed=False)

        void_voucher(voucher)
        period = close_period(YEAR, MONTH, book=self.book, require_pl_closed=False)
        self.assertEqual(period.status, 'closed')
        self.assertTrue(
            list_logs(biz_type='period', action='close').exists(), '结账必须留痕'
        )

        reopened = reopen_period(YEAR, MONTH, book=self.book, operator='tester')
        self.assertEqual(reopened.status, 'open')
        self.assertTrue(
            list_logs(biz_type='period', action='reopen').exists(), '反结账必须留痕'
        )

    # ---------- FIN-P0-05 资产负债表 ----------
    def test_balance_sheet_exposes_balance_status(self):
        empty = balance_sheet(book=self.book, as_of=self._voucher_date())
        self.assertEqual(empty['diff'], Decimal('0'))
        self.assertTrue(empty['balanced'])

        # 只挂收入未结转损益：资产虚增 100，报表必须报不平且给出结转提示
        self._post(
            [
                _entry(self.cash, debit=Decimal('100')),
                _entry(self.income, credit=Decimal('100')),
            ]
        )
        bs = balance_sheet(book=self.book, as_of=self._voucher_date())
        self.assertFalse(bs['balanced'])
        self.assertEqual(bs['diff'], Decimal('100'))
        self.assertIn('结转', bs['hint'])

    def test_period_close_check_includes_bs_identity(self):
        from core.erp.ledger_gap import enhanced_period_checks

        self._post(
            [
                _entry(self.cash, debit=Decimal('100')),
                _entry(self.income, credit=Decimal('100')),
            ]
        )
        checks = {c['code']: c for c in enhanced_period_checks(self.book, YEAR, MONTH)}
        self.assertIn('bs_identity', checks)
        self.assertEqual(checks['bs_identity']['level'], 'error')
        self.assertNotEqual(checks['bs_identity'].get('diff'), Decimal('0'))

    # ---------- FIN-P1-05 利润表 ----------
    def test_income_statement_has_full_lines_and_net_profit(self):
        self._post(
            [
                _entry(self.cash, debit=Decimal('1000')),
                _entry(self.income, credit=Decimal('1000')),
            ]
        )
        self._post(
            [
                _entry(self.expense, debit=Decimal('200')),
                _entry(self.cash, credit=Decimal('200')),
            ]
        )

        report = income_statement(book=self.book, year=YEAR, month=MONTH)
        codes = [line['line_code'] for line in report['lines']]
        self.assertIn('I6001', codes, '缺少「营业利润」行')
        self.assertIn('I6003', codes, '缺少「净利润」行')
        self.assertEqual(report['net_profit'], Decimal('800'))

    # ---------- FIN-P1-07 审计日志查询 ----------
    def test_audit_log_records_operator_and_ip(self):
        request = SimpleNamespace(
            auth=SimpleNamespace(id='u-1', name='张三'),
            META={'REMOTE_ADDR': '10.0.0.9', 'HTTP_X_FORWARDED_FOR': '203.0.113.7, 10.0.0.9'},
        )
        audit(
            biz_type='voucher',
            action='void',
            biz_id='v-1',
            biz_number='记-202603-0001',
            request=request,
            remark='单元测试',
        )

        log = list_logs(biz_type='voucher', action='void', biz_id='v-1').first()
        self.assertIsNotNone(log)
        self.assertEqual(log.operator_id, 'u-1')
        self.assertEqual(log.operator_name, '张三')
        self.assertEqual(log.ip_address, '203.0.113.7', '应取 X-Forwarded-For 首个地址')
        self.assertEqual(log.remark, '单元测试')

        # 过滤条件生效
        self.assertFalse(list_logs(biz_type='voucher', action='void', operator_name='李四').exists())
