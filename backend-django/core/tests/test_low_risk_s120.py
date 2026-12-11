# -*- coding: utf-8 -*-
"""S120：低危扫荡（审计 #20/#22/#24/#33）。

- #20：核销明细行同时挂出库单+订单时，校验从属一致（出库单必须
  属于该订单）——否则 A 订单的钱核到 B 订单的出库上，回算错账；
- #22：销项/进项发票登记（registered）前必须挂来源单——原实现
  凭空登记即可进入申报口径（有票无货）；
- #24：部分开票——同一单据多张票累计勾稽，基数含已勾稽票；
- #33：权限生成器对并列命中菜单各生成一条权限（refunds 双挂
  采购/销售退货菜单，销售侧用户不再拿不到退款权限）。
"""
from datetime import date
from decimal import Decimal

from ninja import NinjaAPI

from core.erp.base_model import Client, Supplier, Warehouse
from core.erp.finance_api import _validate_settlement_partners
from core.erp.invoice_model import TaxInvoice
from core.erp.invoice_service import match_invoice, update_invoice_status
from core.erp.sales_model import SalesOrder, SalesOut
from core.permission.menu_api_map import match_menus_for_path
from core.permission.permission_model import Permission
from core.permission.permission_service import PermissionGenerator
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class SettlementLineConsistencyS120TestCase(TenantTestBase):
    """#20：核销行出库单与订单从属一致。"""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='fin_s120', password='x', is_superuser=True)
        cls.warehouse = Warehouse.objects.create(number='W-S120', name='S120仓')
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S120客户', sys_creator_id=cls.user.id
        )
        # 同一客户两张订单——从属错挂（订单 B + 订单 A 的出库单）时
        # 客户校验全过，只有从属校验能拦住
        cls.order_a = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=cls.customer,
            warehouse=cls.warehouse, order_date=date.today(),
            total_amount=Decimal('500'), status='approved',
            sys_creator_id=cls.user.id,
        )
        cls.order_b = SalesOrder.objects.create(
            number=SalesOrder.get_number(), client=cls.customer,
            warehouse=cls.warehouse, order_date=date.today(),
            total_amount=Decimal('500'), status='approved',
            sys_creator_id=cls.user.id,
        )
        cls.out_of_a = SalesOut.objects.create(
            number=SalesOrder.get_number(), sales_order=cls.order_a,
            client=cls.customer, warehouse=cls.warehouse,
            out_date=date.today(), total_amount=Decimal('500'),
            received_amount=Decimal('0'), status='approved',
            sys_creator_id=cls.user.id,
        )

    def test_line_out_does_not_belong_to_order_rejected(self):
        """订单 B + 订单 A 的出库单 → 从属不一致拦截（客户校验全过）。"""
        with self.assertRaises(Exception) as ctx:
            _validate_settlement_partners(
                {'client_id': str(self.customer.id)},
                [{'sales_order_id': str(self.order_b.id),
                  'sales_out_id': str(self.out_of_a.id), 'amount': Decimal('100')}],
                is_receipt=True, user=self.user,
            )
        self.assertIn('不属于', str(ctx.exception))

    def test_line_out_belonging_to_order_ok(self):
        _validate_settlement_partners(
            {'client_id': str(self.customer.id)},
            [{'sales_order_id': str(self.order_a.id),
              'sales_out_id': str(self.out_of_a.id), 'amount': Decimal('100')}],
            is_receipt=True, user=self.user,
        )


class InvoiceRegisterSourceS120TestCase(TenantTestBase):
    """#22：登记 registered 必须挂来源单。"""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='inv_s120', password='x')
        cls.warehouse = Warehouse.objects.create(number='W-S120B', name='S120仓B')
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S120客户C', sys_creator_id=cls.user.id
        )

    def _invoice(self, **kwargs):
        defaults = dict(
            invoice_no=f'INV-S120-{TaxInvoice.objects.count() + 1}',
            direction='output', invoice_type='normal',
            invoice_date=date.today(),
            buyer_name='买方', seller_name='卖方',
            amount=Decimal('100'), tax_amount=Decimal('13'),
            total_amount=Decimal('113'),
            status='draft', sys_creator_id=self.user.id,
        )
        defaults.update(kwargs)
        return TaxInvoice(**defaults)

    def test_output_register_requires_sales_out(self):
        inv = self._invoice()
        with self.assertRaises(Exception) as ctx:
            update_invoice_status(inv, 'registered')
        self.assertIn('关联销售出库单', str(ctx.exception))

    def test_output_register_with_sales_out_ok(self):
        so = SalesOut.objects.create(
            number=f'SO-S120-{SalesOut.objects.count() + 1}',
            client=self.customer, warehouse=self.warehouse,
            out_date=date.today(), total_amount=Decimal('113'),
            received_amount=Decimal('0'), status='approved',
            sys_creator_id=self.user.id,
        )
        inv = self._invoice(sales_out=so)
        result = update_invoice_status(inv, 'registered')
        self.assertEqual(result.status, 'registered')


class PartialInvoiceMatchS120TestCase(TenantTestBase):
    """#24：同一出库单多张票累计勾稽。"""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='part_s120', password='x')
        cls.warehouse = Warehouse.objects.create(number='W-S120C', name='S120仓C')
        cls.customer = Client.objects.create(
            number=Client.get_number(), name='S120客户D', sys_creator_id=cls.user.id
        )
        cls.sales_out = SalesOut.objects.create(
            number=f'SO-S120-{SalesOut.objects.count() + 1}',
            client=cls.customer, warehouse=cls.warehouse,
            out_date=date.today(), total_amount=Decimal('1000'),
            received_amount=Decimal('0'), status='approved',
            sys_creator_id=cls.user.id,
        )
        # 无明细 → _doc_tax_totals 回退 total_amount=1000、税 0；
        # 票夹具全部 0 税，金额整齐对齐

    def _invoice(self, total: str, tax: str, suffix: str) -> TaxInvoice:
        return TaxInvoice.objects.create(
            invoice_no=f'INV-S120-{suffix}',
            direction='output', invoice_type='normal',
            sales_out=self.sales_out,
            invoice_date=date.today(),
            buyer_name='买方', seller_name='卖方',
            amount=Decimal(total) - Decimal(tax), tax_amount=Decimal(tax),
            total_amount=Decimal(total),
            status='draft', sys_creator_id=self.user.id,
        )

    # 0 税率夹具：tax 恒传 '0'

    def test_cumulative_partial_invoices_match(self):
        """600 + 400 = 1000：两张部分票各自勾稽通过。"""
        inv1 = self._invoice('600', '0', 'P1')
        r1 = match_invoice(inv1)
        self.assertTrue(r1['matched'])
        inv2 = self._invoice('400', '0', 'P2')
        r2 = match_invoice(inv2)
        self.assertTrue(r2['matched'])
        inv2.refresh_from_db()
        self.assertEqual(inv2.match_status, 'matched')

    def test_over_cumulative_invoice_rejected(self):
        """累计已 1000，第三张 200 → 超额拒绝。"""
        inv1 = self._invoice('600', '0', 'O1')
        match_invoice(inv1)
        inv2 = self._invoice('400', '0', 'O2')
        match_invoice(inv2)
        inv3 = self._invoice('200', '0', 'O3')
        with self.assertRaises(Exception) as ctx:
            match_invoice(inv3)
        self.assertIn('超过容差', str(ctx.exception))


class MultiMenuPermissionS120TestCase(TenantTestBase):
    """#33：并列命中菜单各生成一条权限。"""

    @classmethod
    def setUpTestData(cls):
        from core.menu.menu_model import Menu

        cls.menu_purchase = Menu.objects.create(
            name='ErpPurchaseReturn', title='采购退货', path='/erp/purchase-return',
        )
        cls.menu_sales = Menu.objects.create(
            name='ErpSalesReturn', title='销售退货', path='/erp/sales-return',
        )

    def test_refunds_path_maps_to_both_menus(self):
        hits = match_menus_for_path('/api/core/refunds')
        names = {n for n, _ in hits}
        self.assertIn('ErpPurchaseReturn', names)
        self.assertIn('ErpSalesReturn', names)

    def test_generator_creates_permission_per_menu(self):
        api = NinjaAPI()

        # get_all_routes_from_ninja_api 会统一补 /api 前缀（生产挂载路径）
        @api.get('/core/refunds', summary='S120 退款列表')
        def _r(request):
            return []

        result = PermissionGenerator.auto_generate_permissions(api)
        self.assertGreaterEqual(result['created'], 2)
        perm_names = set(
            Permission.objects.filter(
                api_path='/api/core/refunds', http_method=0,
            ).values_list('menu__name', flat=True)
        )
        self.assertIn('ErpPurchaseReturn', perm_names)
        self.assertIn('ErpSalesReturn', perm_names)
