#!/usr/bin/env python
# -*- coding: utf-8 -*-

from ninja import Router

from .api_common import current_user_id, success
from .pos_schema import PosEmptyDataSchema, PosMessageListResponseSchema

router = Router()


@router.get("/message/list", response=PosMessageListResponseSchema, summary="POS 消息列表")
def get_message_list(request):
    current_user_id(request)
    return success([])


@router.post("/message/read", response=dict, summary="POS 消息已读")
def mark_message_read(request, data: dict):
    current_user_id(request)
    return success({}, "操作成功")
