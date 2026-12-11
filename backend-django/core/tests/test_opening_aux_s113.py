# -*- coding: utf-8 -*-
"""S113：期初辅助维 + 辅助余额三段式（审计 #09 + #10 收口）。

审计 #10：OpeningBalanceRowSchema 只收 subject_id + 金额——而底层
SubjectBalance 模型、_balance_aux_keys、_apply_balance_delta、
roll_forward_balances 早已支持按辅助维分桶，纯入口没暴露。
审计 #09：aux_ledger 只统计当月 VoucherEntry 发生额，期初/跨期全缺。

本测试钉住的语义：
1. 期初可按 aux 拆行保存、列表按桶展开回显（含维度名称）；
   原实现 list 用 subject_id 建 map，aux 桶行互相覆盖、根本显示不出；
2. 期初带假/停用维度 ID 被拒（S110 同一把尺，脏维度不进余额表）；
3. aux_ledger 三段式：期初（滚存缓存桶）+ 本期（凭证明细实算）+
   期末（期初+本期），无 aux 行为向后兼容。
"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.dept.dept_model import Dept
from core.erp.base_model import Client
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountSubject, AccountingProject
from core.erp.ledger_reports import aux_ledger
from core.erp.ledger_service import (
    create_voucher,
    list_opening_balances,
    save_opening_balances,
)
from core.tests.tenant_test_base import TenantTestBase

YEAR, MONTH = 2026, 3


class OpeningAuxS113TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        cls.dept_a = Dept.objects.create(name='S113部门A', status=True)
        cls.dept_b = Dept.objects.create(name='S113部门B', status=True)
        cls.client_ok = Client.objects.create(
            name='S113客户', number='C-S113', is_active=True
        )
        cls.client_disabled = Client.objects.create(
            name='S113停用客户', number='C-S113-X', is_active=False
        )
        cls.project_disabled = AccountingProject.objects.create(
            book=cls.book, code='P-S113-X', name='S113停用项目', is_enabled=False
        )
        cls.subj = AccountSubject.objects.create(
            book=cls.book, code='9904', name='S113测试科目',
            subject_type='cost', balance_direction='debit', level=1,
            is_leaf=True, is_enabled=True,
        )
        cls.subj_credit = AccountSubject.objects.create(
            book=cls.book, code='9905', name='S113贷方科目',
            subject_type='liability', balance_direction='credit', level=1,
            is_leaf=True, is_enabled=True,
        )

    # ---------- #10 期初辅助维 ----------

    def test_opening_with_aux_rows_saved_and_listed(self):
        rows = [
            {
                'subject_id': str(self.subj.id),
                'opening_debit': Decimal('100'),
                'aux_dept_id': str(self.dept_a.id),
            },
            {
                'subject_id': str(self.subj.id),
                'opening_debit': Decimal('200'),
                'aux_dept_id': str(self.dept_b.id),
            },
        ]
        save_opening_balances(rows, book=self.book, year=YEAR, month=MONTH, force=True)

        listed = list_opening_balances(book=self.book, year=YEAR, month=MONTH)
        dept_rows = [r for r in listed if r['subject_code'] == '9904']
        # 原实现：dict 按 subject_id 建 map——两个 aux 桶互相覆盖只剩 1 行
        self.assertEqual(len(dept_rows), 2)
        by_dept = {r['aux_dept_id']: r for r in dept_rows}
        self.assertEqual(by_dept[str(self.dept_a.id)]['opening_debit'], Decimal('100'))
        self.assertEqual(by_dept[str(self.dept_b.id)]['opening_debit'], Decimal('200'))
        self.assertEqual(by_dept[str(self.dept_a.id)]['aux_dept_name'], 'S113部门A')

    def test_plain_subject_row_still_listed_without_aux(self):
        rows = [{'subject_id': str(self.subj.id), 'opening_debit': Decimal('50')}]
        save_opening_balances(rows, book=self.book, year=YEAR, month=MONTH, force=True)
        listed = list_opening_balances(book=self.book, year=YEAR, month=MONTH)
        plain = [r for r in listed if r['subject_code'] == '9904']
        self.assertEqual(len(plain), 1)
        self.assertIsNone(plain[0]['aux_dept_id'])
        self.assertIsNone(plain[0]['aux_dept_name'])

    def test_opening_rejects_inactive_aux(self):
        with self.assertRaises(BusinessException) as ctx:
            save_opening_balances(
                [{
                    'subject_id': str(self.subj.id),
                    'opening_debit': Decimal('10'),
                    'aux_customer_id': str(self.client_disabled.id),
                }],
                book=self.book, year=YEAR, month=MONTH, force=True,
            )
        self.assertIn('客户', ctx.exception.message)

    def test_opening_rejects_non_uuid_aux(self):
        with self.assertRaises(BusinessException) as ctx:
            save_opening_balances(
                [{
                    'subject_id': str(self.subj.id),
                    'opening_debit': Decimal('10'),
                    'aux_project_id': 'import: fake',
                }],
                book=self.book, year=YEAR, month=MONTH, force=True,
            )
        self.assertIn('非法', ctx.exception.message)

    # ---------- #09 辅助余额三段式 ----------

    def test_aux_ledger_opening_period_closing(self):
        save_opening_balances(
            [{
                'subject_id': str(self.subj.id),
                'opening_debit': Decimal('100'),
                'aux_dept_id': str(self.dept_a.id),
            }],
            book=self.book, year=YEAR, month=MONTH, force=True,
        )
        create_voucher(
            voucher_date=date(YEAR, MONTH, 10),
            summary='S113 辅助凭证',
            entries=[
                {'subject': self.subj, 'debit_amount': Decimal('50'),
                 'aux_dept_id': str(self.dept_a.id), 'aux_dept_name': 'S113部门A'},
                {'subject': self.subj_credit, 'credit_amount': Decimal('50')},
            ],
            status='posted',
            auto_post=True,
            book=self.book,
        )
        rows = aux_ledger(book=self.book, aux_type='dept', year=YEAR, month=MONTH)
        row = next(r for r in rows if r['aux_id'] == str(self.dept_a.id))
        self.assertEqual(row['opening_debit'], Decimal('100'))
        self.assertEqual(row['period_debit'], Decimal('50'))
        self.assertEqual(row['closing_debit'], Decimal('150'))
        self.assertEqual(row['balance'], Decimal('150'))

    def test_aux_ledger_backward_compatible_without_opening(self):
        """没录期初的桶：期初为 0、期末=本期（原行为字段兼容）。"""
        create_voucher(
            voucher_date=date(YEAR, MONTH, 10),
            summary='S113 无期初凭证',
            entries=[
                {'subject': self.subj, 'debit_amount': Decimal('30'),
                 'aux_dept_id': str(self.dept_b.id), 'aux_dept_name': 'S113部门B'},
                {'subject': self.subj_credit, 'credit_amount': Decimal('30')},
            ],
            status='posted',
            auto_post=True,
            book=self.book,
        )
        rows = aux_ledger(book=self.book, aux_type='dept', year=YEAR, month=MONTH)
        row = next(r for r in rows if r['aux_id'] == str(self.dept_b.id))
        self.assertEqual(row['opening_debit'], Decimal('0'))
        self.assertEqual(row['period_debit'], Decimal('30'))
        self.assertEqual(row['closing_debit'], Decimal('30'))
