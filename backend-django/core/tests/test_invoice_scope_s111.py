# -*- coding: utf-8 -*-
"""S111：税票对象级数据范围（审计 #34 收口）。

审计 #34：data_scope.py 注册的 13 个资源里没有 tax_invoice——税票
详情/更新/认证/删除/附件/查验全部按 ID 直取，拿到 invoice_id 即可越权。
本测试覆盖：
1. 创建人始终可见自己的票（creator_field）；
2. 无归属用户（SELF 范围）对他人票：详情/更新/认证/删除全 403，列表不可见；
3. 归属链追溯——销项沿 sales_out→sales_order 的部门；进项沿
   purchase_in→purchase_order 的部门（extra_q）；
4. by-doc 反查同样套范围。

测试用户带 ErpTaxInvoice 菜单权限（过鉴权层），用 data_scope 差异制造
可见性差异——验的是行级范围，不是功能权限。
"""
from datetime import date
from decimal import Decimal

from django.test import override_settings

from common.auth.jwt_utils import create_token
from common.data_scope import RESOURCE_REGISTRY, DataScope, object_in_scope
from core.erp.base_model import Client, Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.invoice_model import TaxInvoice
from core.erp.purchase_model import PurchaseIn, PurchaseOrder
from core.erp.sales_model import SalesOrder, SalesOut
from core.menu.menu_model import Menu
from core.dept.dept_model import Dept
from core.role.role_model import Role
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User

YEAR_MONTH = '2026-03'


@override_settings(ALLOWED_HOSTS=['tenant.fast-test.com', 'testserver'])
class TaxInvoiceDataScopeS111TestCase(TenantTestBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # 用户侧 API 过 assert_tenant_active_for_api（同 S108 结论）
        cls.tenant.status = 'active'
        cls.tenant.save(update_fields=['status'])

    @classmethod
    def tearDownClass(cls):
        cls.tenant.status = 'draft'
        cls.tenant.save(update_fields=['status'])
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        cls.dept = Dept.objects.create(name='S111部门', status=True)
        cls.client = Client.objects.create(name='S111客户', number='C-S111', is_active=True)
        cls.supplier = Supplier.objects.create(name='S111供应商', number='S-S111', is_active=True)
        cls.warehouse = Warehouse.objects.create(name='S111仓')
        cls.goods = Goods.objects.create(name='S111货', number='G-S111')

        # 权限菜单：所有测试角色都挂 ErpTaxInvoice（过功能鉴权层）
        cls.menu = Menu.objects.create(
            name='S111税票', title='S111税票', authCode='ErpTaxInvoice',
            path='/erp/tax-invoice',
        )

        roles = []

        def _user(name, *, scope=None, dept=None):
            user = User.objects.create(
                username=name, password='secret', is_superuser=False, dept=dept
            )
            role = Role.objects.create(
                name=f'{name}-role', code=f'{name}-role', status=True,
                data_scope=scope if scope is not None else DataScope.SELF,
            )
            role.menu.add(cls.menu)
            if scope == DataScope.CUSTOM and dept:
                role.dept.add(dept)
            user.core_roles.add(role)
            roles.append(role)
            return user

        cls.creator = _user('s111_creator')
        cls.outsider = _user('s111_outsider')  # SELF 范围，无归属
        cls.dept_viewer = _user('s111_dept_view', scope=DataScope.DEPT, dept=cls.dept)

        # 鉴权层按 Permission(api_path, http_method)+角色 M2M 判权（bearer.py
        # _check_permission）——所有角色授予相同功能权限，可见性差异只来自
        # data_scope，这正是本测试要验的行级范围
        from core.permission.permission_model import Permission

        for api_path, method in (
            ('/api/core/tax-invoice', 0),  # GET 列表
            ('/api/core/tax-invoice/by-doc', 0),
            ('/api/core/tax-invoice/{invoice_id}', 0),  # GET 详情
            ('/api/core/tax-invoice/{invoice_id}', 2),  # PUT 更新
            ('/api/core/tax-invoice/{invoice_id}', 3),  # DELETE 删除
            ('/api/core/tax-invoice/{invoice_id}/certify', 1),  # POST 认证
        ):
            perm = Permission.objects.create(
                menu=cls.menu, name=f'S111 {api_path} {method}',
                code=f's111-{method}-{api_path}', permission_type=0,
                api_path=api_path, http_method=method, description='S111',
                is_active=True,
            )
            for role in roles:
                perm.roles.add(role)

        # 销项链：订单归属 S111部门 → 出库 → 发票
        cls.so = SalesOrder.objects.create(
            number='SO-S111', client=cls.client, warehouse=cls.warehouse,
            order_date=date(2026, 3, 10), dept=cls.dept,
            sys_creator=cls.creator,
        )
        cls.so_out = SalesOut.objects.create(
            number='SO-S111-OUT', client=cls.client, warehouse=cls.warehouse,
            out_date=date(2026, 3, 11), sales_order=cls.so,
            total_amount=Decimal('113'), received_amount=Decimal('0'),
            status='approved', sys_creator=cls.creator,
        )
        cls.sales_invoice = TaxInvoice.objects.create(
            number='INV-S111-SALES', direction='output', invoice_type='special',
            invoice_date=date(2026, 3, 12), amount=Decimal('100'),
            tax_amount=Decimal('13'), total_amount=Decimal('113'),
            sales_out=cls.so_out, sys_creator=cls.creator,
        )

        # 进项链：采购订单归属 S111部门 → 入库 → 发票
        cls.po = PurchaseOrder.objects.create(
            number='PO-S111', supplier=cls.supplier, warehouse=cls.warehouse,
            order_date=date(2026, 3, 10), dept=cls.dept,
            sys_creator=cls.creator,
        )
        cls.po_in = PurchaseIn.objects.create(
            number='PO-S111-IN', purchase_order=cls.po, supplier=cls.supplier,
            warehouse=cls.warehouse, in_date=date(2026, 3, 11),
            sys_creator=cls.creator,
        )
        cls.purchase_invoice = TaxInvoice.objects.create(
            number='INV-S111-PUR', direction='input', invoice_type='special',
            invoice_date=date(2026, 3, 12), amount=Decimal('80'),
            tax_amount=Decimal('10.4'), total_amount=Decimal('90.4'),
            purchase_in=cls.po_in, sys_creator=cls.creator,
        )

        # 无链路票：仅创建人可见
        cls.orphan_invoice = TaxInvoice.objects.create(
            number='INV-S111-ORPHAN', direction='output', invoice_type='plain',
            invoice_date=date(2026, 3, 13), amount=Decimal('50'),
            tax_amount=Decimal('6.5'), total_amount=Decimal('56.5'),
            sys_creator=cls.creator,
        )

    # ---------- 工具 ----------

    def _token(self, user) -> str:
        access, _, _ = create_token(
            {
                'id': str(user.id),
                'username': user.username,
                'kind': 'tenant',
                'schema_name': self.tenant.schema_name,
                'tenant_id': str(self.tenant.id),
            }
        )
        return access

    # API 请求必须带租户 host（django-tenants 按 Host 解析 schema；
    # 走 testserver 会落到 public schema：租户不匹配 + 表不存在）
    TENANT_HOST = {'HTTP_HOST': 'tenant.fast-test.com'}

    def _get(self, path, user):
        return self.client.get(
            path, HTTP_AUTHORIZATION=f'Bearer {self._token(user)}', **self.TENANT_HOST
        )

    def _put(self, path, user, payload):
        import json as _json

        return self.client.put(
            path, _json.dumps(payload), content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self._token(user)}', **self.TENANT_HOST,
        )

    def _post(self, path, user, payload):
        import json as _json

        return self.client.post(
            path, _json.dumps(payload), content_type='application/json',
            HTTP_AUTHORIZATION=f'Bearer {self._token(user)}', **self.TENANT_HOST,
        )

    def _delete(self, path, user):
        return self.client.delete(
            path, HTTP_AUTHORIZATION=f'Bearer {self._token(user)}', **self.TENANT_HOST
        )

    def _detail_url(self, invoice) -> str:
        return f'/api/core/tax-invoice/{invoice.id}'

    # ---------- 注册与单元级行为 ----------

    def test_tax_invoice_registered(self):
        self.assertIn('tax_invoice', RESOURCE_REGISTRY)

    def test_static_routes_not_shadowed_by_param_route(self):
        """回归：/summary、/by-doc 必须先于 /{invoice_id} 注册（ninja 按
        路径键首次插入顺序解析），否则被详情路由吞掉 404（潜伏 bug）。"""
        from django.urls import resolve

        self.assertIn('by-doc', resolve('/api/core/tax-invoice/by-doc').route)
        self.assertIn('summary', resolve('/api/core/tax-invoice/summary').route)

    def test_purchase_side_object_in_scope(self):
        # 进项链：部门范围用户可见；SELF 范围的局外人不可见
        self.assertTrue(
            object_in_scope(self.purchase_invoice, self.dept_viewer, 'tax_invoice')
        )
        self.assertFalse(
            object_in_scope(self.purchase_invoice, self.outsider, 'tax_invoice')
        )

    # ---------- API 级：创建人 / 局外人 ----------

    def test_creator_sees_own_invoice(self):
        resp = self._get(self._detail_url(self.orphan_invoice), self.creator)
        self.assertEqual(resp.status_code, 200, resp.content)
        self.assertEqual(resp.json()['number'], 'INV-S111-ORPHAN')

    def test_outsider_blocked_on_detail_update_certify_delete(self):
        url = self._detail_url(self.orphan_invoice)
        self.assertEqual(self._get(url, self.outsider).status_code, 403)
        put_resp = self._put(
            url,
            self.outsider,
            {
                'number': 'INV-S111-ORPHAN',
                'direction': 'output',
                'invoice_type': 'plain',
                'invoice_no': '042031900111',
                'invoice_date': '2026-03-13',
                'buyer_name': 'S111客户',
                'seller_name': '我方公司',
                'amount': 50,
                'tax_amount': 6.5,
                'total_amount': 56.5,
            },
        )
        self.assertEqual(put_resp.status_code, 403, put_resp.content)
        self.assertEqual(
            self._post(f'{url}/certify', self.outsider, {'certify_period': YEAR_MONTH}).status_code,
            403,
        )
        self.assertEqual(self._delete(url, self.outsider).status_code, 403)

    def test_outsider_list_and_bydoc_excluded(self):
        resp = self._get('/api/core/tax-invoice', self.outsider)
        self.assertEqual(resp.status_code, 200)
        numbers = [r['number'] for r in resp.json()['items']]
        self.assertNotIn('INV-S111-ORPHAN', numbers)
        self.assertNotIn('INV-S111-SALES', numbers)

        resp = self._get(
            f'/api/core/tax-invoice/by-doc?sales_out_id={self.so_out.id}',
            self.outsider,
        )
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json(), [])

    # ---------- API 级：部门范围（销项链 / 进项链） ----------

    def test_dept_scope_visible_via_sales_chain(self):
        resp = self._get(self._detail_url(self.sales_invoice), self.dept_viewer)
        self.assertEqual(resp.status_code, 200, resp.content)

        resp = self._get('/api/core/tax-invoice', self.dept_viewer)
        numbers = [r['number'] for r in resp.json()['items']]
        self.assertIn('INV-S111-SALES', numbers)
        # 无链路票对部门用户不可见（不属于该部门任何订单，也非本人创建）
        self.assertNotIn('INV-S111-ORPHAN', numbers)

    def test_dept_scope_visible_via_purchase_chain(self):
        resp = self._get(self._detail_url(self.purchase_invoice), self.dept_viewer)
        self.assertEqual(resp.status_code, 200, resp.content)
        # 认证等写操作同样放行（范围内）
        resp = self._post(
            f'{self._detail_url(self.purchase_invoice)}/certify',
            self.dept_viewer,
            {'certify_period': YEAR_MONTH},
        )
        self.assertIn(resp.status_code, {200, 400}, resp.content)

    def test_creator_can_delete_own_draft(self):
        resp = self._delete(self._detail_url(self.orphan_invoice), self.creator)
        self.assertIn(resp.status_code, {200, 204}, resp.content)
