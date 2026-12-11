# -*- coding: utf-8 -*-
"""单据归属：经手人 / 部门快照回填。"""
from __future__ import annotations

import re
from typing import Optional

_UUID_RE = re.compile(
    r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
    re.I,
)


def dept_id_from_handler(handler: Optional[str]) -> Optional[str]:
    """经手人是用户 ID 时，取其所属部门。"""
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


def fill_ownership(
    values: dict,
    *,
    default_handler: Optional[str] = None,
) -> dict:
    """
    写入/校验前补齐 handler / dept_id。
    - handler 为空时用 default_handler（通常是当前登录用户）
    - dept_id 为空时从 handler 所属部门回填
    """
    if not isinstance(values, dict):
        return values
    handler = values.get('handler')
    if handler in ('', None) and default_handler:
        values['handler'] = str(default_handler)
        handler = values['handler']
    dept_id = values.get('dept_id')
    if dept_id in ('', None):
        resolved = dept_id_from_handler(handler)
        values['dept_id'] = resolved
    return values
