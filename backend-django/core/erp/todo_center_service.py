# -*- coding: utf-8 -*-
"""S44：待办中心 —— 把各域「该去处理的事」收口成一张清单。

为什么单独做一层而不是直接复用「预警中心」：
- 预警中心只覆盖库存，且 `get_dashboard_warnings` 逐客户遍历算往来，慢；
- 待办中心是**跨域的**：库存、财务、PLM、对账各自已有权威服务，
  这里只做汇总与排序，**不重写任何业务口径**，避免「两个页面两个数字」。

每个待办项都带 `link`（前端路由），点一下就能去处理——只给数字不给出路的看板
最后还是会沦为“看一眼就关掉”。
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db.models import DateTimeField, F, Max
from django.db.models.functions import Coalesce
from django.utils import timezone

SEVERITY_ORDER = {'danger': 0, 'warning': 1, 'info': 2}


def _today() -> date:
    now = timezone.now()
    return (timezone.localtime(now) if timezone.is_aware(now) else now).date()


def _inventory_items() -> list[dict]:
    from core.erp.goods_model import Batch, Inventory

    today = _today()
    soon = today + timedelta(days=30)
    stale_cutoff = datetime.combine(today - timedelta(days=90), datetime.max.time())

    shortage = (
        Inventory.objects.filter(
            is_deleted=False,
            goods__enable_inventory_warning=True,
            goods__inventory_lower_limit__isnull=False,
            total_quantity__lt=F('goods__inventory_lower_limit'),
        ).count()
    )
    overstock = (
        Inventory.objects.filter(
            is_deleted=False,
            goods__enable_inventory_warning=True,
            goods__inventory_upper_limit__isnull=False,
            total_quantity__gt=F('goods__inventory_upper_limit'),
        ).count()
    )
    expiring = Batch.objects.filter(
        is_deleted=False,
        remain_quantity__gt=0,
        expiration_date__isnull=False,
        expiration_date__gte=today,
        expiration_date__lte=soon,
    ).count()
    stale = (
        Batch.objects.filter(is_deleted=False, remain_quantity__gt=0)
        .annotate(
            # flow_date 是 DateField、create_time 是 DateTimeField，必须显式给 output_field
            last_flow_at=Coalesce(
                Max('stock_flows__flow_date'),
                F('create_time'),
                output_field=DateTimeField(),
            )
        )
        .filter(last_flow_at__lt=stale_cutoff)
        .count()
    )
    negative_inv = Inventory.objects.filter(
        is_deleted=False, total_quantity__lt=0
    ).count()
    negative_batch = Batch.objects.filter(
        is_deleted=False, remain_quantity__lt=0
    ).count()

    return [
        {
            'key': 'negative_stock',
            'title': '负库存',
            'count': negative_inv + negative_batch,
            'detail': f'主库存 {negative_inv} 条 / 批次 {negative_batch} 条',
            'severity': 'danger',
            # S60：带参直达负库存页签，不再让人进来自己找
            'link': '/erp/warehouse/location-reconcile?tab=negative',
        },
        {
            'key': 'shortage',
            'title': '库存不足',
            'count': shortage,
            'detail': '低于库存下限，需补货',
            'severity': 'warning',
            'link': '/erp/report/warning-center?type=shortage',
        },
        {
            'key': 'overstock',
            'title': '库存超储',
            'count': overstock,
            'detail': '超过库存上限，占压资金',
            'severity': 'info',
            'link': '/erp/report/warning-center?type=overstock',
        },
        {
            'key': 'expiring',
            'title': '临期批次',
            'count': expiring,
            'detail': '30 天内到期',
            'severity': 'warning',
            'link': '/erp/report/warning-center?type=expiring',
        },
        {
            'key': 'stale',
            'title': '呆滞库存',
            'count': stale,
            'detail': '90 天未流转',
            'severity': 'info',
            'link': '/erp/report/warning-center?type=stale',
        },
    ]


def _finance_items(overdue_days: int) -> list[dict]:
    from core.erp.arap_overdue_notify_service import overdue_summary

    summary = overdue_summary(days=overdue_days, limit=1)
    ar, ap = summary['receivable'], summary['payable']
    return [
        {
            'key': 'ar_overdue',
            'title': f'应收逾期 {overdue_days} 天+',
            'count': ar['partner_count'],
            'amount': ar['amount'],
            'detail': f"{ar['document_count']} 张单据，最长 {ar['max_age']} 天",
            'severity': 'danger' if ar['max_age'] >= overdue_days * 3 else 'warning',
            # S61：直达应收/应付对应页签，与 aging 页的 activeTab 同值
            'link': '/erp/report/aging?tab=receivable',
        },
        {
            'key': 'ap_overdue',
            'title': f'应付逾期 {overdue_days} 天+',
            'count': ap['partner_count'],
            'amount': ap['amount'],
            'detail': f"{ap['document_count']} 张单据，最长 {ap['max_age']} 天",
            'severity': 'warning',
            'link': '/erp/report/aging?tab=payable',
        },
    ]


def _plm_items(stale_days: int, handler: str | None = None) -> list[dict]:
    from core.erp.ecn_exec_service import ecn_exec_overview

    data = ecn_exec_overview(stale_days=stale_days, only_pending=True, handler=handler)
    summary = data['summary']
    return [
        {
            'key': 'ecn_pending',
            'title': 'ECN 执行未收尾',
            'count': summary['ecn_with_pending'],
            'detail': f"待处理 {summary['pending']} 项",
            'severity': 'info',
            # S61：待办本身按 only_pending 统计，直达后口径应一致
            'link': '/plm/ecn-exec?only_pending=1',
        },
        {
            'key': 'ecn_stale',
            'title': f'ECN 超期 {stale_days} 天+',
            'count': summary['stale_ecn'],
            'detail': '执行清单长期挂起',
            'severity': 'warning',
            # 超期天数跟统计口径走：待办说「14 天+」，落地筛选也是 14 天+
            'link': f'/plm/ecn-exec?only_pending=1&stale_days={stale_days}',
        },
    ]


def _manufacture_items() -> list[dict]:
    """S55：超领审批此前只在工单页面能找到，审批人得自己翻工单。

    变成待办后，「有 3 张超领单等批」直接出现在首页，与 ECN、账款同级。
    只统计 pending：草稿还没提交，催不动；已批/已用/已驳回都不是待办。
    """
    from core.erp.mfg_ext_model import OverIssueRequest

    qs = OverIssueRequest.objects.filter(
        is_deleted=False, status='pending', work_order__is_deleted=False
    )
    pending = qs.count()
    oldest = (
        qs.order_by('sys_create_datetime')
        .values_list('sys_create_datetime', flat=True)
        .first()
    )
    age = (timezone.now() - oldest).days if oldest else 0
    return [
        {
            'key': 'over_issue_pending',
            'title': '超领待审',
            'count': pending,
            'detail': f'最久已等 {age} 天' if pending else '没有待审的超领申请',
            # 超过 3 天没批就该被看见：车间在等料，审批在等人
            'severity': 'danger' if age >= 3 else ('warning' if pending else 'info'),
            'link': '/erp/manufacture/work-order',
        },
    ]


def _reconcile_items() -> list[dict]:
    from core.erp.reconcile_snapshot_service import list_snapshots

    items = []
    for scope, label in (('location', '库位对账差异'), ('batch', '批次对账差异')):
        rows = list_snapshots(scope=scope, warehouse_id=None, limit=1)
        diff_rows = rows[0]['diff_rows'] if rows else 0
        captured = rows[0]['captured_at'] if rows else None
        items.append(
            {
                'key': f'{scope}_diff',
                'title': label,
                'count': diff_rows,
                'detail': f'最近采集 {captured}' if captured else '尚未采集快照',
                'severity': 'danger' if diff_rows > 0 else 'info',
                # S60：带参直达对应页签并打开「只看差异」——
                # 待办点进来还要手动切页签、开开关，等于把最后一公里留给人
                'link': f'/erp/warehouse/location-reconcile?tab={scope}&only_diff=1',
            }
        )
    return items


def _wms_items() -> list[dict]:
    """S67：波次拣货此前只在仓库菜单里，该去拣、拣完没落账都没人提醒。

    两个入口对应波次生命周期里仅有的两个人工动作：
    - released = 拣货员该干活了；
    - completed 但成员里还有 pending 出库单 = 拣完≠落账，
      别让波次停在「已完成」就没人管（审核即扣库存，压着不审账实就悬着）。
    draft 在建没释放、cancelled 已作废，都不算待办。
    """
    from core.erp.wave_pick_model import WavePick

    released = WavePick.objects.filter(is_deleted=False, status='released')
    done_unpushed = (
        WavePick.objects.filter(is_deleted=False, status='completed')
        .filter(orders__is_deleted=False, orders__sales_out__status='pending')
        .distinct()
    )
    released_count = released.count()
    unpushed_count = done_unpushed.count()
    return [
        {
            'key': 'wave_pick_released',
            'title': '波次待拣',
            'count': released_count,
            'detail': (
                f'{released_count} 个波次拣货中' if released_count else '没有进行中的波次'
            ),
            'severity': 'warning' if released_count else 'info',
            'link': '/erp/warehouse/wave-pick?status=released',
        },
        {
            'key': 'wave_pick_pending_push',
            'title': '拣完待推审核',
            'count': unpushed_count,
            'detail': (
                f'{unpushed_count} 个波次拣完未落账'
                if unpushed_count
                else '拣完的波次都已审核'
            ),
            'severity': 'warning' if unpushed_count else 'info',
            'link': '/erp/warehouse/wave-pick?status=completed',
        },
    ]


GROUPS = (
    ('inventory', '库存', '仓库与库存风险'),
    ('finance', '财务', '逾期应收应付'),
    ('plm', '工程变更', 'ECN 执行清单'),
    ('manufacture', '制程', '超领审批与用料'),
    ('reconcile', '账实一致', '对账差异'),
    ('wms', '仓库作业', '波次拣货'),
)

# S46：分组 → 能查看该域的菜单（authCode）。任一命中即可见；
# 全部不命中则整组不返回，免得用户点进去才发现 403。
GROUP_MENUS = {
    'inventory': (
        'ErpGoodsInventory',
        'ErpGoodsBatch',
        'ErpWarehouseOps',
        'ErpWarningCenter',
        'ErpStockReport',
    ),
    'finance': ('ErpAging', 'ErpClientReceivable', 'ErpSupplierPayable'),
    'plm': ('ErpEcn', 'ErpEcnExec', 'ErpBom'),
    'manufacture': ('ErpWorkOrder', 'ErpManufacture', 'ErpManufactureOverview'),
    'reconcile': ('ErpLocationReconcile', 'ErpWarehouseOps'),
    'wms': ('ErpWavePick',),
}


def _fmt_qty(value) -> str:
    try:
        return f'{float(value):.2f}'
    except Exception:
        return '-'


def _detail_inventory(key: str, limit: int) -> tuple[list, list, int]:
    from django.db.models import F

    from core.erp.goods_model import Batch, Inventory

    if key == 'negative_stock':
        inv_qs = Inventory.objects.filter(
            is_deleted=False, total_quantity__lt=0
        ).select_related('goods', 'warehouse')
        batch_qs = Batch.objects.filter(
            is_deleted=False, remain_quantity__lt=0
        ).select_related('goods', 'warehouse')
        # total 必须是全量：卡片上的 3 与抽屉里的条数要对得上
        total = inv_qs.count() + batch_qs.count()

        rows = []
        for r in inv_qs[:limit]:
            rows.append(
                {
                    'id': str(r.goods_id),
                    'cells': [
                        f'{r.goods.number} / {r.goods.name}',
                        r.warehouse.name,
                        _fmt_qty(r.total_quantity),
                        '主库存',
                    ],
                }
            )
        remain = limit - len(rows)
        if remain > 0:
            for r in batch_qs[:remain]:
                rows.append(
                    {
                        'id': str(r.goods_id),
                        'cells': [
                            f'{r.goods.number} / {r.goods.name}',
                            r.warehouse.name,
                            _fmt_qty(r.remain_quantity),
                            f'批次 {r.number}',
                        ],
                    }
                )
        return ['商品', '仓库', '数量', '来源'], rows, total

    if key in ('shortage', 'overstock'):
        is_short = key == 'shortage'
        qs = Inventory.objects.filter(
            is_deleted=False,
            goods__enable_inventory_warning=True,
        ).select_related('goods', 'warehouse')
        if is_short:
            qs = qs.filter(
                goods__inventory_lower_limit__isnull=False,
                total_quantity__lt=F('goods__inventory_lower_limit'),
            ).order_by('total_quantity')
            limit_label = '下限'
        else:
            qs = qs.filter(
                goods__inventory_upper_limit__isnull=False,
                total_quantity__gt=F('goods__inventory_upper_limit'),
            ).order_by('-total_quantity')
            limit_label = '上限'
        total = qs.count()
        rows = []
        for r in qs[:limit]:
            bound = (
                r.goods.inventory_lower_limit if is_short else r.goods.inventory_upper_limit
            )
            rows.append(
                {
                    'id': str(r.goods_id),
                    'cells': [
                        f'{r.goods.number} / {r.goods.name}',
                        r.warehouse.name,
                        _fmt_qty(r.total_quantity),
                        _fmt_qty(bound),
                    ],
                }
            )
        return ['商品', '仓库', '当前库存', limit_label], rows, total

    if key == 'expiring':
        today = _today()
        qs = Batch.objects.filter(
            is_deleted=False,
            remain_quantity__gt=0,
            expiration_date__isnull=False,
            expiration_date__gte=today,
            expiration_date__lte=today + timedelta(days=30),
        ).select_related('goods', 'warehouse').order_by('expiration_date')
        total = qs.count()
        rows = [
            {
                'id': str(r.id),
                'cells': [
                    r.goods.number,
                    r.number,
                    r.warehouse.name,
                    _fmt_qty(r.remain_quantity),
                    r.expiration_date.isoformat(),
                    f'{(r.expiration_date - today).days} 天',
                ],
            }
            for r in qs[:limit]
        ]
        return ['商品', '批次', '仓库', '剩余', '到期日', '剩余天数'], rows, total

    if key == 'stale':
        today = _today()
        cutoff = datetime.combine(today - timedelta(days=90), datetime.max.time())
        qs = (
            Batch.objects.filter(is_deleted=False, remain_quantity__gt=0)
            .annotate(
                last_flow_at=Coalesce(
                    Max('stock_flows__flow_date'),
                    F('create_time'),
                    output_field=DateTimeField(),
                )
            )
            .filter(last_flow_at__lt=cutoff)
            .select_related('goods', 'warehouse')
            .order_by('last_flow_at')
        )
        total = qs.count()
        rows = []
        for r in qs[:limit]:
            last = r.last_flow_at
            reference = last.date() if hasattr(last, 'date') else last
            rows.append(
                {
                    'id': str(r.id),
                    'cells': [
                        r.goods.number,
                        r.number,
                        r.warehouse.name,
                        _fmt_qty(r.remain_quantity),
                        f'{(today - reference).days} 天',
                    ],
                }
            )
        return ['商品', '批次', '仓库', '剩余', '滞留天数'], rows, total

    # 走到这里说明 key 已在 todo_detail 入口校验，仅为防御性兜底
    raise ValueError(f'未实现的库存待办明细: {key}')


def _detail_finance(key: str, limit: int, overdue_days: int) -> tuple[list, list, int]:
    from core.erp.arap_overdue_notify_service import overdue_partners

    direction = 'receivable' if key == 'ar_overdue' else 'payable'
    data = overdue_partners(direction, days=overdue_days, limit=limit)
    rows = [
        {
            'id': item['partner_id'],
            'cells': [
                f"{item.get('partner_number') or ''} {item.get('partner_name') or ''}".strip(),
                _fmt_qty(item['amount']),
                str(item['documents']),
                f"{item['max_age']} 天",
            ],
        }
        for item in data['items']
    ]
    return ['客商', '逾期金额', '单据数', '最长账龄'], rows, data['partner_count']


def _detail_ecn(
    key: str, limit: int, stale_days: int, handler: str | None = None
) -> tuple[list, list, int]:
    from core.erp.ecn_model import EcnExecItem

    qs = EcnExecItem.objects.filter(
        is_deleted=False, ecn__is_deleted=False, status='pending'
    ).select_related('ecn', 'ecn__product')
    if handler:
        qs = qs.filter(handler=handler)
    if key == 'ecn_stale':
        cutoff = timezone.now() - timedelta(days=stale_days)
        qs = qs.filter(sys_create_datetime__lte=cutoff)
    qs = qs.order_by('sys_create_datetime')
    total = qs.count()
    category_labels = dict(EcnExecItem.CATEGORY_CHOICES)
    now = timezone.now()
    rows = [
        {
            'id': str(r.id),
            'cells': [
                r.ecn.number,
                category_labels.get(r.category, r.category),
                r.title,
                f'{(now - r.sys_create_datetime).days} 天',
                # 没有处理人这一列，用户无从判断「该不该改派、改派给谁」
                r.handler or '未指派',
            ],
        }
        for r in qs[:limit]
    ]
    return ['变更单', '类别', '事项', '滞留天数', '处理人'], rows, total


def _detail_over_issue(key: str, limit: int) -> tuple[list, list, int]:
    from core.erp.mfg_ext_model import OverIssueRequest

    qs = OverIssueRequest.objects.filter(
        is_deleted=False, work_order__is_deleted=False
    ).select_related('work_order').prefetch_related('lines')
    if key == 'over_issue_pending':
        qs = qs.filter(status='pending')
    qs = qs.order_by('sys_create_datetime')

    total = qs.count()
    now = timezone.now()
    rows = []
    for r in qs[:limit]:
        extra = sum((Decimal(str(l.extra_qty or 0)) for l in r.lines.all()), Decimal('0'))
        rows.append(
            {
                'id': str(r.id),
                'cells': [
                    r.number,
                    r.work_order.number if r.work_order_id else '',
                    r.reason,
                    _fmt_qty(extra),
                    f'{(now - r.sys_create_datetime).days} 天',
                    r.get_status_display(),
                ],
            }
        )
    return ['单号', '工单', '申请原因', '申请额外量', '滞留天数', '状态'], rows, total


def _detail_reconcile(key: str, limit: int) -> tuple[list, list, int]:
    from django.db.models.functions import Abs

    from core.erp.wms_api import _batch_reconcile_qs, _location_reconcile_qs

    qs = (
        _location_reconcile_qs(None, None)
        if key == 'location_diff'
        else _batch_reconcile_qs(None, None)
    )
    qs = qs.exclude(diff_quantity=0).annotate(abs_diff=Abs('diff_quantity')).order_by('-abs_diff')
    total = qs.count()
    rows = [
        {
            'id': str(r.goods_id),
            'cells': [
                f'{r.goods.number} / {r.goods.name}',
                r.warehouse.name,
                _fmt_qty(r.total_quantity),
                _fmt_qty(r.diff_quantity),
            ],
        }
        for r in qs[:limit]
    ]
    return ['商品', '仓库', '账面库存', '差异（正=多出）'], rows, total


def _detail_wave_pick(key: str, limit: int) -> tuple[list, list, int]:
    """S67：波次待办明细。拣货进度让催办的人知道卡在哪一行。
    进度不是模型列（wave_pick_out 里现算），这里用 annotate 一次算好。
    """
    from django.db.models import Count, Q

    from core.erp.wave_pick_model import WavePick

    def _annotated(qs):
        return qs.annotate(
            total_lines=Count('lines', distinct=True),
            picked_lines=Count('lines', filter=Q(lines__picked=True), distinct=True),
        ).order_by('sys_create_datetime')

    def _picked_line(w):
        return f'{w.picked_lines}/{w.total_lines}'

    if key == 'wave_pick_released':
        qs = _annotated(
            WavePick.objects.filter(is_deleted=False, status='released')
        )
        rows = [
            {
                'id': str(w.id),
                'cells': [
                    w.number,
                    w.warehouse.name,
                    str(w.order_count),
                    _picked_line(w),
                ],
            }
            for w in qs[:limit]
        ]
        return ['波次编号', '仓库', '出库单数', '拣货进度'], rows, qs.count()

    qs = _annotated(
        WavePick.objects.filter(is_deleted=False, status='completed')
        .filter(orders__is_deleted=False, orders__sales_out__status='pending')
        .distinct()
    )
    rows = [
        {
            'id': str(w.id),
            'cells': [
                w.number,
                w.warehouse.name,
                str(w.order_count),
                _picked_line(w),
            ],
        }
        for w in qs[:limit]
    ]
    return ['波次编号', '仓库', '出库单数', '待审出库单在列'], rows, qs.count()


DETAIL_TITLES = {
    'negative_stock': '负库存',
    'shortage': '库存不足',
    'overstock': '库存超储',
    'expiring': '临期批次',
    'stale': '呆滞库存',
    'ar_overdue': '应收逾期',
    'ap_overdue': '应付逾期',
    'ecn_pending': 'ECN 待处理事项',
    'ecn_stale': 'ECN 超期事项',
    'over_issue_pending': '超领待审',
    'location_diff': '库位对账差异',
    'batch_diff': '批次对账差异',
    'wave_pick_released': '波次待拣',
    'wave_pick_pending_push': '拣完待推审核',
}

# 就地动作白名单（S45/S79）：
# - ECN：标记完成（库存/账款仍禁止就地改数）
# - 超领：批准/驳回（驳回须填原因，与 S59 同口径）
# - 波次拣完待推：一键推审核（与波次页同路径）
DETAIL_ACTIONS = {
    'ecn_pending': ['complete'],
    'ecn_stale': ['complete'],
    'over_issue_pending': ['approve', 'reject'],
    'wave_pick_pending_push': ['push_approve'],
}


def todo_detail(
    key: str,
    *,
    limit: int = 50,
    stale_days: int = 7,
    overdue_days: int = 30,
    handler: str | None = None,
) -> dict:
    """某一待办项的明细。前端抽屉懒加载，避免汇总接口被明细拖慢。"""
    if key not in DETAIL_TITLES:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f'未知待办项: {key}',
            data={'valid_keys': sorted(DETAIL_TITLES)},
        )

    # 上限 2000：抽屉默认只取 50，导出场景允许更大值（S52）
    limit = max(1, min(int(limit or 50), 2000))
    stale_days = max(1, int(stale_days or 7))
    overdue_days = max(1, int(overdue_days or 30))

    if key in ('ar_overdue', 'ap_overdue'):
        columns, rows, total = _detail_finance(key, limit, overdue_days)
    elif key in ('ecn_pending', 'ecn_stale'):
        columns, rows, total = _detail_ecn(key, limit, stale_days, handler)
    elif key in ('location_diff', 'batch_diff'):
        columns, rows, total = _detail_reconcile(key, limit)
    elif key == 'over_issue_pending':
        columns, rows, total = _detail_over_issue(key, limit)
    elif key in ('wave_pick_released', 'wave_pick_pending_push'):
        columns, rows, total = _detail_wave_pick(key, limit)
    else:
        columns, rows, total = _detail_inventory(key, limit)

    return {
        'key': key,
        'title': DETAIL_TITLES[key],
        'total': total,
        'truncated': total > len(rows),
        'columns': columns,
        'rows': rows,
        'actions': DETAIL_ACTIONS.get(key, []),
    }


def _menu_codes_of(user) -> set[str] | None:
    """用户可见菜单 authCode 集合；None 表示不受限（超管或未传用户上下文）。"""
    if user is None:
        return None
    if getattr(user, 'is_superuser', False):
        return None
    try:
        codes = set(
            user.core_roles.filter(is_deleted=False).values_list(
                'menu__authCode', flat=True
            )
        )
    except Exception:
        # 拿不到角色时按不受限处理：宁可多显示，也不要把整页功能隐藏掉
        return None
    codes.discard(None)
    codes.discard('')
    return codes


def _scope_handler(scope: str, user) -> str | None:
    """「只看我的」只对 ECN 有意义：它是四域里唯一有责任人字段的数据。

    库存、账款、对账都没有归属人，硬凑“我的”只会造出假口径，
    所以那些分组在个人视角下仍是全量，并标注 `personalized=False`。
    """
    if scope != 'mine' or user is None:
        return None
    return getattr(user, 'username', None) or None


def build_todo_center(
    *, stale_days: int = 7, overdue_days: int = 30, user=None, scope: str = 'all'
) -> dict:
    """汇总四域待办。全部只读，不修改任何单据。

    `scope='mine'`：ECN 只统计指派给当前用户的待处理项；
    `user`：按菜单授权裁剪可见分组（超管全可见），避免卡片点进去 403。
    """
    stale_days = max(1, int(stale_days or 7))
    overdue_days = max(1, int(overdue_days or 30))
    scope = 'mine' if scope == 'mine' else 'all'
    handler = _scope_handler(scope, user)
    menu_codes = _menu_codes_of(user)

    raw = {
        'inventory': _inventory_items(),
        'finance': _finance_items(overdue_days),
        'plm': _plm_items(stale_days, handler),
        'manufacture': _manufacture_items(),
        'reconcile': _reconcile_items(),
        'wms': _wms_items(),
    }

    groups = []
    hidden = []
    total_count = 0
    for key, title, subtitle in GROUPS:
        if menu_codes is not None and not (menu_codes & set(GROUP_MENUS[key])):
            hidden.append(key)
            continue
        items = raw[key]
        # 组内按严重度排序，danger 在前；同严重度保持业务顺序
        items = sorted(items, key=lambda x: SEVERITY_ORDER.get(x['severity'], 9))
        group_total = sum(i.get('count') or 0 for i in items)
        total_count += group_total
        groups.append(
            {
                'key': key,
                'title': title,
                'subtitle': subtitle,
                'total': group_total,
                'personalized': bool(handler) and key == 'plm',
                'items': items,
            }
        )

    now = timezone.now()
    return {
        'generated_at': now.strftime('%Y-%m-%d %H:%M:%S'),
        'threshold': {'stale_days': stale_days, 'overdue_days': overdue_days},
        'scope': scope,
        'total_count': total_count,
        'groups': groups,
        'hidden_groups': hidden,
        # 分组全被权限裁掉时，要和「真的没有待办」区分开
        'no_permission': not groups,
    }
