#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""采购异常助手（Agno 3.x）。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional


def _load_system_prompt(business_id: str = "", business_number: str = "") -> str:
    path = Path(__file__).resolve().parent.parent / "prompts" / "purchase_system.md"
    text = path.read_text(encoding="utf-8") if path.exists() else "你是采购业务助手。"
    extra = []
    if business_id:
        extra.append(f"当前上下文采购单 ID：{business_id}")
    if business_number:
        extra.append(f"当前上下文采购单号：{business_number}")
    if extra:
        text = text.rstrip() + "\n- " + "\n- ".join(extra)
    return text


def _resolve_model():
    """
    Agno 3：优先 model 字符串（openai:xxx）；
    自定义网关时用 OpenAIChat(base_url=...)。
    无密钥返回 None → 离线模式。
    """
    api_key = (os.environ.get("AI_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
    if not api_key:
        return None

    # 确保兼容网关场景下 openai SDK 能读到 key
    os.environ.setdefault("OPENAI_API_KEY", api_key)

    model_id = (os.environ.get("AI_MODEL") or "gpt-4o-mini").strip()
    base_url = (os.environ.get("AI_BASE_URL") or "").strip()
    provider = (os.environ.get("AI_PROVIDER") or "openai").strip().lower()

    if base_url:
        try:
            from agno.models.openai import OpenAIChat
        except Exception:
            return None
        return OpenAIChat(id=model_id, api_key=api_key, base_url=base_url)

    # Agno 3 推荐：provider:model_id
    if ":" in model_id:
        return model_id
    if provider in {"openai", "openai_compatible"}:
        return f"openai:{model_id}"
    return f"{provider}:{model_id}"


def run_purchase_agent(
    *,
    question: str,
    business_id: str = "",
    business_number: str = "",
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    运行采购助手。
    返回: {content, structured, tool_traces, usage, mode}
    """
    from core.ai.tools.purchase_tools import (
        build_purchase_tool_fns,
        run_offline_purchase_analysis,
    )

    model = _resolve_model()
    if model is None:
        return run_offline_purchase_analysis(
            question=question,
            default_order_id=business_id,
            default_number=business_number,
        )

    try:
        from agno.agent import Agent
    except Exception as exc:
        result = run_offline_purchase_analysis(
            question=question,
            default_order_id=business_id,
            default_number=business_number,
        )
        result["content"] = (
            f"（Agno 未安装或不可用：{exc}，已切换离线模式）\n\n" + result["content"]
        )
        return result

    tools = build_purchase_tool_fns(
        default_order_id=business_id,
        default_number=business_number,
    )
    instructions = [_load_system_prompt(business_id, business_number)]
    agent = Agent(
        name="采购异常助手",
        model=model,
        tools=tools,
        instructions=instructions,
        markdown=True,
    )

    prompt = question
    if history:
        recent = history[-6:]
        hist_text = "\n".join(f"{m.get('role')}: {m.get('content')}" for m in recent)
        prompt = f"历史对话：\n{hist_text}\n\n用户新问题：{question}"

    try:
        response = agent.run(prompt)
        content = getattr(response, "content", None) or str(response)
        usage = {}
        metrics = getattr(response, "metrics", None)
        if metrics:
            usage = {
                "prompt_tokens": getattr(metrics, "input_tokens", 0)
                or getattr(metrics, "prompt_tokens", 0)
                or 0,
                "completion_tokens": getattr(metrics, "output_tokens", 0)
                or getattr(metrics, "completion_tokens", 0)
                or 0,
            }
        return {
            "content": content,
            "structured": {},
            "tool_traces": [],
            "usage": usage,
            "mode": "llm",
        }
    except Exception as exc:
        result = run_offline_purchase_analysis(
            question=question,
            default_order_id=business_id,
            default_number=business_number,
        )
        result["content"] = f"（大模型调用失败：{exc}，已切换离线分析）\n\n" + result["content"]
        result["mode"] = "offline"
        return result
