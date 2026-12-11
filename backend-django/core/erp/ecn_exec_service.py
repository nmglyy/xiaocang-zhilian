# -*- coding: utf-8 -*-
"""S37：ECN 执行清单 —— 把「影响面分析」变成逐项可确认的执行任务。

设计要点：
- 生成幂等：同一 ECN 重复生成不重复建项，也不覆盖人工已勾选的状态；
- 只从既有影响面取数（`analyze_ecn_impact`），不新增口径；
- 清单不阻断任何业务流程，纯执行侧闭环凭证。
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Optional

from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.ecn_model import EcnExecItem, EcnOrder

# 能看见 ECN 执行清单的菜单（authCode）；决定“谁可以被指派”
ECN_HANDLER_MENUS = ('ErpEcn', 'ErpEcnExec', 'ErpBom')
from core.erp.ecn_service import analyze_ecn_impact

logger = logging.getLogger(__name__)


def _ensure_item(
    ecn: EcnOrder,
    *,
    category: str,
    title: str,
    detail: Optional[str] = None,
    ref_id: Optional[str] = None,
    ref_number: Optional[str] = None,
    qty: Optional[Decimal] = None,
) -> bool:
    """按 (ecn, category, ref_id, title) 幂等建项；返回是否新建。"""
    existed = EcnExecItem.objects.filter(
        is_deleted=False,
        ecn=ecn,
        category=category,
        ref_id=ref_id,
        title=title,
    ).exists()
    if existed:
        return False
    EcnExecItem.objects.create(
        ecn=ecn,
        category=category,
        title=title,
        detail=detail,
        ref_id=ref_id,
        ref_number=ref_number,
        qty=qty,
    )
    return True


def build_ecn_exec_checklist(ecn: EcnOrder) -> dict:
    """按影响面生成执行清单（幂等）。返回生成结果与当前进度。"""
    impact = analyze_ecn_impact(ecn)
    created = 0

    # 1) 在制/未结工单：生效后不自动切换版本，需人工确认改挂或按旧版完工
    for wo in impact.get('open_work_orders') or []:
        created += _ensure_item(
            ecn,
            category='wo',
            title=f"处理在制工单 {wo['number']}",
            detail=(
                f"工单状态「{wo.get('status_display') or wo.get('status')}」，计划 {wo.get('qty')}；"
                '确认改挂新版 BOM 或按旧版完工'
            ),
            ref_id=wo.get('id'),
            ref_number=wo.get('number'),
            qty=Decimal(str(wo.get('qty') or 0)),
        )

    # 2) 旧版 BOM 用料现存：变更后可能不再使用，需消耗/退料/报废决策
    for mat in impact.get('material_stock') or []:
        created += _ensure_item(
            ecn,
            category='material',
            title=f"清理旧料 {mat['goods_number']} 库存",
            detail='旧版 BOM 用料仍有库存；确认新 BOM 是否继续使用，否则安排消耗/退料/报废',
            ref_id=mat.get('goods_id'),
            ref_number=mat.get('goods_number'),
            qty=Decimal(str(mat.get('qty') or 0)),
        )

    # 3) 产成品现存：可能需要返工、降价或隔离
    product_on_hand = Decimal(str(impact.get('product_on_hand') or 0))
    if product_on_hand > 0:
        created += _ensure_item(
            ecn,
            category='product',
            title=f'评估产成品 {ecn.product.number} 现存',
            detail='变更后已生产的产成品可能需返工、降价或隔离处理',
            ref_id=str(ecn.product_id),
            ref_number=ecn.product.number,
            qty=product_on_hand,
        )

    # 4) 已发布图纸/工艺文件：确认变更已反映
    drawing_count = int(impact.get('released_drawing_count') or 0)
    if drawing_count:
        created += _ensure_item(
            ecn,
            category='doc',
            title=f'更新图纸/工艺文件（当前 {drawing_count} 份已发布）',
            detail='确认变更已反映到受控文档；需要时发新版文档',
            ref_id=str(ecn.product_id),
            ref_number=ecn.product.number,
        )

    return {'created': created, **ecn_exec_progress(ecn)}


def ecn_exec_progress(ecn: EcnOrder) -> dict:
    items = EcnExecItem.objects.filter(is_deleted=False, ecn=ecn)
    total = items.count()
    pending = items.filter(status='pending').count()
    done = items.filter(status='done').count()
    na = items.filter(status='na').count()
    return {
        'total': total,
        'pending': pending,
        'done': done,
        'na': na,
        'is_complete': total > 0 and pending == 0,
    }


def list_ecn_exec_items(ecn: EcnOrder) -> list[dict]:
    items = (
        EcnExecItem.objects.filter(is_deleted=False, ecn=ecn)
        .order_by('category', 'status', '-sys_create_datetime')
    )
    return [_item_out(item) for item in items]


def update_ecn_exec_item(
    item: EcnExecItem,
    *,
    status: Optional[str] = None,
    remark: Optional[str] = None,
    handler: Optional[str] = None,
) -> EcnExecItem:
    """更新清单项状态：done 记完成时间与处理人，回到 pending 清空。"""
    valid = [s[0] for s in EcnExecItem.STATUS_CHOICES]
    if status is not None:
        if status not in valid:
            raise_business_error(
                ErrorCode.ERP_INVALID_STATUS,
                f'无效状态，可选值: {", ".join(valid)}',
                data={'valid_statuses': valid},
            )
        item.status = status
        if status == 'done':
            item.done_at = timezone.now()
            if handler:
                item.handler = handler
        else:
            item.done_at = None
            if status == 'pending':
                item.handler = None
    if remark is not None:
        item.remark = remark[:512]
    # 空串 = 显式清空处理人（退回未指派）；None = 不动处理人
    if handler is not None and status != 'done':
        item.handler = handler or None
    item.save()
    return item


def ecn_overview_export_rows(
    stale_days: int = 7, only_pending: bool = True
) -> tuple[list, list]:
    """S52：看板导出（与页面同口径）。返回 (表头, 行)，行内数值全部转字符串。"""
    data = ecn_exec_overview(stale_days=stale_days, only_pending=only_pending)
    header = [
        '变更单号',
        '产成品',
        '状态',
        '阶段',
        '待处理',
        '完成',
        '不适用',
        '进度%',
        '最久滞留天数',
        '超期',
        '处理人（待处理数）',
    ]
    rows = []
    for row in data['rows']:
        chips = '；'.join(
            f"{c['handler_display']}:{c['pending']}" for c in row['handlers']
        )
        rows.append(
            [
                row['ecn_number'],
                row['product_number'] or '',
                row['ecn_status_display'],
                row['ecn_stage_display'],
                str(row['pending']),
                str(row['done']),
                str(row['na']),
                str(row['progress']),
                '' if row['oldest_pending_days'] is None else str(row['oldest_pending_days']),
                '是' if row['is_stale'] else '',
                chips,
            ]
        )
    return header, rows


def resolve_ecn_handlers() -> list[dict]:
    """可被指派的候选人：有 ECN 相关菜单授权的启用用户 + 超管。

    只列“能看见并处理 ECN 的人”，否则会出现指派给一个打不开页面的账号，
    事项从此既没人做、也没人知道自己被指派了。
    """
    from django.db.models import Q

    from core.role.role_model import Role
    from core.user.user_model import User

    role_ids = list(
        Role.objects.filter(
            is_deleted=False, status=True, menu__authCode__in=list(ECN_HANDLER_MENUS)
        )
        .values_list('id', flat=True)
        .distinct()
    )

    qs = User.objects.filter(is_deleted=False, user_status=1)
    if role_ids:
        qs = qs.filter(Q(core_roles__in=role_ids) | Q(is_superuser=True))
    else:
        # 菜单还没 seed 过时至少让超管能派活，不至于整页不可用
        qs = qs.filter(is_superuser=True)

    return [
        {
            'username': user.username,
            'name': getattr(user, 'name', None) or user.username,
        }
        for user in qs.distinct().order_by('username')
    ]


def assign_exec_items(ecn: EcnOrder, handler: Optional[str] = None) -> dict:
    """把该 ECN 下**所有待处理项**指派给一个人（`handler` 为空 = 退回未指派）。

    只动 `status='pending'`：已完成/不适用的事项留着原处理人，
    那是“谁做的”的历史记录，不该被改派覆盖。
    """
    handler = (handler or '').strip()
    qs = EcnExecItem.objects.filter(
        is_deleted=False, ecn=ecn, status='pending'
    )

    if handler:
        allowed = {c['username'] for c in resolve_ecn_handlers()}
        if handler not in allowed:
            raise_business_error(
                ErrorCode.ERP_INVALID_STATUS,
                f'处理人 {handler} 不存在或无 ECN 菜单授权',
                data={'valid_handlers': sorted(allowed)},
            )

    # queryset.update 不会触发 auto_now，必须显式写更新时间，否则审计看不出改过
    updated = qs.update(handler=handler or None, sys_update_datetime=timezone.now())
    return {
        'ecn_id': str(ecn.id),
        'ecn_number': ecn.number,
        'handler': handler,
        'updated': updated,
        **ecn_exec_progress(ecn),
    }


def _item_out(item: EcnExecItem) -> dict:
    return {
        'id': str(item.id),
        'ecn_id': str(item.ecn_id),
        'category': item.category,
        'category_display': item.get_category_display(),
        'ref_id': item.ref_id,
        'ref_number': item.ref_number,
        'title': item.title,
        'detail': item.detail,
        'qty': float(item.qty) if item.qty is not None else None,
        'status': item.status,
        'status_display': item.get_status_display(),
        'handler': item.handler,
        'done_at': item.done_at.strftime('%Y-%m-%d %H:%M:%S') if item.done_at else None,
        'remark': item.remark,
        'created_at': item.sys_create_datetime.strftime('%Y-%m-%d %H:%M:%S')
        if getattr(item, 'sys_create_datetime', None)
        else None,
    }


def ecn_exec_overview(
    stale_days: int = 7, only_pending: bool = True, handler: Optional[str] = None
) -> dict:
    """S42：跨 ECN 的执行清单看板。

    单张 ECN 的清单解决「这张变更要做什么」，但没人看得到「哪几张一直没收尾」。
    这里按 ECN 聚合待处理项，并按最老待处理项的滞留天数排序——
    **挂得最久的排最前**，比按单号排序有意义。

    `only_pending=True` 只返回仍有待处理项的 ECN（默认），
    这样看板不会被已收尾的变更淹没。

    `handler`：S46 个人视角，只统计指派给该处理人的事项。
    注意 ECN 本身可能还有别人的事项，所以此时「进度」是**我的进度**而非整单进度。
    """
    from django.db.models import Count, Min, Q

    stale_days = max(1, int(stale_days or 7))
    now = timezone.now()
    stale_cutoff = now - timedelta(days=stale_days)

    items = EcnExecItem.objects.filter(is_deleted=False, ecn__is_deleted=False)
    if handler:
        items = items.filter(handler=handler)

    def _agg(queryset):
        return queryset.aggregate(
            total=Count('id'),
            pending=Count('id', filter=Q(status='pending')),
            done=Count('id', filter=Q(status='done')),
            na=Count('id', filter=Q(status='na')),
        )

    overall = _agg(items)

    # 类别分布：用一次 GROUP BY，避免五类各查一次
    category_labels = dict(EcnExecItem.CATEGORY_CHOICES)
    by_category = []
    for row in items.values('category').annotate(
        total=Count('id'),
        pending=Count('id', filter=Q(status='pending')),
        done=Count('id', filter=Q(status='done')),
        na=Count('id', filter=Q(status='na')),
    ):
        by_category.append(
            {
                'category': row['category'],
                'category_display': category_labels.get(row['category'], row['category']),
                'total': row['total'],
                'pending': row['pending'],
                'done': row['done'],
                'na': row['na'],
            }
        )
    order = {c: i for i, c in enumerate(['wo', 'material', 'product', 'doc', 'manual'])}
    by_category.sort(key=lambda x: order.get(x['category'], 99))

    # S48：按处理人分组（只看待处理项）——回答「积压压在谁身上、有多少没人认领」。
    # 已完成/不适用的事项不占工作量，统计进来会把负荷算小。
    handler_rows = list(
        items.filter(status='pending')
        .values('handler')
        .annotate(
            pending=Count('id'),
            stale=Count('id', filter=Q(sys_create_datetime__lte=stale_cutoff)),
            ecn_count=Count('ecn_id', distinct=True),
            oldest_pending_at=Min('sys_create_datetime'),
        )
    )
    pending_total = sum(r['pending'] for r in handler_rows)
    by_handler = [
        {
            'handler': r['handler'] or '',
            'handler_display': r['handler'] or '未指派',
            'unassigned': not r['handler'],
            'pending': r['pending'],
            'stale': r['stale'],
            'ecn_count': r['ecn_count'],
            'oldest_pending_days': (
                (now - r['oldest_pending_at']).days if r['oldest_pending_at'] else 0
            ),
            'share': round(r['pending'] / pending_total * 100) if pending_total else 0,
        }
        for r in handler_rows
    ]
    # 未指派永远排最前：没人认领的积压才是管理上的真问题，
    # 其余按待处理量降序，谁压得多谁靠前。
    by_handler.sort(
        key=lambda x: (0 if x['unassigned'] else 1, -x['pending'], x['handler_display'])
    )

    rows = list(
        items.values(
            'ecn_id',
            'ecn__number',
            'ecn__status',
            'ecn__stage',
            'ecn__product__number',
        )
        .annotate(
            total=Count('id'),
            pending=Count('id', filter=Q(status='pending')),
            done=Count('id', filter=Q(status='done')),
            na=Count('id', filter=Q(status='na')),
            oldest_pending_at=Min('sys_create_datetime', filter=Q(status='pending')),
        )
        .order_by('-pending', 'ecn__number')
    )

    status_labels = dict(EcnOrder.STATUS_CHOICES)
    stage_labels = dict(EcnOrder.STAGE_CHOICES)
    payload = []
    stale_ecn = 0
    for row in rows:
        if only_pending and not row['pending']:
            continue
        days = None
        if row['oldest_pending_at']:
            days = (now - row['oldest_pending_at']).days
        is_stale = days is not None and days >= stale_days
        if is_stale:
            stale_ecn += 1
        total = row['total'] or 0
        handled = (row['done'] or 0) + (row['na'] or 0)
        payload.append(
            {
                'ecn_id': str(row['ecn_id']),
                'ecn_number': row['ecn__number'],
                'ecn_status': row['ecn__status'],
                'ecn_status_display': status_labels.get(row['ecn__status'], row['ecn__status']),
                'ecn_stage_display': stage_labels.get(row['ecn__stage'], row['ecn__stage']),
                'product_number': row['ecn__product__number'],
                'total': total,
                'pending': row['pending'] or 0,
                'done': row['done'] or 0,
                'na': row['na'] or 0,
                'progress': round(handled / total * 100) if total else 0,
                'oldest_pending_days': days,
                'is_stale': is_stale,
            }
        )

    payload.sort(
        key=lambda x: (-(x['oldest_pending_days'] or 0), -x['pending'], x['ecn_number'])
    )

    # S49：每张 ECN「谁在做、还有多少没人认领」。指派后行内要能立刻看到反馈，
    # 否则用户只在处理人榜里看到变化，会怀疑是否真的写进去了。
    handler_chips: dict = {}
    for r in (
        items.filter(status='pending')
        .values('ecn_id', 'handler')
        .annotate(pending=Count('id'))
        .order_by('-pending', 'handler')
    ):
        handler_chips.setdefault(str(r['ecn_id']), []).append(
            {
                'handler': r['handler'] or '',
                'handler_display': r['handler'] or '未指派',
                'unassigned': not r['handler'],
                'pending': r['pending'],
            }
        )
    for row in payload:
        row['handlers'] = handler_chips.get(row['ecn_id'], [])

    return {
        'summary': {
            'ecn_total': len(rows),
            'ecn_with_pending': len(payload),
            'items_total': overall['total'] or 0,
            'pending': overall['pending'] or 0,
            'done': overall['done'] or 0,
            'na': overall['na'] or 0,
            'stale_ecn': stale_ecn,
            'stale_days': stale_days,
            'unassigned_pending': sum(
                h['pending'] for h in by_handler if h['unassigned']
            ),
        },
        'by_category': by_category,
        'by_handler': by_handler,
        'rows': payload,
    }


def auto_build_after_post(ecn: EcnOrder) -> None:
    """ECN 生效后自动生成清单（失败不影响生效主流程）。"""
    try:
        result = build_ecn_exec_checklist(ecn)
        logger.info('ECN %s 自动生成执行清单：新建 %s 项', ecn.number, result.get('created'))
    except Exception as exc:  # noqa: BLE001 - 清单是执行侧辅助，不阻断生效
        logger.warning('ECN %s 自动生成执行清单失败：%s', ecn.number, exc)
