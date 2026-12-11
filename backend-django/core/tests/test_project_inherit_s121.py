# -*- coding: utf-8 -*-
"""S121b：项目来源继承兜底（审计 #04，方案 A）。

开启「单据项目必填」后，审核门闸在校验前先从上游单据链自动继承
项目（发票/收付款 → 出入库 → 订单）——人工选填压缩到订单源头。
"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Client, Warehouse
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject
from core.erp.project_policy import (
    assert_doc_project_required,
    inherit_project_from_source,
)
from core.erp.invoice_model import TaxInvoice
from core.erp.sales_model import SalesOrder, SalesOut
from core.system_config.system_config_service import SystemConfigService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ProjectInheritS121TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='proj_s121', password='x')
        cls.warehouse = Warehouse.objects.create(number='W-S121', name='S121仓')
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S121客户', sys_creator_id=cls.user.id
        )
        cls.project = AccountingProject.objects.create(
            book=ensure_default_book(), code='P-S121', name='S121项目',
            sys_creator_id=cls.user.id,
        )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        SystemConfigService.set_values('erp_project', {'require_project_on_docs': 'true'})

    @classmethod
    def tearDownClass(cls):
        SystemConfigService.set_values('erp_project', {'require_project_on_docs': 'false'})
        SystemConfigService.invalidate('erp_project')
        super().tearDownClass()

    def _invoice_no_project(self) -> TaxInvoice:
        return TaxInvoice.objects.create(
            invoice_no=f'INV-S121-{TaxInvoice.objects.count() + 1}',
            direction='output', invoice_type='normal',
            invoice_date=date.today(),
            buyer_name='买方', seller_name='卖方',
            amount=Decimal('100'), tax_amount=Decimal('13'),
            total_amount=Decimal('113'),
            status='draft', sys_creator_id=self.user.id,
        )

    def test_invoice_inherits_project_via_chain(self):
        """发票 → 出库 → 订单（订单带项目）：门闸继承后通过并写回。"""
        order = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=self.customer,
            warehouse=self.warehouse, order_date=date.today(),
            total_amount=Decimal('113'), status='approved',
            project_id=str(self.project.id), project_name='S121项目',
            sys_creator_id=self.user.id,
        )
        so = SalesOut.objects.create(
            number=f'SO-S121-{SalesOut.objects.count() + 1}',
            sales_order=order, client=self.customer,
            warehouse=self.warehouse, out_date=date.today(),
            total_amount=Decimal('113'), received_amount=Decimal('0'),
            status='approved', sys_creator_id=self.user.id,
        )
        inv = self._invoice_no_project()
        inv.sales_out = so
        # 诊断：继承函数直接调用
        # 模拟审核门闸（S120 发票登记分支传 new_status='approved'）
        assert_doc_project_required(inv, doc_label='税务发票', new_status='approved')
        inv.refresh_from_db()
        self.assertEqual(str(inv.project_id), str(self.project.id))
        self.assertEqual(inv.project_name, 'S121项目')

    def test_no_source_project_still_rejected(self):
        """全链无项目 → 仍 400（继承只是兜底，不豁免校验）。"""
        order = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=self.customer,
            warehouse=self.warehouse, order_date=date.today(),
            total_amount=Decimal('113'), status='approved',
            sys_creator_id=self.user.id,
        )
        so = SalesOut.objects.create(
            number=f'SO-S121-{SalesOut.objects.count() + 1}',
            sales_order=order, client=self.customer,
            warehouse=self.warehouse, out_date=date.today(),
            total_amount=Decimal('113'), received_amount=Decimal('0'),
            status='approved', sys_creator_id=self.user.id,
        )
        inv = self._invoice_no_project()
        inv.sales_out = so
        with self.assertRaises(BusinessException) as ctx:
            assert_doc_project_required(inv, doc_label='税务发票', new_status='approved')
        self.assertIn('未选择项目', str(ctx.exception))

    def test_existing_project_not_overwritten(self):
        order = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=self.customer,
            warehouse=self.warehouse, order_date=date.today(),
            total_amount=Decimal('113'), status='approved',
            project_id=str(self.project.id), project_name='S121项目',
            sys_creator_id=self.user.id,
        )
        so = SalesOut.objects.create(
            number=f'SO-S121-{SalesOut.objects.count() + 1}',
            sales_order=order, client=self.customer,
            warehouse=self.warehouse, out_date=date.today(),
            total_amount=Decimal('113'), received_amount=Decimal('0'),
            status='approved', project_id=str(self.project.id),
            project_name='S121项目', sys_creator_id=self.user.id,
        )
        inv = self._invoice_no_project()
        inv.sales_out = so
        inv.project_id = str(self.project.id)
        inv.project_name = '已有名'
        self.assertFalse(inherit_project_from_source(inv))
        self.assertEqual(inv.project_name, '已有名')
