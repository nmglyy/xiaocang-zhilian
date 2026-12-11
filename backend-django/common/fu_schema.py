#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Shared Ninja filter/response schemas."""

from ninja import Schema, FilterSchema, Field


class FuFilters(FilterSchema):
    creator_id: str = Field(None, alias="creator_id")
    curr_flag: bool = Field(None, alias="curr_flag")


class UserSchema(Schema):
    id: str = None
    name: str = None


def response_success(message='success', data=None, code=0, **extra):
    if data is None and not isinstance(message, str):
        data = message
        message = 'success'

    payload = {
        "code": code,
        "msg": message,
        "data": data if data is not None else message,
        # 保留 detail，兼容仍按旧结构读取成功响应的历史调用方
        "detail": data if data is not None else message,
    }
    payload.update(extra)
    return payload
