# -*- coding: utf-8 -*-
"""项目 WBS：改父校验、删除约束、树组装。"""
from __future__ import annotations

from typing import Any, List, Optional

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.project_model import ProjectMilestone, ProjectWbs, ProjectWbsDependency


def _node_dict(row: ProjectWbs) -> dict:
    return {
        'id': str(row.id),
        'project_id': str(row.project_id),
        'parent_id': str(row.parent_id) if row.parent_id else None,
        'code': row.code,
        'name': row.name,
        'owner_name': row.owner_name,
        'plan_start': row.plan_start.isoformat() if row.plan_start else None,
        'plan_end': row.plan_end.isoformat() if row.plan_end else None,
        'progress_pct': float(row.progress_pct or 0),
        'status': row.status,
        'status_display': dict(ProjectWbs.STATUS_CHOICES).get(row.status, row.status),
        'sort': row.sort,
        'remark': row.remark,
    }


def build_wbs_tree(rows: List[ProjectWbs]) -> List[dict]:
    """扁平节点 → 嵌套 children（parent_id 约定）。"""
    items = [_node_dict(r) for r in rows]
    by_id = {n['id']: {**n, 'children': []} for n in items}
    roots: List[dict] = []
    for n in items:
        node = by_id[n['id']]
        pid = n.get('parent_id')
        if pid and pid in by_id:
            by_id[pid]['children'].append(node)
        else:
            roots.append(node)

    def _strip_empty(nodes: List[dict]):
        for n in nodes:
            if n.get('children'):
                _strip_empty(n['children'])
            else:
                n.pop('children', None)

    _strip_empty(roots)
    return roots


def assert_parent_valid(project_id: str, node_id: Optional[str], parent_id: Optional[str]):
    """父节点必须同项目；禁止挂到自身或子孙。"""
    if not parent_id:
        return
    parent = ProjectWbs.objects.filter(
        id=parent_id, project_id=project_id, is_deleted=False
    ).first()
    if not parent:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '父节点不存在或不属于本项目')
    if not node_id:
        return
    if str(parent_id) == str(node_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '不能将节点设为自己的父节点')
    # 沿父链向上，若碰到 node_id 则形成环（把祖先挂到子孙）
    cursor = parent
    seen = set()
    while cursor is not None:
        cid = str(cursor.id)
        if cid in seen:
            break
        seen.add(cid)
        if cid == str(node_id):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '不能将节点挂到其子孙节点下',
            )
        if not cursor.parent_id:
            break
        cursor = ProjectWbs.objects.filter(
            id=cursor.parent_id, project_id=project_id, is_deleted=False
        ).first()


def assert_code_unique(project_id: str, code: str, exclude_id: Optional[str] = None):
    code = (code or '').strip()
    if not code:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'WBS编码必填')
    qs = ProjectWbs.objects.filter(project_id=project_id, code=code, is_deleted=False)
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    if qs.exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'WBS编码已存在: {code}')


def assert_wbs_deletable(row: ProjectWbs):
    if ProjectWbs.objects.filter(parent=row, is_deleted=False).exists():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '存在子节点，请先删除或移走子节点',
        )
    if ProjectMilestone.objects.filter(wbs=row, is_deleted=False).exists():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '仍有里程碑挂接该 WBS，请先取消挂接',
        )
    from core.erp.project_model import ProjectBudgetLine

    if ProjectBudgetLine.objects.filter(wbs=row, is_deleted=False).exists():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '仍有预算行挂接该 WBS，请先取消挂接',
        )
    if (
        ProjectWbsDependency.objects.filter(predecessor=row, is_deleted=False).exists()
        or ProjectWbsDependency.objects.filter(successor=row, is_deleted=False).exists()
    ):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '仍有前置依赖关联该 WBS，请先删除依赖',
        )


def resolve_wbs_for_project(project_id: str, wbs_id: Optional[str]) -> Optional[ProjectWbs]:
    if not wbs_id:
        return None
    row = ProjectWbs.objects.filter(
        id=wbs_id, project_id=project_id, is_deleted=False
    ).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'WBS 不存在或不属于本项目')
    return row


def serialize_flat(rows) -> List[dict[str, Any]]:
    return [_node_dict(r) for r in rows]


def _successor_map(project_id: str) -> dict[str, list[str]]:
    """predecessor_id -> [successor_id, ...]"""
    edges: dict[str, list[str]] = {}
    for d in ProjectWbsDependency.objects.filter(
        project_id=project_id, is_deleted=False
    ).only('predecessor_id', 'successor_id'):
        pid = str(d.predecessor_id)
        sid = str(d.successor_id)
        edges.setdefault(pid, []).append(sid)
    return edges


def would_create_cycle(project_id: str, predecessor_id: str, successor_id: str) -> bool:
    """若已存在从 successor 出发可达 predecessor，再加 pred→succ 即成环。"""
    if predecessor_id == successor_id:
        return True
    edges = _successor_map(project_id)
    # 临时加上新边再 DFS
    edges.setdefault(predecessor_id, []).append(successor_id)
    stack = [successor_id]
    seen = set()
    while stack:
        cur = stack.pop()
        if cur == predecessor_id:
            return True
        if cur in seen:
            continue
        seen.add(cur)
        stack.extend(edges.get(cur, []))
    return False


def assert_dependency_acyclic(project_id: str, predecessor_id: str, successor_id: str):
    if would_create_cycle(project_id, predecessor_id, successor_id):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '添加该依赖会形成环路，请检查前置关系',
        )


def create_wbs_dependency(
    *,
    project_id: str,
    predecessor_id: str,
    successor_id: str,
    lag_days: int = 0,
    remark: Optional[str] = None,
    operator=None,
) -> ProjectWbsDependency:
    pred = resolve_wbs_for_project(project_id, predecessor_id)
    succ = resolve_wbs_for_project(project_id, successor_id)
    if not pred or not succ:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '前置/后续 WBS 无效')
    if ProjectWbsDependency.objects.filter(
        predecessor=pred, successor=succ, is_deleted=False
    ).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该前置依赖已存在')
    assert_dependency_acyclic(project_id, str(pred.id), str(succ.id))
    row = ProjectWbsDependency(
        project_id=project_id,
        predecessor=pred,
        successor=succ,
        dep_type='FS',
        lag_days=lag_days or 0,
        remark=remark,
    )
    if operator is not None:
        row.sys_creator = operator
    row.save()
    return row


def serialize_dependencies(project_id: str) -> List[dict[str, Any]]:
    rows = (
        ProjectWbsDependency.objects.filter(project_id=project_id, is_deleted=False)
        .select_related('predecessor', 'successor')
        .order_by('sys_create_datetime')
    )
    return [
        {
            'id': str(d.id),
            'project_id': str(d.project_id),
            'predecessor_id': str(d.predecessor_id),
            'predecessor_code': d.predecessor.code if d.predecessor_id else None,
            'predecessor_name': d.predecessor.name if d.predecessor_id else None,
            'successor_id': str(d.successor_id),
            'successor_code': d.successor.code if d.successor_id else None,
            'successor_name': d.successor.name if d.successor_id else None,
            'dep_type': d.dep_type,
            'lag_days': d.lag_days,
            'remark': d.remark,
        }
        for d in rows
    ]
