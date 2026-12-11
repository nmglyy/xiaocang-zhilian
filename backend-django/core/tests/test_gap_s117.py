# -*- coding: utf-8 -*-
"""S117：「部分解决」收尾扫荡（审计 #14/#15/#19/#21）。

- #15（高）：月结 arap_gl 往来对总账检查补单测（此前零覆盖），
  且汇总不一致时输出逐客商差异明细（个别错配不再被抵消掩盖）；
- #14（中）：预收（2203）/预付（1123）科目级并列对比（warn 级）；
- #21（高）：认证入口拦截红字/查验红冲；税局查验出「已红冲」回写
  业务状态（status='red' + is_red），业务与税局不再两张皮；
- #19（高）：赢单金额以实际订单为准（CRM/ERP 对账同源）。
"""
from datetime import date
from decimal import Decimal
from unittest.mock import MagicMock, patch

from core.erp.base_model import Client, Supplier, Warehouse
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_gap import enhanced_period_checks
from core.erp.ledger_model import AccountSubject, AccountingProject
from core.erp.ledger_service import create_voucher, ensure_default_subjects
from core.erp.invoice_model import TaxInvoice
from core.erp.invoice_service import certify_invoice
from core.erp.purchase_model import PurchaseIn, PurchaseOrder
from core.erp.sales_model import SalesOrder, SalesOut
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class LedgerGapS117TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        cls.user = User.objects.create(username='gap_s117', password='x')
        cls.warehouse = Warehouse.objects.create(number='W-S117', name='S117仓')
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S117客户', sys_creator_id=cls.user.id
        )
        cls.supplier = Supplier.objects.create(
            number=Supplier.get_number(), name='S117供应商', sys_creator_id=cls.user.id
        )
        cls.subj_ar, _ = AccountSubject.objects.get_or_create(
            book=cls.book, code='1122',
            defaults=dict(name='应收账款', subject_type='asset',
                          balance_direction='debit', level=1,
                          is_leaf=True, is_enabled=True),
        )
        cls.subj_ap, _ = AccountSubject.objects.get_or_create(
            book=cls.book, code='2202',
            defaults=dict(name='应付账款', subject_type='liability',
                          balance_direction='credit', level=1,
                          is_leaf=True, is_enabled=True),
        )
        cls.subj_rev = AccountSubject.objects.create(
            book=cls.book, code='9906', name='S117收入',
            subject_type='income', balance_direction='credit', level=1,
            is_leaf=True, is_enabled=True,
        )

    def _check(self, code: str) -> dict:
        checks = enhanced_period_checks(self.book, date.today().year, date.today().month)
        return next(c for c in checks if c['code'] == code)

    def _sales_out(self, amount: str) -> SalesOut:
        return SalesOut.objects.create(
            number=f'SO-OUT-S117-{SalesOut.objects.count() + 1}',
            client=self.customer, warehouse=self.warehouse,
            out_date=date.today(), total_amount=Decimal(amount),
            received_amount=Decimal('0'), status='approved',
            sys_creator_id=self.user.id,
        )

    def _post_ar_voucher(self, amount: str, customer: Client):
        """借 1122（挂客户辅助维）/ 贷收入——总账与子账对齐。"""
        create_voucher(
            voucher_date=date.today(),
            summary='S117 往来凭证',
            entries=[
                {'subject': self.subj_ar, 'debit_amount': Decimal(amount),
                 'aux_customer_id': str(customer.id), 'aux_customer_name': customer.name},
                {'subject': self.subj_rev, 'credit_amount': Decimal(amount)},
            ],
            status='posted', auto_post=True, book=self.book,
        )

    def test_arap_gl_consistent_when_voucher_matches(self):
        so = self._sales_out('300')
        self._post_ar_voucher('300', self.customer)
        check = self._check('arap_gl')
        self.assertEqual(check['level'], 'ok')
        self.assertEqual(Decimal(check['biz_ar']), Decimal('300'))
        self.assertEqual(Decimal(check['gl_ar']), Decimal('300'))

    def test_arap_gl_error_and_partner_detail_when_unmatched(self):
        """出库单有 open 但总账无凭证 → error + 逐客商明细定位。"""
        self._sales_out('300')
        check = self._check('arap_gl')
        self.assertEqual(check['level'], 'error')
        mism = check.get('partner_mismatches') or []
        self.assertTrue(mism)
        hit = next(x for x in mism if x['partner_id'] == str(self.customer.id))
        self.assertEqual(Decimal(hit['biz_open']), Decimal('300'))
        self.assertIn('S117客户', check['message'])

    def test_advance_gl_check_present(self):
        """#14：预收/预付科目级并列对比检查存在（warn 级不阻断）。"""
        check = self._check('advance_gl')
        self.assertIn(check['level'], ('ok', 'warn'))
        self.assertIn('gl_advance_receipt', check)


class InvoiceRedS117TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        cls.user = User.objects.create(username='inv_s117', password='x')
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S117红票客户', sys_creator_id=cls.user.id
        )
        cls.project = AccountingProject.objects.create(
            book=cls.book, code='P-S117', name='S117项目', is_enabled=True
        )

    def _invoice(self, **kwargs) -> TaxInvoice:
        defaults = dict(
            number=f'TI-S117-{TaxInvoice.objects.count() + 1}',
            direction='input', invoice_type='special',
            invoice_no=f'INV-S117-{TaxInvoice.objects.count() + 1}',
            invoice_date=date.today(),
            buyer_name='买方', seller_name='卖方',
            amount=Decimal('100'), tax_amount=Decimal('13'),
            total_amount=Decimal('113'),
            status='registered',
            sys_creator_id=self.user.id,
        )
        defaults.update(kwargs)
        return TaxInvoice.objects.create(**defaults)

    def test_certify_rejects_verify_red(self):
        """#21：认证入口拦截查验红冲/已作废（此前只有勾稽拦）。"""
        inv = self._invoice(verify_status='red')
        with self.assertRaises(Exception) as ctx:
            certify_invoice(inv, '2026-03')
        self.assertIn('禁止认证抵扣', str(ctx.exception))

    def test_certify_rejects_red_invoice(self):
        inv = self._invoice(status='red', is_red=True)
        with self.assertRaises(Exception) as ctx:
            certify_invoice(inv, '2026-03')
        self.assertIn('红字发票不可认证', str(ctx.exception))

    def test_verify_red_writes_back_business_status(self):
        """#21：税局查出已红冲 → 业务状态回写 red + is_red。"""
        from core.erp.invoice_verify_service import verify_invoice_with_bureau

        inv = self._invoice(status='matched')

        resp = MagicMock()
        resp.raise_for_status.return_value = None
        resp.json.return_value = {'verified': True, 'status': '红冲', 'message': '该票已红冲'}
        with patch('core.erp.invoice_verify_service._cfg', return_value='http://gw'), \
             patch('core.erp.invoice_verify_service.is_tax_bureau_verify_enabled', return_value=True), \
             patch('core.erp.invoice_verify_service.httpx.post', return_value=resp):
            result = verify_invoice_with_bureau(inv)

        self.assertEqual(result['verify_status'], 'red')
        inv.refresh_from_db()
        self.assertEqual(inv.verify_status, 'red')
        self.assertEqual(inv.status, 'red')
        self.assertTrue(inv.is_red)


class WinAmountS117TestCase(TenantTestBase):
    """#19：赢单金额以实际订单为准。"""

    @classmethod
    def setUpTestData(cls):
        from core.crm import crm_service as svc
        from core.crm.crm_model import CrmOpportunityStage

        cls.user = User.objects.create(username='crm_s117', password='x', is_superuser=True)
        cls.req = MagicMock(auth=cls.user)
        svc.ensure_default_stages(cls.req)
        cls.won_stage = CrmOpportunityStage.objects.filter(is_won=True).first()
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S117商机客户', sys_creator_id=cls.user.id
        )
        cls.warehouse = Warehouse.objects.create(number='W-S117B', name='S117仓B')

    def test_win_via_order_uses_order_amount(self):
        from core.crm import crm_service as svc
        from core.crm.crm_model import CrmOpportunity
        from core.crm.crm_schema import CrmOpportunityWinIn
        from core.erp.sales_model import SalesOrder
        from datetime import date as d

        opp = CrmOpportunity.objects.create(
            name='S117商机', client=self.customer, owner_id=self.user.id,
            stage=self.won_stage, amount=Decimal('99999'),
            sys_creator_id=self.user.id,
        )
        order = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=self.customer,
            warehouse=self.warehouse, order_date=d.today(),
            total_amount=Decimal('555'), status='draft',
            sys_creator_id=self.user.id,
        )
        result = svc.win_opportunity(
            self.req, opp, CrmOpportunityWinIn(sales_order_id=str(order.id))
        )
        self.assertEqual(result.status, 'won')
        self.assertEqual(result.amount, Decimal('555'))
