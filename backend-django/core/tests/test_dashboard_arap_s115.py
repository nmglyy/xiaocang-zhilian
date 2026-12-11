# -*- coding: utf-8 -*-
"""S115：首页应收应付口径收敛（审计 #13 收口）。

审计 #13：dashboard 的欠款数字用「订单口径」（销售/采购订单总额−收付款），
AR/AP 子账用「出入库口径」（出库/入库单 open + 期初 − 退货贷项 − 预收）。
同一个客户首页说欠 1050、子账说欠 400——两个权威数字互相矛盾。

S115 修法：dashboard 的 `_get_client_receivable_amount` /
`_get_supplier_payable_amount` 直接复用子账权威口径
`partner_summaries().arrears_amount`，不再自算第二套。

测试用「订单口径干扰项」证明收敛：挂一张大额已审核订单（旧订单口径
会把它全额算进欠款），子账口径完全不认——期望值=期初+出库/入库单。
"""
from datetime import date
from decimal import Decimal

from core.erp.arap_service import partner_summaries
from core.erp.base_model import Client, Supplier
from core.erp.dashboard_api import (
    _get_client_receivable_amount,
    _get_supplier_payable_amount,
)
from core.erp.purchase_model import PurchaseIn, PurchaseOrder
from core.erp.sales_model import SalesOrder, SalesOut
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class DashboardArapConsistencyS115TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='dash_s115', password='x')
        # 客户夹具用 customer——cls.client 会被 TestCase 内置 HTTP client 遮蔽（S110 踩过的坑）
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S115客户',
            initial_arrears_amount=Decimal('100'), sys_creator_id=cls.user.id,
        )
        cls.supplier = Supplier.objects.create(
            number=Supplier.get_number(), name='S115供应商',
            initial_arrears_amount=Decimal('200'), sys_creator_id=cls.user.id,
        )
        from core.erp.base_model import Warehouse

        cls.warehouse = Warehouse.objects.create(number='W-S115', name='S115仓')

    def test_receivable_aligned_with_subledger(self):
        # 订单口径干扰项：旧实现会把它全额计入（1050）
        SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=self.customer,
            warehouse=self.warehouse, order_date=date.today(),
            total_amount=Decimal('1000'), status='approved',
            sys_creator_id=self.user.id,
        )
        # 子账口径的真实事实：出库单 300 未收
        SalesOut.objects.create(
            number='SO-OUT-S115-1', client=self.customer,
            warehouse=self.warehouse, out_date=date.today(),
            total_amount=Decimal('300'), received_amount=Decimal('0'),
            status='approved', sys_creator_id=self.user.id,
        )
        expected = Decimal('400')  # 期初 100 + 出库 open 300
        got = _get_client_receivable_amount(self.customer)
        self.assertEqual(got, expected)
        # 与子账汇总严格同源
        sub = partner_summaries(direction='receivable', partner_id=str(self.customer.id))
        self.assertEqual(got, sub[0]['arrears_amount'])

    def test_payable_aligned_with_subledger(self):
        PurchaseOrder.objects.create(
            number=PurchaseOrder.get_number(), supplier=self.supplier,
            warehouse=self.warehouse, order_date=date.today(),
            total_amount=Decimal('999'), status='approved',
            sys_creator_id=self.user.id,
        )
        PurchaseIn.objects.create(
            number='PI-S115-1', supplier=self.supplier,
            warehouse=self.warehouse, in_date=date.today(),
            total_amount=Decimal('500'), paid_amount=Decimal('0'),
            status='approved', sys_creator_id=self.user.id,
        )
        expected = Decimal('700')  # 期初 200 + 入库 open 500
        got = _get_supplier_payable_amount(self.supplier)
        self.assertEqual(got, expected)
        sub = partner_summaries(direction='payable', partner_id=str(self.supplier.id))
        self.assertEqual(got, sub[0]['arrears_amount'])

    def test_zero_when_no_open_documents(self):
        """没有出库单的客户：只剩期初（旧订单口径没有单时也返回期初，一致）。"""
        c = Client.objects.create(
            number=Client.get_number(), name='S115干净客户',
            initial_arrears_amount=Decimal('77'), sys_creator_id=self.user.id,
        )
        self.assertEqual(_get_client_receivable_amount(c), Decimal('77'))
