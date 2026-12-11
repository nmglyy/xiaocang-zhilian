# -*- coding: utf-8 -*-
"""S57/S58：对账差异 → 盘点单草稿（把「差多少」推进到「怎么改」）。

为什么不在这里直接改库存：
- 差异只是一条线索，不是结论。真实原因可能是漏记、串位、实物短少；
- 系统里已经有**盘点单**这条合规路径（草稿 → 盘点中 → 已盘点 → 已审核 → 完成，
  完成时才动库存并记 `check_profit/check_loss` 流水）。生成草稿等于把人接到那条路上，
  而不是另造一条捷径。

两个口径共用一套逻辑，差别只在「拿哪个明细合计当实盘建议值」：
- `location`：仓级账面 vs Σ 库位存量；
- `batch`：仓级账面 vs Σ 批次余量（只覆盖有批次行的商品，与对账列表一致）。

预填口径（都可以人工改）：
- `book_quantity` = 仓级账面库存；
- `check_quantity` 建议值 = 对应明细合计，**但当这个合计为 0 且不足以采信时不预填 0**：
  库位口径下「一条库位记录都没有」、批次口径下「批次余量合计为 0」，
  都更像「没分位 / 没挂批次」而不是「实物为空」，预填 0 等于一次审核把库存清零。
- 明细既不带 `location_id` 也不带 `batch_id`：差异是「仓级账面 vs 明细合计」的加总差，
  只修账面才闭合；带上明细维度会把它再改一次，反而制造新差异。
"""
from __future__ import annotations

from decimal import Decimal

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode

# 这些状态下的盘点单还没结束：同一商品重复建单，完成时会二次调整库存
ACTIVE_STATUSES = ('draft', 'checking', 'checked', 'approved')
MAX_ITEMS = 200

SCOPES = {
    'location': {
        'label': '库位',
        'qty_attr': 'location_quantity',
        'no_diff': '所选商品没有库位差异，无需生成盘点单',
        'remark': '由库位对账差异生成：请逐项核对实盘数量，确认后再走审核/完成，届时才会调整库存。',
    },
    'batch': {
        'label': '批次',
        'qty_attr': 'batch_quantity',
        'no_diff': '所选商品没有批次差异，无需生成盘点单',
        'remark': '由批次对账差异生成：请逐项核对实盘数量，确认后再走审核/完成，届时才会调整库存。',
    },
}


def _q(value) -> Decimal:
    return Decimal(str(value or 0))


def _reconcile_qs(scope: str):
    from core.erp.wms_api import _batch_reconcile_qs, _location_reconcile_qs

    return _batch_reconcile_qs if scope == 'batch' else _location_reconcile_qs


def build_check_draft(
    warehouse_id: str,
    goods_ids: list[str],
    *,
    scope: str = 'location',
    check_date=None,
    remark: str | None = None,
    user=None,
) -> dict:
    from core.erp.stock_operation_model import StockCheckOrder, StockCheckOrderItem
    from core.erp.wms_model import StockLocationQty

    if scope not in SCOPES:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f'未知的对账口径: {scope}',
            data={'valid_scopes': sorted(SCOPES)},
        )
    meta = SCOPES[scope]

    ids = [str(x) for x in (goods_ids or []) if x]
    if not ids:
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '请选择要生成盘点单的商品')
    if len(ids) > MAX_ITEMS:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS, f'一次最多生成 {MAX_ITEMS} 项，请分批处理'
        )

    rows = list(
        _reconcile_qs(scope)(warehouse_id, None)
        .filter(goods_id__in=ids)
        .select_related('goods', 'goods__unit', 'warehouse')
        .order_by('goods__number')
    )
    if not rows:
        raise_business_error(
            ErrorCode.COMMON_NOT_FOUND, '该仓库下没有所选商品的库存记录', status_code=404
        )
    if not any(_q(r.diff_quantity) != 0 for r in rows):
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, meta['no_diff'])

    # 已在进行中的盘点单里出现过的商品：跳过而不是报错，
    # 让一次「把全部差异开成一张单」的动作不会被一条历史单挡住
    active = (
        StockCheckOrderItem.objects.filter(
            stock_check_order__warehouse_id=warehouse_id,
            stock_check_order__status__in=ACTIVE_STATUSES,
            stock_check_order__is_deleted=False,
            is_deleted=False,
            goods_id__in=[r.goods_id for r in rows],
        )
        .select_related('goods', 'stock_check_order')
        .order_by('stock_check_order__sys_create_datetime')
    )
    active_map: dict[str, str] = {}
    for item in active:
        active_map.setdefault(str(item.goods_id), item.stock_check_order.number)

    # 只有库位口径需要额外判断「到底有没有库位记录」：
    # 批次口径的查询本身就只返回有批次行的商品，看合计是否为 0 就够了
    has_location: set[str] = set()
    if scope == 'location':
        has_location = {
            str(x)
            for x in StockLocationQty.objects.filter(
                is_deleted=False, warehouse_id=warehouse_id, goods_id__in=ids
            ).values_list('goods_id', flat=True)
        }

    order = StockCheckOrder(
        number=StockCheckOrder.get_number(),
        warehouse_id=warehouse_id,
        check_date=check_date or _today(),
        status='draft',
        remark=remark or meta['remark'],
    )
    if user is not None and getattr(user, 'username', None):
        order.handler = user.username
        order.sys_creator = user
    order.save()

    profit_quantity = Decimal('0')
    profit_amount = Decimal('0')
    loss_quantity = Decimal('0')
    loss_amount = Decimal('0')
    skipped: list[dict] = []

    for row in rows:
        goods_key = str(row.goods_id)
        if goods_key in active_map:
            skipped.append(
                {
                    'goods_id': goods_key,
                    'goods_number': row.goods.number,
                    'goods_name': row.goods.name,
                    'sheet_number': active_map[goods_key],
                }
            )
            continue

        book = _q(row.total_quantity)
        detail_total = _q(getattr(row, meta['qty_attr']))

        if scope == 'location':
            if goods_key in has_location:
                check = detail_total
                note = f'库位合计 {detail_total}（与账面差 {book - detail_total}），请按实盘确认'
            else:
                # 没有任何库位记录：不能用 0 当实盘，否则等于直接盘成零库存
                check = book
                note = '该仓库无库位记录，请按实盘数量填写'
        elif detail_total != 0:
            check = detail_total
            note = f'批次余量合计 {detail_total}（与账面差 {book - detail_total}），请按实盘确认'
        else:
            # 批次余量合计为 0：多为「库存没挂批次」，不是「实物为空」
            check = book
            note = '批次余量合计为 0，请实盘确认（多为库存未挂批次）'

        diff = check - book
        price = _q(getattr(row.goods, 'purchase_price', 0))
        amount = abs(diff * price)
        if diff > 0:
            item_type = 'profit'
            profit_quantity += diff
            profit_amount += amount
        elif diff < 0:
            item_type = 'loss'
            loss_quantity += abs(diff)
            loss_amount += amount
        else:
            item_type = 'normal'

        StockCheckOrderItem.objects.create(
            stock_check_order=order,
            goods_id=row.goods_id,
            unit_id=row.goods.unit_id,
            book_quantity=book,
            check_quantity=check,
            diff_quantity=diff,
            type=item_type,
            price=price,
            amount=amount,
            remark=note,
        )

    item_count = order.items.count()
    if not item_count:
        # 全被跳过：不留一张空单
        order.delete()
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f'所选商品都已在进行中的盘点单里（如 {skipped[0]["sheet_number"]}），请先处理原单',
        )

    order.profit_quantity = profit_quantity
    order.profit_amount = profit_amount
    order.loss_quantity = loss_quantity
    order.loss_amount = loss_amount
    order.save()

    return {
        'order_id': str(order.id),
        'order_number': order.number,
        'status': order.status,
        'scope': scope,
        'item_count': item_count,
        'profit_quantity': profit_quantity,
        'loss_quantity': loss_quantity,
        'skipped': skipped,
    }


def _today():
    from django.utils import timezone

    now = timezone.now()
    return (timezone.localtime(now) if timezone.is_aware(now) else now).date()
