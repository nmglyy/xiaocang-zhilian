# -*- coding: utf-8 -*-
"""
@Desc: S31 产品文档库 — 文档类型 + 有效版本解析 + 版本互斥
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S31

设计要点：
1. 复用图纸审签模式：DrawingDoc 的状态机不变，新增 doc_type 区分文档类型。
2. 版本互斥：同 product + doc_no 发新版（released）时自动作废旧 released 版本，
   保证任一 doc_no 任意时刻至多一个有效版本——「产品可查全部受控文档有效版本」的数据基础。
3. 存量等价：doc_type 默认 drawing；互斥只在新增的发放路径触发，不改历史数据。
"""
from typing import Optional

from django.db.models import Q

from common.error_codes import ErrorCode
from common.business_exceptions import raise_business_error
from core.erp.drawing_model import DrawingDoc


def supersede_previous_released(doc: DrawingDoc, actor: Optional[str] = None) -> int:
    """发新版时作废同 product+doc_no 的其他 released 版本，返回受影响行数。"""
    return DrawingDoc.objects.filter(
        product_id=doc.product_id,
        doc_no=doc.doc_no,
        is_deleted=False,
        status='released',
    ).exclude(id=doc.id).update(status='obsolete')


def get_valid_doc(product_id, doc_no: str) -> Optional[DrawingDoc]:
    """取某文档号当前有效版本（released，多省时取最近发放）。"""
    return (
        DrawingDoc.objects.filter(
            product_id=product_id,
            doc_no=doc_no,
            is_deleted=False,
            status='released',
        )
        .select_related('product', 'bom', 'routing', 'project')
        .order_by('-released_at', '-sys_create_datetime')
        .first()
    )


def product_doc_library(
    product_id,
    doc_type: Optional[str] = None,
    valid_only: bool = False,
) -> dict:
    """产品文档库：按 doc_no 分组。

    每组返回 valid（当前有效版本，可能为空=尚无发放）与 versions（全版本列表）；
    valid_only=True 时只返回存在有效版本的组。
    """
    qs = DrawingDoc.objects.filter(product_id=product_id, is_deleted=False).select_related(
        'product', 'bom', 'routing', 'project'
    )
    if doc_type:
        qs = qs.filter(doc_type=doc_type)
    docs = list(qs.order_by('doc_no', '-sys_create_datetime')[:2000])

    groups: dict[str, dict] = {}
    for d in docs:
        g = groups.setdefault(
            d.doc_no,
            {'doc_no': d.doc_no, 'doc_type': d.doc_type, 'title': d.title, 'versions': []},
        )
        g['versions'].append(d)

    items = []
    for g in groups.values():
        released = [v for v in g['versions'] if v.status == 'released']
        valid = (
            max(released, key=lambda v: (v.released_at or v.sys_create_datetime, v.version))
            if released
            else None
        )
        if valid_only and not valid:
            continue
        items.append(
            {
                'doc_no': g['doc_no'],
                'doc_type': g['doc_type'],
                'title': g['title'],
                'valid': _brief(valid) if valid else None,
                'version_count': len(g['versions']),
            }
        )
    items.sort(key=lambda x: (x['doc_type'], x['doc_no']))
    return {'items': items, 'total': len(items)}


def _brief(d: DrawingDoc) -> dict:
    return {
        'id': str(d.id),
        'version': d.version,
        'title': d.title,
        'status': d.status,
        'file_id': d.file_id,
        'file_name': d.file_name,
        'released_at': d.released_at.isoformat() if d.released_at else None,
        'bom_id': str(d.bom_id) if d.bom_id else None,
    }


def doc_type_stats(product_id) -> dict:
    """按文档类型统计有效版本数，给产品档案页用。"""
    qs = DrawingDoc.objects.filter(
        product_id=product_id, is_deleted=False, status='released'
    )
    # 同 doc_no 多版本 released（历史数据未互斥）只计一个
    seen: set[tuple] = set()
    counts: dict[str, int] = {}
    for d in qs.values('doc_no', 'doc_type'):
        key = (d['doc_no'],)
        if key in seen:
            continue
        seen.add(key)
        counts[d['doc_type']] = counts.get(d['doc_type'], 0) + 1
    return counts


def assert_doc_no_unique_per_product(product_id, doc_no: str, exclude_id=None):
    """创建时提示同号已存在（同号不同类型属于异常用法，文档库以 doc_no 为组键）。"""
    if not doc_no:
        return
    qs = DrawingDoc.objects.filter(product_id=product_id, doc_no=doc_no, is_deleted=False)
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    if qs.exists():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '该产品下已存在同名文档，请沿用并新增版本，或更换文档号',
        )
