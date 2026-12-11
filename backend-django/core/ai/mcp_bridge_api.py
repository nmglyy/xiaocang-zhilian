#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Read-only tool bridge for the public MCP gateway.

Runs inside the tenant selected by Host + JWT. The gateway is the only
intended caller and must send ``X-Mcp-Gateway-Key`` when configured.
"""
from __future__ import annotations

import inspect
import json
import logging
from typing import Any, Callable, Dict

from ninja import Router, Schema
from ninja.errors import HttpError

from application.settings import MCP_GATEWAY_KEY
from core.ai.tools.crm_tools import build_crm_tool_fns
from core.ai.tools.purchase_tools import build_purchase_tool_fns
from core.ai.tools.workflow_tools import build_approval_tool_fns

logger = logging.getLogger(__name__)
router = Router()


class McpInvokeIn(Schema):
    tool: str
    arguments: Dict[str, Any] = {}


def _tool_map() -> Dict[str, Callable]:
    fns = [
        *build_purchase_tool_fns(),
        *build_crm_tool_fns(),
        *build_approval_tool_fns(),
    ]
    return {fn.__name__: fn for fn in fns}


def _call(fn: Callable, arguments: Dict[str, Any]) -> str:
    params = inspect.signature(fn).parameters
    kwargs = {}
    for key, value in (arguments or {}).items():
        if key not in params:
            continue
        if value is None:
            continue
        kwargs[key] = value
    result = fn(**kwargs)
    if isinstance(result, str):
        return result
    return json.dumps(result, ensure_ascii=False, default=str)


@router.post("/mcp/invoke", summary="MCP 只读工具调用（网关专用）")
def mcp_invoke(request, data: McpInvokeIn):
    if MCP_GATEWAY_KEY:
        given = request.headers.get("X-Mcp-Gateway-Key", "")
        if given != MCP_GATEWAY_KEY:
            raise HttpError(403, "MCP 网关密钥无效")

    tools = _tool_map()
    fn = tools.get((data.tool or "").strip())
    if fn is None:
        raise HttpError(400, "未知工具")

    user = request.auth
    logger.info("mcp invoke tool=%s user=%s", data.tool, getattr(user, "id", ""))
    try:
        raw = _call(fn, data.arguments or {})
    except Exception as exc:
        logger.exception("mcp invoke failed tool=%s", data.tool)
        raise HttpError(500, f"工具执行失败: {exc}") from exc

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = {"found": True, "text": raw}
    return payload
