#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""AI API Schema。"""
from typing import Any, Dict, List, Optional

from ninja import Field, Schema


class AiAgentOut(Schema):
    key: str
    name: str
    description: str
    enabled: bool = True


class AiSessionCreateIn(Schema):
    agent_key: str = Field(..., description="purchase / crm / approval")
    business_type: Optional[str] = ""
    business_id: Optional[str] = ""
    title: Optional[str] = ""
    context: Optional[Dict[str, Any]] = None


class AiMessageOut(Schema):
    id: str
    role: str
    content: str
    structured: Dict[str, Any] = {}
    tool_traces: List[Dict[str, Any]] = []
    usage: Dict[str, Any] = {}
    created_at: Optional[str] = None


class AiSessionOut(Schema):
    id: str
    agent_key: str
    title: str
    business_type: str
    business_id: str
    business_number: str
    context: Dict[str, Any] = {}
    status: str
    messages: List[AiMessageOut] = []
    created_at: Optional[str] = None


class AiChatIn(Schema):
    content: str = Field(..., min_length=1, max_length=4000, description="用户问题")
    client_message_id: Optional[str] = None


class AiChatOut(Schema):
    session_id: str
    reply: AiMessageOut
    mode: str = Field("llm", description="llm / offline")
