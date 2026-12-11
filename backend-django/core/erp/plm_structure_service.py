# -*- coding: utf-8 -*-
"""PLM P2：EBOM ↔ 工艺路线对照（按产成品聚合启用版本）。"""
from __future__ import annotations

from collections import defaultdict

from django.db.models import Count, Prefetch, Q

from core.erp.drawing_model import DrawingDoc
from core.erp.manufacture_model import Bom, BomItem
from core.erp.routing_model import Routing, RoutingOp


def build_structure_check(*, only_issues: bool = True, limit: int = 500) -> dict:
    """
    对每个有启用 BOM 或启用工艺的产成品给出对照行与问题标签。
    issues:
      - no_routing: 有启用 BOM 无启用工艺
      - no_bom: 有启用工艺无启用 BOM
      - empty_bom: 启用 BOM 无明细
      - empty_routing: 启用工艺无工序
      - no_released_drawing: 产品无已发放图纸（或未挂到该启用 BOM）
    """
    boms = list(
        Bom.objects.filter(is_deleted=False, is_active=True)
        .select_related('product')
        .prefetch_related(
            Prefetch('items', queryset=BomItem.objects.filter(is_deleted=False)),
        )
        .annotate(
            item_count=Count('items', filter=Q(items__is_deleted=False), distinct=True)
        )
        .order_by('product__number', '-sys_create_datetime')
    )
    routings = list(
        Routing.objects.filter(is_deleted=False, is_active=True)
        .select_related('product')
        .prefetch_related(
            Prefetch('ops', queryset=RoutingOp.objects.filter(is_deleted=False)),
        )
        .annotate(
            op_count=Count('ops', filter=Q(ops__is_deleted=False), distinct=True)
        )
        .order_by('product__number', '-sys_create_datetime')
    )

    bom_by_product: dict[str, Bom] = {}
    for b in boms:
        pid = str(b.product_id)
        if pid not in bom_by_product:
            bom_by_product[pid] = b

    routing_by_product: dict[str, Routing] = {}
    for r in routings:
        pid = str(r.product_id)
        if pid not in routing_by_product:
            routing_by_product[pid] = r

    product_ids = set(bom_by_product) | set(routing_by_product)

    released_by_product: dict[str, int] = defaultdict(int)
    released_bom_ids: set[str] = set()
    if product_ids:
        for row in DrawingDoc.objects.filter(
            is_deleted=False, status='released', product_id__in=product_ids
        ).values('product_id', 'bom_id'):
            released_by_product[str(row['product_id'])] += 1
            if row['bom_id']:
                released_bom_ids.add(str(row['bom_id']))

    rows = []
    issue_counts = {
        'no_routing': 0,
        'no_bom': 0,
        'empty_bom': 0,
        'empty_routing': 0,
        'no_released_drawing': 0,
    }

    # stable order by product number
    def _prod_key(pid: str) -> str:
        b = bom_by_product.get(pid)
        r = routing_by_product.get(pid)
        p = (b.product if b else None) or (r.product if r else None)
        return (getattr(p, 'number', None) or '') + pid

    for pid in sorted(product_ids, key=_prod_key):
        bom = bom_by_product.get(pid)
        routing = routing_by_product.get(pid)
        product = (bom.product if bom else None) or (routing.product if routing else None)
        issues: list[str] = []

        if bom and not routing:
            issues.append('no_routing')
        if routing and not bom:
            issues.append('no_bom')
        if bom:
            item_count = getattr(bom, 'item_count', None)
            if item_count is None:
                item_count = len(bom.items.all())
            if int(item_count or 0) == 0:
                issues.append('empty_bom')
        else:
            item_count = 0
        if routing:
            op_count = getattr(routing, 'op_count', None)
            if op_count is None:
                op_count = len(routing.ops.all())
            if int(op_count or 0) == 0:
                issues.append('empty_routing')
        else:
            op_count = 0

        released_n = released_by_product.get(pid, 0)
        bom_has_drawing = bool(bom and str(bom.id) in released_bom_ids)
        # 产品维度：启用 BOM 但该产品无任何已发放图纸
        if bom and released_n == 0:
            issues.append('no_released_drawing')

        for code in issues:
            issue_counts[code] = issue_counts.get(code, 0) + 1

        if only_issues and not issues:
            continue

        rows.append(
            {
                'product_id': pid,
                'product_number': getattr(product, 'number', None),
                'product_name': getattr(product, 'name', None),
                'bom_id': str(bom.id) if bom else None,
                'bom_number': bom.number if bom else None,
                'bom_version': bom.version if bom else None,
                'bom_item_count': int(item_count or 0) if bom else None,
                'routing_id': str(routing.id) if routing else None,
                'routing_number': routing.number if routing else None,
                'routing_version': routing.version if routing else None,
                'routing_op_count': int(op_count or 0) if routing else None,
                'released_drawing_count': released_n,
                'bom_has_released_drawing': bom_has_drawing,
                'issues': issues,
                'issue_labels': [_issue_label(x) for x in issues],
            }
        )
        if len(rows) >= limit:
            break

    return {
        'only_issues': only_issues,
        'row_count': len(rows),
        'issue_counts': issue_counts,
        'rows': rows,
    }


def _issue_label(code: str) -> str:
    return {
        'no_routing': '有 BOM 无工艺',
        'no_bom': '有工艺无 BOM',
        'empty_bom': 'BOM 无明细',
        'empty_routing': '工艺无工序',
        'no_released_drawing': '无已发放图纸',
    }.get(code, code)


def structure_summary_counts() -> dict:
    data = build_structure_check(only_issues=True, limit=10000)
    ic = data['issue_counts']
    return {
        'bom_without_routing_count': ic.get('no_routing', 0),
        'routing_without_bom_count': ic.get('no_bom', 0),
        'structure_issue_product_count': data['row_count'],
    }


def get_product_structure_gate(
    product_id: str,
    *,
    bom_id: str | None = None,
) -> dict:
    """
    单产品结构门禁（软提示，不拦业务）。
    用于启用 BOM / 下工单前确认。
    """
    pid = str(product_id)
    warnings: list[str] = []
    codes: list[str] = []

    bom = None
    if bom_id:
        bom = Bom.objects.filter(id=bom_id, is_deleted=False).select_related('product').first()
        if bom and str(bom.product_id) != pid:
            warnings.append('BOM 与产品不一致')
            codes.append('bom_product_mismatch')
    if bom is None:
        bom = (
            Bom.objects.filter(product_id=pid, is_deleted=False, is_active=True)
            .order_by('-sys_create_datetime')
            .first()
        )

    routing = (
        Routing.objects.filter(product_id=pid, is_deleted=False, is_active=True)
        .annotate(op_count=Count('ops', filter=Q(ops__is_deleted=False), distinct=True))
        .order_by('-sys_create_datetime')
        .first()
    )

    if bom:
        item_n = BomItem.objects.filter(bom=bom, is_deleted=False).count()
        if item_n == 0:
            warnings.append('启用 BOM 无明细行')
            codes.append('empty_bom')
    else:
        warnings.append('该产品无启用 BOM')
        codes.append('no_bom')

    if not routing:
        warnings.append('该产品无启用工艺路线')
        codes.append('no_routing')
    elif int(getattr(routing, 'op_count', 0) or 0) == 0:
        warnings.append('启用工艺无工序')
        codes.append('empty_routing')

    released_n = DrawingDoc.objects.filter(
        product_id=pid, is_deleted=False, status='released'
    ).count()
    if released_n == 0:
        warnings.append('该产品无已发放图纸')
        codes.append('no_released_drawing')

    return {
        'product_id': pid,
        'bom_id': str(bom.id) if bom else None,
        'bom_number': bom.number if bom else None,
        'bom_version': bom.version if bom else None,
        'routing_id': str(routing.id) if routing else None,
        'routing_number': routing.number if routing else None,
        'routing_version': routing.version if routing else None,
        'released_drawing_count': released_n,
        'ok': len(warnings) == 0,
        'codes': codes,
        'warnings': warnings,
    }
