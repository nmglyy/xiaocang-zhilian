# -*- coding: utf-8 -*-
"""ERP 单据归属字段辅助：经手人 / 部门快照回填。"""
from __future__ import annotations

import re
from typing import Any, Mapping, MutableMapping, Optional

_UUID_RE = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
    re.I,
)


def dept_id_from_handler(handler: Optional[str]) -> Optional[str]:
    if not handler or not _UUID_RE.match(str(handler)):
        return None
    try:
        from core.user.user_model import User

        user = User.objects.filter(id=handler).only('dept_id').first()
        if user and user.dept_id:
            return str(user.dept_id)
    except Exception:
        pass
    return None


def fill_dept_from_handler(values: Any) -> Any:
    """Pydantic model_validator(mode='before') 用：缺 dept_id 时从 handler 推断。"""
    if not isinstance(values, dict):
        return values
    dept_id = values.get('dept_id')
    if dept_id in ('', None):
        resolved = dept_id_from_handler(values.get('handler'))
        values['dept_id'] = resolved
    return values


def apply_owner_defaults(payload: MutableMapping[str, Any], user) -> MutableMapping[str, Any]:
    """
    创建单据时固化经手人/部门：
    - handler 空 → 当前用户
    - dept_id 空 → 经手人部门，再退回当前用户部门
    """
    if not user:
        return payload
    uid = str(getattr(user, 'id', '') or '')
    if not payload.get('handler') and uid:
        payload['handler'] = uid
    if not payload.get('dept_id'):
        resolved = dept_id_from_handler(payload.get('handler'))
        if not resolved:
            dept = getattr(user, 'dept_id', None)
            resolved = str(dept) if dept else None
        payload['dept_id'] = resolved
    return payload
