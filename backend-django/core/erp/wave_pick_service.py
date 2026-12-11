# -*- coding: utf-8 -*-
"""S63：波次拣货服务。

口径决策：
- **零侵入**：波次不扣库存。扣库存只发生在销售出库单 `approved`
  （`apply_outbound_line`），波次只产出拣货指引与进度。
  拣货节奏与财务审核解耦，波次做错也不污染库存。
- **建波次全有或全无**：与审批队列的「部分成功」不同，建波次是用户
  主动勾选的结果——混进一张错仓单就该整单报错让用户改选择，
  而不是悄悄生成一个残缺波次。
- **一张出库单同时只在一个活跃波次里**：cancelled/completed 的波次
  不再占用单据，单据没审核掉还可以进下一波。
- **批次建议按波次口径 FEFO**：同一商品跨单的需求合并后一次性分配，
  避免「每单各自 FEFO」把同一批次的库存重复许诺给多张单。
  建议只是建议——缺口如实展示（shortfall），审核时的库存校验兜底。
"""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.db.models import Prefetch

from common.business_exceptions import BusinessException, raise_business_error
from common.error_codes import ErrorCode
from core.erp.goods_model import Batch, Goods
from core.erp.sales_model import SalesOut
from core.erp.stock_flow_service import BatchAllocationService
from core.erp.wave_pick_model import WavePick, WavePickLine, WavePickOrder

MAX_WAVE_ORDERS = 100
# 波次可吸收的出库单状态：还没扣过库存的才有「拣货」可言
ELIGIBLE_SALES_OUT_STATUS = ('draft', 'pending')


def _qty(v) -> Decimal:
    return Decimal(str(v or 0))


def _wave_qs():
    return WavePick.objects.filter(is_deleted=False).select_related('warehouse')


def annotate_wave_number(queryset):
    """S66：出库单列表/详情标注最近一个未取消的波次编号。

    cancelled 的波次不算归属——单据被释放后进过别的波次，显示旧的
    只会误导。列表用 Subquery 一次 SQL，避免逐行 N+1。
    """
    from django.db.models import OuterRef, Subquery

    wave_subq = WavePick.objects.filter(
        orders__sales_out=OuterRef('pk'),
        is_deleted=False,
    ).exclude(status='cancelled').order_by('-sys_create_datetime')
    return queryset.annotate(
        wave_number=Subquery(wave_subq.values('number')[:1])
    )


def _active_wave_conflicts(sales_out_ids: list[str]) -> list[str]:
    return list(
        WavePickOrder.objects.filter(
            sales_out_id__in=sales_out_ids,
            wave__is_deleted=False,
            wave__status__in=WavePick.ACTIVE_STATUSES,
        )
        .select_related('wave', 'sales_out')
        .values_list('sales_out__number', 'wave__number')
    )


def _batch_suggestions(
    warehouse_id: str, demand: dict[str, Decimal]
) -> dict[str, list[dict]]:
    """按商品做波次级 FEFO 分配建议（只读，不落任何库存数据）。"""
    result: dict[str, list[dict]] = {}
    goods_map = Goods.objects.in_bulk(list(demand))
    for goods_id, quantity in demand.items():
        goods = goods_map.get(goods_id)
        if goods is None or not goods.enable_batch_control:
            result[goods_id] = []
            continue
        allocations = BatchAllocationService.allocate_batch_for_outbound(
            goods_id, float(quantity), 'EXP', warehouse_id
        )
        batch_map = Batch.objects.in_bulk([b for b, _ in allocations])
        entries = []
        for batch_id, allocated in allocations:
            batch = batch_map.get(batch_id)
            if batch is None:
                continue
            entries.append(
                {
                    'batch_id': str(batch_id),
                    'batch_number': batch.number,
                    'quantity': str(_qty(allocated)),
                    'expiration_date': (
                        batch.expiration_date.isoformat()
                        if batch.expiration_date
                        else None
                    ),
                }
            )
        result[goods_id] = entries
    return result


def _location_hints(
    warehouse_id: str, goods_ids: list[str]
) -> dict[str, list[dict]]:
    """S80：按库位编码给出拣货提示（只读，不改库存）。

    StockLocationQty 是「仓+商品+库位」维度，与批次无直接绑定——
    所以提示的是「去哪些货位拿这个商品」，不是「某批次在哪」。
    未分位商品返回空列表，排序时排到最后。
    """
    from core.erp.wms_model import StockLocationQty

    if not goods_ids:
        return {}
    qs = (
        StockLocationQty.objects.filter(
            is_deleted=False,
            warehouse_id=warehouse_id,
            goods_id__in=goods_ids,
            quantity__gt=0,
            location__is_deleted=False,
            location__is_active=True,
        )
        .select_related('location')
        .order_by('location__code', '-quantity')
    )
    hints: dict[str, list[dict]] = {gid: [] for gid in goods_ids}
    for row in qs:
        gid = str(row.goods_id)
        hints.setdefault(gid, []).append(
            {
                'location_id': str(row.location_id),
                'location_code': row.location.code,
                'location_name': row.location.name or row.location.code,
                'quantity': str(_qty(row.quantity)),
            }
        )
    return hints


def _primary_location_code(locations: list[dict]) -> str:
    return locations[0]['location_code'] if locations else ''


def _sort_lines_by_location(lines, location_hints: dict[str, list[dict]]):
    """拣货行走货顺序：有库位按编码升序，未分位最后，同库位再按商品编号。"""

    def key(line):
        locs = location_hints.get(str(line.goods_id), [])
        code = _primary_location_code(locs) or '\uffff'
        return (code, line.goods.number or '')

    return sorted(lines, key=key)


@transaction.atomic
def create_wave_pick(
    *, warehouse_id: str, sales_out_ids: list[str], remark: str | None = None, user=None
) -> WavePick:
    seen: set[str] = set()
    ids = [
        x
        for x in (str(i) for i in sales_out_ids or [])
        if x and not (x in seen or seen.add(x))
    ]
    if not ids:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请先选择销售出库单')
    if len(ids) > MAX_WAVE_ORDERS:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR, f'一个波次最多 {MAX_WAVE_ORDERS} 张出库单'
        )

    sales_outs = list(
        SalesOut.objects.filter(is_deleted=False)
        .select_related('client', 'warehouse')
        .prefetch_related('items__goods')
        .in_bulk(ids)
        .values()
    )
    missing = set(ids) - {str(o.id) for o in sales_outs}
    if missing:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '存在无效的销售出库单', status_code=404)

    # 同仓 + 可拣状态：建波次全有或全无，把整批拒绝的原因说清楚
    for o in sales_outs:
        if str(o.warehouse_id) != str(warehouse_id):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'出库单 {o.number} 不属于该仓库，波次内的单据必须同仓',
            )
        if o.status not in ELIGIBLE_SALES_OUT_STATUS:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'出库单 {o.number} 状态为{o.get_status_display()}，仅草稿/待审核可进波次',
            )

    conflicts = _active_wave_conflicts(ids)
    if conflicts:
        out_number, wave_number = conflicts[0]
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'出库单 {out_number} 已在波次 {wave_number} 中，一张单同时只能在一个未完结波次里',
        )

    wave = WavePick.objects.create(
        number=WavePick.get_number(),
        warehouse_id=warehouse_id,
        order_count=len(ids),
        remark=remark or None,
    )
    WavePickOrder.objects.bulk_create(
        [WavePickOrder(wave=wave, sales_out_id=o.id) for o in sales_outs]
    )

    # 按商品汇总全波次需求（跨单合并，这是波次存在的意义）
    demand: dict[str, Decimal] = {}
    for o in sales_outs:
        for item in o.items.all():
            demand[str(item.goods_id)] = demand.get(str(item.goods_id), Decimal('0')) + _qty(
                item.quantity
            )
    suggestions = _batch_suggestions(warehouse_id, demand)
    WavePickLine.objects.bulk_create(
        [
            WavePickLine(
                wave=wave,
                goods_id=goods_id,
                quantity=quantity,
                batch_suggestions=suggestions.get(goods_id, []),
            )
            for goods_id, quantity in demand.items()
        ]
    )
    return wave


def get_wave(wave_id: str) -> WavePick:
    from django.shortcuts import get_object_or_404

    return get_object_or_404(
        _wave_qs().prefetch_related(
            'lines__goods__unit',
            Prefetch(
                'orders',
                queryset=WavePickOrder.objects.select_related(
                    'sales_out__client', 'sales_out__warehouse'
                ),
            ),
        ),
        id=wave_id,
    )


def wave_pick_out(wave: WavePick) -> dict:
    lines = list(wave.lines.all())
    orders = list(wave.orders.all())
    picked_lines = sum(1 for l in lines if l.picked)
    # S80：详情按库位编码走货顺序；库位提示取实时存量，不写死在建波次快照里
    location_hints = _location_hints(
        str(wave.warehouse_id), [str(l.goods_id) for l in lines]
    )
    lines = _sort_lines_by_location(lines, location_hints)
    return {
        'id': str(wave.id),
        'number': wave.number,
        'warehouse_id': str(wave.warehouse_id),
        'warehouse_name': wave.warehouse.name,
        'status': wave.status,
        'status_display': wave.get_status_display(),
        'order_count': wave.order_count,
        'remark': wave.remark,
        'total_lines': len(lines),
        'picked_lines': picked_lines,
        'sort_by': 'location',
        'orders': [
            {
                'sales_out_id': str(o.sales_out_id),
                'number': o.sales_out.number,
                'client_name': o.sales_out.client.name if o.sales_out.client_id else None,
                # 出库单可能被单独审核掉：如实展示当前状态，不替波次隐瞒
                'status': o.sales_out.status,
                'status_display': o.sales_out.get_status_display(),
                'total_amount': o.sales_out.total_amount,
            }
            for o in orders
        ],
        'lines': [
            {
                'id': str(l.id),
                'goods_id': str(l.goods_id),
                'goods_number': l.goods.number,
                'goods_name': l.goods.name,
                'unit_name': l.goods.unit.name if l.goods.unit_id else None,
                'quantity': l.quantity,
                'picked_quantity': l.picked_quantity,
                'picked': l.picked,
                'allocated_total': sum(
                    (_qty(s['quantity']) for s in l.batch_suggestions), Decimal('0')
                ),
                'shortfall': max(
                    _qty(l.quantity)
                    - sum((_qty(s['quantity']) for s in l.batch_suggestions), Decimal('0')),
                    Decimal('0'),
                ),
                'batch_suggestions': l.batch_suggestions,
                'locations': location_hints.get(str(l.goods_id), []),
                'primary_location_code': _primary_location_code(
                    location_hints.get(str(l.goods_id), [])
                )
                or None,
            }
            for l in lines
        ],
    }


def list_wave_picks(
    *, status: str | None = None, warehouse_id: str | None = None, keyword: str | None = None
) -> list[dict]:
    qs = _wave_qs()
    if status:
        qs = qs.filter(status=status)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    if keyword and keyword.strip():
        qs = qs.filter(number__icontains=keyword.strip())
    waves = list(qs.prefetch_related('lines')[:200])
    return [
        {
            'id': str(w.id),
            'number': w.number,
            'warehouse_name': w.warehouse.name,
            'status': w.status,
            'status_display': w.get_status_display(),
            'order_count': w.order_count,
            'total_lines': len(w.lines.all()),
            'picked_lines': sum(1 for l in w.lines.all() if l.picked),
            'remark': w.remark,
        }
        for w in waves
    ]


def wave_pick_export_rows(wave: WavePick) -> tuple[list[str], list[list[str]]]:
    """S64/S80：拣货单导出。一行 = 拾货行 × 批次建议（FEFO 顺序），
    行顺序按建议库位编码走货；非批次/无库存各收一行并给缺口。
    """
    header = [
        '波次编号',
        '仓库',
        '建议库位',
        '商品编号',
        '商品名称',
        '单位',
        '需求数量',
        '批次号',
        '建议数量',
        '到期日',
        '实拣数量',
        '缺口数量',
        '拣货状态',
    ]
    rows: list[list[str]] = []
    lines = list(wave.lines.all())
    location_hints = _location_hints(
        str(wave.warehouse_id), [str(l.goods_id) for l in lines]
    )
    lines = _sort_lines_by_location(lines, location_hints)
    for line in lines:
        locs = location_hints.get(str(line.goods_id), [])
        loc_text = ';'.join(x['location_code'] for x in locs) if locs else '未分位'
        base = [
            wave.number,
            wave.warehouse.name,
            loc_text,
            line.goods.number,
            line.goods.name,
            line.goods.unit.name if line.goods.unit_id else '',
            f'{_qty(line.quantity).normalize()}',
        ]
        allocated = sum(
            (_qty(s['quantity']) for s in line.batch_suggestions), Decimal('0')
        )
        shortfall = max(_qty(line.quantity) - allocated, Decimal('0'))
        picked_text = f'{_qty(line.picked_quantity).normalize()}' if line.picked else ''
        # 缺口只对批次商品有意义：非批次商品本来就不参与批次分配，
        # 需求数量照需拣即可，缺口列留空避免拣货员误读
        shortfall_text = (
            f'{shortfall.normalize()}'
            if shortfall > 0 and line.goods.enable_batch_control
            else ''
        )
        line_rows: list[list[str]] = []
        if line.batch_suggestions:
            for s in line.batch_suggestions:
                line_rows.append(
                    base
                    + [
                        s['batch_number'],
                        f'{_qty(s["quantity"]).normalize()}',
                        s.get('expiration_date') or '',
                        picked_text,
                        '',
                    ]
                )
            if shortfall_text:
                line_rows.append(base + ['', '', '', picked_text, shortfall_text])
        else:
            # 非批次商品，或批次商品但一条建议都没有（=没库存可分）
            line_rows.append(base + ['', '', '', picked_text, shortfall_text])
        # 状态列补到本行每一行，不是只补最后一行（漏了会列错位）
        for r in line_rows:
            r.append('已拣' if line.picked else '未拣')
        rows.extend(line_rows)
    return header, rows


@transaction.atomic
def release_wave_pick(wave_id: str) -> WavePick:
    wave = get_wave(wave_id)
    if wave.status != 'draft':
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅草稿波次可释放'
        )
    wave.status = 'released'
    wave.save(update_fields=['status', 'sys_update_datetime'])
    return wave


@transaction.atomic
def cancel_wave_pick(wave_id: str) -> WavePick:
    wave = get_wave(wave_id)
    if wave.status not in WavePick.ACTIVE_STATUSES:
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN,
            f'波次状态为{wave.get_status_display()}，不可取消',
        )
    wave.status = 'cancelled'
    wave.save(update_fields=['status', 'sys_update_datetime'])
    return wave


def push_wave_orders(wave_id: str, user=None) -> dict:
    """S65：把波次内 pending 的成员出库单批量推到 approved。

    口径：
    - **部分成功、逐单回报**（同 S59 批量审批）：队列里常混着已被
      别人处理掉的单，全有或全无会逼用户一张张挑出坏 id；
    - **每单独立事务**：一单库存不足不影响其他单；
    - **只推 pending**：draft 单业务员还没提交（可能还在改数量），
      波次不该替他做提交动作——跳过并说明；已 approved/completed/
      cancelled 的如实标记 skipped；
    - 只允许 released/completed 的波次推：draft 还没释放给拣货，
      cancelled 波次的单据本就不该被它动。
    """
    wave = get_wave(wave_id)
    if wave.status not in ('released', 'completed'):
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅已释放/已完成的波次可推审核'
        )

    from core.erp.sales_out_service import transition_sales_out

    results = []
    pushed = failed = skipped = 0
    for binding in wave.orders.select_related('sales_out').all():
        out = binding.sales_out
        entry = {'sales_out_id': str(out.id), 'number': out.number}
        if out.status == 'approved':
            entry.update(ok=True, outcome='skipped', message='已审核')
            skipped += 1
        elif out.status != 'pending':
            entry.update(
                ok=True,
                outcome='skipped',
                message=f'状态为{out.get_status_display()}，跳过',
            )
            skipped += 1
        else:
            try:
                # 每单独立事务：一单失败不连坐（外层无 atomic 包裹）
                transition_sales_out(out=out, target_status='approved', user=user)
                entry.update(ok=True, outcome='pushed', message='已审核')
                pushed += 1
            except BusinessException as e:
                # 库存不足等业务校验失败：如实回报给用户
                entry.update(ok=False, outcome='failed', message=str(e.message))
                failed += 1
        results.append(entry)
    return {'results': results, 'pushed': pushed, 'failed': failed, 'skipped': skipped}


@transaction.atomic
def pick_wave_line(line_id: str, *, picked_quantity, user=None) -> WavePickLine:
    """记录实拣数量。允许与需求不一致（缺货少拣/补拣修正）——
    波次只记事实，不做库存扣减，差异由出库单审核时的库存校验兜底。
    """
    from django.shortcuts import get_object_or_404

    line = get_object_or_404(
        WavePickLine.objects.select_related('wave', 'goods'), id=line_id, is_deleted=False
    )
    wave = line.wave
    if wave.status != 'released':
        raise_business_error(
            ErrorCode.ERP_WO_STATUS_FORBIDDEN, '仅已释放的波次可记录拣货'
        )
    qty = _qty(picked_quantity)
    if qty < 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '实拣数量不能为负数')

    line.picked_quantity = qty
    line.picked = True
    line.save(update_fields=['picked_quantity', 'picked', 'sys_update_datetime'])

    # 最后一行拣完自动完结：不需要人工再点一次「完成」
    if not wave.lines.filter(picked=False, is_deleted=False).exists():
        wave.status = 'completed'
        wave.save(update_fields=['status', 'sys_update_datetime'])
    return line
