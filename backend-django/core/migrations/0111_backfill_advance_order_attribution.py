# -*- coding: utf-8 -*-
"""Backfill AdvanceBalance.sales_order / purchase_order from source cash items."""
from decimal import Decimal

from django.db import migrations


def _money(v) -> Decimal:
    return Decimal(str(v or 0)).quantize(Decimal('0.01'))


def _resolve_receipt_settle(item) -> str:
    explicit = (getattr(item, 'settle_type', None) or '').strip()
    if explicit in ('sales_out', 'opening', 'advance'):
        return explicit
    if item.sales_out_id:
        return 'sales_out'
    return 'advance'


def _resolve_payment_settle(item) -> str:
    explicit = (getattr(item, 'settle_type', None) or '').strip()
    if explicit in ('purchase_in', 'opening', 'advance'):
        return explicit
    if item.purchase_in_id:
        return 'purchase_in'
    return 'advance'


def backfill_advance_orders(apps, schema_editor):
    AdvanceBalance = apps.get_model('core', 'AdvanceBalance')
    ReceiptItem = apps.get_model('core', 'ReceiptItem')
    PaymentItem = apps.get_model('core', 'PaymentItem')

    used_receipt_item_ids = set()
    for adv in AdvanceBalance.objects.filter(
        is_deleted=False,
        source_receipt_id__isnull=False,
        sales_order_id__isnull=True,
    ).iterator():
        items = list(
            ReceiptItem.objects.filter(
                receipt_id=adv.source_receipt_id,
                is_deleted=False,
                sales_order_id__isnull=False,
            )
        )
        candidates = [
            i
            for i in items
            if _resolve_receipt_settle(i) == 'advance' and i.id not in used_receipt_item_ids
        ]
        match = next(
            (i for i in candidates if _money(i.amount) == _money(adv.original_amount)),
            None,
        )
        if match is None and len(candidates) == 1:
            match = candidates[0]
        if match is None:
            continue
        AdvanceBalance.objects.filter(id=adv.id).update(sales_order_id=match.sales_order_id)
        used_receipt_item_ids.add(match.id)

    used_payment_item_ids = set()
    for adv in AdvanceBalance.objects.filter(
        is_deleted=False,
        source_payment_id__isnull=False,
        purchase_order_id__isnull=True,
    ).iterator():
        items = list(
            PaymentItem.objects.filter(
                payment_id=adv.source_payment_id,
                is_deleted=False,
                purchase_order_id__isnull=False,
            )
        )
        candidates = [
            i
            for i in items
            if _resolve_payment_settle(i) == 'advance' and i.id not in used_payment_item_ids
        ]
        match = next(
            (i for i in candidates if _money(i.amount) == _money(adv.original_amount)),
            None,
        )
        if match is None and len(candidates) == 1:
            match = candidates[0]
        if match is None:
            continue
        AdvanceBalance.objects.filter(id=adv.id).update(purchase_order_id=match.purchase_order_id)
        used_payment_item_ids.add(match.id)


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [('core', '0110_advance_application_reversal')]

    operations = [
        migrations.RunPython(backfill_advance_orders, noop_reverse),
    ]
