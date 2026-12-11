# -*- coding: utf-8 -*-
"""S114：CRM 赢单/转单状态机收口（审计 #17 + #18）。

审计 #18（高）：win_opportunity 三个分支全空时直接标 won——
商机可无任何销售订单凭空赢单，销售漏斗失真。
审计 #17（中）：convert_quote_to_sales_order 允许 draft 报价转单，
且把 draft/sent 报价伪造成 accepted + accepted_at=now——
制造从未发生的「客户接受」。

钉住的语义：
1. 赢单必须三选一挂订单来源（报价/订单/建草稿单），全空拒绝；
2. draft 报价不可转单；sent/accepted 可转；转单不改报价状态；
   accepted_at 只能由 accept_quote 产生。
"""
from datetime import date
from decimal import Decimal

from core.crm import crm_quote_service as quote_svc
from core.crm import crm_service as svc
from core.crm.crm_model import CrmOpportunity, CrmOpportunityStage, CrmQuote, CrmQuoteLine
from core.erp.base_model import Client
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.sales_model import SalesOrder
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User
from django.core.exceptions import ObjectDoesNotExist


class _Req:
    def __init__(self, user):
        self.auth = user


class CrmWinStateMachineS114TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(
            username='crm_s114', password='x', is_superuser=True, is_active=True
        )
        cls.req = _Req(cls.user)
        svc.ensure_default_stages(cls.req)
        cls.won_stage = CrmOpportunityStage.objects.filter(is_won=True).first()
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S114客户', sys_creator_id=cls.user.id
        )
        cls.warehouse = Warehouse.objects.create(number='W-S114', name='S114仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.goods = Goods.objects.create(number='G-S114', name='S114货', unit=cls.unit)

    def _opportunity(self) -> CrmOpportunity:
        return CrmOpportunity.objects.create(
            name=f'S114商机-{CrmOpportunity.objects.count() + 1}',
            client=self.customer,
            owner_id=self.user.id,
            stage=self.won_stage,
            sys_creator_id=self.user.id,
        )

    def _quote(self, status: str) -> CrmQuote:
        from django.utils import timezone

        quote = CrmQuote.objects.create(
            quote_no=f'QT-S114-{CrmQuote.objects.count() + 1}',
            name='S114报价',
            client=self.customer,
            amount=Decimal('1000'),
            status=status,
            # accepted 状态必须由正规 accept 动作产生（转单不再伪造），
            # 夹具直接造 accepted 时要自带 accepted_at
            accepted_at=timezone.now() if status == 'accepted' else None,
            sys_creator_id=self.user.id,
        )
        CrmQuoteLine.objects.create(
            quote=quote, goods=self.goods, unit=self.unit,
            quantity=Decimal('1'), price=Decimal('1000'),
            line_no=1, sys_creator_id=self.user.id,
        )
        return quote

    def _data(self, **kwargs):
        from core.crm.crm_schema import CrmOpportunityWinIn

        return CrmOpportunityWinIn(**kwargs)

    # ---------- #18 赢单必须挂订单 ----------

    def test_win_without_order_source_rejected(self):
        opp = self._opportunity()
        with self.assertRaises(Exception) as ctx:
            svc.win_opportunity(self.req, opp, self._data())
        self.assertIn('赢单必须关联销售订单', str(ctx.exception))
        opp.refresh_from_db()
        self.assertNotEqual(opp.status, 'won')

    def test_win_with_sales_order_ok(self):
        opp = self._opportunity()
        order = SalesOrder.objects.create(
            number=SalesOrder.get_number(),
            client=self.customer,
            warehouse=self.warehouse,
            order_date=date.today(),
            total_amount=Decimal('500'),
            status='draft',
            sys_creator_id=self.user.id,
        )
        result = svc.win_opportunity(self.req, opp, self._data(sales_order_id=str(order.id)))
        self.assertEqual(result.status, 'won')
        self.assertEqual(result.sales_order_id, str(order.id))

    # ---------- #17 转单状态机 ----------

    def test_draft_quote_cannot_convert(self):
        quote = self._quote('draft')
        with self.assertRaises(Exception) as ctx:
            quote_svc.convert_quote_to_sales_order(self.req, quote, str(self.warehouse.id))
        self.assertIn('不可转销售单', str(ctx.exception))
        quote.refresh_from_db()
        self.assertEqual(quote.status, 'draft')
        self.assertIsNone(quote.accepted_at)

    def test_sent_quote_converts_without_faking_accepted(self):
        """sent 报价可转单，但状态保持 sent、accepted_at 仍为空。"""
        quote = self._quote('sent')
        result = quote_svc.convert_quote_to_sales_order(
            self.req, quote, str(self.warehouse.id)
        )
        order = SalesOrder.objects.get(id=result['sales_order_id'])
        self.assertEqual(order.status, 'draft')
        quote.refresh_from_db()
        self.assertEqual(quote.status, 'sent')
        self.assertIsNone(quote.accepted_at)
        self.assertEqual(quote.sales_order_id, order.id)

    def test_accepted_quote_converts_and_stays_accepted(self):
        quote = self._quote('accepted')
        result = quote_svc.convert_quote_to_sales_order(
            self.req, quote, str(self.warehouse.id)
        )
        quote.refresh_from_db()
        self.assertEqual(quote.status, 'accepted')
        self.assertIsNotNone(quote.accepted_at)
        self.assertTrue(result['sales_order_id'])

    def test_win_via_quote_links_order(self):
        """赢单走报价分支：sent 报价转单成订单并挂到商机上。"""
        opp = self._opportunity()
        quote = self._quote('sent')
        result = svc.win_opportunity(
            self.req, opp, self._data(quote_id=str(quote.id), warehouse_id=str(self.warehouse.id))
        )
        self.assertEqual(result.status, 'won')
        self.assertIsNotNone(result.sales_order_id)
        quote.refresh_from_db()
        self.assertEqual(quote.status, 'sent')
        self.assertIsNone(quote.accepted_at)

    def test_accept_quote_still_works(self):
        """正规接受动作不受影响：sent → accepted + accepted_at。"""
        quote = self._quote('sent')
        quote_svc.accept_quote(quote)
        quote.refresh_from_db()
        self.assertEqual(quote.status, 'accepted')
        self.assertIsNotNone(quote.accepted_at)
