# -*- coding: utf-8 -*-
"""S119：撤销退货单拦草稿退款（审计 #08 收口）。

原状：purchase_api/sales_api 撤销（approved→cancelled）时只拦
status='completed' 的退款单——ReturnRefund 默认 draft，草稿退款悬空：
退货单已撤销，草稿退款仍可完成付款，钱出去了单已撤销。

修法：拦截所有非 cancelled 退款单（draft/completed），错误消息带单号。
cancelled 退款单不拦（已取消的退款不影响撤销）。

用 RequestFactory 直调 API 函数——测的是状态机逻辑本身，鉴权不在
本审计范围（对象级范围 superuser 跳过）。
"""
from datetime import date
from decimal import Decimal

from django.test import RequestFactory

from core.erp.base_model import Account, Client, Supplier, Warehouse
from core.erp.finance_model import ReturnRefund
from core.erp.purchase_api import update_purchase_return_status
from core.erp.purchase_model import PurchaseIn, PurchaseOrder, PurchaseReturn
from core.erp.sales_api import update_sales_return_status
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn
from core.erp.common_schema import StatusUpdateSchema
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ReturnRefundDraftGuardS119TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s119', password='x', is_superuser=True)
        cls.rf = RequestFactory()
        cls.warehouse = Warehouse.objects.create(number='W-S119', name='S119仓')
        cls.customer = Client.objects.create(number=Client.get_number(), name='S119客户')
        cls.supplier = Supplier.objects.create(number=Supplier.get_number(), name='S119供应商')
        cls.account = Account.objects.create(
            number='A-S119', name='S119账户', type='bank_account',
            balance_amount=Decimal('1000'), initial_balance_amount=Decimal('1000'),
            has_balance=True,
        )

    def _make_purchase_chain(self, number: str) -> PurchaseReturn:
        po = PurchaseOrder.objects.create(
            number=PurchaseOrder.get_number(), supplier=self.supplier,
            warehouse=self.warehouse, order_date=date.today(),
            total_amount=Decimal('100'), status='completed',
            sys_creator_id=self.user.id,
        )
        pi = PurchaseIn.objects.create(
            number=f'PI-{number}', purchase_order=po, supplier=self.supplier,
            warehouse=self.warehouse, in_date=date.today(),
            total_amount=Decimal('100'), paid_amount=Decimal('0'),
            status='completed', sys_creator_id=self.user.id,
        )
        return PurchaseReturn.objects.create(
            number=f'PR-{number}', purchase_in=pi, supplier=self.supplier,
            warehouse=self.warehouse, return_date=date.today(),
            total_amount=Decimal('100'), refund_amount=Decimal('0'),
            status='approved', sys_creator_id=self.user.id,
        )

    def _make_sales_chain(self, number: str) -> SalesReturn:
        so = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=self.customer,
            warehouse=self.warehouse, order_date=date.today(),
            total_amount=Decimal('100'), status='completed',
            sys_creator_id=self.user.id,
        )
        sout = SalesOut.objects.create(
            number=f'SO-{number}', sales_order=so, client=self.customer,
            warehouse=self.warehouse, out_date=date.today(),
            total_amount=Decimal('100'), received_amount=Decimal('0'),
            status='completed', sys_creator_id=self.user.id,
        )
        return SalesReturn.objects.create(
            number=f'SR-{number}', sales_out=sout, client=self.customer,
            warehouse=self.warehouse, return_date=date.today(),
            total_amount=Decimal('100'), refund_amount=Decimal('0'),
            status='approved', sys_creator_id=self.user.id,
        )

    def _refund(self, number: str, status: str, *, pr=None, sr=None) -> ReturnRefund:
        return ReturnRefund.objects.create(
            number=f'RR-{number}',
            refund_type='refund' if sr else 'payment_refund',
            sales_return=sr, purchase_return=pr,
            account=self.account, refund_date=date.today(),
            amount=Decimal('50'), status=status,
            sys_creator_id=self.user.id,
        )

    def _put_status(self, fn, return_id: str):
        req = self.rf.put(f'/x/{return_id}/status', content_type='application/json')
        req.auth = self.user
        return fn(req, return_id, StatusUpdateSchema(status='cancelled'))

    # ---------- 采购退货单 ----------

    def test_purchase_revoke_blocked_by_draft_refund(self):
        pr = self._make_purchase_chain('P1')
        rr = self._refund('P1D', 'draft', pr=pr)
        with self.assertRaises(Exception) as ctx:
            self._put_status(update_purchase_return_status, str(pr.id))
        self.assertIn('草稿（进行中）', str(ctx.exception))
        self.assertIn(rr.number, str(ctx.exception))
        pr.refresh_from_db()
        self.assertEqual(pr.status, 'approved')

    def test_purchase_revoke_blocked_by_completed_refund(self):
        pr = self._make_purchase_chain('P2')
        self._refund('P2C', 'completed', pr=pr)
        with self.assertRaises(Exception) as ctx:
            self._put_status(update_purchase_return_status, str(pr.id))
        self.assertIn('已完成', str(ctx.exception))
        pr.refresh_from_db()
        self.assertEqual(pr.status, 'approved')

    def test_purchase_revoke_allowed_with_cancelled_refund(self):
        pr = self._make_purchase_chain('P3')
        self._refund('P3X', 'cancelled', pr=pr)
        self._put_status(update_purchase_return_status, str(pr.id))
        pr.refresh_from_db()
        self.assertEqual(pr.status, 'cancelled')

    # ---------- 销售退货单 ----------

    def test_sales_revoke_blocked_by_draft_refund(self):
        sr = self._make_sales_chain('S1')
        rr = self._refund('S1D', 'draft', sr=sr)
        with self.assertRaises(Exception) as ctx:
            self._put_status(update_sales_return_status, str(sr.id))
        self.assertIn('草稿（进行中）', str(ctx.exception))
        self.assertIn(rr.number, str(ctx.exception))
        sr.refresh_from_db()
        self.assertEqual(sr.status, 'approved')

    def test_sales_revoke_allowed_with_cancelled_refund(self):
        sr = self._make_sales_chain('S2')
        self._refund('S2X', 'cancelled', sr=sr)
        self._put_status(update_sales_return_status, str(sr.id))
        sr.refresh_from_db()
        self.assertEqual(sr.status, 'cancelled')
