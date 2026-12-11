# -*- coding: utf-8 -*-
"""
FIN-P1-02 坏账计提回归测试。

重点验证：
- 按账龄分档计提的金额算得对、边界分档不越界
- 次月只补提差额、应收下降时冲回
- 重复计提被拒、作废后可重新计提
- 坏账准备作为备抵科目在资产负债表中是**减项**（不能虚增资产总计）
"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.bad_debt_service import (
    aging_bucket_key,
    bad_debt_provision_preview,
    create_bad_debt_provision,
    void_bad_debt_provision,
)
from core.erp.base_model import Client, Warehouse
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_reports import balance_sheet
from core.erp.ledger_service import (
    SUBJ_AR,
    SUBJ_BAD_DEBT_PROVISION,
    SUBJ_CREDIT_IMPAIRMENT_LOSS,
    _entry,
    create_voucher,
    ensure_default_subjects,
    get_or_create_period,
    get_subject,
)
from core.erp.sales_model import SalesOut
from core.tests.tenant_test_base import TenantTestBase

YEAR = 2026


class BadDebtProvisionTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        for month in (1, 2, 3, 4):
            get_or_create_period(YEAR, month, book=cls.book)

        cls.warehouse = Warehouse.objects.create(number='W-BD', name='坏账测试仓')
        cls.customer = Client.objects.create(
            number='C-BD',
            name='坏账测试客户',
            initial_arrears_amount=Decimal('1000.00'),
        )
        cls.ar = get_subject(SUBJ_AR, book=cls.book)
        cls.provision = get_subject(SUBJ_BAD_DEBT_PROVISION, book=cls.book)
        cls.loss = get_subject(SUBJ_CREDIT_IMPAIRMENT_LOSS, book=cls.book)
        # S110：辅助维度必须是真实对象（原来用占位 ID 会被维度校验拦截）
        from core.dept.dept_model import Dept
        from core.erp.ledger_model import AccountingProject

        cls.dept = Dept.objects.create(name='测试部门', status=True)
        cls.project = AccountingProject.objects.create(
            book=cls.book, code='P-BD', name='测试项目', is_enabled=True
        )

    # ---------- 造数 ----------
    def _sales_out(self, number: str, out_date: date, remaining) -> SalesOut:
        return SalesOut.objects.create(
            number=number,
            client=self.customer,
            warehouse=self.warehouse,
            out_date=out_date,
            total_amount=Decimal(str(remaining)),
            received_amount=Decimal('0'),
            status='approved',
        )

    def _aging_data(self):
        """四笔不同账龄的应收 + 客户期初欠款 1000。"""
        self._sales_out('SO-BD-1', date(YEAR, 3, 1), '500')    # 3月末账龄 30 天
        self._sales_out('SO-BD-2', date(YEAR, 2, 1), '300')    # 58 天
        self._sales_out('SO-BD-3', date(YEAR, 1, 5), '200')    # 85 天
        self._sales_out('SO-BD-4', date(2025, 11, 1), '100')   # 远超 90 天

    def _ar_balance(self, amount):
        """把应收账款做到账上（1122 启用客户核算，必须带客户辅助项）。"""
        income = get_subject('5001', book=self.book)
        # 5001 经营收入启用部门+项目辅助：测试造数补占位维，避免与业务必填冲突
        create_voucher(
            voucher_date=date(YEAR, 3, 1),
            summary='测试应收',
            entries=[
                _entry(
                    self.ar,
                    debit=Decimal(str(amount)),
                    aux_customer_id=str(self.customer.id),
                    aux_customer_name=self.customer.name,
                ),
                _entry(
                    income,
                    credit=Decimal(str(amount)),
                    aux_dept_id=str(self.dept.id),
                    aux_dept_name=self.dept.name,
                    aux_project_id=str(self.project.id),
                    aux_project_name=self.project.name,
                ),
            ],
            book=self.book,
        )

    # ---------- 用例 ----------
    def test_aging_bucket_boundaries(self):
        self.assertEqual(aging_bucket_key(0), 'within_30')
        self.assertEqual(aging_bucket_key(30), 'within_30')
        self.assertEqual(aging_bucket_key(31), 'within_60')
        self.assertEqual(aging_bucket_key(60), 'within_60')
        self.assertEqual(aging_bucket_key(61), 'within_90')
        self.assertEqual(aging_bucket_key(90), 'within_90')
        self.assertEqual(aging_bucket_key(91), 'over_90')

    def test_preview_calculates_required_balance_by_bucket(self):
        self._aging_data()
        preview = bad_debt_provision_preview(book=self.book, year=YEAR, month=3)

        amounts = {line['bucket']: line['receivable'] for line in preview['lines']}
        self.assertEqual(amounts['opening'], Decimal('1000.00'))
        self.assertEqual(amounts['within_30'], Decimal('500.00'))
        self.assertEqual(amounts['within_60'], Decimal('300.00'))
        self.assertEqual(amounts['within_90'], Decimal('200.00'))
        self.assertEqual(amounts['over_90'], Decimal('100.00'))

        # 默认比例：期初 50%、30天内 1%、60天 5%、90天 20%、90天以上 50%
        self.assertEqual(preview['receivable_total'], Decimal('2100.00'))
        self.assertEqual(preview['required_balance'], Decimal('610.00'))
        self.assertEqual(preview['opening_balance'], Decimal('0.00'))
        self.assertEqual(preview['provision_amount'], Decimal('610.00'))
        self.assertEqual(preview['action'], 'provision')

    def test_first_provision_posts_voucher(self):
        self._aging_data()
        result = create_bad_debt_provision(book=self.book, year=YEAR, month=3)

        self.assertEqual(result['provision_amount'], Decimal('610.00'))
        voucher_id = result['voucher_id']
        from core.erp.ledger_model import VoucherEntry

        entries = {e.subject.code: e for e in VoucherEntry.objects.filter(voucher_id=voucher_id)}
        self.assertEqual(entries[SUBJ_CREDIT_IMPAIRMENT_LOSS].debit_amount, Decimal('610.00'))
        self.assertEqual(entries[SUBJ_BAD_DEBT_PROVISION].credit_amount, Decimal('610.00'))

    def test_next_month_only_provisions_the_difference(self):
        self._aging_data()
        create_bad_debt_provision(book=self.book, year=YEAR, month=3)

        # 4 月所有单据账龄都变长一档，应有余额上升，但只需补提差额
        preview = bad_debt_provision_preview(book=self.book, year=YEAR, month=4)
        self.assertEqual(preview['opening_balance'], Decimal('610.00'))
        self.assertEqual(preview['required_balance'], Decimal('735.00'))
        self.assertEqual(preview['provision_amount'], Decimal('125.00'))

    def test_reversal_when_required_balance_drops(self):
        self._aging_data()
        create_bad_debt_provision(book=self.book, year=YEAR, month=3)

        zero_rates = {key: 0 for key in ('opening', 'within_30', 'within_60', 'within_90', 'over_90')}
        result = create_bad_debt_provision(book=self.book, year=YEAR, month=4, rates=zero_rates)

        self.assertEqual(result['required_balance'], Decimal('0.00'))
        self.assertEqual(result['provision_amount'], Decimal('-610.00'))
        self.assertEqual(result['action'], 'reversal')

        from core.erp.ledger_model import VoucherEntry

        entries = {e.subject.code: e for e in VoucherEntry.objects.filter(voucher_id=result['voucher_id'])}
        self.assertEqual(entries[SUBJ_BAD_DEBT_PROVISION].debit_amount, Decimal('610.00'))
        self.assertEqual(entries[SUBJ_CREDIT_IMPAIRMENT_LOSS].credit_amount, Decimal('610.00'))

    def test_duplicate_provision_rejected(self):
        self._aging_data()
        create_bad_debt_provision(book=self.book, year=YEAR, month=3)
        with self.assertRaises(BusinessException):
            create_bad_debt_provision(book=self.book, year=YEAR, month=3)

    def test_reprovision_after_void(self):
        self._aging_data()
        create_bad_debt_provision(book=self.book, year=YEAR, month=3)
        void_bad_debt_provision(book=self.book, year=YEAR, month=3)

        # 作废后期初已计提归零，可以重新按新比例计提。
        # 只覆盖 opening / over_90，其余区间仍走默认比例：
        # 1000×10% + 500×1% + 300×5% + 200×20% + 100×10% = 170
        result = create_bad_debt_provision(
            book=self.book, year=YEAR, month=3, rates={'over_90': 10, 'opening': 10}
        )
        self.assertEqual(result['opening_balance'], Decimal('0.00'))
        self.assertEqual(result['required_balance'], Decimal('170.00'))

    def test_invalid_rates_rejected(self):
        self._aging_data()
        with self.assertRaises(BusinessException):
            bad_debt_provision_preview(book=self.book, year=YEAR, month=3, rates={'over_90': 150})
        with self.assertRaises(BusinessException):
            bad_debt_provision_preview(book=self.book, year=YEAR, month=3, rates={'over_180': 10})

    def test_bad_debt_provision_is_a_contra_item_on_balance_sheet(self):
        """坏账准备必须减少资产，而不是被当成加项虚增资产总计。"""
        self._ar_balance('1000.00')
        self._aging_data()
        create_bad_debt_provision(book=self.book, year=YEAR, month=3)

        sheet = balance_sheet(book=self.book, as_of=date(YEAR, 3, 31))
        lines = {line['line_code']: line['amount'] for line in sheet['lines']}

        self.assertEqual(lines['A1122'], Decimal('1000.00'))
        self.assertEqual(lines['A1231'], Decimal('-610.00'))
        self.assertEqual(lines['A1129'], Decimal('390.00'))
        # 资产总计里应收账款按净额 390 计入，备抵科目不得加回
        self.assertEqual(sheet['total_assets'], Decimal('390.00'))

    def test_credit_impairment_loss_appears_on_income_statement(self):
        self._aging_data()
        create_bad_debt_provision(book=self.book, year=YEAR, month=3)

        from core.erp.ledger_reports import income_statement

        stmt = income_statement(book=self.book, year=YEAR, month=3)
        lines = {line['line_code']: line['amount'] for line in stmt['lines']}
        self.assertEqual(lines['I6701'], Decimal('-610.00'))
