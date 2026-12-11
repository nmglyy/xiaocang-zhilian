#!/usr/bin/env python
# -*- coding: utf-8 -*-

import logging

from ninja import Router
from ninja.errors import HttpError

from common.utils.request_util import get_request_ip
from core.user.user_model import User

from .api_common import success
from .pos_auth_schema import PosLoginIn, PosLoginOut, PosLogoutOut, PosPermissionCodesOut, PosUserInfoOut
from .pos_auth_service import PosAuthService

logger = logging.getLogger(__name__)

router = Router()


@router.post("/login", response=PosLoginOut, auth=None, summary="POS 登录")
def login(request, data: PosLoginIn):
    ip_address = get_request_ip(request)
    user_agent = request.META.get("HTTP_USER_AGENT", "")

    username, mobile = PosAuthService.resolve_login_identity(
        username=data.username,
        mobile=data.mobile,
        account=data.account,
    )
    if not username and not mobile:
        raise HttpError(status_code=400, message="请输入账号或手机号")

    try:
        user, access_token, refresh_token, expire_time = PosAuthService.login(
            username=data.username,
            mobile=data.mobile,
            account=data.account,
            password=data.password,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return success(
            {
                "id": str(user.pk),
                "accessToken": access_token,
                "username": user.username,
                "realName": user.name,
                "refreshToken": refresh_token,
                "expireTime": expire_time,
            }
        )
    except ValueError as e:
        error_msg = str(e)
        if "频繁" in error_msg:
            raise HttpError(status_code=429, message=error_msg)
        if "禁用" in error_msg or "锁定" in error_msg:
            raise HttpError(status_code=403, message=error_msg)
        raise HttpError(status_code=401, message=error_msg)


@router.post("/refresh_token", response=PosLoginOut, auth=None, summary="POS 刷新访问令牌")
def refresh_token(request):
    try:
        user, access_token, refresh_token, access_token_expire = PosAuthService.refresh_token(request)
        return success(
            {
                "id": str(user.pk),
                "accessToken": access_token,
                "username": user.username,
                "realName": user.name,
                "refreshToken": refresh_token,
                "expireTime": access_token_expire,
            }
        )
    except ValueError as e:
        error_msg = str(e)
        if "频繁" in error_msg:
            raise HttpError(message=error_msg, status_code=429)
        if "禁用" in error_msg:
            raise HttpError(message=error_msg, status_code=403)
        raise HttpError(message=error_msg, status_code=401)
    except Exception as e:
        logger.error(f"POS refresh token error: {str(e)}", exc_info=True)
        raise HttpError(message="内部服务器错误", status_code=500)


@router.get("/logout", response=PosLogoutOut, summary="POS 退出登录")
def logout(request):
    PosAuthService.logout(request)
    return success({"success": True}, "退出成功")


@router.get("/userinfo", response=PosUserInfoOut, summary="获取 POS 当前用户信息")
def get_userinfo(request):
    user_info = request.auth
    if not user_info:
        raise HttpError(message="未授权", status_code=401)

    user = PosAuthService.get_current_user(user_info.id)
    return success(
        {
            "id": str(user.pk),
            "username": user.username,
            "realName": user.name,
            "avatar": user.avatar,
        }
    )


@router.get("/permCode", response=PosPermissionCodesOut, summary="获取 POS 用户权限码")
def get_permission_codes(request):
    user_info = request.auth
    if not user_info:
        raise HttpError(message="未授权", status_code=401)

    try:
        return success(PosAuthService.get_permission_codes(user_info.id))
    except User.DoesNotExist:
        raise HttpError(message="用户不存在", status_code=404)
