#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import Optional

from ninja import Field, Schema


class PosLoginIn(Schema):
    username: Optional[str] = Field(None, description="用户名")
    mobile: Optional[str] = Field(None, description="手机号")
    account: Optional[str] = Field(None, description="POS账号")
    password: str = Field(..., description="密码", min_length=6)


class PosAuthPayloadSchema(Schema):
    id: str = Field(..., description="用户ID")
    accessToken: str = Field(..., description="访问令牌")
    refreshToken: str = Field(..., description="刷新令牌")
    expireTime: int = Field(..., description="过期时间戳")
    username: str = Field(..., description="用户名")
    realName: str = Field(..., description="真实姓名")


class PosLoginOut(Schema):
    code: int = Field(..., description="状态码")
    msg: str = Field(..., description="响应消息")
    data: PosAuthPayloadSchema = Field(..., description="登录结果")


class PosUserInfoPayloadSchema(Schema):
    id: str = Field(..., description="用户ID")
    username: str = Field(..., description="用户名")
    realName: str = Field(..., description="真实姓名")
    avatar: Optional[str] = Field(None, description="头像")


class PosUserInfoOut(Schema):
    code: int = Field(..., description="状态码")
    msg: str = Field(..., description="响应消息")
    data: PosUserInfoPayloadSchema = Field(..., description="当前用户信息")


class PosLogoutPayloadSchema(Schema):
    success: bool = Field(..., description="是否成功")


class PosLogoutOut(Schema):
    code: int = Field(..., description="状态码")
    msg: str = Field(..., description="响应消息")
    data: PosLogoutPayloadSchema = Field(..., description="退出结果")


class PosPermissionCodesOut(Schema):
    code: int = Field(..., description="状态码")
    msg: str = Field(..., description="响应消息")
    data: list[str] = Field(..., description="权限码列表")
