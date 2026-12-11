# -*- coding: utf-8 -*-
"""S110：凭证辅助核算维度有效性校验（审计 #36/#37 收口）。

审计 #36：手工凭证只校验「启用了辅助就必须填」，不校验填的 ID 是否真实
存在/启用/属于当前账套——可携带不存在、停用、其他账套的维度落账；
审计 #37：Excel 导入直接写 `import:<名称>`/`import:pending` 伪造 ID 绕过。

本服务是唯一校验入口：任何**非空** aux_*_id 都按「存在 + 未删除 + 状态
正常（项目还须属于当前账套）」校验，手工、业务自动、Excel 导入同一把尺。
AUX_DIM_EXEMPT_SOURCE_TYPES 的豁免语义是「不强制携带」（结转类凭证按科目
合计生成，天然没有部门/项目），不是「允许伪造」——带了假 ID 照样拦。

维度模型备忘：
- 客户 Client / 供应商 Supplier：is_active 开关 + RootModel.is_deleted；
- 部门 Dept.status 是 BooleanField（True=启用）；
- 员工 Employee.status：active/probation/left——离职(left)不再作为新分录维度；
- 项目 AccountingProject 按账套隔离（book 外键），必须属于当前账套且 is_enabled；
- 存货 aux_inventory_id 实际存 **Goods 存货档案 ID**（manufacture_service 等业务
  侧口径如此），Inventory 是仓×货的库存量记录、不是主数据。
"""
from __future__ import annotations

import uuid
from typing import Iterable

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.dept.dept_model import Dept
from core.erp.base_model import Client, Supplier
from core.erp.goods_model import Goods
from core.hr.employee_model import Employee
from core.erp.ledger_model import AccountingProject

# dim 前缀 → (展示名, 模型, 有效性过滤, 账套隔离字段或 None)
AUX_DIM_SPECS: dict[str, tuple] = {
    'aux_customer': ('客户', Client, {'is_active': True}, None),
    'aux_supplier': ('供应商', Supplier, {'is_active': True}, None),
    'aux_dept': ('部门', Dept, {'status': True}, None),
    'aux_employee': ('员工', Employee, {'status__in': ['active', 'probation']}, None),
    'aux_project': ('项目', AccountingProject, {'is_enabled': True}, 'book'),
    'aux_inventory': ('存货', Goods, {}, None),
}


def _entry_value(row, key: str):
    """分录行兼容 dict 与模型实例两种形态。"""
    if isinstance(row, dict):
        return row.get(key)
    return getattr(row, key, None)


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(str(value))
        return True
    except (ValueError, AttributeError, TypeError):
        return False


def validate_aux_dimensions(entries: Iterable, *, book) -> None:
    """校验分录里所有非空辅助维度 ID。无效直接整单拒绝（逐行定位）。

    与金额借贷校验同一层级：宁可整单打回，也不落脏维度进辅助余额。
    """
    entries = list(entries)
    problems: list[str] = []
    for dim, (label, model, filters, book_field) in AUX_DIM_SPECS.items():
        id_key = f'{dim}_id'
        hits: dict[str, list[int]] = {}
        for idx, row in enumerate(entries, start=1):
            value = _entry_value(row, id_key)
            if value in (None, ''):
                continue
            hits.setdefault(str(value), []).append(idx)
        if not hits:
            continue
        # 非 UUID 形态（如 import:xxx / import:pending）直接判无效，
        # 不进数据库查询——UUIDField 收到非法值会抛 ValidationError
        valid_uuids = [k for k in hits if _is_uuid(k)]
        for bad in (k for k in hits if not _is_uuid(k)):
            problems.append(
                f'第 {",".join(map(str, hits[bad]))} 行 {label} ID 非法: {bad}'
            )
        if not valid_uuids:
            continue
        qs = model.objects.filter(is_deleted=False, **filters)
        if book_field:
            qs = qs.filter(**{book_field: book})
        found = {str(x) for x in qs.filter(id__in=valid_uuids).values_list('id', flat=True)}
        for missing in (k for k in valid_uuids if k not in found):
            problems.append(
                f'第 {",".join(map(str, hits[missing]))} 行 {label} 不存在、已停用'
                + ('或不属于当前账套' if book_field else '')
                + f'（ID: {missing}）'
            )
    if problems:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '辅助核算维度无效，禁止落账: ' + '；'.join(problems[:6]),
        )
