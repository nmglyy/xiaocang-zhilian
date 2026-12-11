# -*- coding: utf-8 -*-
"""S106：WorkBuddy 应用授权 —— API。

两组端点、两种鉴权：
- 管理端点（应用列表/授权/撤销/我的授权）→ 全局 BearerAuth（用户操作，
  「设置 → 应用管理」页面用）；
- 读取端点（/me/todo）→ AppBearerAuth（应用拿授权 token 调）。

授权模型语义（对照北森 WorkBuddy 的授权弹窗）：
「授权后，AI·HR 专家将能读取你的以下信息……可在 WorkBuddy 设置 →
应用管理 中随时撤销授权」—— scope 文案即弹窗里的「以下信息」清单。
"""
from typing import Optional

from ninja import Router, Schema

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.app_auth_bearer import AppBearerAuth
from core.erp.app_auth_model import AppGrant, ConnectedApp
from core.erp.app_auth_service import (
    APP_SCOPES,
    authorize_app,
    build_app_todo,
    renew_app_token,
    revoke_grant,
)

router = Router()


class AppOut(Schema):
    code: str
    name: str
    description: str = ''
    icon: str = ''
    scopes: list = []
    # 当前用户是否已授权（及授权详情），供应用管理页渲染
    granted: bool = False
    granted_scopes: Optional[list] = None
    grant_id: Optional[str] = None
    last_auth_at: Optional[str] = None


class AuthorizeIn(Schema):
    scopes: list


class GrantOut(Schema):
    id: str
    app_code: str
    app_name: str
    icon: str = ''
    scopes: list = []
    status: str
    last_auth_at: Optional[str] = None
    revoked_at: Optional[str] = None


def _fmt(dt):
    return dt.strftime('%Y-%m-%d %H:%M:%S') if dt else None


@router.get('/apps', response=list[AppOut], summary='可接入的应用列表（含我的授权状态）')
def list_apps(request):
    user_grants = {
        g.app_id: g
        for g in AppGrant.objects.filter(user=request.auth, is_deleted=False).select_related('app')
    }
    out = []
    for app in ConnectedApp.objects.filter(is_enabled=True, is_deleted=False):
        g = user_grants.get(app.id)
        out.append(
            {
                'code': app.code,
                'name': app.name,
                'description': app.description,
                'icon': app.icon,
                'scopes': app.scopes,
                'granted': bool(g and g.status == 'active'),
                'granted_scopes': g.scopes if g and g.status == 'active' else None,
                'grant_id': str(g.id) if g else None,
                'last_auth_at': _fmt(g.last_auth_at) if g else None,
            }
        )
    return out


@router.post('/apps/{code}/authorize', summary='授权应用（返回应用访问 token）')
def api_authorize_app(request, code: str, data: AuthorizeIn):
    result = authorize_app(request.auth, code, data.scopes)
    grant = result['grant']
    return {
        'grant_id': str(grant.id),
        'app_code': grant.app.code,
        'app_name': grant.app.name,
        'scopes': grant.scopes,
        'access_token': result['access_token'],
        'expires_at': result['expires_at'],
    }


@router.get('/grants', response=list[GrantOut], summary='我的应用授权列表')
def list_grants(request):
    rows = AppGrant.objects.filter(user=request.auth, is_deleted=False).select_related('app')
    return [
        {
            'id': str(g.id),
            'app_code': g.app.code,
            'app_name': g.app.name,
            'icon': g.app.icon,
            'scopes': g.scopes,
            'status': g.status,
            'last_auth_at': _fmt(g.last_auth_at),
            'revoked_at': _fmt(g.revoked_at),
        }
        for g in rows
    ]


@router.delete('/grants/{grant_id}', summary='撤销应用授权')
def api_revoke_grant(request, grant_id: str, reason: Optional[str] = None):
    grant = (
        AppGrant.objects.filter(id=grant_id, user=request.auth, is_deleted=False)
        .select_related('app')
        .first()
    )
    if not grant:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '授权记录不存在')
    revoke_grant(grant, request.auth, reason or '')
    return {'revoked': True, 'grant_id': str(grant.id)}


# ---------- 以下为应用 token 读取端点（AppBearerAuth） ----------


@router.get('/me/todo', auth=AppBearerAuth(), summary='应用读取授权用户的待办任务列表与详情')
def app_read_todo(request):
    grant = request.app_grant
    data = build_app_todo(grant)
    return {'app': grant.app.name, **data}


@router.post('/me/renew', auth=AppBearerAuth(), summary='应用续期令牌（旧令牌立即失效）')
def app_renew_token(request):
    """S108：应用在令牌到期前自助续期。轮换语义：返回新令牌的同时
    旧令牌立即失效——应用拿到新令牌后应立刻切换，不要两把轮流用。
    """
    result = renew_app_token(request.app_grant, operator=None)
    grant = result['grant']
    return {
        'grant_id': str(grant.id),
        'app_code': grant.app.code,
        'scopes': grant.scopes,
        'access_token': result['access_token'],
        'expires_at': result['expires_at'],
    }


@router.post('/grants/{grant_id}/renew', summary='重新获取授权令牌（应用管理页用，用户身份）')
def api_renew_grant_token(request, grant_id: str):
    """S108：解决「token 只在授权弹窗展示一次」的 UX 缺口——应用丢失令牌时
    用户在应用管理页直接补发，不必重新走一遍授权确认。
    轮换语义同 /me/renew：旧令牌立即失效。
    """
    grant = (
        AppGrant.objects.filter(id=grant_id, user=request.auth, is_deleted=False)
        .select_related('app')
        .first()
    )
    if not grant:
        raise_business_error(ErrorCode.ERP_INVALID_STATUS, '授权记录不存在')
    result = renew_app_token(grant, operator=request.auth)
    return {
        'grant_id': str(grant.id),
        'app_code': grant.app.code,
        'app_name': grant.app.name,
        'scopes': grant.scopes,
        'access_token': result['access_token'],
        'expires_at': result['expires_at'],
    }
