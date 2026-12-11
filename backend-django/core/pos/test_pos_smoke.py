#!/usr/bin/env python
# -*- coding: utf-8 -*-

import json
from contextlib import ExitStack
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory
from django.utils import timezone

from common.auth import login_protection, token_blacklist
from decimal import Decimal
from datetime import timedelta

from core.erp.base_model import Account, ChargeItem, Client, Warehouse
from core.erp.finance_model import Charge, Receipt
from core.erp.goods_model import Goods, GoodsCategory, GoodsUnit, Inventory
from core.erp.sales_model import SalesOut, SalesReturn
from core.erp.stock_flow_model import StockFlow
from core.pos.cart_api import change_cart, change_cart_price, compute_order, del_cart, get_cart, set_cart, set_cart_num
from core.pos.config_api import SecondaryAuthVerifySchema, verify_secondary_auth
from core.pos.customer_api import create_customer, get_customer_detail_info, get_customer_template, search_customer, update_customer
from core.pos.message_api import get_message_list, mark_message_read
from core.pos.order_api import (
    create_hang_order,
    create_order,
    delete_hang_order,
    get_cashier_scan_payment_methods,
    get_coupon_list,
    get_hang_order_detail,
    get_hang_order_list,
    get_order_info,
    get_order_list,
    get_order_receipt,
    get_order_status,
    get_refund_info,
    get_refund_list,
    get_verify_cart_info_by_order,
    get_verify_list,
    order_cancel,
    order_pay,
    refund_order,
    update_refund_remark,
    write_off_order,
)
from core.pos.pos_auth_api import get_userinfo, login
from core.pos.pos_model import PosAuthLog, PosBalanceRecord, PosCart, PosCoupon, PosCustomer, PosOrder, PosPayment, PosRefund, PosSystemConfig
from core.pos.store_model import PosStore
from core.pos.pos_schema import (
    PosCartCreateSchema,
    PosCartUpdateSchema,
    PosComputeCartSchema,
    PosCustomerCreateSchema,
    PosCustomerUpdateSchema,
    PosDeleteCartSchema,
)
from core.pos.product_api import get_product_category, get_product_list
from core.pos.store_api import StoreRechargeSchema, StoreSwitchSchema, get_recharge_info, get_store_info, store_recharge, switch_store
from core.pos.user_api import get_pos_user_menu, get_user_record
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User
from core.pos.cart_api import PosCartChangePriceSchema


class _NoopCache:
    """缓存桩：读一律返回默认值，写一律忽略，避免测试间互相污染。"""

    def get(self, key, default=None):
        return default

    def set(self, *args, **kwargs):
        return None

    def delete(self, *args, **kwargs):
        return None


class PosSmokeTestCase(TenantTestBase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create(
            username="pos_cashier",
            name="POS Cashier",
            mobile="13800000001",
            user_status=1,
            is_active=True,
        )
        self.user.set_password("123456")
        self.user.save(update_fields=["password"])

        self.category = GoodsCategory.objects.create(name="Default Category")
        self.unit = GoodsUnit.objects.create(name="pcs")
        self.warehouse = Warehouse.objects.create(number=Warehouse.get_number(), name="POS Test Warehouse")
        self.cash_account = Account.objects.create(
            number=Account.get_number(),
            name="POS Cash Account",
            type="cash",
            initial_balance_amount=Decimal("1000.00"),
            balance_amount=Decimal("1000.00"),
            has_balance=True,
            is_active=True,
        )
        self.wechat_account = Account.objects.create(
            number="A-WX-001",
            name="POS Wechat Account",
            type="wechat",
            initial_balance_amount=Decimal("200.00"),
            balance_amount=Decimal("200.00"),
            has_balance=True,
            is_active=True,
        )
        self.alipay_account = Account.objects.create(
            number="A-ALI-001",
            name="POS Alipay Account",
            type="alipay",
            initial_balance_amount=Decimal("300.00"),
            balance_amount=Decimal("300.00"),
            has_balance=True,
            is_active=True,
        )
        self.refund_charge_item = ChargeItem.objects.create(name="POS Refund", type="expenditure")
        self.store = PosStore.objects.create(
            code="S001",
            name="POS Test Store",
            warehouse=self.warehouse,
            currency="CNY",
            cash_account=self.cash_account,
            wechat_account=self.wechat_account,
            alipay_account=self.alipay_account,
            recharge_enabled=True,
            recharge_min_amount=100,
            recharge_suggested_amounts=[100, 200, 500],
            recharge_bonus_rules=[{"amount": 500, "bonus": 50}],
        )
        self.store.users.add(self.user)
        self.auth = SimpleNamespace(id=self.user.id, username=self.user.username)

        self.manager = User.objects.create(
            username="pos_manager",
            name="POS Manager",
            mobile="13800000099",
            user_status=1,
            is_active=True,
            is_superuser=True,
            user_type=0,
        )
        self.manager.set_password("manager123")
        self.manager.save(update_fields=["password"])

        config = PosSystemConfig.get_solo()
        config.require_auth_price_change = False
        config.require_auth_large_refund = False
        config.large_refund_auth_amount = Decimal("100")
        config.save(
            update_fields=[
                "require_auth_price_change",
                "require_auth_large_refund",
                "large_refund_auth_amount",
                "sys_update_datetime",
            ]
        )

    def _login_cache_patches(self):
        """
        登录限流走 common.auth.login_protection 的模块级 cache。

        之前 patch 的是 fu_auth.cache，但 fu_auth 只是转发包，根本没有
        cache 属性，patch.object 会直接 AttributeError。
        """
        targets = [login_protection, token_blacklist]
        return [
            patch.object(module, "cache", _NoopCache()) for module in targets
        ]

    def _authed_request(self, method: str, path: str):
        request = getattr(self.factory, method.lower())(path)
        request.auth = self.auth
        return request

    def _create_goods(self, *, name: str = "POS Latte", price: float = 12.5, barcode: str = "POS001", **extra) -> Goods:
        return Goods.objects.create(
            number=f"G-{barcode}",
            name=name,
            barcode=barcode,
            category=self.category,
            unit=self.unit,
            spec="default",
            retail_price=price,
            level_price1=extra.get("level_price1", price),
            level_price2=extra.get("level_price2", 0),
            level_price3=extra.get("level_price3", 0),
            is_active=True,
        )

    def _create_inventory(self, goods: Goods, quantity: float = 50):
        return Inventory.objects.create(
            warehouse=self.warehouse,
            goods=goods,
            initial_quantity=quantity,
            total_quantity=quantity,
            has_stock=quantity > 0,
        )

    def _add_cart_item(self, goods: Goods, *, quantity: int = 1, client_id: str = None) -> str:
        payload = set_cart(
            self._authed_request("post", f"/api/pos/cart/set_cart/{self.user.id}"),
            uid=str(self.user.id),
            data=PosCartCreateSchema(
                goods_id=str(goods.id),
                quantity=quantity,
                client_id=client_id,
                staff_id=str(self.user.id),
            ),
        )
        return payload["data"]["cartId"]

    def test_pos_login_returns_tokens(self):
        request = self.factory.post(
            "/api/pos/login",
            data={"account": "pos_cashier", "password": "123456"},
            content_type="application/json",
            HTTP_USER_AGENT="pos-smoke-test",
            REMOTE_ADDR="127.0.0.1",
        )

        with ExitStack() as stack:
            for ctx in self._login_cache_patches():
                stack.enter_context(ctx)
            payload = login(request, data=SimpleNamespace(account="pos_cashier", username=None, mobile=None, password="123456"))

        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["username"], self.user.username)
        self.assertEqual(payload["data"]["realName"], self.user.name)
        self.assertTrue(payload["data"]["accessToken"])
        self.assertTrue(payload["data"]["refreshToken"])

    def test_pos_userinfo_returns_current_user(self):
        payload = get_userinfo(self._authed_request("get", "/api/pos/userinfo"))

        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["id"], str(self.user.id))
        self.assertEqual(payload["data"]["username"], self.user.username)
        self.assertEqual(payload["data"]["realName"], self.user.name)

    def test_store_info_returns_cashier_profile(self):
        payload = get_store_info(self._authed_request("get", "/api/pos/store/info"))

        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["store_id"], str(self.store.id))
        self.assertEqual(payload["data"]["store_name"], self.store.name)
        self.assertEqual(payload["data"]["warehouse_id"], str(self.warehouse.id))
        self.assertEqual(payload["data"]["role"], "cashier")

    def test_store_recharge_info_returns_default_config(self):
        payload = get_recharge_info(self._authed_request("get", "/api/pos/store/recharge_info"))

        self.assertEqual(payload["code"], 200)
        self.assertTrue(payload["data"]["enabled"])
        self.assertEqual(payload["data"]["store_id"], str(self.store.id))
        self.assertEqual(payload["data"]["min_amount"], 100.0)
        self.assertIsInstance(payload["data"]["suggested_amounts"], list)
        self.assertIsInstance(payload["data"]["recharge_quota"], list)
        self.assertGreaterEqual(len(payload["data"]["recharge_quota"]), 1)
        self.assertIn("price", payload["data"]["recharge_quota"][0])
        self.assertIn("give_money", payload["data"]["recharge_quota"][0])
        self.assertIsInstance(payload["data"]["recharge_attention"], list)

    def test_user_menu_returns_pos_entries(self):
        payload = get_pos_user_menu(self._authed_request("post", "/api/pos/user/menu"))

        self.assertEqual(payload["code"], 200)
        self.assertGreaterEqual(len(payload["data"]), 1)
        self.assertEqual(payload["data"][0]["path"], "/cashier")

    def test_user_record_returns_empty_list_shape(self):
        payload = get_user_record(
            self._authed_request("get", f"/api/pos/user/record/{self.user.id}"),
            uid=str(self.user.id),
            type="order",
            page=1,
            limit=10,
        )

        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["uid"], str(self.user.id))
        self.assertEqual(payload["data"]["type"], "order")
        self.assertEqual(payload["data"]["list"], [])

    def test_order_list_time_filter_works_with_use_tz_disabled(self):
        """
        项目 USE_TZ=False，timezone.localtime(timezone.now()) 会抛
        ValueError: localtime() cannot be applied to a naive datetime。
        订单列表只要带时间筛选就会走到这里，之前必然 500。
        """
        goods = self._create_goods(price=8.8, barcode="TIMEFILTER001")
        self._create_inventory(goods)
        cart_id = self._add_cart_item(goods, quantity=1)
        create_order(
            self._authed_request("post", f"/api/pos/order/create/{self.user.id}"),
            uid=str(self.user.id),
            data={"cart_id": [cart_id], "pay_type": "cash"},
        )

        for time_value in ("today", "week", "month", "year"):
            payload = get_order_list(
                self._authed_request("post", "/api/pos/order/get_order_list"),
                data={"page": 1, "limit": 10, "time": time_value},
            )
            self.assertEqual(payload["code"], 200, f"time={time_value} 筛选失败")
            self.assertEqual(payload["data"]["count"], 1, f"time={time_value} 应筛出 1 单")

    def test_product_category_returns_created_categories(self):
        payload = get_product_category(self._authed_request("get", "/api/pos/product/get_one_category"))

        self.assertEqual(payload["code"], 200)
        self.assertEqual(len(payload["data"]), 1)
        self.assertEqual(payload["data"][0]["id"], str(self.category.id))
        self.assertEqual(payload["data"][0]["name"], self.category.name)
        self.assertIn("children", payload["data"][0])
        self.assertEqual(payload["data"][0].get("parent_id"), None)

    def test_order_list_returns_empty_payload_without_orders(self):
        payload = get_order_list(self._authed_request("post", "/api/pos/order/get_order_list"), data={"page": 1, "limit": 10})

        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["count"], 0)
        self.assertEqual(payload["data"]["list"], [])

    def test_message_endpoints_return_empty_success_payload(self):
        message_list = get_message_list(self._authed_request("get", "/api/pos/message/list"))
        self.assertEqual(message_list["code"], 200)
        self.assertEqual(message_list["data"], [])

        marked = mark_message_read(
            self._authed_request("post", "/api/pos/message/read"),
            data={"ids": ["1"]},
        )
        self.assertEqual(marked["code"], 200)

    def test_customer_create_and_update_flow(self):
        created = create_customer(
            self._authed_request("post", "/api/pos/customer/create"),
            data=PosCustomerCreateSchema(
                name="VIP Customer",
                phone="13800000002",
                email="vip@example.com",
                contact="Alice",
                address="Shanghai",
                level="gold",
                remark="first visit",
            ),
        )

        self.assertEqual(created["code"], 200)
        client_id = created["data"]["id"]
        self.assertTrue(Client.objects.filter(id=client_id, name="VIP Customer").exists())
        self.assertTrue(PosCustomer.objects.filter(client_id=client_id).exists())

        updated = update_customer(
            self._authed_request("post", "/api/pos/customer/update"),
            data=PosCustomerUpdateSchema(
                client_id=client_id,
                name="VIP Customer Updated",
                phone="13800000003",
                birthday="2024-03-04",
                remark="updated",
            ),
        )

        self.assertEqual(updated["code"], 200)
        self.assertEqual(updated["data"]["full_name"], "VIP Customer Updated")

        search_result = search_customer(
            self._authed_request("get", "/api/pos/customer/search"),
            keyword="Updated",
            page=1,
            limit=10,
        )
        self.assertEqual(search_result["code"], 200)
        self.assertEqual(search_result["data"]["count"], 1)

        detail = get_customer_detail_info(
            self._authed_request("get", f"/api/pos/customer/detail-info/{client_id}"),
            client_id=client_id,
        )
        self.assertEqual(detail["code"], 200)
        self.assertEqual(detail["data"]["birthday"], "2024-03-04")

    def test_customer_template_returns_form_schema(self):
        payload = get_customer_template(
            self._authed_request("get", "/api/pos/customer/template/0"),
            customer_id="0",
        )

        self.assertEqual(payload["code"], 200)
        self.assertGreaterEqual(len(payload["data"]), 1)
        self.assertIn("list", payload["data"][0])

    def test_cart_lifecycle_flow(self):
        goods = self._create_goods(price=19.9, barcode="CART001")
        cart_id = self._add_cart_item(goods, quantity=2)

        self.assertTrue(PosCart.objects.filter(id=cart_id, user_id=self.user.id).exists())

        cart_payload = get_cart(
            self._authed_request("get", f"/api/pos/cart/get_cart/{self.user.id}/{self.user.id}"),
            uid=str(self.user.id),
            staff_id=str(self.user.id),
        )
        self.assertEqual(cart_payload["code"], 200)
        self.assertEqual(cart_payload["data"]["count"], 1)

        updated = set_cart_num(
            self._authed_request("put", f"/api/pos/cart/set_cart_num/{self.user.id}"),
            uid=str(self.user.id),
            data=PosCartUpdateSchema(id=cart_id, number=3),
        )
        self.assertEqual(updated["code"], 200)
        self.assertEqual(updated["data"]["cart_num"], 3)

        changed = change_cart(
            self._authed_request("put", "/api/pos/cart/change_cart"),
            data=PosCartUpdateSchema(cart_id=cart_id, number=4),
        )
        self.assertEqual(changed["code"], 200)
        self.assertEqual(changed["data"]["cart_num"], 4)

        computed = compute_order(
            self._authed_request("post", f"/api/pos/order/compute/{self.user.id}"),
            uid=str(self.user.id),
            data=PosComputeCartSchema(cart_id=[cart_id]),
        )
        self.assertEqual(computed["code"], 200)
        self.assertEqual(computed["data"]["totalPrice"], 79.6)
        self.assertEqual(computed["data"]["cartIds"], [cart_id])

        deleted = del_cart(
            self._authed_request("delete", f"/api/pos/cart/del_cart/{self.user.id}"),
            uid=str(self.user.id),
            data=PosDeleteCartSchema(ids=[cart_id]),
        )
        self.assertEqual(deleted["code"], 200)
        self.assertFalse(PosCart.objects.filter(id=cart_id).exists())

    def test_cart_create_accepts_daoke_pos_legacy_payload(self):
        goods = self._create_goods(price=8.8, barcode="LEGACY001")

        payload = set_cart(
            self._authed_request("post", "/api/pos/cart/set_cart/0"),
            uid="0",
            data=PosCartCreateSchema(
                productId=str(goods.id),
                cartNum=1,
                cartId=[],
                uniqueId=None,
                staff_id=str(self.user.id),
                tourist_uid="tourist-1",
                new=0,
                seckillId=0,
            ),
        )

        self.assertEqual(payload["code"], 200)
        self.assertTrue(payload["data"]["cartId"])

    def test_compute_accepts_numeric_coupon_id(self):
        goods = self._create_goods(price=6.6, barcode="COMPUTE001")
        cart_id = self._add_cart_item(goods, quantity=1)

        payload = compute_order(
            self._authed_request("post", "/api/pos/order/compute/0"),
            uid="0",
            data=PosComputeCartSchema(cart_id=[cart_id], coupon=False, coupon_id=0, integral=False),
        )

        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["cartIds"], [cart_id])

    def test_order_create_refund_and_remark_flow(self):
        goods = self._create_goods(price=18.5, barcode="ORD001")
        self._create_inventory(goods, quantity=20)
        client = Client.objects.create(number=Client.get_number(), name="Retail Customer", phone="13800000004")
        cart_id = self._add_cart_item(goods, quantity=2, client_id=str(client.id))

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id], "client_id": str(client.id), "pay_type": "cash", "remarks": "paid order"},
        )

        self.assertEqual(created["code"], 200)
        json.dumps(created)
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.assertEqual(order.total_amount, order.received_amount)
        self.assertEqual(PosPayment.objects.filter(pos_order=order).count(), 1)
        self.assertFalse(PosCart.objects.filter(id=cart_id).exists())

        order_info = get_order_info(
            self._authed_request("get", f"/api/pos/order/get_order_Info/{order.id}"),
            order_id=str(order.id),
        )
        self.assertEqual(order_info["code"], 200)
        self.assertEqual(order_info["data"]["pay_price"], 37.0)

        status = get_order_status(
            self._authed_request("get", f"/api/pos/order/get_order_status/{order.id}"),
            order_id=str(order.id),
        )
        self.assertEqual(status["code"], 200)
        self.assertEqual(len(status["data"]), 2)

        refunded = refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order.id}"),
            order_id=str(order.id),
            data={"refund_price": 10, "remark": "partial refund"},
        )
        self.assertEqual(refunded["code"], 200)
        refund_id = refunded["data"]["id"]
        self.assertTrue(PosRefund.objects.filter(id=refund_id, pos_order=order).exists())
        inventory = Inventory.objects.get(warehouse=self.warehouse, goods=goods)
        self.assertEqual(inventory.total_quantity, 18)
        self.assertEqual(SalesReturn.objects.count(), 0)
        order.refresh_from_db()
        order_meta = json.loads(order.remark)
        self.assertTrue(order_meta["last_refund_finance_only"])
        self.assertEqual(order_meta["last_refund_stock_sync_skip_reason"], "partial_amount_refund")

        remarked = update_refund_remark(
            self._authed_request("put", f"/api/pos/order/refund/remark/{refund_id}"),
            refund_id=refund_id,
            data={"remark": "manager approved"},
        )
        self.assertEqual(remarked["code"], 200)
        self.assertEqual(remarked["data"]["remark"], "manager approved")

        refund_list = get_refund_list(self._authed_request("get", "/api/pos/order/get_refund_list"))
        self.assertEqual(refund_list["code"], 200)
        self.assertEqual(refund_list["data"]["count"], 1)

        refund_info = get_refund_info(
            self._authed_request("get", f"/api/pos/order/get_refund_Info/{refund_id}"),
            refund_id=refund_id,
        )
        self.assertEqual(refund_info["code"], 200)
        self.assertEqual(refund_info["data"]["refund_id"], refund_id)

    def test_order_payment_and_refund_syncs_erp_inventory_finance_and_sales_docs(self):
        goods = self._create_goods(price=25, barcode="SYNC001")
        self._create_inventory(goods, quantity=10)
        client = Client.objects.create(number=Client.get_number(), name="Sync Customer", phone="13800000005")
        cart_id = self._add_cart_item(goods, quantity=2, client_id=str(client.id))

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id], "client_id": str(client.id), "pay_type": "cash", "remarks": "sync flow"},
        )

        self.assertEqual(created["code"], 200)
        order = PosOrder.objects.get(id=created["data"]["id"])
        order.refresh_from_db()

        inventory = Inventory.objects.get(warehouse=self.warehouse, goods=goods)
        self.assertEqual(inventory.total_quantity, 8)

        self.assertEqual(Receipt.objects.count(), 1)
        receipt = Receipt.objects.first()
        self.assertEqual(str(receipt.account_id), str(self.cash_account.id))
        self.assertEqual(receipt.total_amount, Decimal("50"))
        self.cash_account.refresh_from_db()
        self.assertEqual(self.cash_account.balance_amount, Decimal("1050.00"))

        self.assertEqual(SalesOut.objects.count(), 1)
        sales_out = SalesOut.objects.first()
        self.assertEqual(str(sales_out.client_id), str(client.id))
        self.assertEqual(str(sales_out.warehouse_id), str(self.warehouse.id))
        self.assertEqual(sales_out.total_amount, Decimal("50"))

        sales_out_item = sales_out.items.get()
        self.assertEqual(str(sales_out_item.goods_id), str(goods.id))
        self.assertEqual(sales_out_item.quantity, 2)

        self.assertEqual(
            StockFlow.objects.filter(order_type="sales_out", order_id=str(order.id), goods_id=goods.id).count(),
            1,
        )

        refunded = refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order.id}"),
            order_id=str(order.id),
            data={"refund_price": 50, "order_ids": [str(order.items.get().id)], "remark": "full refund"},
        )
        self.assertEqual(refunded["code"], 200)

        inventory.refresh_from_db()
        self.assertEqual(inventory.total_quantity, 10)

        self.assertEqual(SalesReturn.objects.count(), 1)
        sales_return = SalesReturn.objects.first()
        self.assertEqual(sales_return.sales_out_id, sales_out.id)
        self.assertEqual(sales_return.total_amount, Decimal("50"))
        self.assertEqual(sales_return.refund_amount, Decimal("50"))

        self.assertEqual(Charge.objects.count(), 1)
        refund_charge = Charge.objects.first()
        self.assertEqual(refund_charge.account_id, self.cash_account.id)
        self.assertEqual(refund_charge.amount, Decimal("50"))
        self.assertEqual(refund_charge.type, "expenditure")

        self.cash_account.refresh_from_db()
        self.assertEqual(self.cash_account.balance_amount, Decimal("1000.00"))

        self.assertEqual(
            StockFlow.objects.filter(order_type="sales_return", order_id=str(refunded["data"]["id"]), goods_id=goods.id).count(),
            1,
        )

    def test_order_uses_pos_store_warehouse_before_inventory_default(self):
        other_warehouse = Warehouse.objects.create(number=Warehouse.get_number(), name="Other Warehouse")
        goods = self._create_goods(price=21, barcode="STOREWARE001")
        Inventory.objects.create(goods=goods, warehouse=other_warehouse, total_quantity=50, has_stock=True)
        Inventory.objects.create(goods=goods, warehouse=self.warehouse, total_quantity=30, has_stock=True)
        client = Client.objects.create(number=Client.get_number(), name="Store Warehouse Customer", phone="13800000015")
        cart_id = self._add_cart_item(goods, quantity=1, client_id=str(client.id))

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id], "client_id": str(client.id), "pay_type": "cash"},
        )

        self.assertEqual(created["code"], 200)
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.assertEqual(str(order.warehouse_id), str(self.warehouse.id))
        self.assertEqual(str(order.store_id), str(self.store.id))

        sales_out = SalesOut.objects.get()
        self.assertEqual(str(sales_out.warehouse_id), str(self.warehouse.id))

    def test_order_create_falls_back_to_active_cart_when_cart_ids_missing(self):
        goods = self._create_goods(price=11.2, barcode="FALLBACK001")
        self._create_inventory(goods)
        cart_id = self._add_cart_item(goods, quantity=1)

        created = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={"cart_id": [], "tourist_uid": "tourist-1", "pay_type": "cash"},
        )

        self.assertEqual(created["code"], 200)
        self.assertEqual(created["data"]["cart_id"], cart_id)
        self.assertFalse(PosCart.objects.filter(id=cart_id).exists())

    def test_order_create_falls_back_when_cart_ids_are_stale(self):
        goods = self._create_goods(price=13.4, barcode="STALE001")
        self._create_inventory(goods)
        cart_id = self._add_cart_item(goods, quantity=1)

        created = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={"cart_id": ["missing-cart-id"], "tourist_uid": "tourist-1", "pay_type": "cash", "staff_id": str(self.user.id)},
        )

        self.assertEqual(created["code"], 200)
        self.assertEqual(created["data"]["cart_id"], cart_id)

    def test_order_verify_and_write_off_flow(self):
        goods = self._create_goods(price=9.9, barcode="WO001")
        self._create_inventory(goods)
        cart_id = self._add_cart_item(goods, quantity=1)

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{self.user.id}"),
            uid=str(self.user.id),
            data={"cart_id": [cart_id], "pay_type": "cash"},
        )
        order_id = created["data"]["id"]

        verify_list = get_verify_list(
            self._authed_request("post", "/api/pos/order/get_verify_list"),
            data={"page": 1, "limit": 10},
        )
        self.assertEqual(verify_list["code"], 200)
        self.assertEqual(verify_list["data"]["count"], 1)

        verify_cart = get_verify_cart_info_by_order(
            self._authed_request("get", f"/api/pos/order/verify_cart_info/{order_id}"),
            order_id=order_id,
        )
        self.assertEqual(verify_cart["code"], 200)
        self.assertEqual(len(verify_cart["data"]), 1)

        written_off = write_off_order(
            self._authed_request("put", f"/api/pos/order/write_off/{order_id}"),
            order_id=order_id,
            data={"remark": "checked"},
        )
        self.assertEqual(written_off["code"], 200)
        # 核销后状态位展示的是中文名，不存在 "write_off" 这个状态码
        self.assertEqual(written_off["data"]["status_name"]["status_name"], "已核销")

        verify_after = get_verify_list(
            self._authed_request("post", "/api/pos/order/get_verify_list"),
            data={"page": 1, "limit": 10},
        )
        self.assertEqual(verify_after["code"], 200)
        self.assertEqual(verify_after["data"]["count"], 0)

    def test_hang_order_lifecycle(self):
        goods = self._create_goods(price=15, barcode="HANG001")
        cart_id = self._add_cart_item(goods, quantity=1)

        created = create_hang_order(
            self._authed_request("post", "/api/pos/order/cashier/hang"),
            data={"cart_id": [cart_id], "remarks": "hold this order"},
        )
        self.assertEqual(created["code"], 200)
        order_id = created["data"]["id"]

        hang_list = get_hang_order_list(
            self._authed_request("get", f"/api/pos/order/get_hang_list/{self.user.id}"),
            cashier_id=str(self.user.id),
            keyword="",
            page=1,
            limit=10,
        )
        self.assertEqual(hang_list["code"], 200)
        self.assertEqual(hang_list["data"]["count"], 1)

        hang_detail = get_hang_order_detail(
            self._authed_request("get", f"/api/pos/order/get_user_list/{order_id}"),
            order_id=order_id,
        )
        self.assertEqual(hang_detail["code"], 200)
        self.assertEqual(hang_detail["data"]["id"], order_id)

        deleted = delete_hang_order(
            self._authed_request("delete", "/api/pos/order/del_hang"),
            id=order_id,
        )
        self.assertEqual(deleted["code"], 200)
        self.assertFalse(PosOrder.objects.filter(id=order_id).exists())

    def test_payment_method_and_coupon_endpoints(self):
        payment_methods = get_cashier_scan_payment_methods(
            self._authed_request("get", "/api/pos/order/cashier/cashier_scan")
        )
        self.assertEqual(payment_methods["code"], 200)
        self.assertGreaterEqual(len(payment_methods["data"]), 1)
        self.assertEqual(payment_methods["data"][0]["code"], "alipayWechat")

        coupons = get_coupon_list(
            self._authed_request("post", f"/api/pos/order/coupon_list/{self.user.id}"),
            uid=str(self.user.id),
            data={},
        )
        self.assertEqual(coupons["code"], 200)
        self.assertEqual(coupons["data"], [])

    def test_tourist_order_uses_walk_in_client_and_syncs_erp(self):
        goods = self._create_goods(price=18, barcode="WALKIN001")
        self._create_inventory(goods, quantity=20)
        cart_id = self._add_cart_item(goods, quantity=1)

        created = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={"cart_id": [cart_id], "tourist_uid": "tourist-walkin", "pay_type": "cash"},
        )
        self.assertEqual(created["code"], 200)

        order = PosOrder.objects.get(id=created["data"]["id"])
        walk_in = PosSystemConfig.ensure_walk_in_client()
        self.assertEqual(str(order.store_id), str(self.store.id))
        self.assertEqual(str(order.client_id), str(walk_in.id))
        self.assertEqual(str(order.warehouse_id), str(self.warehouse.id))

        self.assertEqual(SalesOut.objects.count(), 1)
        self.assertEqual(str(SalesOut.objects.first().client_id), str(walk_in.id))
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(str(Receipt.objects.first().client_id), str(walk_in.id))

    def test_product_list_stock_is_store_warehouse_scoped(self):
        other_warehouse = Warehouse.objects.create(number=Warehouse.get_number(), name="Other WH")
        goods = self._create_goods(price=9, barcode="STOCKSCOPE001")
        Inventory.objects.create(goods=goods, warehouse=other_warehouse, total_quantity=80, has_stock=True)
        Inventory.objects.create(goods=goods, warehouse=self.warehouse, total_quantity=12, has_stock=True)

        payload = get_product_list(
            self._authed_request("get", "/api/pos/product/get_list"),
            page=1,
            limit=50,
            keyword=goods.name,
        )
        self.assertEqual(payload["code"], 200)
        item = next(row for row in payload["data"]["list"] if row["id"] == str(goods.id))
        self.assertEqual(item["stock"], 12.0)

    def test_store_switch_updates_current_store(self):
        other_warehouse = Warehouse.objects.create(number=Warehouse.get_number(), name="Switch WH")
        other_store = PosStore.objects.create(
            code="S002",
            name="POS Switch Store",
            warehouse=other_warehouse,
            currency="CNY",
            cash_account=self.cash_account,
        )
        other_store.users.add(self.user)

        switched = switch_store(
            self._authed_request("post", "/api/pos/store/switch"),
            data=StoreSwitchSchema(store_id=str(other_store.id)),
        )
        self.assertEqual(switched["code"], 200)
        self.assertEqual(switched["data"]["store_id"], str(other_store.id))

        info = get_store_info(self._authed_request("get", "/api/pos/store/info"))
        self.assertEqual(info["data"]["store_id"], str(other_store.id))
        self.assertEqual(info["data"]["warehouse_id"], str(other_warehouse.id))

    def test_create_order_idempotent_by_client_request_id(self):
        goods = self._create_goods(price=10, barcode="IDEM001")
        self._create_inventory(goods, quantity=5)
        cart_id = self._add_cart_item(goods, quantity=1)
        req_id = "req-idem-001"

        first = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={
                "cart_id": [cart_id],
                "pay_type": "cash",
                "client_request_id": req_id,
                "tourist_uid": "t-idem",
            },
        )
        self.assertEqual(first["code"], 200)
        order_id = first["data"]["id"]

        # Cart already cleared; second call with same request id returns same order.
        second = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={
                "cart_id": [],
                "pay_type": "cash",
                "client_request_id": req_id,
                "tourist_uid": "t-idem",
            },
        )
        self.assertEqual(second["code"], 200)
        self.assertEqual(second["data"]["id"], order_id)
        self.assertEqual(PosOrder.objects.filter(client_request_id=req_id).count(), 1)

    def test_pay_later_then_split_pay_and_receipt(self):
        goods = self._create_goods(price=50, barcode="SPLIT001")
        self._create_inventory(goods, quantity=10)
        cart_id = self._add_cart_item(goods, quantity=1)

        created = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={"cart_id": [cart_id], "pay_later": True, "tourist_uid": "t-split"},
        )
        self.assertEqual(created["code"], 200)
        order_id = created["data"]["id"]
        order = PosOrder.objects.get(id=order_id)
        self.assertEqual(order.order_status, "pending_payment")
        self.assertEqual(Inventory.objects.get(warehouse=self.warehouse, goods=goods).total_quantity, 10)
        self.assertEqual(SalesOut.objects.count(), 0)

        partial = order_pay(
            self._authed_request("post", f"/api/pos/order/pay/{order_id}"),
            order_id=order_id,
            data={"payments": [{"pay_type": "cash", "amount": 20}]},
        )
        self.assertEqual(partial["code"], 200)
        self.assertEqual(partial["data"]["order_status"], "pending_payment")
        self.assertAlmostEqual(partial["data"]["remaining_amount"], 30.0)
        self.assertEqual(SalesOut.objects.count(), 0)

        done = order_pay(
            self._authed_request("post", f"/api/pos/order/pay/{order_id}"),
            order_id=order_id,
            data={"payments": [{"pay_type": "wechat", "amount": 30}]},
        )
        self.assertEqual(done["code"], 200)
        self.assertEqual(done["data"]["order_status"], "completed")
        self.assertEqual(len(done["data"]["payments"]), 2)
        self.assertEqual(SalesOut.objects.count(), 1)
        self.assertEqual(Receipt.objects.count(), 1)
        self.assertEqual(Inventory.objects.get(warehouse=self.warehouse, goods=goods).total_quantity, 9)

        receipt = get_order_receipt(
            self._authed_request("get", f"/api/pos/order/{order_id}/receipt"),
            order_id=order_id,
        )
        self.assertEqual(receipt["code"], 200)
        self.assertEqual(receipt["data"]["order_no"], order.number)
        self.assertEqual(len(receipt["data"]["items"]), 1)
        self.assertEqual(len(receipt["data"]["payments"]), 2)
        self.assertEqual(receipt["data"]["payable_amount"], 50.0)
        self.assertEqual(receipt["data"]["paid_amount"], 50.0)

    def test_cancel_unpaid_order(self):
        goods = self._create_goods(price=12, barcode="CANCEL001")
        self._create_inventory(goods, quantity=3)
        cart_id = self._add_cart_item(goods, quantity=1)

        created = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={"cart_id": [cart_id], "pay_later": True, "tourist_uid": "t-cancel"},
        )
        order_id = created["data"]["id"]
        cancelled = order_cancel(
            self._authed_request("post", f"/api/pos/order/cancel/{order_id}"),
            order_id=order_id,
            data={"reason": "customer left"},
        )
        self.assertEqual(cancelled["code"], 200)
        self.assertEqual(cancelled["data"]["order_status"], "cancelled")
        self.assertEqual(Inventory.objects.get(warehouse=self.warehouse, goods=goods).total_quantity, 3)

    def test_reject_overpay_on_split(self):
        goods = self._create_goods(price=30, barcode="OVERPAY001")
        self._create_inventory(goods, quantity=3)
        cart_id = self._add_cart_item(goods, quantity=1)
        created = create_order(
            self._authed_request("post", "/api/pos/order/create/0"),
            uid="0",
            data={"cart_id": [cart_id], "pay_later": True, "tourist_uid": "t-over"},
        )
        order_id = created["data"]["id"]
        with self.assertRaises(Exception):
            order_pay(
                self._authed_request("post", f"/api/pos/order/pay/{order_id}"),
                order_id=order_id,
                data={"payments": [{"pay_type": "cash", "amount": 40}]},
            )

    def test_member_price_applied_on_cart_and_order(self):
        goods = self._create_goods(
            price=100,
            barcode="MEMBERPRICE001",
            level_price1=90,
            level_price2=80,
            level_price3=70,
        )
        self._create_inventory(goods, quantity=20)
        silver = Client.objects.create(
            number=Client.get_number(),
            name="Silver Member",
            phone="13900000001",
            level="silver",
        )
        PosCustomer.objects.create(client=silver, level="silver")

        # Walk-in / no client → retail
        walk_in_cart = self._add_cart_item(goods, quantity=1)
        walk_item = PosCart.objects.get(id=walk_in_cart)
        self.assertEqual(walk_item.unit_price, Decimal("100"))

        # Silver member → level_price1
        silver_cart = self._add_cart_item(goods, quantity=1, client_id=str(silver.id))
        silver_item = PosCart.objects.get(id=silver_cart)
        self.assertEqual(silver_item.unit_price, Decimal("90"))

        computed = compute_order(
            self._authed_request("post", f"/api/pos/order/compute/{silver.id}"),
            uid=str(silver.id),
            data=PosComputeCartSchema(cart_id=[silver_cart], client_id=str(silver.id)),
        )
        self.assertEqual(computed["code"], 200)
        self.assertEqual(computed["data"]["totalPrice"], 90.0)
        self.assertEqual(computed["data"]["retailPrice"], 100.0)
        self.assertEqual(computed["data"]["memberSaving"], 10.0)

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{silver.id}"),
            uid=str(silver.id),
            data={
                "cart_id": [silver_cart],
                "client_id": str(silver.id),
                "pay_type": "cash",
            },
        )
        self.assertEqual(created["code"], 200)
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.assertEqual(order.total_amount, Decimal("90"))
        self.assertEqual(order.items.get().unit_price, Decimal("90"))

    def test_member_price_respects_enable_flag(self):
        goods = self._create_goods(price=50, barcode="MEMBEROFF001", level_price1=40)
        gold = Client.objects.create(number=Client.get_number(), name="Gold M", level="gold")
        PosCustomer.objects.create(client=gold, level="gold")
        config = PosSystemConfig.get_solo()
        config.enable_member_discount = False
        config.save(update_fields=["enable_member_discount", "sys_update_datetime"])

        cart_id = self._add_cart_item(goods, quantity=2, client_id=str(gold.id))
        item = PosCart.objects.get(id=cart_id)
        self.assertEqual(item.unit_price, Decimal("50"))

        config.enable_member_discount = True
        config.save(update_fields=["enable_member_discount", "sys_update_datetime"])

    def test_store_recharge_credits_balance_with_bonus(self):
        client = Client.objects.create(number=Client.get_number(), name="Recharge Member", phone="13900001111")
        PosCustomer.objects.create(client=client, level="normal", balance=Decimal("0"))

        # package id 3 -> suggested 500 with bonus 50 from store config
        payload = store_recharge(
            self._authed_request("post", "/api/pos/store/recharge"),
            data=StoreRechargeSchema(uid=str(client.id), ids="3", pay_type="cash"),
        )
        self.assertEqual(payload["code"], 200)
        self.assertEqual(payload["data"]["recharge_amount"], 500.0)
        self.assertEqual(payload["data"]["give_money"], 50.0)
        self.assertEqual(payload["data"]["credit_amount"], 550.0)
        self.assertEqual(payload["data"]["balance"], 550.0)

        pos_customer = PosCustomer.objects.get(client=client)
        self.assertEqual(pos_customer.balance, Decimal("550.00"))
        self.assertEqual(PosBalanceRecord.objects.filter(client=client, change_type="recharge").count(), 1)

        info = get_customer_detail_info(
            self._authed_request("get", f"/api/pos/user/info/{client.id}"),
            client_id=str(client.id),
        )
        self.assertEqual(info["code"], 200)
        self.assertEqual(info["data"]["now_money"], 550.0)
        self.assertEqual(info["data"]["balance"], 550.0)

    def test_balance_pay_deducts_and_refund_restores(self):
        goods = self._create_goods(price=40, barcode="BALPAY001")
        self._create_inventory(goods, quantity=10)
        client = Client.objects.create(number=Client.get_number(), name="Balance Pay", phone="13900002222")
        PosCustomer.objects.create(client=client, level="normal", balance=Decimal("100.00"))
        cart_id = self._add_cart_item(goods, quantity=1, client_id=str(client.id))

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id], "client_id": str(client.id), "pay_type": "yue"},
        )
        self.assertEqual(created["code"], 200)
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.assertEqual(order.order_status, "completed")
        self.assertEqual(order.payments.get().payment_method, "member_balance")

        pos_customer = PosCustomer.objects.get(client=client)
        self.assertEqual(pos_customer.balance, Decimal("60.00"))
        self.assertTrue(PosBalanceRecord.objects.filter(client=client, change_type="consume").exists())

        refunded = refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order.id}"),
            order_id=str(order.id),
            data={"refund_price": 40, "order_ids": [str(order.items.get().id)]},
        )
        self.assertEqual(refunded["code"], 200)
        pos_customer.refresh_from_db()
        self.assertEqual(pos_customer.balance, Decimal("100.00"))
        self.assertTrue(PosBalanceRecord.objects.filter(client=client, change_type="refund").exists())

    def test_recharge_order_type_credits_on_pay(self):
        client = Client.objects.create(number=Client.get_number(), name="Order Recharge", phone="13900003333")
        PosCustomer.objects.create(client=client, level="normal", balance=Decimal("10.00"))

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={
                "type": "recharge",
                "client_id": str(client.id),
                "cart_id": [3],
                "total_price": 500,
                "pay_type": "cash",
            },
        )
        self.assertEqual(created["code"], 200)
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.assertEqual(order.order_type, "recharge")
        self.assertEqual(order.order_status, "completed")
        self.assertEqual(order.total_amount, Decimal("500"))
        self.assertEqual(order.items.count(), 0)

        pos_customer = PosCustomer.objects.get(client=client)
        # 10 + 500 + bonus 50
        self.assertEqual(pos_customer.balance, Decimal("560.00"))
        self.assertEqual(Receipt.objects.filter(client_id=client.id).count(), 1)

    def _create_coupon(self, client, *, name="满100减10", coupon_type="cash", discount_value=10, min_amount=100, max_usage=1):
        now = timezone.now()
        return PosCoupon.objects.create(
            name=name,
            coupon_type=coupon_type,
            discount_value=Decimal(str(discount_value)),
            min_amount=Decimal(str(min_amount)),
            client=client,
            start_date=now - timedelta(days=1),
            end_date=now + timedelta(days=30),
            usage_count=0,
            max_usage=max_usage,
            is_active=True,
        )

    def test_coupon_list_threshold_and_redeem_rollback(self):
        goods = self._create_goods(price=60, barcode="COUPON001")
        self._create_inventory(goods, quantity=20)
        client = Client.objects.create(number=Client.get_number(), name="Coupon Member", phone="13900004444")
        PosCustomer.objects.create(client=client, level="normal")
        coupon = self._create_coupon(client, discount_value=10, min_amount=100)

        # below threshold: listed but not applicable
        cart_id = self._add_cart_item(goods, quantity=1, client_id=str(client.id))
        listed_low = get_coupon_list(
            self._authed_request("post", f"/api/pos/order/coupon_list/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id]},
        )
        self.assertEqual(listed_low["code"], 200)
        self.assertEqual(len(listed_low["data"]), 1)
        self.assertFalse(listed_low["data"][0]["applicable"])

        computed_low = compute_order(
            self._authed_request("post", f"/api/pos/order/compute/{client.id}"),
            uid=str(client.id),
            data=PosComputeCartSchema(cart_id=[cart_id], coupon=True, coupon_id=str(coupon.id)),
        )
        self.assertEqual(computed_low["data"]["payPrice"], 60.0)
        self.assertEqual(computed_low["data"]["couponPrice"], 0.0)

        # meet threshold: bump qty to 2 => 120
        set_cart_num(
            self._authed_request("put", f"/api/pos/cart/set_cart_num/{client.id}"),
            uid=str(client.id),
            data=PosCartUpdateSchema(id=cart_id, number=2),
        )
        listed_ok = get_coupon_list(
            self._authed_request("post", f"/api/pos/order/coupon_list/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id]},
        )
        self.assertTrue(listed_ok["data"][0]["applicable"])

        computed = compute_order(
            self._authed_request("post", f"/api/pos/order/compute/{client.id}"),
            uid=str(client.id),
            data=PosComputeCartSchema(
                cart_id=[cart_id],
                coupon=True,
                coupon_id=str(coupon.id),
            ),
        )
        self.assertEqual(computed["data"]["totalPrice"], 120.0)
        self.assertEqual(computed["data"]["couponPrice"], 10.0)
        self.assertEqual(computed["data"]["payPrice"], 110.0)

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={
                "cart_id": [cart_id],
                "client_id": str(client.id),
                "pay_type": "cash",
                "coupon": True,
                "coupon_id": str(coupon.id),
            },
        )
        self.assertEqual(created["code"], 200)
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.assertEqual(order.discount_amount, Decimal("10.00"))
        self.assertEqual(order.total_amount, Decimal("120.00"))
        self.assertEqual(str(order.coupon_id), str(coupon.id))
        self.assertEqual(order.received_amount, Decimal("110.00"))
        coupon.refresh_from_db()
        self.assertEqual(coupon.usage_count, 1)

        # used coupon disappears from valid list
        listed_after = get_coupon_list(
            self._authed_request("post", f"/api/pos/order/coupon_list/{client.id}"),
            uid=str(client.id),
            data={},
        )
        self.assertEqual(listed_after["data"], [])

        refunded = refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order.id}"),
            order_id=str(order.id),
            data={
                "refund_price": 110,
                "order_ids": [str(item.id) for item in order.items.all()],
            },
        )
        self.assertEqual(refunded["code"], 200)
        coupon.refresh_from_db()
        self.assertEqual(coupon.usage_count, 0)

    def test_coupon_cancel_unpaid_releases(self):
        goods = self._create_goods(price=120, barcode="COUPON002")
        self._create_inventory(goods, quantity=5)
        client = Client.objects.create(number=Client.get_number(), name="Coupon Cancel", phone="13900005555")
        coupon = self._create_coupon(client, discount_value=20, min_amount=100)
        cart_id = self._add_cart_item(goods, quantity=1, client_id=str(client.id))

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={
                "cart_id": [cart_id],
                "client_id": str(client.id),
                "coupon_id": str(coupon.id),
                "pay_later": True,
            },
        )
        self.assertEqual(created["code"], 200)
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.assertEqual(order.order_status, "pending_payment")
        coupon.refresh_from_db()
        self.assertEqual(coupon.usage_count, 1)

        cancelled = order_cancel(
            self._authed_request("post", f"/api/pos/order/cancel/{order.id}"),
            order_id=str(order.id),
            data={"reason": "abandon"},
        )
        self.assertEqual(cancelled["code"], 200)
        coupon.refresh_from_db()
        self.assertEqual(coupon.usage_count, 0)

    def test_day_close_refund_only_reduces_cash_expected(self):
        from core.pos.day_close_service import open_day_shift, preview_day_close

        goods = self._create_goods(price=100, barcode="DAYCLOSE001")
        self._create_inventory(goods, quantity=10)
        client = Client.objects.create(number=Client.get_number(), name="Day Close", phone="13900007777")

        open_day_shift(cashier=self.user, opening_cash=200)

        # wechat sale + refund should NOT reduce expected cash
        cart_wx = self._add_cart_item(goods, quantity=1, client_id=str(client.id))
        created_wx = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_wx], "client_id": str(client.id), "pay_type": "wechat"},
        )
        order_wx = PosOrder.objects.get(id=created_wx["data"]["id"])
        refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order_wx.id}"),
            order_id=str(order_wx.id),
            data={"refund_price": 100, "order_ids": [str(order_wx.items.get().id)]},
        )

        preview = preview_day_close(cashier_id=str(self.user.id))
        self.assertEqual(preview["opening_cash"], 200.0)
        self.assertEqual(preview["refund_amount"], 100.0)
        self.assertEqual(preview["refund_cash_amount"], 0.0)
        self.assertEqual(preview["expected_cash"], 200.0)

        # cash sale + refund DOES reduce expected cash
        cart_cash = self._add_cart_item(goods, quantity=1, client_id=str(client.id))
        created_cash = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_cash], "client_id": str(client.id), "pay_type": "cash"},
        )
        order_cash = PosOrder.objects.get(id=created_cash["data"]["id"])
        refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order_cash.id}"),
            order_id=str(order_cash.id),
            data={"refund_price": 100, "order_ids": [str(order_cash.items.get().id)]},
        )

        preview2 = preview_day_close(cashier_id=str(self.user.id))
        self.assertEqual(preview2["cash_revenue"], 100.0)
        self.assertEqual(preview2["refund_cash_amount"], 100.0)
        self.assertEqual(preview2["expected_cash"], 200.0)  # 200 + 100 cash - 100 cash refund

    def test_wechat_refund_charges_wechat_account_not_cash(self):
        goods = self._create_goods(price=80, barcode="WXREF001")
        self._create_inventory(goods, quantity=5)
        client = Client.objects.create(number=Client.get_number(), name="Wx Refund", phone="13900008888")
        cart_id = self._add_cart_item(goods, quantity=1, client_id=str(client.id))

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id], "client_id": str(client.id), "pay_type": "wechat"},
        )
        order = PosOrder.objects.get(id=created["data"]["id"])
        self.wechat_account.refresh_from_db()
        wechat_before = self.wechat_account.balance_amount
        self.cash_account.refresh_from_db()
        cash_before = self.cash_account.balance_amount

        refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order.id}"),
            order_id=str(order.id),
            data={"refund_price": 80, "order_ids": [str(order.items.get().id)]},
        )

        self.wechat_account.refresh_from_db()
        self.cash_account.refresh_from_db()
        self.assertEqual(self.wechat_account.balance_amount, wechat_before - Decimal("80"))
        self.assertEqual(self.cash_account.balance_amount, cash_before)

        charge = Charge.objects.order_by("-sys_create_datetime").first()
        self.assertEqual(charge.account_id, self.wechat_account.id)

    def test_force_open_day_shift(self):
        from core.pos.day_close_service import open_day_shift
        from core.pos.pos_model import PosCheckoutRecord
        from common.business_exceptions import BusinessException

        first = open_day_shift(cashier=self.user, opening_cash=50)
        with self.assertRaises(Exception):
            open_day_shift(cashier=self.user, opening_cash=80)

        second = open_day_shift(cashier=self.user, opening_cash=80, force=True)
        first.refresh_from_db()
        self.assertIsNotNone(first.end_time)
        self.assertIn("强制开班", first.remark or "")
        self.assertEqual(second.opening_cash, Decimal("80"))
        self.assertIsNone(second.end_time)
        self.assertEqual(
            PosCheckoutRecord.objects.filter(cashier=self.user, end_time__isnull=True, is_deleted=False).count(),
            1,
        )
        goods = self._create_goods(price=50, barcode="AUTHPRICE001")
        cart_id = self._add_cart_item(goods, quantity=1)

        config = PosSystemConfig.get_solo()
        config.require_auth_price_change = True
        config.save(update_fields=["require_auth_price_change", "sys_update_datetime"])

        from ninja.errors import HttpError

        with self.assertRaises(HttpError):
            change_cart_price(
                self._authed_request("put", "/api/pos/cart/change_price"),
                data=PosCartChangePriceSchema(cart_id=cart_id, unit_price=30),
            )

        changed = change_cart_price(
            self._authed_request("put", "/api/pos/cart/change_price"),
            data=PosCartChangePriceSchema(
                cart_id=cart_id,
                unit_price=30,
                auth_account="pos_manager",
                auth_password="manager123",
            ),
        )
        self.assertEqual(changed["code"], 200)
        self.assertEqual(changed["data"]["unit_price"], 30.0)
        item = PosCart.objects.get(id=cart_id)
        self.assertTrue(item.price_overridden)
        self.assertEqual(item.unit_price, Decimal("30"))
        self.assertTrue(PosAuthLog.objects.filter(action="price_change").exists())

        # member price refresh must not overwrite override
        compute_order(
            self._authed_request("post", f"/api/pos/order/compute/{self.user.id}"),
            uid=str(self.user.id),
            data=PosComputeCartSchema(cart_id=[cart_id], coupon=False, coupon_id=0),
        )
        item.refresh_from_db()
        self.assertEqual(item.unit_price, Decimal("30"))

    def test_large_refund_requires_manager_auth(self):
        goods = self._create_goods(price=120, barcode="AUTHREF001")
        self._create_inventory(goods, quantity=5)
        client = Client.objects.create(number=Client.get_number(), name="Auth Refund", phone="13900006666")
        cart_id = self._add_cart_item(goods, quantity=1, client_id=str(client.id))

        config = PosSystemConfig.get_solo()
        config.require_auth_large_refund = True
        config.large_refund_auth_amount = Decimal("100")
        config.save(update_fields=["require_auth_large_refund", "large_refund_auth_amount", "sys_update_datetime"])

        created = create_order(
            self._authed_request("post", f"/api/pos/order/create/{client.id}"),
            uid=str(client.id),
            data={"cart_id": [cart_id], "client_id": str(client.id), "pay_type": "cash"},
        )
        order_id = created["data"]["id"]

        from ninja.errors import HttpError

        with self.assertRaises(HttpError):
            refund_order(
                self._authed_request("post", f"/api/pos/order/refund/{order_id}"),
                order_id=str(order_id),
                data={"refund_price": 120, "order_ids": [str(PosOrder.objects.get(id=order_id).items.get().id)]},
            )

        refunded = refund_order(
            self._authed_request("post", f"/api/pos/order/refund/{order_id}"),
            order_id=str(order_id),
            data={
                "refund_price": 120,
                "order_ids": [str(PosOrder.objects.get(id=order_id).items.get().id)],
                "auth_account": "pos_manager",
                "auth_password": "manager123",
            },
        )
        self.assertEqual(refunded["code"], 200)
        self.assertTrue(PosAuthLog.objects.filter(action="large_refund").exists())

    def test_secondary_auth_verify_endpoint(self):
        ok = verify_secondary_auth(
            self._authed_request("post", "/api/pos/auth/verify"),
            data=SecondaryAuthVerifySchema(auth_account="pos_manager", auth_password="manager123"),
        )
        self.assertEqual(ok["code"], 200)
        self.assertEqual(ok["data"]["authorizer"], "pos_manager")

        bad = verify_secondary_auth(
            self._authed_request("post", "/api/pos/auth/verify"),
            data=SecondaryAuthVerifySchema(auth_account="pos_manager", auth_password="wrong"),
        )
        self.assertEqual(bad["code"], 400)

    def test_pos_coupon_admin_crud_and_batch_issue(self):
        from core.pos.admin_api import (
            batch_issue_pos_coupon,
            create_pos_coupon,
            delete_pos_coupon,
            update_pos_coupon,
        )
        from core.pos.admin_schema import (
            PosAdminCouponBatchIssueSchema,
            PosAdminCouponSchemaIn,
            PosAdminCouponUpdateSchema,
        )

        client_a = Client.objects.create(number=Client.get_number(), name="Coupon A", phone="13900005501")
        client_b = Client.objects.create(number=Client.get_number(), name="Coupon B", phone="13900005502")
        now = timezone.now()

        created = create_pos_coupon(
            self._authed_request("post", "/api/pos/pos-coupon"),
            data=PosAdminCouponSchemaIn(
                name="Admin Cash Coupon",
                coupon_type="cash",
                discount_value=20,
                min_amount=50,
                client_id=str(client_a.id),
                start_date=now - timedelta(hours=1),
                end_date=now + timedelta(days=7),
                max_usage=1,
                is_active=True,
            ),
        )
        self.assertEqual(created.name, "Admin Cash Coupon")
        coupon_id = str(created.id)

        updated = update_pos_coupon(
            self._authed_request("put", f"/api/pos/pos-coupon/{coupon_id}"),
            coupon_id=coupon_id,
            data=PosAdminCouponUpdateSchema(discount_value=25, name="Admin Cash Coupon Updated"),
        )
        self.assertEqual(float(updated.discount_value), 25.0)
        self.assertEqual(updated.name, "Admin Cash Coupon Updated")

        batch = batch_issue_pos_coupon(
            self._authed_request("post", "/api/pos/pos-coupon/batch-issue"),
            data=PosAdminCouponBatchIssueSchema(
                name="Batch Coupon",
                coupon_type="cash",
                discount_value=5,
                min_amount=0,
                client_ids=[str(client_a.id), str(client_b.id)],
                start_date=now - timedelta(hours=1),
                end_date=now + timedelta(days=3),
                max_usage=1,
                is_active=True,
            ),
        )
        self.assertEqual(batch["code"], 0)
        self.assertEqual(batch["data"]["count"], 2)
        self.assertEqual(PosCoupon.objects.filter(name="Batch Coupon", is_deleted=False).count(), 2)
        self.assertTrue(
            PosCoupon.objects.filter(name="Admin Cash Coupon Updated", is_deleted=False, is_active=True).exists()
        )

        delete_pos_coupon(
            self._authed_request("delete", f"/api/pos/pos-coupon/{coupon_id}"),
            coupon_id=coupon_id,
        )
        self.assertFalse(PosCoupon.objects.filter(id=coupon_id, is_deleted=False).exists())

