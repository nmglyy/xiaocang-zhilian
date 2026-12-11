# -*- coding: utf-8 -*-
"""
ERP 金额/数量工具 - 统一 Decimal 运算，避免 float 精度污染
"""
from decimal import Decimal, ROUND_HALF_UP


def to_decimal(value, default: str = '0') -> Decimal:
    if value is None or value == '':
        return Decimal(default)
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def to_money(value, places: str = '0.01') -> Decimal:
    """金额默认保留 2 位；成本可用 places='0.0001'。"""
    return to_decimal(value).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def to_qty(value, places: str = '0.0001') -> Decimal:
    """数量默认保留 4 位小数。"""
    return to_decimal(value).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def to_rate(value, places: str = '0.01') -> Decimal:
    """折扣率/税率(%)。"""
    return to_decimal(value).quantize(Decimal(places), rounding=ROUND_HALF_UP)


def calc_line_amounts(price, quantity, discount_rate=0, tax_rate=0, *, money_places: str = '0.01'):
    """
    行金额：base = price * qty
    discount = base * discount_rate%
    tax = (base - discount) * tax_rate%
    total = base - discount + tax
    返回 (discount_amount, tax_amount, total_amount)
    """
    qty = to_qty(quantity)
    unit_price = to_decimal(price)
    discount = to_rate(discount_rate) / Decimal('100')
    tax = to_rate(tax_rate) / Decimal('100')
    base = unit_price * qty
    discount_amount = to_money(base * discount, money_places)
    tax_amount = to_money((base - discount_amount) * tax, money_places)
    total_amount = to_money(base - discount_amount + tax_amount, money_places)
    return discount_amount, tax_amount, total_amount
