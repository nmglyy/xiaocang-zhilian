#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AI 助手 API。"""
from typing import List

from ninja import Router

from core.ai import ai_service
from core.ai.ai_schema import (
    AiAgentOut,
    AiChatIn,
    AiChatOut,
    AiSessionCreateIn,
    AiSessionOut,
)

router = Router()


@router.get("/ai/agents", response=List[AiAgentOut], summary="可用业务助手列表")
def list_ai_agents(request):
    return ai_service.list_agents_for_user(request.auth)


@router.post("/ai/sessions", response=AiSessionOut, summary="创建助手会话")
def create_ai_session(request, data: AiSessionCreateIn):
    session = ai_service.create_session(
        user=request.auth,
        agent_key=data.agent_key,
        business_type=data.business_type or "",
        business_id=data.business_id or "",
        title=data.title or "",
        context=data.context or {},
    )
    return ai_service.serialize_session(session)


@router.get("/ai/sessions/{session_id}", response=AiSessionOut, summary="获取助手会话")
def get_ai_session(request, session_id: str):
    session = ai_service.get_session_for_user(session_id, request.auth)
    return ai_service.serialize_session(session)


@router.post("/ai/sessions/{session_id}/messages", response=AiChatOut, summary="发送消息")
def post_ai_message(request, session_id: str, data: AiChatIn):
    session = ai_service.get_session_for_user(session_id, request.auth)
    return ai_service.chat(session, request.auth, data.content)
