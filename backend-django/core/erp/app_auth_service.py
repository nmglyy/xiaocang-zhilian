# -*- coding: utf-8 -*-
"""S106：WorkBuddy 应用授权 —— 服务层。

三条安全底线：
1. **范围只能收窄不能放大**：授予 scopes ⊆ app.scopes，越界请求整单拒绝；
2. **撤销即时生效**：token 里带 grant_id，每次请求回查 grant 是否 active——
   token 不吊销也能用，靠的是授权记录，不是等它过期；
3. **应用 token 不等于用户 token**：payload 无 id/username 键，
   普通 BearerAuth 解析不出用户 → 业务 API 天然 401；
   AppBearerAuth 只放行 /api/appauth/*，双向隔离。

scope 注册表是唯一事实源：应用的申请清单、授权页展示文案、
读取端点的 scope 校验都从这一个 dict 出，不维护第二份。
"""
from __future__ import annotations

import logging
from calendar import timegm
from datetime import datetime, timedelta

import jwt
from django.utils import timezone

from application import settings
from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.app_auth_model import AppGrant, ConnectedApp

logger = logging.getLogger(__name__)

# 应用 token 有效期：授权可随时撤销，长有效期只是省去应用刷新的麻烦
APP_TOKEN_EXPIRE_HOURS = 24 * 30

APP_SCOPES = {
    'todo:read': '读取你的待办中心任务列表与详情（各域待办汇总、分组与明细）',
}


def _now():
    return datetime.utcnow()


def create_app_token(grant: AppGrant):
    """为授权签发应用 token。payload 故意不带 id/username（见模块 docstring）。

    S108 起 payload 带 ver（token_version）：续期会 +1，旧 token 立即失效。
    """
    expire = _now() + timedelta(hours=APP_TOKEN_EXPIRE_HOURS)
    payload = {
        'kind': 'app',
        'grant_id': str(grant.id),
        'app_code': grant.app.code,
        'user_id': str(grant.user_id),
        'scopes': grant.scopes,
        'ver': grant.token_version,
        'exp': expire,
        'iat': _now(),
        'type': 'access',
    }
    token = jwt.encode(payload, settings.JWT_ACCESS_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, timegm(expire.utctimetuple())


def resolve_app_grant(payload: dict) -> AppGrant:
    """由 token payload 回查有效授权。撤销/禁用即失效。"""
    grant = (
        AppGrant.objects.filter(id=payload.get('grant_id'), is_deleted=False)
        .select_related('app')
        .first()
    )
    if not grant or grant.status != 'active':
        raise_business_error(ErrorCode.COMMON_UNAUTHORIZED, '应用授权已撤销或不存在')
    if not grant.app.is_enabled or grant.app.is_deleted:
        raise_business_error(ErrorCode.COMMON_UNAUTHORIZED, '应用已下架或停用')
    if grant.scopes != payload.get('scopes'):
        # token 里的范围与库内不一致：范围被改过，旧 token 作废
        raise_business_error(ErrorCode.COMMON_UNAUTHORIZED, '授权范围已变更，请重新授权')
    if payload.get('ver') != grant.token_version:
        # S108：续期/轮换后旧 token 立即失效（不是等过期）
        raise_business_error(ErrorCode.COMMON_UNAUTHORIZED, '令牌已被续期替换，请使用新令牌')
    return grant


def assert_scope(grant_or_payload, scope: str):
    granted = (
        grant_or_payload.scopes
        if hasattr(grant_or_payload, 'scopes')
        else grant_or_payload.get('scopes', [])
    )
    if scope not in granted:
        raise_business_error(ErrorCode.COMMON_FORBIDDEN, f'应用未获授权: {scope}')


def authorize_app(user, app_code: str, scopes: list[str]):
    """授权（或续期）。范围非法直接拒绝，绝不静默裁剪——申请了没授权的
    范围说明客户端理解错了应用能力，应该报错而不是发一个更小的授权。
    """
    app = ConnectedApp.objects.filter(code=app_code, is_deleted=False).first()
    if not app or not app.is_enabled:
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, f'应用不存在或已下架: {app_code}')
    invalid = [s for s in scopes if s not in app.scopes]
    if invalid:
        raise_business_error(
            ErrorCode.ERP_INVALID_STATUS,
            f'应用未申请以下权限: {invalid}',
        )
    if not scopes:
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '授权范围不能为空')
    unknown = [s for s in scopes if s not in APP_SCOPES]
    if unknown:
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, f'未知权限: {unknown}')

    grant, _ = AppGrant.objects.update_or_create(
        app=app,
        user=user,
        defaults={'scopes': list(scopes), 'status': 'active', 'last_auth_at': timezone.now()},
    )
    token, exp = create_app_token(grant)
    return {'grant': grant, 'access_token': token, 'expires_at': exp}


def revoke_grant(grant: AppGrant, user, reason: str = '') -> AppGrant:
    """撤销。status 翻转 + 留痕；应用侧下一次请求即 401。"""
    if grant.status != 'active':
        return grant
    grant.status = 'revoked'
    grant.revoked_at = timezone.now()
    grant.revoke_reason = reason or ''
    grant.save(update_fields=['status', 'revoked_at', 'revoke_reason', 'sys_update_datetime'])
    logger.info('应用授权撤销: app=%s user=%s by=%s', grant.app.code, grant.user_id, user.id)
    return grant


def renew_app_token(grant: AppGrant, operator=None) -> dict:
    """S108：续期 = 令牌轮换。

    - 版本 +1：旧 token **立即**失效（与撤销即时生效同一哲学——
      「新旧并存到过期」意味着泄露的旧 token 在窗口期内还能用）；
    - 新 token 的 scopes 取**当前 grant.scopes**：范围被改过，续期
      自动拿到新范围，不需要重新走授权弹窗；
    - last_auth_at 顺延（续期即授权延续）；
    - 撤销状态不可续期——恢复授权请重新走 authorize_app。

    authorize（用户重新授权）不轮换版本：授权语义是「再给一份同样的
    授权」，应用拿着两个 token 都合法，直到各自过期。
    """
    grant = AppGrant.objects.select_for_update().filter(id=grant.id).first()
    if not grant or grant.status != 'active':
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '授权已撤销，请重新授权')
    grant.token_version = (grant.token_version or 0) + 1
    grant.last_auth_at = timezone.now()
    grant.save(update_fields=['token_version', 'last_auth_at', 'sys_update_datetime'])
    token, exp = create_app_token(grant)
    logger.info('应用令牌续期: app=%s user=%s ver=%s by=%s',
                grant.app.code, grant.user_id, grant.token_version,
                getattr(operator, 'id', 'app-self'))
    return {'grant': grant, 'access_token': token, 'expires_at': exp}


def build_app_todo(grant: AppGrant) -> dict:
    """todo:read 的读取实现。复用待办中心口径（S44），
    个人视角（按该用户菜单权限裁剪）——应用看到的就是这个用户能看到的。
    """
    assert_scope(grant, 'todo:read')
    from core.erp.todo_center_service import build_todo_center

    data = build_todo_center(user=grant.user)
    # 应用版瘦身：不给 threshold 等页面交互字段，只留任务本体
    return {
        'generated_at': data['generated_at'],
        'total_count': data['total_count'],
        'groups': data['groups'],
    }
