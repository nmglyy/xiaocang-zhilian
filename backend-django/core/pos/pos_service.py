#!/usr/bin/env python
# -*- coding: utf-8 -*-

import json
import logging
from datetime import timedelta
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR, ROUND_HALF_UP
from typing import Any, Optional

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone

from core.erp.base_model import Account, ChargeItem, Client, Warehouse
from core.erp.finance_model import Charge, Receipt, ReceiptItem
from core.erp.sales_model import SalesOut, SalesOutItem, SalesReturn, SalesReturnItem
from core.erp.goods_model import Goods, GoodsCategory, Inventory
from core.erp.stock_flow_model import StockFlow
from core.erp.status_service import sync_accounting_status_effect
from core.erp.stock_flow_service import StockFlowService
from core.user.user_model import User

from .pos_model import (
    PosAuthLog,
    PosBalanceRecord,
    PosCart,
    PosCoupon,
    PosCustomer,
    PosOrder,
    PosOrderItem,
    PosPayment,
    PosPointsRecord,
    PosRefund,
    PosSystemConfig,
)
from .store_model import PosStore
from .pos_cache import PosCacheManager

logger = logging.getLogger(__name__)


def _local_now():
    """
    本地当前时间。

    项目 USE_TZ=False，timezone.now() 返回朴素 datetime，再交给
    timezone.localtime() 会抛 ValueError，导致按时间筛选订单直接 500。
    """
    now = timezone.now()
    return timezone.localtime(now) if timezone.is_aware(now) else now


def _to_decimal(value: Any, default: str = "0") -> Decimal:
    if value in (None, ""):
        return Decimal(default)
    return Decimal(str(value))


def _to_float(value: Any) -> float:
    return float(_to_decimal(value))


def _to_tourist_uid(value: Any) -> int:
    """DAOKE schema expects int; coerce timestamps / ignore non-numeric smoke values."""
    if value in (None, "", "undefined", "null", "None"):
        return 0
    try:
        return int(float(str(value)))
    except (TypeError, ValueError):
        return 0


def _normalize_id_list(value: Any) -> list[str]:
    if value in (None, "", []):
        return []
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value if item not in (None, "")]
    if isinstance(value, str):
        return [item.strip() for item in value.split(",") if item.strip()]
    return [str(value)]


def _sum_item_amounts(items: list[Any]) -> Decimal:
    total = Decimal("0")
    for item in items:
        total += _to_decimal(getattr(item, "total_amount", 0))
    return total


def _goods_image(goods: Optional[Goods]) -> Optional[str]:
    if not goods:
        return None
    image = goods.goods_images.first()
    if not image:
        return None
    try:
        return image.file.url
    except Exception:
        return str(image.file)


def _order_meta(order: PosOrder) -> dict:
    if not order.remark:
        return {}
    try:
        payload = json.loads(order.remark)
    except (TypeError, ValueError):
        return {"note": order.remark}
    return payload if isinstance(payload, dict) else {}


def _order_note(order: PosOrder) -> str:
    return _order_meta(order).get("note", "")


def _save_order_meta(order: PosOrder, **kwargs) -> None:
    meta = _order_meta(order)
    meta.update(kwargs)
    order.remark = json.dumps(meta, ensure_ascii=True)
    order.save(update_fields=["remark", "sys_update_datetime"])


# Member level → preferred Goods price field cascade (0 / null falls back).
_MEMBER_LEVEL_PRICE_FIELDS = {
    "normal": (),
    "regular": (),
    "silver": ("level_price1",),
    "gold": ("level_price2", "level_price1"),
    "platinum": ("level_price3", "level_price2", "level_price1"),
    "diamond": ("level_price3", "level_price2", "level_price1"),
}


def _resolve_member_level(client: Optional[Client] = None, client_id: Optional[str] = None) -> str:
    if client is None and client_id not in (None, "", "0", 0):
        client = Client.objects.filter(id=str(client_id), is_deleted=False).first()
    if not client:
        return ""
    pos_customer = PosCustomer.objects.filter(client_id=client.id).first()
    level = (pos_customer.level if pos_customer else None) or client.level or ""
    return str(level).strip().lower()


def resolve_goods_unit_price(
    goods: Goods,
    *,
    client: Optional[Client] = None,
    client_id: Optional[str] = None,
    override_price: Any = None,
    enable_member_discount: Optional[bool] = None,
) -> Decimal:
    """Resolve POS sell price: explicit override > member level price > retail."""
    if override_price not in (None, "", False):
        return _to_decimal(override_price)

    retail = _to_decimal(goods.retail_price)
    if enable_member_discount is None:
        enable_member_discount = bool(PosSystemConfig.get_solo().enable_member_discount)
    if not enable_member_discount:
        return retail

    level = _resolve_member_level(client=client, client_id=client_id)
    for field in _MEMBER_LEVEL_PRICE_FIELDS.get(level, ()):
        value = _to_decimal(getattr(goods, field, 0) or 0)
        if value > 0:
            return value
    return retail


def _goods_vip_display_price(goods: Goods) -> Decimal:
    """Generic VIP label price (best non-zero level price), for product cards without a member."""
    for field in ("level_price1", "level_price2", "level_price3"):
        value = _to_decimal(getattr(goods, field, 0) or 0)
        if value > 0:
            return value
    return _to_decimal(goods.retail_price)


class PosProductService:
    @staticmethod
    def _stock(goods: Goods, warehouse_id: Optional[str] = None) -> float:
        queryset = goods.inventories.filter(is_deleted=False)
        if warehouse_id not in (None, "", 0, "0"):
            queryset = queryset.filter(warehouse_id=str(warehouse_id))
        total = queryset.aggregate(total=Sum("total_quantity"))["total"]
        return float(total or 0)

    @classmethod
    def serialize_product_card(cls, goods: Goods, warehouse_id: Optional[str] = None, client_id: Optional[str] = None) -> dict:
        stock = cls._stock(goods, warehouse_id=warehouse_id)
        image = _goods_image(goods)
        retail = _to_decimal(goods.retail_price)
        member_price = resolve_goods_unit_price(goods, client_id=client_id)
        vip_display = member_price if client_id not in (None, "", "0", 0) else _goods_vip_display_price(goods)
        return {
            "id": str(goods.id),
            "store_name": goods.name,
            "product_name": goods.name,
            "image": image,
            "price": _to_float(retail),
            "vip_price": _to_float(vip_display),
            "member_price": _to_float(member_price),
            "stock": stock,
            "code": goods.number,
            "barcode": goods.barcode or "",
            "category_id": str(goods.category_id) if goods.category_id else None,
        }

    @classmethod
    def list_products(
        cls,
        page: int,
        limit: int,
        keyword: str = "",
        category_id: Optional[str] = None,
        warehouse_id: Optional[str] = None,
        client_id: Optional[str] = None,
    ) -> dict:
        wh_key = str(warehouse_id or "")
        client_key = str(client_id or "")
        cached_list = PosCacheManager.get_cached_goods_list(
            keyword, category_id or "", page, limit, f"{wh_key}|c:{client_key}"
        )
        if cached_list is not None:
            if isinstance(cached_list, dict):
                return cached_list
            if isinstance(cached_list, list):
                return {
                    "list": cached_list,
                    "count": len(cached_list),
                    "page": page,
                    "limit": limit,
                    "total_page": 1 if cached_list else 0,
                }
        
        queryset = Goods.objects.filter(is_deleted=False, is_active=True)
        if keyword:
            queryset = queryset.filter(name__icontains=keyword)
        if category_id:
            category_ids = cls._category_self_and_descendant_ids(category_id)
            queryset = queryset.filter(category_id__in=category_ids)
        
        queryset = queryset.select_related('category', 'unit').prefetch_related('inventories')
        
        total = queryset.count()
        goods_list = queryset.order_by("name")[(page - 1) * limit: page * limit]
        
        result = {
            "list": [
                cls.serialize_product_card(goods, warehouse_id=warehouse_id, client_id=client_id)
                for goods in goods_list
            ],
            "count": total,
            "page": page,
            "limit": limit,
            "total_page": (total + limit - 1) // limit,
        }
        
        PosCacheManager.set_cached_goods_list(
            keyword, category_id or "", page, limit, result, f"{wh_key}|c:{client_key}"
        )
        
        return result

    @classmethod
    def list_products_v2(
        cls,
        page: int,
        limit: int,
        keyword: str = "",
        category_id: Optional[str] = None,
        warehouse_id: Optional[str] = None,
        client_id: Optional[str] = None,
    ) -> list[dict]:
        return cls.list_products(
            page,
            limit,
            keyword=keyword,
            category_id=category_id,
            warehouse_id=warehouse_id,
            client_id=client_id,
        )["list"]

    @staticmethod
    def _category_self_and_descendant_ids(category_id: str) -> list[str]:
        """Include selected category and all nested child categories."""
        root_id = str(category_id)
        categories = list(
            GoodsCategory.objects.filter(is_deleted=False).values_list("id", "parent_id")
        )
        children_map: dict[str, list[str]] = {}
        for cid, pid in categories:
            key = str(cid)
            parent_key = str(pid) if pid else ""
            children_map.setdefault(parent_key, []).append(key)
        collected = []
        stack = [root_id]
        seen = set()
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            collected.append(current)
            stack.extend(children_map.get(current, []))
        return collected or [root_id]

    @staticmethod
    def _build_category_tree(categories) -> list[dict]:
        nodes = []
        for category in categories:
            nodes.append(
            {
                "id": str(category.id),
                "name": category.name,
                    "pid": str(category.parent_id) if category.parent_id else None,
                    "parent_id": str(category.parent_id) if category.parent_id else None,
                "sort": category.sort,
                    "children": [],
                }
            )
        node_map = {node["id"]: node for node in nodes}
        roots = []
        for node in nodes:
            parent_id = node["parent_id"]
            if parent_id and parent_id in node_map:
                node_map[parent_id]["children"].append(node)
            else:
                roots.append(node)
        return roots

    @staticmethod
    def get_categories() -> list[dict]:
        categories = (
            GoodsCategory.objects.filter(is_deleted=False)
            .select_related("parent")
            .order_by("-sort", "name")
        )
        return PosProductService._build_category_tree(categories)

    @classmethod
    def get_product_detail(
        cls,
        goods_id: str,
        warehouse_id: Optional[str] = None,
        client_id: Optional[str] = None,
    ) -> dict:
        try:
            goods = Goods.objects.select_related('category', 'unit').prefetch_related('inventories').get(
                id=goods_id, is_deleted=False, is_active=True
            )
        except Goods.DoesNotExist:
            from django.http import Http404
            raise Http404(f"Product not found: {goods_id}")
        
        store_info = cls.serialize_product_card(goods, warehouse_id=warehouse_id, client_id=client_id)
        store_info["unit_name"] = goods.unit.name if goods.unit else ""
        store_info["spec"] = goods.spec or ""
        
        return {
            "storeInfo": store_info,
            "productAttr": [],
            "productValue": {
                "default": {
                    "suk": goods.spec or "default",
                    "stock": store_info["stock"],
                    "price": store_info["member_price"],
                    "image": store_info["image"],
                    "unique": str(goods.id),
                    "code": goods.number,
                }
            },
        }

    @classmethod
    def scan_code(
        cls,
        code: str,
        warehouse_id: Optional[str] = None,
        client_id: Optional[str] = None,
    ) -> Optional[dict]:
        try:
            goods = Goods.objects.select_related('category', 'unit').prefetch_related('inventories').get(
                Q(barcode=code) | Q(number=code), is_deleted=False, is_active=True
            )
        except Goods.DoesNotExist:
            return None
        
        return cls.serialize_product_card(goods, warehouse_id=warehouse_id, client_id=client_id)


class PosSecondaryAuthService:
    """Manager password gate for price change / large refund."""

    AUTH_ACCOUNT_KEYS = ("auth_account", "manager_account", "authorizer", "auth_user", "account")
    AUTH_PASSWORD_KEYS = ("auth_password", "manager_password", "authorizer_password", "auth_code", "password")

    @classmethod
    def can_authorize(cls, user: Optional[User]) -> bool:
        if not user or getattr(user, "is_deleted", False):
            return False
        if int(getattr(user, "user_status", 1) or 0) != 1:
            return False
        return bool(user.is_superuser or getattr(user, "user_type", 1) == 0)

    @classmethod
    def extract_credentials(cls, payload: Optional[dict]) -> tuple[Optional[str], Optional[str]]:
        payload = payload or {}
        account = None
        password = None
        for key in cls.AUTH_ACCOUNT_KEYS:
            if payload.get(key) not in (None, ""):
                account = str(payload.get(key)).strip()
                break
        for key in cls.AUTH_PASSWORD_KEYS:
            if payload.get(key) not in (None, ""):
                password = str(payload.get(key))
                break
        return account, password

    @classmethod
    def verify(cls, account: Optional[str], password: Optional[str]) -> User:
        if not account or not password:
            raise ValueError("secondary authorization required")
        user = (
            User.objects.filter(is_deleted=False, username=account).first()
            or User.objects.filter(is_deleted=False, mobile=account).first()
        )
        if not user or not user.check_password(password):
            raise ValueError("invalid authorizer credentials")
        if not cls.can_authorize(user):
            raise ValueError("authorizer has no permission")
        return user

    @classmethod
    def verify_payload(cls, payload: Optional[dict]) -> User:
        account, password = cls.extract_credentials(payload)
        return cls.verify(account, password)

    @classmethod
    def log(
        cls,
        *,
        action: str,
        operator_id: Optional[str],
        authorizer: Optional[User],
        reference_no: Optional[str] = None,
        amount: Any = 0,
        detail: Optional[dict] = None,
        remark: Optional[str] = None,
    ) -> PosAuthLog:
        return PosAuthLog.objects.create(
            action=action,
            operator_id=operator_id,
            authorizer=authorizer,
            reference_no=reference_no or "",
            amount=_to_decimal(amount),
            detail=detail or {},
            remark=remark or "",
        )

    @classmethod
    def require_for_price_change(
        cls,
        *,
        operator_id: str,
        original_price: Decimal,
        new_price: Decimal,
        payload: Optional[dict],
        reference_no: Optional[str] = None,
        detail: Optional[dict] = None,
    ) -> Optional[User]:
        config = PosSystemConfig.get_solo()
        if not config.require_auth_price_change:
            return None
        diff = abs(_to_decimal(new_price) - _to_decimal(original_price))
        min_diff = _to_decimal(config.price_change_auth_min_diff or 0)
        if diff < min_diff:
            return None
        authorizer = cls.verify_payload(payload)
        cls.log(
            action="price_change",
            operator_id=operator_id,
            authorizer=authorizer,
            reference_no=reference_no,
            amount=diff,
            detail={
                "original_price": _to_float(original_price),
                "new_price": _to_float(new_price),
                **(detail or {}),
            },
        )
        return authorizer

    @classmethod
    def require_for_large_refund(
        cls,
        *,
        operator_id: str,
        refund_amount: Decimal,
        payload: Optional[dict],
        reference_no: Optional[str] = None,
        detail: Optional[dict] = None,
    ) -> Optional[User]:
        config = PosSystemConfig.get_solo()
        if not config.require_auth_large_refund:
            return None
        amount = _to_decimal(refund_amount)
        threshold = _to_decimal(config.large_refund_auth_amount or 0)
        if amount < threshold:
            return None
        authorizer = cls.verify_payload(payload)
        cls.log(
            action="large_refund",
            operator_id=operator_id,
            authorizer=authorizer,
            reference_no=reference_no,
            amount=amount,
            detail=detail or {},
        )
        return authorizer


class PosBalanceService:
    """Member stored-value credit / debit ledger."""

    DEFAULT_ATTENTION = [
        "充值后帐户的金额不能提现，可用于门店消费使用",
        "账户充值出现问题可联系门店客服",
    ]

    @classmethod
    def build_recharge_quota(cls, store: Optional[PosStore]) -> list[dict]:
        if store and store.recharge_suggested_amounts:
            amounts = list(store.recharge_suggested_amounts)
        else:
            amounts = [100, 200, 500, 1000]
        bonus_map: dict[str, Decimal] = {}
        rules = (store.recharge_bonus_rules if store else None) or []
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            amount = rule.get("amount", rule.get("price"))
            bonus = rule.get("bonus", rule.get("give_money", 0))
            if amount in (None, ""):
                continue
            bonus_map[str(_to_decimal(amount))] = _to_decimal(bonus)
        quota = []
        for index, raw in enumerate(amounts, start=1):
            price = _to_decimal(raw)
            quota.append(
                {
                    "id": index,
                    "price": _to_float(price),
                    "give_money": _to_float(bonus_map.get(str(price), Decimal("0"))),
                }
            )
        return quota

    @classmethod
    def resolve_package_bonus(cls, store: Optional[PosStore], package_id: Any, price: Decimal) -> Decimal:
        quota = cls.build_recharge_quota(store)
        if package_id not in (None, "", []):
            for item in quota:
                if str(item["id"]) == str(package_id):
                    return _to_decimal(item.get("give_money") or 0)
        for item in quota:
            if _to_decimal(item.get("price")) == _to_decimal(price):
                return _to_decimal(item.get("give_money") or 0)
        return Decimal("0")

    @classmethod
    def serialize_recharge_info(cls, store: Optional[PosStore]) -> dict:
        if store:
            return {
                "enabled": bool(store.recharge_enabled),
                "min_amount": _to_float(store.recharge_min_amount or 0),
                "suggested_amounts": store.recharge_suggested_amounts or [],
                "bonus_rules": store.recharge_bonus_rules or [],
                "store_id": str(store.id),
                "recharge_quota": cls.build_recharge_quota(store),
                "recharge_attention": list(cls.DEFAULT_ATTENTION),
            }
        return {
            "enabled": True,
            "min_amount": 0,
            "suggested_amounts": [100, 200, 500, 1000],
            "bonus_rules": [],
            "store_id": None,
            "recharge_quota": cls.build_recharge_quota(None),
            "recharge_attention": list(cls.DEFAULT_ATTENTION),
        }

    @classmethod
    def get_or_create_customer(cls, client: Client) -> PosCustomer:
        pos_customer, _ = PosCustomer.objects.get_or_create(client=client)
        return PosCustomer.objects.select_for_update().get(pk=pos_customer.pk)

    @classmethod
    def change_balance(
        cls,
        *,
        client: Client,
        change_amount: Decimal,
        change_type: str,
        reference_no: Optional[str] = None,
        order: Optional[PosOrder] = None,
        operator_id: Optional[str] = None,
        remark: Optional[str] = None,
    ) -> PosCustomer:
        change_amount = _to_decimal(change_amount)
        if change_amount == 0:
            return cls.get_or_create_customer(client)
        pos_customer = cls.get_or_create_customer(client)
        before = _to_decimal(pos_customer.balance)
        after = before + change_amount
        if after < 0:
            raise ValueError("insufficient member balance")
        pos_customer.balance = after
        pos_customer.save(update_fields=["balance", "sys_update_datetime"])
        PosBalanceRecord.objects.create(
            client=client,
            change_type=change_type,
            change_amount=change_amount,
            balance_before=before,
            balance_after=after,
            reference_no=reference_no or "",
            order=order,
            operator_id=operator_id,
            remark=remark or "",
        )
        return pos_customer

    @classmethod
    def credit(
        cls,
        client: Client,
        amount: Decimal,
        *,
        change_type: str = "recharge",
        **kwargs,
    ) -> PosCustomer:
        amount = _to_decimal(amount)
        if amount <= 0:
            raise ValueError("recharge amount must be greater than 0")
        return cls.change_balance(client=client, change_amount=amount, change_type=change_type, **kwargs)

    @classmethod
    def debit(
        cls,
        client: Client,
        amount: Decimal,
        *,
        change_type: str = "consume",
        **kwargs,
    ) -> PosCustomer:
        amount = _to_decimal(amount)
        if amount <= 0:
            raise ValueError("debit amount must be greater than 0")
        return cls.change_balance(client=client, change_amount=-amount, change_type=change_type, **kwargs)

    @classmethod
    def recharge(
        cls,
        *,
        client_id: str,
        amount: Decimal,
        user_id: str,
        store: Optional[PosStore] = None,
        package_id: Any = None,
        pay_type: str = "cash",
        bonus: Optional[Decimal] = None,
        remark: Optional[str] = None,
    ) -> dict:
        client = Client.objects.filter(id=client_id, is_deleted=False).first()
        if not client:
            raise ValueError("member not found")
        walk_in_id = getattr(PosSystemConfig.get_solo(), "walk_in_client_id", None)
        if walk_in_id and str(client.id) == str(walk_in_id):
            raise ValueError("walk-in customer cannot recharge")
        if store and not store.recharge_enabled:
            raise ValueError("store recharge disabled")
        amount = _to_decimal(amount)
        if amount <= 0 and package_id not in (None, ""):
            for item in cls.build_recharge_quota(store):
                if str(item["id"]) == str(package_id):
                    amount = _to_decimal(item["price"])
                    if bonus is None:
                        bonus = _to_decimal(item.get("give_money") or 0)
                    break
        min_amount = _to_decimal(store.recharge_min_amount if store else 0)
        if amount < min_amount:
            raise ValueError(f"recharge amount below minimum ({min_amount})")
        if amount <= 0:
            raise ValueError("recharge amount must be greater than 0")
        if bonus is None:
            bonus = cls.resolve_package_bonus(store, package_id, amount)
        bonus = _to_decimal(bonus)
        credit_total = amount + bonus
        with transaction.atomic():
            pos_customer = cls.credit(
                client,
                credit_total,
                change_type="recharge",
                reference_no=f"RCH-{timezone.now().strftime('%Y%m%d%H%M%S')}",
                operator_id=user_id,
                remark=remark
                or (
                    f"recharge {amount}" + (f" + bonus {bonus}" if bonus else "")
                ),
            )
        return {
            "uid": str(client.id),
            "balance": _to_float(pos_customer.balance),
            "now_money": _to_float(pos_customer.balance),
            "recharge_amount": _to_float(amount),
            "give_money": _to_float(bonus),
            "credit_amount": _to_float(credit_total),
            "pay_type": pay_type,
        }


class PosCouponService:
    """Member coupon list / threshold / redeem / rollback."""

    @staticmethod
    def _normalize_coupon_id(coupon_id: Any) -> Optional[str]:
        if coupon_id in (None, "", 0, "0", False, "false"):
            return None
        return str(coupon_id)

    @classmethod
    def calc_discount(cls, coupon: PosCoupon, amount: Decimal) -> Decimal:
        amount = max(_to_decimal(amount), Decimal("0"))
        if amount <= 0:
            return Decimal("0")
        if _to_decimal(coupon.min_amount) > amount:
            return Decimal("0")
        coupon_type = (coupon.coupon_type or "cash").lower()
        value = _to_decimal(coupon.discount_value)
        if coupon_type == "cash":
            return min(value, amount)
        if coupon_type == "discount":
            # discount_value as percent off, e.g. 20 => 20% off
            percent = min(max(value, Decimal("0")), Decimal("100"))
            return (amount * percent / Decimal("100")).quantize(Decimal("0.01"))
        # gift: no monetary discount
        return Decimal("0")

    @classmethod
    def serialize(cls, coupon: PosCoupon, *, cart_total: Optional[Decimal] = None) -> dict:
        amount = _to_decimal(cart_total) if cart_total is not None else None
        discount = cls.calc_discount(coupon, amount) if amount is not None else _to_decimal(coupon.discount_value)
        applicable = True
        if amount is not None:
            meets_min = amount >= _to_decimal(coupon.min_amount)
            if (coupon.coupon_type or "").lower() == "gift":
                applicable = coupon.is_valid() and meets_min
            else:
                applicable = coupon.is_valid() and meets_min and discount > 0
        elif not coupon.is_valid():
            applicable = False
        start = coupon.start_date.strftime("%Y-%m-%d %H:%M:%S") if coupon.start_date else ""
        end = coupon.end_date.strftime("%Y-%m-%d %H:%M:%S") if coupon.end_date else ""
        return {
            "id": str(coupon.id),
            "coupon_id": str(coupon.id),
            "name": coupon.name,
            "coupon_title": coupon.name,
            "title": coupon.name,
            "coupon_type": coupon.coupon_type,
            "coupon_type_display": coupon.get_coupon_type_display(),
            "type": coupon.coupon_type,
            "discount_value": _to_float(coupon.discount_value),
            "coupon_price": _to_float(coupon.discount_value),
            "min_amount": _to_float(coupon.min_amount),
            "use_min_price": _to_float(coupon.min_amount),
            "start_date": start,
            "end_date": end,
            "start_time": start,
            "end_time": end,
            "usage_count": int(coupon.usage_count or 0),
            "max_usage": int(coupon.max_usage or 1),
            "is_active": bool(coupon.is_active),
            "is_valid": coupon.is_valid(),
            "applicable": applicable,
            "discount_amount": _to_float(discount) if amount is not None else _to_float(coupon.discount_value),
        }

    @classmethod
    def list_for_member(
        cls,
        client_id: Optional[str],
        *,
        cart_total: Optional[Decimal] = None,
        only_valid: bool = True,
    ) -> list[dict]:
        config = PosSystemConfig.get_solo()
        if not config.enable_coupon:
            return []
        if client_id in (None, "", "0", 0):
            return []
        walk_in_id = getattr(config, "walk_in_client_id", None)
        if walk_in_id and str(client_id) == str(walk_in_id):
            return []
        queryset = PosCoupon.objects.filter(client_id=str(client_id), is_deleted=False).order_by("-sys_create_datetime")
        items = []
        for coupon in queryset:
            if only_valid and not coupon.is_valid():
                continue
            items.append(cls.serialize(coupon, cart_total=cart_total))
        return items

    @classmethod
    def get_locked(cls, coupon_id: str) -> PosCoupon:
        coupon = PosCoupon.objects.select_for_update().filter(id=str(coupon_id), is_deleted=False).first()
        if not coupon:
            raise ValueError("coupon not found")
        return coupon

    @classmethod
    def validate_for_amount(cls, coupon: PosCoupon, *, client_id: Optional[str], amount: Decimal) -> Decimal:
        if not PosSystemConfig.get_solo().enable_coupon:
            raise ValueError("coupon disabled")
        if not coupon.is_valid():
            raise ValueError("coupon invalid or expired")
        if coupon.client_id and client_id and str(coupon.client_id) != str(client_id):
            raise ValueError("coupon does not belong to member")
        if coupon.client_id and not client_id:
            raise ValueError("coupon requires a member")
        amount = _to_decimal(amount)
        if amount < _to_decimal(coupon.min_amount):
            raise ValueError(f"order amount below coupon threshold ({coupon.min_amount})")
        discount = cls.calc_discount(coupon, amount)
        if discount <= 0 and (coupon.coupon_type or "").lower() != "gift":
            raise ValueError("coupon discount is zero")
        return discount

    @classmethod
    def redeem(cls, coupon_id: Any, *, client_id: Optional[str], amount: Decimal) -> tuple[PosCoupon, Decimal]:
        cid = cls._normalize_coupon_id(coupon_id)
        if not cid:
            raise ValueError("coupon_id required")
        coupon = cls.get_locked(cid)
        discount = cls.validate_for_amount(coupon, client_id=client_id, amount=amount)
        coupon.usage_count = int(coupon.usage_count or 0) + 1
        coupon.save(update_fields=["usage_count", "sys_update_datetime"])
        return coupon, discount

    @classmethod
    def release(cls, coupon_id: Any) -> None:
        cid = cls._normalize_coupon_id(coupon_id)
        if not cid:
            return
        coupon = PosCoupon.objects.select_for_update().filter(id=cid, is_deleted=False).first()
        if not coupon:
            return
        coupon.usage_count = max(int(coupon.usage_count or 0) - 1, 0)
        coupon.save(update_fields=["usage_count", "sys_update_datetime"])


class PosCustomerService:
    @staticmethod
    def _get_pos_customer(client_id: str) -> Optional[PosCustomer]:
        return PosCustomer.objects.filter(client_id=client_id).first()

    @classmethod
    def serialize_basic(cls, client: Client) -> dict:
        pos_customer = cls._get_pos_customer(str(client.id))
        balance = _to_float(pos_customer.balance) if pos_customer else 0
        return {
            "uid": str(client.id),
            "id": str(client.id),
            "full_name": client.name,
            "nickname": client.name,
            "phone": client.phone or "",
            "phone_no": client.phone or "",
            "email": client.email or "",
            "avatar": None,
            "balance": balance,
            "now_money": balance,
            "integral": pos_customer.available_points if pos_customer else 0,
            "tourist_uid": 0,
            "level": (pos_customer.level if pos_customer else client.level) or "",
            "contact": client.contact or "",
            "address": client.address or "",
            "remark": client.remark or "",
        }

    @classmethod
    def serialize_detail(cls, client: Client) -> dict:
        pos_customer = cls._get_pos_customer(str(client.id))
        basic = cls.serialize_basic(client)
        basic.update(
            {
                "last_name": client.contact or client.name or "",
                "birthday": pos_customer.birthday.isoformat() if pos_customer and pos_customer.birthday else "",
                "sex": "--",
                "country": "--",
                "city": "--",
                "district": "--",
                "post_code": "--",
                "addres": client.address or "",
                "agreeded": "--",
                "member_since": pos_customer.member_since.isoformat() if pos_customer and pos_customer.member_since else "",
                "last_purchase_date": pos_customer.last_purchase_date.isoformat() if pos_customer and pos_customer.last_purchase_date else "",
                "total_consumption": _to_float(pos_customer.total_consumption) if pos_customer else 0,
                "total_orders": pos_customer.total_orders if pos_customer else 0,
                "total_points": pos_customer.total_points if pos_customer else 0,
                "available_points": pos_customer.available_points if pos_customer else 0,
            }
        )
        return basic

    @staticmethod
    def _normalize_customer_level(level: Optional[str] = None) -> str:
        config = PosSystemConfig.get_solo()
        rules = config.level_points_rules if isinstance(config.level_points_rules, list) else []
        valid_levels = [str(item.get("level") or "").strip() for item in rules if isinstance(item, dict) and str(item.get("level") or "").strip()]
        if level in (None, ""):
            return valid_levels[0] if valid_levels else "normal"
        level = str(level).strip()
        return level if (not valid_levels or level in valid_levels) else (valid_levels[0] if valid_levels else "normal")

    @classmethod
    def search(cls, keyword: str, page: int, limit: int) -> dict:
        queryset = Client.objects.filter(is_deleted=False)
        if keyword:
            queryset = queryset.filter(Q(name__icontains=keyword) | Q(phone__icontains=keyword) | Q(email__icontains=keyword))
        total = queryset.count()
        clients = queryset.order_by("name")[(page - 1) * limit: page * limit]
        return {"list": [cls.serialize_basic(client) for client in clients], "count": total}

    @classmethod
    def get_basic(cls, client_id: str) -> dict:
        return cls.serialize_basic(Client.objects.get(id=client_id, is_deleted=False))

    @classmethod
    def get_detail(cls, client_id: str) -> dict:
        return cls.serialize_detail(Client.objects.get(id=client_id, is_deleted=False))

    @classmethod
    def create_customer(cls, payload: dict) -> dict:
        client = Client.objects.create(
            number=Client.get_number(),
            name=payload["name"],
            level=cls._normalize_customer_level(payload.get("level")),
            contact=payload.get("contact") or "",
            phone=payload.get("phone") or "",
            email=payload.get("email") or "",
            address=payload.get("address") or "",
            remark=payload.get("remark") or "",
        )
        PosCustomer.objects.get_or_create(client=client, defaults={"level": cls._normalize_customer_level(payload.get("level"))})
        return cls.serialize_basic(client)

    @classmethod
    def update_customer(cls, client_id: str, payload: dict) -> dict:
        client = Client.objects.get(id=client_id, is_deleted=False)
        for field in ("name", "contact", "phone", "email", "address", "remark", "level"):
            value = payload.get(field)
            if value is not None:
                setattr(client, field, value)
        client.save()

        pos_customer, _ = PosCustomer.objects.get_or_create(client=client, defaults={"level": cls._normalize_customer_level(payload.get("level"))})
        if payload.get("level") is not None:
            normalized_level = cls._normalize_customer_level(payload["level"])
            pos_customer.level = normalized_level
            client.level = normalized_level
        if payload.get("birthday"):
            pos_customer.birthday = payload["birthday"]
        pos_customer.save()
        return cls.serialize_basic(client)


class PosCashierService:
    @staticmethod
    def serialize_cashier(user: User) -> dict:
        dept_name = ""
        try:
            if getattr(user, "dept", None) is not None:
                dept_name = user.dept.name or ""
        except Exception:
            dept_name = ""
        return {
            "id": str(user.id),
            "account": user.username,
            "phone": user.mobile or "",
            "avatar": user.avatar,
            "staff_name": user.name or user.username,
            "dept_id": str(user.dept_id) if getattr(user, "dept_id", None) else "",
            "dept_name": dept_name,
            "department": dept_name,
            "language": "",
            "store_id": 0,
            "type": "cashier",
            "is_admin": int(bool(user.is_superuser)),
            "is_cashier": 1,
            "is_manager": int(bool(user.is_superuser)),
        }

    @classmethod
    def current_cashier(cls, user_id: str) -> dict:
        return cls.serialize_cashier(
            User.objects.select_related("dept").get(id=user_id, is_deleted=False)
        )

    @classmethod
    def cashier_list(cls, user_id: str) -> dict:
        users = (
            User.objects.filter(is_deleted=False, user_status=1)
            .select_related("dept")
            .order_by("name", "username")
        )
        return {
            "staffInfo": cls.current_cashier(user_id),
            "staffList": [cls.serialize_cashier(user) for user in users],
        }


class PosCartService:
    @staticmethod
    def _normalize_add_payload(payload: dict) -> dict:
        goods_id = payload.get("goods_id") or payload.get("productId") or payload.get("product_id")
        quantity = payload.get("quantity") or payload.get("cartNum") or payload.get("number") or 1
        return {
            "goods_id": goods_id,
            "quantity": float(quantity or 1),
            "unit_price": (
                _to_decimal(payload.get("unit_price"))
                if payload.get("unit_price") not in (None, "")
                else None
            ),
            "client_id": payload.get("client_id"),
            "discount_rate": float(payload.get("discount_rate") or 0),
            "tourist_uid": payload.get("tourist_uid"),
            "staff_id": payload.get("staff_id"),
        }

    @classmethod
    def _serialize_cart_leaf(cls, item: PosCart, tourist_uid: Optional[str], staff_id: Optional[str]) -> dict:
        image = _goods_image(item.goods)
        price = _to_float(item.unit_price)
        retail = _to_float(item.goods.retail_price) if item.goods else price
        return {
            "id": str(item.id),
            "cart_num": int(item.quantity),
            "tourist_uid": tourist_uid or 0,
            "staff_id": str(staff_id or item.user_id),
            "productInfo": {
                "id": str(item.goods_id),
                "store_name": item.goods.name,
                "product_name": item.goods.name,
                "price": price,
                "ot_price": retail,
                "vip_price": price,
                "image": image,
                "code": item.goods.number,
            },
            "attrInfo": {
                "image": image,
                "suk": item.goods.spec or "",
                "unique": str(item.goods_id),
                "price": price,
                "code": item.goods.number,
                "weight": item.goods.spec or "",
            },
        }

    @classmethod
    def add_to_cart(cls, user_id: str, payload: dict) -> dict:
        data = cls._normalize_add_payload(payload)
        goods = Goods.objects.get(id=data["goods_id"], is_deleted=False)
        list_price = resolve_goods_unit_price(goods, client_id=data.get("client_id"))
        override = data.get("unit_price")
        price_overridden = False
        if override is not None and _to_decimal(override) != list_price:
            PosSecondaryAuthService.require_for_price_change(
                operator_id=user_id,
                original_price=list_price,
                new_price=_to_decimal(override),
                payload=payload,
                reference_no=str(goods.id),
                detail={"goods_id": str(goods.id), "goods_name": goods.name},
            )
            unit_price = _to_decimal(override)
            price_overridden = True
        else:
            unit_price = list_price
        cart_item, created = PosCart.objects.get_or_create(
            user_id=user_id,
            goods_id=data["goods_id"],
            client_id=data["client_id"],
            defaults={
                "quantity": data["quantity"],
                "unit_price": unit_price,
                "total_amount": Decimal("0"),
                "discount_rate": data["discount_rate"],
                "price_overridden": price_overridden,
            },
        )
        if not created:
            cart_item.quantity = _to_decimal(cart_item.quantity) + _to_decimal(data["quantity"])
            if price_overridden or not cart_item.price_overridden:
                cart_item.unit_price = unit_price
                cart_item.price_overridden = price_overridden or cart_item.price_overridden
            cart_item.discount_rate = data["discount_rate"]
        else:
            cart_item.quantity = _to_decimal(data["quantity"])
            cart_item.unit_price = unit_price
            cart_item.price_overridden = price_overridden
        cart_item.calculate_total()
        cart_item.save()
        return {"cartId": str(cart_item.id), "item": cls._serialize_cart_leaf(cart_item, data["tourist_uid"], data["staff_id"])}

    @classmethod
    def change_price(cls, user_id: str, cart_id: str, unit_price: Any, payload: Optional[dict] = None) -> dict:
        item = PosCart.objects.select_related("goods").get(id=cart_id, user_id=user_id)
        new_price = _to_decimal(unit_price)
        if new_price < 0:
            raise ValueError("unit price cannot be negative")
        original = resolve_goods_unit_price(item.goods, client_id=str(item.client_id) if item.client_id else None)
        if new_price != _to_decimal(item.unit_price):
            PosSecondaryAuthService.require_for_price_change(
                operator_id=user_id,
                original_price=original,
                new_price=new_price,
                payload=payload or {},
                reference_no=str(item.id),
                detail={
                    "cart_id": str(item.id),
                    "goods_id": str(item.goods_id),
                    "goods_name": item.goods.name if item.goods else "",
                },
            )
        item.unit_price = new_price
        item.price_overridden = True
        item.calculate_total()
        item.save(update_fields=["unit_price", "price_overridden", "total_amount", "discount_amount", "sys_update_datetime"])
        return {
            "cartId": str(item.id),
            "unit_price": _to_float(item.unit_price),
            "total_amount": _to_float(item.total_amount),
            "price_overridden": True,
        }

    @staticmethod
    def _query_user_cart(user_id: str, client_id: Optional[str] = None):
        queryset = PosCart.objects.filter(user_id=user_id).select_related("goods", "client", "user")
        if client_id:
            queryset = queryset.filter(client_id=client_id)
        return queryset.order_by("sys_create_datetime")

    @classmethod
    def get_cart_response(cls, user_id: str, staff_id: str, tourist_uid: Optional[str] = None, client_id: Optional[str] = None) -> dict:
        items = cls._query_user_cart(user_id, client_id=client_id)
        valid = [{"id": str(item.id), "cart": [cls._serialize_cart_leaf(item, tourist_uid, staff_id)]} for item in items]
        return {"valid": valid, "count": len(valid)}

    @classmethod
    def update_cart_quantity(cls, user_id: str, cart_id: str, number: int) -> dict:
        item = PosCart.objects.get(id=cart_id, user_id=user_id)
        item.quantity = max(1, int(number))
        item.calculate_total()
        item.save()
        return {"cartId": str(item.id), "cart_num": int(item.quantity)}

    @classmethod
    def change_cart(cls, user_id: str, cart_id: str, number: Optional[int] = None) -> dict:
        item = PosCart.objects.get(id=cart_id, user_id=user_id)
        if number is not None:
            item.quantity = max(1, int(number))
        item.calculate_total()
        item.save()
        return {"cartId": str(item.id), "cart_num": int(item.quantity)}

    @staticmethod
    def delete_cart_items(user_id: str, ids: list[str]) -> int:
        return PosCart.objects.filter(user_id=user_id, id__in=ids).delete()[0]

    @classmethod
    def apply_member_prices(cls, queryset, *, client_id: Optional[str] = None) -> list[PosCart]:
        """Refresh cart line prices from member level; skip manual overrides."""
        items = list(queryset.select_related("goods", "client"))
        for item in items:
            if getattr(item, "price_overridden", False):
                continue
            target_client_id = client_id or (str(item.client_id) if item.client_id else None)
            new_price = resolve_goods_unit_price(item.goods, client_id=target_client_id)
            if _to_decimal(item.unit_price) != new_price:
                item.unit_price = new_price
                item.calculate_total()
                item.save(update_fields=["unit_price", "total_amount", "discount_amount", "sys_update_datetime"])
        return items

    @classmethod
    def compute(
        cls,
        user_id: str,
        cart_ids: list[str],
        client_id: Optional[str] = None,
        *,
        coupon: bool = False,
        coupon_id: Any = None,
    ) -> dict:
        queryset = PosCart.objects.filter(user_id=user_id, id__in=cart_ids)
        items = cls.apply_member_prices(queryset, client_id=client_id)
        total = sum((_to_decimal(item.total_amount) for item in items), Decimal("0"))
        retail_total = Decimal("0")
        for item in items:
            retail_total += _to_decimal(item.goods.retail_price) * _to_decimal(item.quantity)
        member_saving = max(retail_total - total, Decimal("0"))

        coupon_discount = Decimal("0")
        coupon_payload = None
        use_coupon = bool(coupon) or PosCouponService._normalize_coupon_id(coupon_id) is not None
        if use_coupon and PosSystemConfig.get_solo().enable_coupon:
            cid = PosCouponService._normalize_coupon_id(coupon_id)
            if cid:
                coupon_obj = PosCoupon.objects.filter(id=cid, is_deleted=False).first()
                if coupon_obj:
                    try:
                        coupon_discount = PosCouponService.validate_for_amount(
                            coupon_obj, client_id=client_id, amount=total
                        )
                        coupon_payload = PosCouponService.serialize(coupon_obj, cart_total=total)
                    except ValueError:
                        coupon_discount = Decimal("0")
                        coupon_payload = PosCouponService.serialize(coupon_obj, cart_total=total)

        pay_price = max(total - coupon_discount, Decimal("0"))
        return {
            "totalPrice": _to_float(total),
            "payPrice": _to_float(pay_price),
            "couponPrice": _to_float(coupon_discount),
            "coupon_price": _to_float(coupon_discount),
            "retailPrice": _to_float(retail_total),
            "memberSaving": _to_float(member_saving),
            "order_sn": f"TEMP{timezone.now().strftime('%Y%m%d%H%M%S')}",
            "cartIds": cart_ids,
            "coupon": coupon_payload,
        }


class PosOrderService:
    PAY_TYPE_NAME = {
        "cash": "现金",
        "creditCard": "银行卡",
        "card": "银行卡",
        "alipayWechat": "支付宝/微信",
        "alipay": "支付宝",
        "wechat": "微信",
        "yue": "会员余额",
        "member_balance": "会员余额",
        "crypto": "其他",
        "unpaid": "未支付",
        "mixed": "组合支付",
        "groupon": "团购券",
        "meituan": "美团",
        "douyin": "抖音",
    }
    ORDER_STATUS_NAME = {
        "draft": "草稿",
        "pending": "待付款",
        "pending_payment": "待付款",
        "paid": "已付款",
        "completed": "已完成",
        "cancelled": "已取消",
    }
    REFUND_STATUS_NAME = {
        "pending": "待审核",
        "approved": "已通过",
        "rejected": "已拒绝",
        "completed": "已退款",
    }

    @staticmethod
    def _resolve_store_for_user(user_id: Optional[str]) -> Optional[PosStore]:
        related = ("warehouse", "cash_account", "wechat_account", "alipay_account")
        if user_id:
            current_store_id = PosCacheManager.get_current_store_id(str(user_id))
            if current_store_id:
                store = (
                    PosStore.objects.filter(id=current_store_id, is_deleted=False, is_active=True)
                    .select_related(*related)
                .first()
            )
                if store:
                    return store
            store = (
            PosStore.objects.filter(
                is_deleted=False,
                is_active=True,
                users__id=user_id,
            )
                .select_related(*related)
            .first()
            )
            if store:
                return store
        return (
            PosStore.objects.filter(is_deleted=False, is_active=True)
            .select_related(*related)
            .first()
        )

    @classmethod
    def resolve_store(
        cls,
        user_id: Optional[str] = None,
        store_id: Optional[str] = None,
        *,
        persist: bool = False,
    ) -> Optional[PosStore]:
        related = ("warehouse", "cash_account", "wechat_account", "alipay_account")
        store = None
        if store_id not in (None, "", 0, "0"):
            store = (
                PosStore.objects.filter(id=str(store_id), is_deleted=False, is_active=True)
                .select_related(*related)
                .first()
            )
        if not store:
            store = cls._resolve_store_for_user(user_id)
        if persist and user_id and store:
            PosCacheManager.set_current_store_id(str(user_id), str(store.id))
        return store

    @classmethod
    def switch_store(cls, user_id: str, store_id: str) -> PosStore:
        store = (
            PosStore.objects.filter(id=str(store_id), is_deleted=False, is_active=True)
            .select_related("warehouse", "cash_account", "wechat_account", "alipay_account")
            .first()
        )
        if not store:
            raise ValueError("store not found")
        # Non-admin cashiers may only switch into stores they belong to.
        user = User.objects.filter(id=user_id).first()
        is_admin = bool(user and getattr(user, "is_superuser", False))
        if not is_admin and not store.users.filter(id=user_id).exists():
            # Allow if user has no store bindings yet (bootstrap / single store).
            if PosStore.objects.filter(is_deleted=False, is_active=True, users__id=user_id).exists():
                raise ValueError("store not allowed for current user")
        PosCacheManager.set_current_store_id(str(user_id), str(store.id))
        return store

    @classmethod
    def _warehouse_id_from_store(cls, store_id: Optional[str] = None, user_id: Optional[str] = None) -> Optional[str]:
        store = cls.resolve_store(user_id=user_id, store_id=store_id)
        if store and store.warehouse_id:
            return str(store.warehouse_id)
        return None

    @classmethod
    def _default_warehouse_id(cls, user_id: Optional[str] = None, store_id: Optional[str] = None) -> Optional[str]:
        store_warehouse_id = cls._warehouse_id_from_store(store_id=store_id, user_id=user_id)
        if store_warehouse_id:
            return store_warehouse_id
        warehouse_id = (
            Inventory.objects.filter(is_deleted=False)
            .values_list("warehouse_id", flat=True)
            .first()
        )
        if warehouse_id:
            return str(warehouse_id)
        fallback = (
            Warehouse.objects.filter(is_deleted=False, is_active=True)
            .values_list("id", flat=True)
            .first()
        )
        return str(fallback) if fallback else None

    @classmethod
    def _default_account(cls, payment_method: str, order: Optional[PosOrder] = None) -> Optional[Account]:
        store = None
        if order:
            if getattr(order, "store_id", None):
                store = (
                    PosStore.objects.filter(id=order.store_id, is_deleted=False, is_active=True)
                    .select_related("cash_account", "wechat_account", "alipay_account")
                    .first()
                )
            if not store and order.cashier_id:
                store = (
                    PosStore.objects.filter(
                        is_deleted=False,
                        is_active=True,
                        users__id=order.cashier_id,
                    )
                    .select_related("cash_account", "wechat_account", "alipay_account")
                    .first()
                )
            if not store and order.warehouse_id:
                store = (
                    PosStore.objects.filter(
                        is_deleted=False,
                        is_active=True,
                        warehouse_id=order.warehouse_id,
                    )
                    .select_related("cash_account", "wechat_account", "alipay_account")
                    .first()
                )

        if store:
            mapped_account = {
                "cash": store.cash_account,
                "alipayWechat": store.alipay_account or store.wechat_account,
                "alipay": store.alipay_account,
                "wechat": store.wechat_account,
                "creditCard": store.cash_account,
                "card": store.cash_account,
                "yue": store.cash_account,
                "member_balance": store.cash_account,
            }.get(payment_method)
            if mapped_account:
                return mapped_account

        account_type = {
            "cash": "cash",
            "alipayWechat": "alipay",
            "alipay": "alipay",
            "wechat": "wechat",
            "creditCard": "bank_account",
            "card": "bank_account",
            "yue": "other",
        }.get(payment_method, "cash")
        return (
            Account.objects.filter(type=account_type, is_deleted=False).first()
            or Account.objects.filter(is_deleted=False).first()
        )

    @staticmethod
    def _client_points(client: Optional[Client]) -> int:
        if not client:
            return 0
        pos_customer = PosCustomer.objects.filter(client=client).first()
        return pos_customer.available_points if pos_customer else 0

    @staticmethod
    def _normalize_points_value(value: Any) -> int:
        if value in (None, "", False):
            return 0
        if value is True:
            return 0
        try:
            return max(int(Decimal(str(value))), 0)
        except Exception:
            return 0

    @staticmethod
    def _pos_system_config() -> PosSystemConfig:
        return PosSystemConfig.get_solo()

    @classmethod
    def _level_points_ratio(cls, client: Optional[Client], config: PosSystemConfig) -> Decimal:
        if not client or not config.enable_level_points_ratio:
            return Decimal("1")
        pos_customer = cls._get_or_create_pos_customer(client)
        if not pos_customer:
            return Decimal("1")
        rules = config.level_points_rules if isinstance(config.level_points_rules, list) else []
        for item in rules:
            if not isinstance(item, dict):
                continue
            if str(item.get("level") or "").strip() != str(pos_customer.level or ""):
                continue
            try:
                return max(Decimal(str(item.get("ratio") or 1)), Decimal("0"))
            except Exception:
                return Decimal("1")
        return Decimal("1")

    @classmethod
    def _earned_points_from_amount(cls, amount: Decimal, client: Optional[Client] = None) -> int:
        config = cls._pos_system_config()
        if not config.enable_points:
            return 0
        amount_per_point = max(_to_decimal(config.amount_per_point, default="1"), Decimal("0.01"))
        base_points = _to_decimal(amount) / amount_per_point
        total_points = base_points * cls._level_points_ratio(client, config)
        rounding_rule = (config.points_rounding_rule or "floor").lower()
        if rounding_rule == "ceil":
            rounded_points = total_points.to_integral_value(rounding=ROUND_CEILING)
        elif rounding_rule == "round":
            rounded_points = total_points.to_integral_value(rounding=ROUND_HALF_UP)
        else:
            rounded_points = total_points.to_integral_value(rounding=ROUND_FLOOR)
        return max(int(rounded_points), 0)

    @staticmethod
    def _get_or_create_pos_customer(client: Optional[Client]) -> Optional[PosCustomer]:
        if not client:
            return None
        pos_customer, _ = PosCustomer.objects.get_or_create(client=client)
        if not pos_customer.member_since:
            pos_customer.member_since = timezone.now().date()
            pos_customer.save(update_fields=["member_since", "sys_update_datetime"])
        return pos_customer

    @classmethod
    def _create_points_record(
        cls,
        client: Optional[Client],
        order: Optional[PosOrder],
        record_type: str,
        points_change: int,
        points_before: int,
        points_after: int,
        remark: str,
    ) -> None:
        if not client or points_change == 0:
            return
        PosPointsRecord.objects.create(
            client=client,
            pos_order=order,
            record_type=record_type,
            points_change=points_change,
            points_before=points_before,
            points_after=points_after,
            remark=remark,
        )

    @classmethod
    def _apply_points_for_completed_order(cls, order: PosOrder) -> None:
        if not order.client_id:
            return
        walk_in_id = getattr(cls._pos_system_config(), "walk_in_client_id", None)
        if walk_in_id and str(order.client_id) == str(walk_in_id):
            return
        client = Client.objects.filter(id=order.client_id, is_deleted=False).first()
        if not client:
            return
        config = cls._pos_system_config()
        if not config.enable_points:
            if order.points_deducted:
                order.points_deducted = 0
                order.points_earned = 0
                order.save(update_fields=["points_deducted", "points_earned", "sys_update_datetime"])
            return
        meta = _order_meta(order)
        if meta.get("points_applied"):
            return
        pos_customer = cls._get_or_create_pos_customer(client)
        if not pos_customer:
            return

        before_points = int(pos_customer.available_points or 0)
        deducted_points = cls._normalize_points_value(order.points_deducted)
        if deducted_points > before_points:
            raise ValueError("insufficient member points")

        earned_points = cls._earned_points_from_amount(
            max(_to_decimal(order.received_amount or order.total_amount), Decimal("0")),
            client,
        )
        after_deduction = before_points - deducted_points
        after_points = after_deduction + earned_points

        pos_customer.total_consumption = _to_decimal(pos_customer.total_consumption) + _to_decimal(order.received_amount or order.total_amount)
        pos_customer.total_orders = int(pos_customer.total_orders or 0) + 1
        pos_customer.total_points = int(pos_customer.total_points or 0) + earned_points
        pos_customer.available_points = after_points
        pos_customer.last_purchase_date = timezone.now()
        pos_customer.save(
            update_fields=[
                "total_consumption",
                "total_orders",
                "total_points",
                "available_points",
                "last_purchase_date",
                "sys_update_datetime",
            ]
        )

        if deducted_points:
            cls._create_points_record(
                order.client,
                order,
                "deducted",
                -deducted_points,
                before_points,
                after_deduction,
                f"POS order {order.number} deducted points",
            )
        if earned_points:
            cls._create_points_record(
                order.client,
                order,
                "earned",
                earned_points,
                after_deduction,
                after_points,
                f"POS order {order.number} earned points",
            )

        order.points_earned = earned_points
        order.save(update_fields=["points_earned", "sys_update_datetime"])
        _save_order_meta(
            order,
            points_applied=True,
            points_rule=f"amount_per_point={config.amount_per_point};rounding={config.points_rounding_rule};level_ratio={config.enable_level_points_ratio}",
            refunded_earned_points=meta.get("refunded_earned_points", 0),
            refunded_deducted_points=meta.get("refunded_deducted_points", 0),
        )

    @classmethod
    def _apply_points_for_refund(cls, order: PosOrder, refund: PosRefund, total_refunded: Decimal) -> None:
        if not order.client_id:
            return
        pos_customer = cls._get_or_create_pos_customer(order.client)
        if not pos_customer:
            return

        total_amount = _to_decimal(order.total_amount)
        if total_amount <= 0:
            return

        meta = _order_meta(order)
        prev_reversed_earned = cls._normalize_points_value(meta.get("refunded_earned_points"))
        prev_restored_deducted = cls._normalize_points_value(meta.get("refunded_deducted_points"))
        is_full_refund = total_refunded >= total_amount

        total_earned = cls._normalize_points_value(order.points_earned)
        total_deducted = cls._normalize_points_value(order.points_deducted)

        target_reversed_earned = total_earned if is_full_refund else int((Decimal(total_earned) * total_refunded) / total_amount)
        target_restored_deducted = total_deducted if is_full_refund else int((Decimal(total_deducted) * total_refunded) / total_amount)

        earned_delta = max(target_reversed_earned - prev_reversed_earned, 0)
        deducted_delta = max(target_restored_deducted - prev_restored_deducted, 0)
        if earned_delta == 0 and deducted_delta == 0:
            return

        current_available = int(pos_customer.available_points or 0)
        current_total_points = int(pos_customer.total_points or 0)

        if earned_delta:
            after_points = max(current_available - earned_delta, 0)
            after_total_points = max(current_total_points - earned_delta, 0)
            cls._create_points_record(
                order.client,
                order,
                "deducted",
                -earned_delta,
                current_available,
                after_points,
                f"POS refund {refund.refund_number} reversed earned points",
            )
            pos_customer.available_points = after_points
            pos_customer.total_points = after_total_points
            current_available = after_points
            current_total_points = after_total_points

        if deducted_delta:
            after_points = current_available + deducted_delta
            cls._create_points_record(
                order.client,
                order,
                "earned",
                deducted_delta,
                current_available,
                after_points,
                f"POS refund {refund.refund_number} restored deducted points",
            )
            pos_customer.available_points = after_points
            current_available = after_points

        pos_customer.total_consumption = max(
            _to_decimal(pos_customer.total_consumption) - _to_decimal(refund.refund_amount),
            Decimal("0"),
        )
        pos_customer.save(
            update_fields=[
                "total_consumption",
                "total_points",
                "available_points",
                "sys_update_datetime",
            ]
        )
        _save_order_meta(
            order,
            refunded_earned_points=target_reversed_earned,
            refunded_deducted_points=target_restored_deducted,
        )

    @classmethod
    def _order_payable_amount(cls, order: PosOrder) -> Decimal:
        points_deduction = _to_decimal(cls._pos_system_config().deduction_amount_per_point, default="1") * Decimal(
            cls._normalize_points_value(order.points_deducted)
        )
        return max(
            _to_decimal(order.total_amount) - _to_decimal(order.discount_amount) - points_deduction,
            Decimal("0"),
        )

    @classmethod
    def _successful_payment_statuses(cls) -> tuple[str, ...]:
        return ("success", "completed")

    @classmethod
    def _paid_amount(cls, order: PosOrder) -> Decimal:
        total = order.payments.filter(
            is_deleted=False,
            payment_status__in=cls._successful_payment_statuses(),
        ).aggregate(total=Sum("payment_amount"))["total"]
        return _to_decimal(total)

    @classmethod
    def _remaining_amount(cls, order: PosOrder) -> Decimal:
        return max(cls._order_payable_amount(order) - cls._paid_amount(order), Decimal("0"))

    @classmethod
    def _normalize_pay_method(cls, pay_type: str) -> str:
        return {
            "alipayWechat": "alipay",
            "creditCard": "card",
            "cash": "cash",
            "yue": "member_balance",
            "wechat": "wechat",
            "alipay": "alipay",
            "card": "card",
            "member_balance": "member_balance",
            "groupon": "groupon",
            "meituan": "groupon",
            "douyin": "groupon",
        }.get(pay_type or "cash", "cash")

    @classmethod
    def _extract_payment_lines(cls, payload: dict, order: PosOrder) -> list[dict]:
        raw_payments = payload.get("payments")
        if isinstance(raw_payments, list) and raw_payments:
            lines = []
            for item in raw_payments:
                if not isinstance(item, dict):
                    continue
                pay_type = item.get("pay_type") or item.get("payment_method") or "cash"
                amount = _to_decimal(item.get("amount") or item.get("payment_amount"))
                if amount <= 0:
                    raise ValueError("payment amount must be greater than 0")
                lines.append(
                    {
                        "pay_type": pay_type,
                        "amount": amount,
                        "transaction_id": item.get("transaction_id") or item.get("auth_code") or "",
                    }
                )
            if not lines:
                raise ValueError("payments is empty")
            return lines

        pay_type = payload.get("payment_method") or payload.get("pay_type")
        if pay_type is None and payload.get("auto_pay") is False:
            return []
        amount = payload.get("payment_amount")
        if amount is None:
            amount = cls._remaining_amount(order)
        amount = _to_decimal(amount)
        if amount <= 0:
            return []
        return [
            {
                "pay_type": pay_type or "cash",
                "amount": amount,
                "transaction_id": payload.get("transaction_id") or payload.get("auth_code") or "",
            }
        ]

    @classmethod
    def _serialize_payment_line(cls, payment: PosPayment) -> dict:
        return {
            "id": str(payment.id),
            "pay_type": payment.payment_method,
            "pay_type_name": cls.PAY_TYPE_NAME.get(payment.payment_method, payment.payment_method),
            "amount": _to_float(payment.payment_amount),
            "status": "success" if payment.payment_status in cls._successful_payment_statuses() else payment.payment_status,
            "transaction_id": payment.transaction_id or "",
            "payment_time": payment.payment_time.strftime("%Y-%m-%d %H:%M:%S") if payment.payment_time else "",
        }

    @classmethod
    def _add_payment_line(
        cls,
        order: PosOrder,
        pay_type: str,
        amount: Decimal,
        *,
        transaction_id: Optional[str] = None,
        status: str = "success",
    ) -> PosPayment:
        amount = _to_decimal(amount)
        if amount <= 0:
            raise ValueError("payment amount must be greater than 0")
        method = cls._normalize_pay_method(pay_type)
        if status in cls._successful_payment_statuses() and method == "member_balance":
            meta = _order_meta(order)
            if meta.get("is_recharge") or order.order_type == "recharge":
                raise ValueError("recharge cannot be paid with member balance")
            if not order.client_id:
                raise ValueError("member balance payment requires a member")
            walk_in_id = getattr(cls._pos_system_config(), "walk_in_client_id", None)
            if walk_in_id and str(order.client_id) == str(walk_in_id):
                raise ValueError("walk-in customer cannot pay with balance")
            client = Client.objects.select_for_update().filter(id=order.client_id, is_deleted=False).first()
            if not client:
                raise ValueError("member not found")
            PosBalanceService.debit(
                client,
                amount,
                change_type="consume",
                reference_no=order.number,
                order=order,
                operator_id=str(order.cashier_id) if order.cashier_id else None,
                remark=f"POS order {order.number}",
            )
        payment = PosPayment.objects.create(
            pos_order=order,
            payment_method=method,
            payment_amount=amount,
            transaction_id=transaction_id or "",
            payment_status=status,
            payment_time=timezone.now(),
        )
        if status in cls._successful_payment_statuses():
            try:
                from core.pos.payment_service import create_gateway_payment

                channel_map = {
                    "wechat": "wechat_pay",
                    "alipay": "alipay",
                    "cash": "cash",
                    "member_balance": "balance",
                    "card": "union_pay",
                }
                create_gateway_payment(
                    order_id=str(order.id),
                    order_no=order.number,
                    amount=amount,
                    channel=channel_map.get(method, "cash"),
                    subject=f"POS {order.number}",
                    extra={"pos_payment_id": str(payment.id), "source": "pos_checkout"},
                    mark_success=True,
                    transaction_id=transaction_id or "",
                )
            except Exception:
                logger.exception(
                    "POS gateway payment persist failed order=%s payment=%s",
                    getattr(order, "number", order.id),
                    getattr(payment, "id", None),
                )
        return payment

    @classmethod
    def _fulfill_paid_order(cls, order: PosOrder) -> PosOrder:
        """Stock + ERP docs + points once order is fully paid. Idempotent."""
        order = PosOrder.objects.select_for_update().get(id=order.id)
        meta = _order_meta(order)
        if meta.get("fulfilled") or order.order_status == "completed":
            return order

        paid = cls._paid_amount(order)
        payable = cls._order_payable_amount(order)
        if paid + Decimal("0.001") < payable:
            order.received_amount = paid
            order.order_status = "pending_payment"
            order.save(update_fields=["received_amount", "order_status", "sys_update_datetime"])
            return order

        if meta.get("is_recharge") or order.order_type == "recharge":
            return cls._fulfill_recharge_order(order)

        cls._sync_order_stock_out(order)
        cls._sync_sales_out_doc(order)

        # One ERP receipt for the full payable when settlement completes.
        pay_type = meta.get("pay_type") or ""
        success_payments = list(
            order.payments.filter(is_deleted=False, payment_status__in=cls._successful_payment_statuses()).order_by("payment_time")
        )
        if success_payments and not pay_type:
            methods = {p.payment_method for p in success_payments}
            pay_type = success_payments[0].payment_method if len(methods) == 1 else "cash"
        if not meta.get("erp_receipt_id"):
            cls._sync_receipt_from_payment(order, pay_type=pay_type or "cash", amount=payable)

        order.received_amount = paid
        order.order_status = "completed"
        _save_order_meta(order, fulfilled=True, pay_type=pay_type or meta.get("pay_type") or "")
        order.save(update_fields=["received_amount", "order_status", "sys_update_datetime"])
        cls._apply_points_for_completed_order(order)
        return order

    @classmethod
    def _fulfill_recharge_order(cls, order: PosOrder) -> PosOrder:
        """Credit member balance after recharge order is paid. No stock/sales."""
        order = PosOrder.objects.select_for_update().get(id=order.id)
        meta = _order_meta(order)
        if meta.get("fulfilled") or order.order_status == "completed":
            return order
        if not order.client_id:
            raise ValueError("recharge order requires a member")

        paid = cls._paid_amount(order)
        payable = cls._order_payable_amount(order)
        client = Client.objects.select_for_update().filter(id=order.client_id, is_deleted=False).first()
        if not client:
            raise ValueError("member not found")

        bonus = _to_decimal(meta.get("recharge_bonus") or 0)
        credit_total = payable + bonus
        if not meta.get("balance_credited"):
            PosBalanceService.credit(
                client,
                credit_total,
                change_type="recharge",
                reference_no=order.number,
                order=order,
                operator_id=str(order.cashier_id) if order.cashier_id else None,
                remark=f"POS recharge {order.number}" + (f" + bonus {bonus}" if bonus else ""),
            )

        pay_type = meta.get("pay_type") or ""
        success_payments = list(
            order.payments.filter(is_deleted=False, payment_status__in=cls._successful_payment_statuses()).order_by("payment_time")
        )
        if success_payments and not pay_type:
            methods = {p.payment_method for p in success_payments}
            pay_type = success_payments[0].payment_method if len(methods) == 1 else "cash"
        if not meta.get("erp_receipt_id"):
            cls._sync_receipt_from_payment(order, pay_type=pay_type or "cash", amount=payable)

        order.received_amount = paid
        order.order_status = "completed"
        _save_order_meta(
            order,
            fulfilled=True,
            balance_credited=True,
            recharge_credit_amount=str(credit_total),
            pay_type=pay_type or meta.get("pay_type") or "",
        )
        order.save(update_fields=["received_amount", "order_status", "sys_update_datetime"])
        return order

    @classmethod
    def _apply_balance_for_refund(cls, order: PosOrder, refund: PosRefund, total_refunded: Decimal) -> None:
        """Restore consumed balance, or claw back recharge credits."""
        if not order.client_id:
            return
        client = Client.objects.select_for_update().filter(id=order.client_id, is_deleted=False).first()
        if not client:
            return

        meta = _order_meta(order)
        total_amount = max(_to_decimal(order.total_amount), Decimal("0.01"))
        is_full_refund = total_refunded >= _to_decimal(order.total_amount)
        prev_restored = _to_decimal(meta.get("refunded_balance") or 0)

        if meta.get("is_recharge") or order.order_type == "recharge":
            credit_total = _to_decimal(meta.get("recharge_credit_amount") or order.total_amount)
            target = credit_total if is_full_refund else (credit_total * total_refunded / total_amount)
            delta = target - prev_restored
            if delta > 0:
                PosBalanceService.debit(
                    client,
                    delta,
                    change_type="adjust",
                    reference_no=refund.refund_number,
                    order=order,
                    operator_id=str(refund.refunded_by_id) if refund.refunded_by_id else None,
                    remark=f"POS recharge refund {refund.refund_number}",
                )
                _save_order_meta(order, refunded_balance=str(target))
            return

        balance_paid = Decimal("0")
        for payment in order.payments.filter(
            is_deleted=False,
            payment_method="member_balance",
            payment_status__in=cls._successful_payment_statuses() + ("refunded",),
        ):
            balance_paid += _to_decimal(payment.payment_amount)
        if balance_paid <= 0:
            return

        target = balance_paid if is_full_refund else (balance_paid * total_refunded / total_amount)
        delta = target - prev_restored
        if delta <= 0:
            return
        PosBalanceService.credit(
            client,
            delta,
            change_type="refund",
            reference_no=refund.refund_number,
            order=order,
            operator_id=str(refund.refunded_by_id) if refund.refunded_by_id else None,
            remark=f"POS refund restore {refund.refund_number}",
        )
        _save_order_meta(order, refunded_balance=str(target))

    @classmethod
    def build_receipt_payload(cls, order: PosOrder) -> dict:
        store = order.store
        if not store and order.cashier_id:
            store = cls._resolve_store_for_user(str(order.cashier_id))
        payments = [
            cls._serialize_payment_line(p)
            for p in order.payments.filter(is_deleted=False).order_by("payment_time")
        ]
        items = []
        for item in order.items.select_related("goods", "goods__unit").all():
            goods = item.goods
            items.append(
                {
                    "name": goods.name if goods else "-",
                    "code": goods.number if goods else "",
                    "barcode": goods.barcode if goods else "",
                    "spec": goods.spec if goods else "",
                    "unit": goods.unit.name if goods and goods.unit else "",
                    "quantity": float(item.quantity or 0),
                    "unit_price": _to_float(item.unit_price),
                    "total_price": _to_float(item.total_amount),
                    "discount_amount": _to_float(item.discount_amount),
                }
            )
        payable = cls._order_payable_amount(order)
        paid = cls._paid_amount(order)
        change = max(paid - payable, Decimal("0"))
        return {
            "order_id": str(order.id),
            "order_no": order.number,
            "order_status": order.order_status,
            "store_id": str(store.id) if store else None,
            "store_name": store.name if store else "POS Store",
            "store_address": (store.address if store else "") or "",
            "store_phone": (store.phone if store else "") or "",
            "cashier_id": str(order.cashier_id) if order.cashier_id else None,
            "cashier_name": (order.cashier.name or order.cashier.username) if order.cashier else "",
            "client_id": str(order.client_id) if order.client_id else None,
            "member_name": order.client.name if order.client else "散客",
            "member_phone": (order.client.phone if order.client else "") or "",
            "order_time": order.order_date.strftime("%Y-%m-%d %H:%M:%S") if order.order_date else "",
            "items": items,
            "subtotal": _to_float(order.total_amount),
            "discount": _to_float(order.discount_amount),
            "tax": 0,
            "payable_amount": _to_float(payable),
            "paid_amount": _to_float(paid),
            "remaining_amount": _to_float(cls._remaining_amount(order)),
            "change": _to_float(change),
            "payments": payments,
            "payment_method": ",".join(sorted({p["pay_type_name"] for p in payments})) if payments else "unpaid",
            "points_deducted": order.points_deducted or 0,
            "points_earned": order.points_earned or 0,
            "remark": _order_note(order),
            "barcode": order.number,
            "footer_message": "感谢您的惠顾，欢迎再次光临",
        }

    @staticmethod
    def _refund_total(order: PosOrder) -> Decimal:
        total = order.refunds.filter(is_deleted=False, refund_status="completed").aggregate(total=Sum("refund_amount"))["total"]
        return _to_decimal(total)

    @staticmethod
    def _is_written_off(order: PosOrder) -> bool:
        return bool(_order_meta(order).get("write_off"))

    @classmethod
    def _resolve_warehouse_id(cls, order: PosOrder) -> str:
        if order.warehouse_id:
            return str(order.warehouse_id)

        store_id = str(order.store_id) if getattr(order, "store_id", None) else None
        store_warehouse_id = cls._warehouse_id_from_store(
            store_id=store_id,
            user_id=str(order.cashier_id) if order.cashier_id else None,
        )
        if store_warehouse_id:
            order.warehouse_id = store_warehouse_id
            order.save(update_fields=["warehouse_id", "sys_update_datetime"])
            return store_warehouse_id

        for item in order.items.all():
            warehouse_id = (
                Inventory.objects.filter(is_deleted=False, goods_id=item.goods_id)
                .values_list("warehouse_id", flat=True)
                .first()
            )
            if warehouse_id:
                order.warehouse_id = warehouse_id
                order.save(update_fields=["warehouse_id", "sys_update_datetime"])
                return str(warehouse_id)

        default_warehouse_id = cls._default_warehouse_id(
            user_id=str(order.cashier_id) if order.cashier_id else None,
            store_id=store_id,
        )
        if default_warehouse_id:
            order.warehouse_id = default_warehouse_id
            order.save(update_fields=["warehouse_id", "sys_update_datetime"])
            return str(default_warehouse_id)
        raise ValueError("no warehouse available for POS stock sync")

    @classmethod
    def _resolve_order_client_id(cls, order: PosOrder, *, assign: bool = True) -> Optional[str]:
        """Return order client, falling back to walk-in (散客) so ERP sync never skips."""
        if order.client_id:
            return str(order.client_id)
        walk_in = PosSystemConfig.ensure_walk_in_client()
        if not walk_in:
            return None
        if assign:
            order.client_id = walk_in.id
            order.save(update_fields=["client_id", "sys_update_datetime"])
        return str(walk_in.id)

    @classmethod
    def _sync_order_stock_out(cls, order: PosOrder) -> None:
        meta = _order_meta(order)
        if meta.get("stock_synced"):
            return

        warehouse_id = cls._resolve_warehouse_id(order)
        items = list(order.items.select_related("goods").all())
        if not items:
            raise ValueError("order has no items for stock sync")

        from core.erp.outbound_service import apply_outbound_line

        for item in items:
            quantity = float(item.quantity or 0)
            if quantity <= 0:
                continue
            if not item.goods:
                raise ValueError(f"goods missing on order item {item.id}")
            apply_outbound_line(
                    warehouse_id=warehouse_id,
                    goods=item.goods,
                    quantity=quantity,
                        business_type="sales_out",
                        order_type="sales_out",
                        order_id=str(order.id),
                        order_number=order.number,
                        flow_date=timezone.now(),
                    price=_to_decimal(item.unit_price),
                use_cost_as_price=False,
                flow_key=f"pos-out:{order.id}:{item.id}",
                )

        _save_order_meta(
            order,
            stock_synced=True,
            stock_synced_time=timezone.now().strftime("%Y-%m-%d %H:%M:%S"),
        )

    @classmethod
    def _sync_sales_out_doc(cls, order: PosOrder) -> Optional[SalesOut]:
        meta = _order_meta(order)
        sales_out_id = meta.get("erp_sales_out_id")
        if sales_out_id:
            sales_out = SalesOut.objects.filter(id=sales_out_id, is_deleted=False).first()
            if sales_out:
                return sales_out

        if not order.client_id:
            client_id = cls._resolve_order_client_id(order)
            if not client_id:
                _save_order_meta(order, erp_sales_out_skipped=True, erp_sales_out_skip_reason="missing_client")
                return None
        if not order.warehouse_id:
            _save_order_meta(order, erp_sales_out_skipped=True, erp_sales_out_skip_reason="missing_warehouse")
            return None

        sales_out = SalesOut.objects.create(
            number=SalesOut.get_number(),
            sales_order_id=None,
            client_id=order.client_id,
            warehouse_id=order.warehouse_id,
            out_date=timezone.now().date(),
            total_amount=Decimal("0"),
            received_amount=Decimal("0"),
            status="completed",
            remark=f"POS order {order.number} auto synced",
            sys_creator_id=order.cashier_id,
        )

        total_amount = Decimal("0")
        for item in order.items.select_related("goods", "goods__unit").all():
            if not item.goods or not item.goods.unit_id:
                _save_order_meta(order, erp_sales_out_skipped=True, erp_sales_out_skip_reason=f"missing_unit:{item.id}")
                sales_out.delete()
                return None

            flows = []
            if item.goods.enable_batch_control:
                flows = list(
                    StockFlow.objects.filter(
                        order_id=str(order.id),
                        order_type="sales_out",
                        goods_id=item.goods_id,
                        batch_id__isnull=False,
                        reverse_flow__isnull=True,
                        is_deleted=False,
                    ).order_by("flow_date", "sys_create_datetime")
                )

            if flows:
                for flow in flows:
                    qty = abs(_to_decimal(flow.change_quantity))
                    line_total = _to_decimal(item.unit_price) * qty
                    SalesOutItem.objects.create(
                        sales_out=sales_out,
                        goods_id=item.goods_id,
                        batch_id=flow.batch_id,
                        quantity=float(qty),
                        unit_id=item.goods.unit_id,
                        price=_to_decimal(item.unit_price),
                        discount_rate=float(item.discount_rate or 0),
                        discount_amount=Decimal("0"),
                        tax_rate=0,
                        tax_amount=Decimal("0"),
                        total_amount=line_total,
                        remark=f"POS order item {item.id}",
                        sys_creator_id=order.cashier_id,
                    )
                    total_amount += line_total
            else:
                qty = _to_decimal(item.quantity)
                line_total = _to_decimal(item.unit_price) * qty
                SalesOutItem.objects.create(
                    sales_out=sales_out,
                    goods_id=item.goods_id,
                    batch_id=None,
                    quantity=float(item.quantity),
                    unit_id=item.goods.unit_id,
                    price=_to_decimal(item.unit_price),
                    discount_rate=float(item.discount_rate or 0),
                    discount_amount=_to_decimal(item.discount_amount),
                    tax_rate=0,
                    tax_amount=Decimal("0"),
                    total_amount=line_total,
                    remark=f"POS order item {item.id}",
                    sys_creator_id=order.cashier_id,
                )
                total_amount += line_total

        sales_out.total_amount = total_amount
        sales_out.save(update_fields=["total_amount", "received_amount", "sys_update_datetime"])
        _save_order_meta(
            order,
            erp_sales_out_id=str(sales_out.id),
            erp_sales_out_number=sales_out.number,
            erp_sales_out_skipped=False,
        )
        return sales_out

    @classmethod
    def _sync_receipt_from_payment(cls, order: PosOrder, pay_type: str, amount: Decimal) -> Optional[Receipt]:
        meta = _order_meta(order)
        receipt_id = meta.get("erp_receipt_id")
        if receipt_id:
            receipt = Receipt.objects.filter(id=receipt_id, is_deleted=False).first()
            if receipt:
                return receipt

        if not order.client_id:
            client_id = cls._resolve_order_client_id(order)
            if not client_id:
                _save_order_meta(order, erp_receipt_skipped=True, erp_receipt_skip_reason="missing_client")
                return None

        account = cls._default_account(pay_type, order=order)
        if not account:
            _save_order_meta(order, erp_receipt_skipped=True, erp_receipt_skip_reason="missing_account")
            return None

        receipt = Receipt.objects.create(
            number=Receipt.get_number(),
            client_id=order.client_id,
            account_id=account.id,
            receipt_date=timezone.now().date(),
            total_amount=amount,
            received_amount=Decimal("0"),
            status="pending",
            remark=f"POS order {order.number} auto synced",
            sys_creator_id=order.cashier_id,
        )
        ReceiptItem.objects.create(
            receipt=receipt,
            sales_out_id=_order_meta(order).get("erp_sales_out_id"),
            amount=amount,
            remark=f"POS order {order.number}",
            sys_creator_id=order.cashier_id,
        )
        old_status = receipt.status
        receipt.status = "completed"
        from core.erp.settle_service import sync_receipt_writeoff_by_status

        sync_receipt_writeoff_by_status(receipt, old_status, "completed")
        sync_accounting_status_effect(
            receipt,
            old_status=old_status,
            new_status="completed",
            amount_field="total_amount",
            settled_field="received_amount",
            direction="in",
        )
        _save_order_meta(
            order,
            erp_receipt_id=str(receipt.id),
            erp_receipt_number=receipt.number,
            erp_receipt_sync_time=timezone.now().strftime("%Y-%m-%d %H:%M:%S"),
            erp_receipt_skipped=False,
        )
        return receipt

    @classmethod
    def _status_name(cls, order: PosOrder) -> dict:
        if cls._is_written_off(order):
            return {"status_name": "已核销"}
        if cls._refund_total(order) > 0:
            return {"status_name": "已退款"}
        return {"status_name": cls.ORDER_STATUS_NAME.get(order.order_status, order.order_status)}

    @classmethod
    def _cart_queryset(cls, user_id: str, cart_ids: list[str], staff_id: Optional[str] = None):
        queryset = PosCart.objects.filter(id__in=cart_ids).select_related("goods", "client", "user")
        owner_ids = [str(user_id)]
        if staff_id and str(staff_id) not in owner_ids:
            owner_ids.append(str(staff_id))
        return queryset.filter(user_id__in=owner_ids)

    @staticmethod
    def _cart_fallback_queryset(user_id: str, staff_id: Optional[str] = None, client_id: Optional[str] = None, tourist_uid: Optional[str] = None):
        owner_ids = [str(user_id)]
        if staff_id and str(staff_id) not in owner_ids:
            owner_ids.append(str(staff_id))
        queryset = PosCart.objects.filter(user_id__in=owner_ids).select_related("goods", "client", "user")
        if client_id:
            queryset = queryset.filter(client_id=client_id)
        elif tourist_uid:
            queryset = queryset.filter(client_id__isnull=True)
        return queryset.order_by("sys_create_datetime")

    @classmethod
    def _order_queryset(cls, *, include_draft: bool = False):
        queryset = PosOrder.objects.filter(is_deleted=False).select_related("client", "cashier").prefetch_related("items__goods", "payments", "refunds").order_by("-order_date")
        if not include_draft:
            queryset = queryset.exclude(order_status="draft")
        return queryset

    @staticmethod
    def _match_time(order_date, time_value: str) -> bool:
        if not time_value or time_value == "all":
            return True
        now = _local_now()
        if time_value == "today":
            return order_date.date() == now.date()
        if time_value == "week":
            return order_date >= now - timedelta(days=7)
        if time_value == "month":
            return order_date >= now - timedelta(days=30)
        if time_value == "year":
            return order_date >= now - timedelta(days=365)
        return True

    @classmethod
    def _match_order_filters(cls, order: PosOrder, payload: dict, *, verify_only: bool = False) -> bool:
        keyword = (payload.get("keyword") or "").strip().lower()
        if keyword:
            values = [
                order.number,
                order.client.name if order.client else "",
                order.client.phone if order.client else "",
                order.cashier.name if order.cashier else "",
                order.cashier.username if order.cashier else "",
            ]
            if not any(keyword in str(value).lower() for value in values if value):
                return False

        staff_id = payload.get("staff_id")
        if staff_id and order.cashier_id != staff_id:
            return False

        status = payload.get("status") or ""
        if status and status != "all":
            status_map = {
                "unpaid": "pending_payment",
                "pending": "pending_payment",
                "pending_payment": "pending_payment",
                "paid": "paid",
                "completed": "completed",
                "canceled": "cancelled",
                "cancelled": "cancelled",
            }
            target = status_map.get(status, status)
            if target == "pending_payment":
                if order.order_status not in ("pending_payment", "pending"):
                    return False
            elif order.order_status != target:
                return False

        if not cls._match_time(order.order_date, payload.get("time") or ""):
            return False

        source = payload.get("type") or payload.get("source") or ""
        if source and source != "all" and _order_meta(order).get("source", "offline") != source:
            return False

        if verify_only and (cls._is_written_off(order) or cls._refund_total(order) > 0):
            return False
        return True

    @classmethod
    def _serialize_item(cls, item: PosOrderItem, *, wrapped: bool) -> dict:
        goods = item.goods
        image = _goods_image(goods) if goods else None
        price = _to_float(item.unit_price)
        payload = {
            "id": str(item.id),
            "cart_num": int(item.quantity),
            "attrInfo": {
                "image": image,
                "suk": goods.spec if goods else "",
                "price": price,
                "weight": goods.spec if goods else "",
                "code": goods.number if goods else "",
            },
            "productInfo": {
                "id": str(goods.id) if goods else "",
                "store_name": goods.name if goods else "",
                "product_name": goods.name if goods else "",
                "price": price,
                "image": image,
                "code": goods.number if goods else "",
            },
        }
        return {"cart_info": payload} if wrapped else payload

    @classmethod
    def _serialize_order_items(cls, order: PosOrder, *, wrapped: bool = True) -> list[dict]:
        return [cls._serialize_item(item, wrapped=wrapped) for item in order.items.all()]

    @classmethod
    def _serialize_order_summary(cls, order: PosOrder) -> dict:
        meta = _order_meta(order)
        payments = list(order.payments.all())
        refunded_total = cls._refund_total(order)
        payment_method = payments[0].payment_method if payments else meta.get("pay_type", "")
        paid_total = max(cls._paid_amount(order) - refunded_total, Decimal("0"))
        payable = cls._order_payable_amount(order)
        items = cls._serialize_order_items(order, wrapped=True)
        add_time = order.order_date.strftime("%Y-%m-%d %H:%M:%S")
        channel = str(meta.get("groupon_channel") or "").lower()
        plat_name = {
            "meituan": "美团团购",
            "douyin": "抖音团购",
        }.get(channel, "")
        if not plat_name and meta.get("source") == "groupon_writeoff":
            plat_name = "团购核销"
        return {
            "id": str(order.id),
            "order_id": order.number,
            "uid": str(order.client_id) if order.client_id else 0,
            "tourist_uid": _to_tourist_uid(meta.get("tourist_uid", 0)),
            "nickname": order.client.name if order.client else "temporaryCustomer",
            "avatar": None,
            "price": _to_float(order.total_amount),
            "total_price": _to_float(order.total_amount),
            "pay_price": _to_float(paid_total),
            "payable_amount": _to_float(payable),
            "paid_amount": _to_float(cls._paid_amount(order)),
            "remaining_amount": _to_float(cls._remaining_amount(order)),
            "order_status": order.order_status,
            "total_num": sum(int(item.quantity) for item in order.items.all()),
            "integral": cls._client_points(order.client),
            "now_money": (
                _to_float(PosCustomer.objects.filter(client_id=order.client_id).values_list("balance", flat=True).first() or 0)
                if order.client_id
                else 0
            ),
            "mark": _order_note(order),
            "remark": _order_note(order),
            "add_time": add_time,
            "add_time_label": add_time,
            "_add_time": add_time,
            "info": items,
            "_info": items,
            "status_name": cls._status_name(order),
            "pay_type_name": cls.PAY_TYPE_NAME.get(payment_method, payment_method or "unpaid"),
            "plat_name": plat_name,
            "pink_name": str(meta.get("groupon_coupon_code") or "")[:64],
            "refund_status": 1 if refunded_total > 0 else 0,
            "refunded_price": _to_float(refunded_total),
            "clerk_name": order.cashier.name if order.cashier else "",
            "cart_id": ",".join(meta.get("cart_ids", [])),
            "store_order_sn": order.number,
        }

    @classmethod
    def _serialize_order_detail(cls, order: PosOrder) -> dict:
        summary = cls._serialize_order_summary(order)
        payment = order.payments.order_by("-payment_time").first()
        payments = [
            cls._serialize_payment_line(p)
            for p in order.payments.filter(is_deleted=False).order_by("payment_time")
        ]
        payable = cls._order_payable_amount(order)
        paid = cls._paid_amount(order)
        detail = dict(summary)
        detail.update(
            {
                "phone": (order.client.phone or "") if order.client else "",
                "user_phone": (order.client.phone or "") if order.client else "",
                "user_address": (order.client.address or "") if order.client else "",
                "real_name": (order.client.name or "temporaryCustomer") if order.client else "temporaryCustomer",
                "promotions_price": _to_float(order.discount_amount),
                "use_integral": order.points_deducted,
                "vip_price": 0,
                "pay_time_label": payment.payment_time.strftime("%Y-%m-%d %H:%M:%S") if payment else "",
                "pay_type_label": summary["pay_type_name"],
                "_pay_time": payment.payment_time.strftime("%Y-%m-%d %H:%M:%S") if payment else "",
                "_payType": summary["pay_type_name"],
                "cartInfo": cls._serialize_order_items(order, wrapped=False),
                "orderInfo": dict(summary),
                "order_status": order.order_status,
                "client_request_id": order.client_request_id or "",
                "payable_amount": _to_float(payable),
                "paid_amount": _to_float(paid),
                "remaining_amount": _to_float(max(payable - paid, Decimal("0"))),
                "payments": payments,
                "store_id": str(order.store_id) if getattr(order, "store_id", None) else None,
            }
        )
        return detail

    @classmethod
    def _serialize_refund_summary(cls, refund: PosRefund) -> dict:
        order = refund.pos_order
        return {
            "id": str(refund.id),
            "refund_id": str(refund.id),
            "refund_order_id": refund.refund_number,
            "order_id": order.number,
            "uid": str(order.client_id) if order.client_id else 0,
            "nickname": order.client.name if order.client else "temporaryCustomer",
            "avatar": None,
            "integral": cls._client_points(order.client),
            "now_money": 0,
            "remark": refund.remark or "",
            "refund_price": _to_float(refund.refund_amount),
            "refunded_price": _to_float(refund.refund_amount),
            "total_num": sum(int(item.quantity) for item in order.items.all()),
            "add_time": refund.refund_time.strftime("%Y-%m-%d %H:%M:%S"),
            "status_name": {"status_name": cls.REFUND_STATUS_NAME.get(refund.refund_status, refund.refund_status)},
            "cartInfo": cls._serialize_order_items(order, wrapped=False),
            "clerk_name": refund.refunded_by.name if refund.refunded_by else (order.cashier.name if order.cashier else ""),
            "orderInfo": cls._serialize_order_detail(order),
        }

    @classmethod
    def _resolve_order(cls, object_id: str) -> PosOrder:
        order = PosOrder.objects.filter(id=object_id).select_related("client", "cashier").prefetch_related("items__goods", "payments", "refunds").first()
        if order:
            return order
        refund = PosRefund.objects.filter(id=object_id).select_related("pos_order").first()
        if refund:
            return PosOrder.objects.select_related("client", "cashier").prefetch_related("items__goods", "payments", "refunds").get(id=refund.pos_order_id)
        raise PosOrder.DoesNotExist(object_id)

    @classmethod
    def _create_recharge_order(cls, user_id: str, payload: dict, *, hang: bool = False) -> PosOrder:
        client_id = payload.get("client_id") or payload.get("uid") or None
        if client_id in ("", "0", 0, None):
            raise ValueError("recharge requires a member")
        client = Client.objects.filter(id=client_id, is_deleted=False).first()
        if not client:
            raise ValueError("member not found")
        walk_in_id = getattr(cls._pos_system_config(), "walk_in_client_id", None)
        if walk_in_id and str(client.id) == str(walk_in_id):
            raise ValueError("walk-in customer cannot recharge")

        store = cls.resolve_store(user_id=user_id, store_id=payload.get("store_id") or payload.get("storeId"), persist=True)
        if store and not store.recharge_enabled:
            raise ValueError("store recharge disabled")

        package_ids = _normalize_id_list(payload.get("cart_id") or payload.get("ids"))
        package_id = package_ids[0] if package_ids else payload.get("ids")
        amount = _to_decimal(
            payload.get("total_price")
            or payload.get("price")
            or payload.get("amount")
            or payload.get("recharge_amount")
            or 0
        )
        if amount <= 0 and package_id not in (None, ""):
            for item in PosBalanceService.build_recharge_quota(store):
                if str(item["id"]) == str(package_id):
                    amount = _to_decimal(item["price"])
                    break
        min_amount = _to_decimal(store.recharge_min_amount if store else 0)
        if amount < min_amount:
            raise ValueError(f"recharge amount below minimum ({min_amount})")
        if amount <= 0:
            raise ValueError("recharge amount must be greater than 0")

        bonus = PosBalanceService.resolve_package_bonus(store, package_id, amount)
        warehouse_id = (
            payload.get("warehouse_id")
            or (store.warehouse_id if store and store.warehouse_id else None)
            or cls._default_warehouse_id(user_id=user_id, store_id=str(store.id) if store else None)
        )
        client_request_id = (payload.get("client_request_id") or payload.get("request_id") or "").strip() or None
        order = PosOrder.objects.create(
            number=PosOrder.get_number(),
            order_type="recharge",
            order_status="draft" if hang else "pending_payment",
            client_id=str(client.id),
            cashier_id=user_id,
            store_id=store.id if store else None,
            warehouse_id=warehouse_id,
            client_request_id=client_request_id,
            order_date=timezone.now(),
            total_amount=amount,
            received_amount=Decimal("0"),
            discount_amount=Decimal("0"),
            points_deducted=0,
            points_earned=0,
            remark=payload.get("remarks") or "会员储值充值",
        )
        _save_order_meta(
            order,
            note=payload.get("remarks") or "会员储值充值",
            is_recharge=True,
            recharge_bonus=str(bonus),
            recharge_package_id=str(package_id) if package_id not in (None, "") else "",
            pay_type=payload.get("pay_type") or "",
            source="recharge",
            write_off=False,
            fulfilled=False,
            balance_credited=False,
        )
        if not hang:
            pay_later = bool(payload.get("pay_later"))
            has_pay_intent = bool(payload.get("payments") or payload.get("pay_type") or payload.get("payment_method"))
            if not pay_later and (has_pay_intent or payload.get("auto_pay", True)):
                cls.pay_order(str(order.id), payload, order=order)
                order.refresh_from_db()
        return order

    @classmethod
    def create_order(cls, user_id: str, payload: dict, *, hang: bool = False) -> PosOrder:
        with transaction.atomic():
            client_request_id = (payload.get("client_request_id") or payload.get("request_id") or "").strip() or None
            if client_request_id:
                existing = (
                    PosOrder.objects.filter(client_request_id=client_request_id, is_deleted=False)
                    .select_related("client", "cashier", "store")
                    .prefetch_related("items__goods", "payments", "refunds")
                    .first()
                )
                if existing:
                    return existing

            order_source = str(payload.get("type") or payload.get("source") or "").strip().lower()
            if order_source == "recharge":
                return cls._create_recharge_order(user_id, payload, hang=hang)

            cart_ids = _normalize_id_list(payload.get("cart_id"))
            client_id = payload.get("client_id") or None
            staff_id = str(payload.get("staff_id") or user_id)
            tourist_uid = payload.get("tourist_uid")

            if cart_ids:
                cart_items = list(cls._cart_queryset(user_id, cart_ids, staff_id=staff_id))
            else:
                cart_items = []

            if not cart_items:
                queryset = cls._cart_fallback_queryset(
                    user_id,
                    staff_id=staff_id,
                    client_id=client_id if client_id not in (None, "", "0", "undefined", "null") else None,
                    tourist_uid=tourist_uid,
                )
                cart_items = list(queryset)
                cart_ids = [str(item.id) for item in cart_items]
            if not cart_items:
                raise ValueError("cart is empty")

            client_id = client_id or (cart_items[0].client_id if cart_items[0].client_id else None)
            if client_id in ("", "0", 0, "undefined", "null", "None"):
                client_id = None
            if client_id and not Client.objects.filter(id=client_id, is_deleted=False).exists():
                # POS create URL may pass cashier uid as client_id; treat invalid ids as walk-in.
                client_id = None
            total_amount = sum((_to_decimal(item.total_amount) for item in cart_items), Decimal("0"))
            config = cls._pos_system_config()
            points_deducted = cls._normalize_points_value(payload.get("integral") or payload.get("points_used"))
            if not config.enable_points:
                points_deducted = 0
            if client_id and points_deducted:
                available_points = cls._client_points(Client.objects.filter(id=client_id).first())
                if points_deducted > available_points:
                    raise ValueError("insufficient member points")

            coupon_obj = None
            coupon_discount = Decimal("0")
            raw_coupon_id = payload.get("coupon_id")
            use_coupon = bool(payload.get("coupon")) or PosCouponService._normalize_coupon_id(raw_coupon_id) is not None
            if use_coupon:
                if not config.enable_coupon:
                    raise ValueError("coupon disabled")
                coupon_obj, coupon_discount = PosCouponService.redeem(
                    raw_coupon_id,
                    client_id=client_id,
                    amount=total_amount,
                )

            requested_warehouse_id = (
                payload.get("warehouse_id")
                or payload.get("warehouseId")
            )
            requested_store_id = payload.get("store_id") or payload.get("storeId")
            store = cls.resolve_store(user_id=user_id, store_id=requested_store_id, persist=True)
            warehouse_id = (
                requested_warehouse_id
                or (store.warehouse_id if store and store.warehouse_id else None)
                or cls._default_warehouse_id(user_id=user_id, store_id=str(store.id) if store else requested_store_id)
            )
            if not client_id:
                walk_in = PosSystemConfig.ensure_walk_in_client()
                client_id = walk_in.id if walk_in else None
            order = PosOrder.objects.create(
                number=PosOrder.get_number(),
                order_type="retail",
                order_status="draft" if hang else "pending_payment",
                client_id=client_id,
                cashier_id=user_id,
                store_id=store.id if store else None,
                warehouse_id=warehouse_id,
                client_request_id=client_request_id,
                order_date=timezone.now(),
                total_amount=total_amount,
                received_amount=Decimal("0"),
                discount_amount=coupon_discount,
                points_deducted=points_deducted,
                points_earned=0,
                coupon=coupon_obj,
                remark="",
            )

            for cart_item in cart_items:
                PosOrderItem.objects.create(
                    pos_order=order,
                    goods_id=cart_item.goods_id,
                    quantity=cart_item.quantity,
                    unit_price=cart_item.unit_price,
                    total_amount=cart_item.total_amount,
                    discount_rate=cart_item.discount_rate,
                    discount_amount=cart_item.discount_amount,
                )

            _save_order_meta(
                order,
                note=payload.get("remarks") or "",
                tourist_uid=_to_tourist_uid(payload.get("tourist_uid")),
                cart_ids=cart_ids,
                pay_type=payload.get("pay_type") or "",
                source=payload.get("source") or payload.get("type") or "offline",
                write_off=False,
                fulfilled=False,
                coupon_id=str(coupon_obj.id) if coupon_obj else "",
                coupon_redeemed=bool(coupon_obj),
                coupon_discount=str(coupon_discount),
            )

            # 挂单/下单后都清空原购物车；挂单商品已落在 draft 订单上，取单时再还原
            PosCart.objects.filter(id__in=cart_ids).delete()
            if not hang:
                # DAOKE / one-shot checkout: pay immediately when pay_type or payments provided.
                # Explicit pay_later keeps order in pending_payment.
                pay_later = bool(payload.get("pay_later"))
                has_pay_intent = bool(payload.get("payments") or payload.get("pay_type") or payload.get("payment_method"))
                if not pay_later and (has_pay_intent or payload.get("auto_pay", True)):
                    cls.pay_order(str(order.id), payload, order=order)
                    order.refresh_from_db()
            return order

    @classmethod
    def create_payment(cls, order: PosOrder, pay_type: str, amount: Decimal, transaction_id: Optional[str] = None) -> PosPayment:
        """Backward-compatible single payment + fulfill."""
        with transaction.atomic():
            payment = cls._add_payment_line(
                order,
                pay_type,
                amount,
                transaction_id=transaction_id,
                status="success",
            )
            _save_order_meta(order, pay_type=pay_type)
            cls._fulfill_paid_order(order)
            return payment

    @classmethod
    def pay_order(cls, order_id: str, payload: dict, order: Optional[PosOrder] = None) -> dict:
        with transaction.atomic():
            if order is None:
                order = PosOrder.objects.select_for_update().get(id=order_id)
            else:
                order = PosOrder.objects.select_for_update().get(id=order.id)

            if order.order_status in ("completed", "paid"):
                return cls._serialize_order_detail(
                    PosOrder.objects.select_related("client", "cashier", "store")
                    .prefetch_related("items__goods", "payments", "refunds")
                    .get(id=order.id)
                )
            if order.order_status == "cancelled":
                raise ValueError("order already cancelled")
            if order.order_status not in ("pending_payment", "pending", "draft", "paid"):
                raise ValueError(f"order status {order.order_status} cannot accept payment")

            lines = cls._extract_payment_lines(payload, order)
            if not lines:
                raise ValueError("no payment amount")

            remaining = cls._remaining_amount(order)
            incoming = sum((line["amount"] for line in lines), Decimal("0"))
            if incoming > remaining + Decimal("0.01"):
                raise ValueError(f"payment exceeds remaining amount ({remaining})")

            for line in lines:
                cls._add_payment_line(
                    order,
                    line["pay_type"],
                    line["amount"],
                    transaction_id=line.get("transaction_id"),
                    status="success",
                )
            if len(lines) == 1:
                _save_order_meta(order, pay_type=lines[0]["pay_type"])
            else:
                _save_order_meta(order, pay_type="mixed", split_payments=True)

            cls._fulfill_paid_order(order)
            return cls._serialize_order_detail(
                PosOrder.objects.select_related("client", "cashier", "store")
                .prefetch_related("items__goods", "payments", "refunds")
                .get(id=order.id)
            )

    @classmethod
    def _release_order_coupon(cls, order: PosOrder) -> None:
        meta = _order_meta(order)
        if not meta.get("coupon_redeemed"):
            return
        coupon_id = order.coupon_id or meta.get("coupon_id")
        PosCouponService.release(coupon_id)
        _save_order_meta(order, coupon_redeemed=False, coupon_released=True)

    @classmethod
    def cancel_order(cls, order_id: str, *, reason: str = "") -> dict:
        with transaction.atomic():
            order = PosOrder.objects.select_for_update().get(id=order_id)
            if order.order_status in ("completed", "paid"):
                raise ValueError("paid order cannot be cancelled")
            if order.order_status == "cancelled":
                return cls._serialize_order_detail(order)
            if order.order_status not in ("pending_payment", "pending", "draft"):
                raise ValueError(f"order status {order.order_status} cannot be cancelled")
            if cls._paid_amount(order) > 0:
                raise ValueError("partially paid order cannot be cancelled; refund instead")
            cls._release_order_coupon(order)
            order.order_status = "cancelled"
            _save_order_meta(order, cancel_reason=reason or "cancelled")
            order.save(update_fields=["order_status", "sys_update_datetime"])
            order.payments.filter(payment_status="pending").update(payment_status="cancelled")
            return cls._serialize_order_detail(order)

    @classmethod
    def list_hang_orders(cls, cashier_id: str, keyword: str = "", page: int = 1, limit: int = 12) -> dict:
        queryset = (
            PosOrder.objects.filter(order_status="draft", is_deleted=False)
            .select_related("client", "cashier")
            .prefetch_related("items__goods", "payments", "refunds")
            .order_by("-order_date")
        )
        if cashier_id not in (None, "", "0", "undefined", "null", "all"):
            queryset = queryset.filter(cashier_id=cashier_id)
        orders = [cls._serialize_order_summary(order) for order in queryset]
        if keyword:
            keyword = keyword.lower()
            orders = [
                order
                for order in orders
                if keyword in str(order["nickname"]).lower() or keyword in str(order["order_id"]).lower()
            ]
        start = (page - 1) * limit
        return {"data": orders[start : start + limit], "count": len(orders)}

    @classmethod
    def get_hang_order(cls, order_id: str) -> dict:
        order = PosOrder.objects.select_related("client", "cashier").prefetch_related("items__goods", "payments", "refunds").get(id=order_id)
        return cls._serialize_order_detail(order)

    @classmethod
    def pickup_hang_order(cls, user_id: str, order_id: str) -> dict:
        """取单：把挂单明细还原进购物车，并删除 draft 挂单。"""
        with transaction.atomic():
            order = (
                PosOrder.objects.select_for_update()
                .filter(id=order_id, order_status="draft", is_deleted=False)
                .prefetch_related("items__goods")
                .first()
            )
            if not order:
                raise ValueError("挂单不存在或已取走")

            meta = _order_meta(order)
            client_id = str(order.client_id) if order.client_id else None
            walk_in = PosSystemConfig.ensure_walk_in_client()
            if walk_in and client_id and str(walk_in.id) == str(client_id):
                client_id = None

            for item in order.items.all():
                if not item.goods_id:
                    continue
                cart_item, created = PosCart.objects.get_or_create(
                    user_id=user_id,
                    goods_id=item.goods_id,
                    client_id=client_id,
                    defaults={
                        "quantity": int(item.quantity),
                        "unit_price": item.unit_price,
                        "total_amount": Decimal("0"),
                        "discount_rate": item.discount_rate or 0,
                        "discount_amount": item.discount_amount or Decimal("0"),
                        "price_overridden": True,
                    },
                )
                if not created:
                    cart_item.quantity = int(cart_item.quantity or 0) + int(item.quantity)
                    cart_item.unit_price = item.unit_price
                    cart_item.price_overridden = True
                cart_item.calculate_total()
                cart_item.save()

            summary = cls._serialize_order_summary(order)
            cls._release_order_coupon(order)
            order.delete()
            return {
                **summary,
                "tourist_uid": _to_tourist_uid(meta.get("tourist_uid", 0)),
                "client_id": client_id or 0,
                "restored": True,
            }

    @staticmethod
    def delete_hang_order(order_id: str) -> None:
        with transaction.atomic():
            order = PosOrder.objects.select_for_update().filter(id=order_id, order_status="draft").first()
            if not order:
                return
            PosOrderService._release_order_coupon(order)
            order.delete()

    @classmethod
    def list_orders(cls, payload: dict) -> dict:
        queryset = cls._order_queryset()
        
        keyword = (payload.get("keyword") or "").strip()
        if keyword:
            queryset = queryset.filter(
                Q(number__icontains=keyword) |
                Q(client__name__icontains=keyword) |
                Q(client__phone__icontains=keyword) |
                Q(cashier__name__icontains=keyword) |
                Q(cashier__username__icontains=keyword)
            )

        staff_id = payload.get("staff_id")
        if staff_id:
            queryset = queryset.filter(cashier_id=staff_id)

        status = payload.get("status") or ""
        if status and status != "all":
            status_map = {
                "unpaid": "pending_payment",
                "pending": "pending_payment",
                "pending_payment": "pending_payment",
                "paid": "paid",
                "completed": "completed",
                "canceled": "cancelled",
                "cancelled": "cancelled",
            }
            target = status_map.get(status, status)
            if target == "pending_payment":
                queryset = queryset.filter(order_status__in=["pending_payment", "pending"])
            else:
                queryset = queryset.filter(order_status=target)

        time_value = payload.get("time") or ""
        if time_value and time_value != "all":
            now = _local_now()
            if time_value == "today":
                queryset = queryset.filter(order_date__date=now.date())
            elif time_value == "week":
                queryset = queryset.filter(order_date__gte=now - timedelta(days=7))
            elif time_value == "month":
                queryset = queryset.filter(order_date__gte=now - timedelta(days=30))
            elif time_value == "year":
                queryset = queryset.filter(order_date__gte=now - timedelta(days=365))

        # source is stored in order meta (remark JSON), so we filter it in Python.
        source = payload.get("type") or payload.get("source") or ""
        
        # Pagination
        page = int(payload.get("page") or 1)
        limit = int(payload.get("limit") or 10)
        
        if not source or source == "all":
            count = queryset.count()
            orders = queryset[(page - 1) * limit : page * limit]
            return {
                "list": [cls._serialize_order_summary(order) for order in orders],
                "count": count
            }
        
        orders = [order for order in queryset if _order_meta(order).get("source", "offline") == source]
        if keyword and source == "groupon_writeoff":
            kw = keyword.lower()
            filtered = []
            for order in orders:
                meta = _order_meta(order)
                hay = " ".join(
                    [
                        str(order.number or ""),
                        str(meta.get("groupon_coupon_code") or ""),
                        str(meta.get("groupon_channel") or ""),
                        str(order.remark or ""),
                    ]
                ).lower()
                if kw in hay:
                    filtered.append(order)
            orders = filtered
        start = (page - 1) * limit
        return {
            "list": [cls._serialize_order_summary(order) for order in orders[start:start + limit]],
            "count": len(orders)
        }

    @classmethod
    def get_order_info(cls, order_id: str) -> dict:
        return cls._serialize_order_detail(cls._resolve_order(order_id))

    @classmethod
    def get_order_status(cls, object_id: str) -> list[dict]:
        order = cls._resolve_order(object_id)
        records = [{"oid": order.number, "change_message": "订单创建", "change_time": order.order_date.strftime("%Y-%m-%d %H:%M:%S")}]
        for payment in order.payments.order_by("payment_time"):
            records.append(
                {
                    "oid": order.number,
                    "change_message": f"支付方式 {cls.PAY_TYPE_NAME.get(payment.payment_method, payment.payment_method)}",
                    "change_time": payment.payment_time.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
        for refund in order.refunds.filter(is_deleted=False).order_by("refund_time"):
            records.append(
                {
                    "oid": refund.refund_number,
                    "change_message": f"退款金额 {refund.refund_amount}",
                    "change_time": refund.refund_time.strftime("%Y-%m-%d %H:%M:%S"),
                }
            )
        meta = _order_meta(order)
        if meta.get("write_off_time"):
            records.append({"oid": order.number, "change_message": "核销完成", "change_time": str(meta["write_off_time"])})
        return records
        meta = _order_meta(order)
        if meta.get("write_off_time"):
            records.append({"oid": order.number, "change_message": "核销完成", "change_time": str(meta["write_off_time"])})
        return records

    @classmethod
    def _resolve_refund_target_items(cls, order: PosOrder, refund_item_ids: list[str]) -> list[PosOrderItem]:
        meta = _order_meta(order)
        refunded_item_ids = set(_normalize_id_list(meta.get("refunded_item_ids")))
        target_items = list(order.items.select_related("goods").all())
        if refund_item_ids:
            target_items = [item for item in target_items if str(item.id) in refund_item_ids]
            duplicated = refunded_item_ids.intersection(refund_item_ids)
            if duplicated:
                raise ValueError("selected items already refunded")
        else:
            target_items = [item for item in target_items if str(item.id) not in refunded_item_ids]

        if not target_items:
            raise ValueError("no refundable items selected")
        return target_items

    @classmethod
    def _sync_refund_stock_in(cls, order: PosOrder, refund: PosRefund, target_items: list[PosOrderItem]) -> None:
        warehouse_id = cls._resolve_warehouse_id(order)
        from core.erp.outbound_service import apply_inbound_line

        for item in target_items:
            quantity = float(item.quantity or 0)
            if quantity <= 0:
                continue
            if not item.goods:
                raise ValueError(f"goods missing on refund item {item.id}")
            apply_inbound_line(
                warehouse_id=warehouse_id,
                goods=item.goods,
                quantity=quantity,
                business_type="sales_return",
                order_type="sales_return",
                order_id=str(refund.id),
                order_number=refund.refund_number,
                flow_date=timezone.now(),
                unit_price=_to_decimal(item.unit_price),
                flow_key=f"pos-refund-in:{refund.id}:{item.id}",
            )

    @classmethod
    def _sync_refund_charge_out(cls, order: PosOrder, refund: PosRefund, amount: Decimal) -> Optional[Charge]:
        """Create ERP expenditure charge(s) by original payment method weight."""
        from core.pos.day_close_service import allocate_refund_across_payments

        meta = _order_meta(order)
        allocations = allocate_refund_across_payments(order, amount)
        if not allocations:
            allocations = [{"payment_method": meta.get("pay_type") or "cash", "amount": amount, "payment_id": None}]

        charge_item = ChargeItem.objects.filter(type="expenditure", is_deleted=False).first()
        if not charge_item:
            _save_order_meta(order, erp_refund_charge_skipped=True, erp_refund_charge_skip_reason="missing_charge_item")
            return None

        created_charges: list[Charge] = []
        skipped: list[dict] = []
        for line in allocations:
            method = line.get("payment_method") or "cash"
            line_amount = _to_decimal(line.get("amount"))
            if line_amount <= 0:
                continue
            # Member balance refund is restored via PosBalanceService; skip cash/bank charge.
            if method in ("member_balance", "yue"):
                skipped.append({"payment_method": method, "amount": float(line_amount), "reason": "balance_ledger"})
                continue
            account = cls._default_account(method, order=order)
            if not account:
                skipped.append({"payment_method": method, "amount": float(line_amount), "reason": "missing_account"})
                continue
            charge = Charge.objects.create(
                number=Charge.get_number(),
                type="expenditure",
                account_id=account.id,
                charge_item_id=charge_item.id,
                charge_date=timezone.now().date(),
                amount=line_amount,
                status="pending",
                remark=f"POS refund {refund.refund_number} for order {order.number} via {method}",
                sys_creator_id=refund.refunded_by_id or order.cashier_id,
            )
            sync_accounting_status_effect(
                charge,
                old_status=charge.status,
                new_status="completed",
                amount_field="amount",
                direction="out",
            )
            created_charges.append(charge)

        _save_order_meta(
            order,
            erp_refund_allocations=[
                {
                    "payment_method": line.get("payment_method"),
                    "amount": float(_to_decimal(line.get("amount"))),
                    "payment_id": line.get("payment_id"),
                }
                for line in allocations
            ],
            erp_refund_charge_ids=[str(c.id) for c in created_charges],
            erp_refund_charge_skipped=bool(skipped) and not created_charges,
            erp_refund_charge_skip_reason=("all_non_cash_or_missing" if skipped and not created_charges else None),
            erp_refund_skipped_methods=skipped,
        )
        return created_charges[0] if created_charges else None


    @classmethod
    def _sync_refund_sales_return_doc(
        cls,
        order: PosOrder,
        refund: PosRefund,
        target_items: list[PosOrderItem],
        amount: Decimal,
    ) -> Optional[SalesReturn]:
        if not order.client_id:
            client_id = cls._resolve_order_client_id(order)
            if not client_id:
                _save_order_meta(order, erp_sales_return_skipped=True, erp_sales_return_skip_reason="missing_client")
                return None
        if not order.warehouse_id:
            _save_order_meta(order, erp_sales_return_skipped=True, erp_sales_return_skip_reason="missing_warehouse")
            return None

        sales_return = SalesReturn.objects.create(
            number=SalesReturn.get_number(),
            sales_out_id=_order_meta(order).get("erp_sales_out_id"),
            client_id=order.client_id,
            warehouse_id=order.warehouse_id,
            return_date=timezone.now().date(),
            total_amount=Decimal("0"),
            refund_amount=amount,
            status="completed",
            remark=f"POS refund {refund.refund_number} auto synced",
            sys_creator_id=refund.refunded_by_id or order.cashier_id,
        )

        total_amount = Decimal("0")
        for item in target_items:
            if not item.goods or not item.goods.unit_id:
                raise ValueError(f"goods unit missing for refund item {item.id}")
            line_total = _to_decimal(item.total_amount)
            SalesReturnItem.objects.create(
                sales_return=sales_return,
                goods_id=item.goods_id,
                batch_id=None,
                quantity=item.quantity,
                unit_id=item.goods.unit_id,
                price=_to_decimal(item.unit_price),
                discount_rate=float(item.discount_rate or 0),
                discount_amount=_to_decimal(item.discount_amount),
                tax_rate=0,
                tax_amount=Decimal("0"),
                total_amount=line_total,
                remark=f"POS refund item {item.id}",
                sys_creator_id=refund.refunded_by_id or order.cashier_id,
            )
            total_amount += line_total

        sales_return.total_amount = total_amount
        sales_return.save(update_fields=["total_amount", "sys_update_datetime"])
        return sales_return

    @classmethod
    def refund_order(cls, order_id: str, payload: dict, user_id: str) -> dict:
        with transaction.atomic():
            order = PosOrder.objects.select_related("client", "cashier").prefetch_related("items__goods", "payments", "refunds").get(id=order_id)
            refunded_total = cls._refund_total(order)
            remaining_amount = max(_to_decimal(order.total_amount) - refunded_total, Decimal("0"))
            if remaining_amount <= 0:
                raise ValueError("order already fully refunded")

            amount = _to_decimal(payload.get("refund_price"), default=str(remaining_amount))
            if amount <= 0 or amount > remaining_amount:
                amount = remaining_amount

            authorizer = PosSecondaryAuthService.require_for_large_refund(
                operator_id=user_id,
                refund_amount=amount,
                payload=payload,
                reference_no=order.number,
                detail={"order_id": str(order.id), "order_number": order.number},
            )

            refund_item_ids = _normalize_id_list(payload.get("order_ids"))
            is_recharge = bool(_order_meta(order).get("is_recharge") or order.order_type == "recharge")
            if is_recharge:
                target_items = []
                finance_only_refund = True
            else:
                target_items = cls._resolve_refund_target_items(order, refund_item_ids)
                target_items_amount = _sum_item_amounts(target_items)
                finance_only_refund = amount < target_items_amount
            refund = PosRefund.objects.create(
                pos_order=order,
                refund_number=PosRefund.get_refund_number(),
                refund_reason=payload.get("refund_reason") or payload.get("reason") or "POS refund",
                refund_amount=amount,
                refund_status="completed",
                refund_time=timezone.now(),
                refunded_by_id=user_id,
                remark=payload.get("remark") or "",
            )
            if authorizer:
                _save_order_meta(
                    order,
                    large_refund_authorizer_id=str(authorizer.id),
                    large_refund_authorizer=authorizer.username,
            )

            if not finance_only_refund:
                cls._sync_refund_stock_in(order, refund, target_items)
            refund_charge = cls._sync_refund_charge_out(order, refund, amount)
            sales_return = None
            if not finance_only_refund:
                sales_return = cls._sync_refund_sales_return_doc(order, refund, target_items, amount)
            total_refunded = refunded_total + amount
            existing_refunded_item_ids = set(_normalize_id_list(_order_meta(order).get("refunded_item_ids")))
            if not finance_only_refund:
                existing_refunded_item_ids.update(str(item.id) for item in target_items)
            _save_order_meta(
                order,
                refunded_total=str(total_refunded),
                last_refund_id=str(refund.id),
                last_refund_time=refund.refund_time.strftime("%Y-%m-%d %H:%M:%S"),
                last_refund_items=refund_item_ids,
                refunded_item_ids=list(existing_refunded_item_ids),
                last_refund_finance_only=finance_only_refund,
                last_refund_stock_sync_skipped=finance_only_refund,
                last_refund_stock_sync_skip_reason=(
                    "recharge_refund" if is_recharge else ("partial_amount_refund" if finance_only_refund else None)
                ),
                erp_refund_charge_id=str(refund_charge.id) if refund_charge else None,
                erp_refund_charge_number=refund_charge.number if refund_charge else None,
                erp_sales_return_id=str(sales_return.id) if sales_return else None,
                erp_sales_return_number=sales_return.number if sales_return else None,
            )
            for payment in order.payments.all():
                payment.payment_status = "refunded" if total_refunded >= _to_decimal(order.total_amount) else "completed"
                payment.save(update_fields=["payment_status", "sys_update_datetime"])
            cls._apply_balance_for_refund(order, refund, total_refunded)
            if not is_recharge:
                cls._apply_points_for_refund(order, refund, total_refunded)
            if total_refunded + Decimal("0.001") >= max(
                _to_decimal(order.received_amount),
                cls._order_payable_amount(order),
                Decimal("0"),
            ):
                cls._release_order_coupon(order)
            return cls._serialize_refund_summary(refund)

    @classmethod
    def list_refunds(cls, payload: dict) -> dict:
        queryset = PosRefund.objects.filter(is_deleted=False).select_related("pos_order__client", "pos_order__cashier", "refunded_by").prefetch_related("pos_order__items__goods", "pos_order__payments", "pos_order__refunds").order_by("-refund_time")
        refunds = []
        keyword = (payload.get("keyword") or "").strip().lower()
        status = payload.get("refund_type") or ""
        for refund in queryset:
            if keyword:
                values = [refund.refund_number, refund.pos_order.number, refund.pos_order.client.name if refund.pos_order.client else "", refund.pos_order.client.phone if refund.pos_order.client else ""]
                if not any(keyword in str(value).lower() for value in values if value):
                    continue
            if status and status != "all" and refund.refund_status != status:
                continue
            if not cls._match_time(refund.refund_time, payload.get("time") or ""):
                continue
            refunds.append(refund)

        page = int(payload.get("page") or 1)
        limit = int(payload.get("limit") or 10)
        start = (page - 1) * limit
        return {
            "list": [cls._serialize_refund_summary(refund) for refund in refunds[start:start + limit]],
            "count": len(refunds),
            "conditions": [
                {
                    "title": "refund.select.createTime",
                    "type": "time",
                    "list": [
                        {"name": "refund.select.all", "value": "all"},
                        {"name": "refund.select.today", "value": "today"},
                        {"name": "refund.select.week", "value": "week"},
                        {"name": "refund.select.month", "value": "month"},
                        {"name": "refund.select.year", "value": "year"},
                    ],
                },
                {
                    "title": "refund.select.refundType",
                    "type": "refund_type",
                    "list": [
                        {"name": "refund.select.all", "value": "all"},
                        {"name": "refund.select.pending", "value": "pending"},
                        {"name": "refund.select.completed", "value": "completed"},
                    ],
                },
            ],
        }

    @classmethod
    def get_refund_info(cls, refund_id: str) -> dict:
        refund = PosRefund.objects.select_related("pos_order__client", "pos_order__cashier", "refunded_by").prefetch_related("pos_order__items__goods", "pos_order__payments", "pos_order__refunds").get(id=refund_id)
        return cls._serialize_refund_summary(refund)

    @classmethod
    def update_refund_remark(cls, refund_id: str, remark: str) -> dict:
        refund = PosRefund.objects.select_related("pos_order__client", "pos_order__cashier", "refunded_by").prefetch_related("pos_order__items__goods", "pos_order__payments", "pos_order__refunds").get(id=refund_id)
        refund.remark = remark
        refund.save(update_fields=["remark", "sys_update_datetime"])
        return cls._serialize_refund_summary(refund)

    @classmethod
    def list_verify_orders(cls, payload: dict) -> dict:
        orders = [order for order in cls._order_queryset() if cls._match_order_filters(order, payload, verify_only=True)]
        page = int(payload.get("page") or 1)
        limit = int(payload.get("limit") or 10)
        start = (page - 1) * limit
        return {"data": [cls._serialize_order_summary(order) for order in orders[start:start + limit]], "count": len(orders)}

    @classmethod
    def verify_cart_info(cls, order_id: Optional[str] = None, payload: Optional[dict] = None) -> list[dict]:
        data = payload or {}
        target_id = order_id or data.get("id") or data.get("order_id")
        if not target_id:
            return []
        return cls._serialize_order_items(cls._resolve_order(target_id), wrapped=False)

    @classmethod
    def write_off_order(cls, order_id: str, user_id: str, payload: Optional[dict] = None) -> dict:
        order = PosOrder.objects.select_related("client", "cashier").prefetch_related("items__goods", "payments", "refunds").get(id=order_id)
        _save_order_meta(
            order,
            write_off=True,
            write_off_by=user_id,
            write_off_time=timezone.now().strftime("%Y-%m-%d %H:%M:%S"),
            write_off_remark=(payload or {}).get("remark") or "",
        )
        order.order_status = "completed"
        order.save(update_fields=["order_status", "sys_update_datetime"])
        return cls._serialize_order_detail(order)









