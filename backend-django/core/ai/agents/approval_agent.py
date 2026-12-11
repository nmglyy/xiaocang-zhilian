#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""审批辅助助手（Agno 3.x）。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional


def _load_system_prompt(business_type: str = "", business_id: str = "", business_number: str = "") -> str:
    path = Path(__file__).resolve().parent.parent / "prompts" / "approval_system.md"
    text = path.read_text(encoding="utf-8") if path.exists() else "你是审批辅助助手。"
    extra = []
    if business_type:
        extra.append(f"当前业务类型：{business_type}")
    if business_id:
        extra.append(f"当前业务 ID：{business_id}")
    if business_number:
        extra.append(f"当前业务编号：{business_number}")
    if extra:
        text = text.rstrip() + "\n- " + "\n- ".join(extra)
    return text


def _resolve_model():
    api_key = (os.environ.get("AI_API_KEY") or os.environ.get("OPENAI_API_KEY") or "").strip()
    if not api_key:
        return None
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
    if ":" in model_id:
        return model_id
    if provider in {"openai", "openai_compatible"}:
        return f"openai:{model_id}"
    return f"{provider}:{model_id}"


def run_approval_agent(
    *,
    question: str,
    ticket_id: str = "",
    business_type: str = "",
    business_id: str = "",
    business_number: str = "",
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    from core.ai.tools.workflow_tools import build_approval_tool_fns, run_offline_approval_analysis

    offline_kwargs = dict(
        question=question,
        ticket_id=ticket_id,
        business_type=business_type,
        business_id=business_id,
        business_number=business_number,
    )
    model = _resolve_model()
    if model is None:
        return run_offline_approval_analysis(**offline_kwargs)

    try:
        from agno.agent import Agent
    except Exception as exc:
        result = run_offline_approval_analysis(**offline_kwargs)
        result["content"] = f"（Agno 不可用：{exc}，已切换离线模式）\n\n" + result["content"]
        return result

    tools = build_approval_tool_fns(
        ticket_id=ticket_id,
        business_type=business_type,
        business_id=business_id,
        business_number=business_number,
    )
    agent = Agent(
        name="审批辅助助手",
        model=model,
        tools=tools,
        instructions=[_load_system_prompt(business_type, business_id, business_number)],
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
        offline = run_offline_approval_analysis(**offline_kwargs)
        structured = offline.get("structured") or {}
        usage = {}
        metrics = getattr(response, "metrics", None)
        if metrics:
            usage = {
                "prompt_tokens": getattr(metrics, "input_tokens", 0) or 0,
                "completion_tokens": getattr(metrics, "output_tokens", 0) or 0,
            }
        return {
            "content": content,
            "structured": structured,
            "tool_traces": offline.get("tool_traces") or [],
            "usage": usage,
            "mode": "llm",
        }
    except Exception as exc:
        result = run_offline_approval_analysis(**offline_kwargs)
        result["content"] = f"（大模型调用失败：{exc}，已切换离线分析）\n\n" + result["content"]
        result["mode"] = "offline"
        return result
