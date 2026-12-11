#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""租户上下文：JWT claims、登录门禁、cache key 作用域。"""
from typing import Any, Optional

from django.conf import settings
from django.db import connection


def multi_tenant_enabled() -> bool:
    return bool(getattr(settings, 'MULTI_TENANT_ENABLED', False))


def current_schema_name() -> str:
    return getattr(connection, 'schema_name', None) or 'public'


def cache_scope() -> str:
    """登录失败计数 / token 黑名单等 Redis key 前缀。"""
    if multi_tenant_enabled():
        return current_schema_name()
    return 'default'


def get_request_tenant(request) -> Any:
    return getattr(request, 'tenant', None) if request is not None else None


def resolve_tenant_jwt_claims(request=None) -> dict:
    """租户 access/refresh JWT 附加字段。"""
    claims: dict = {'kind': 'tenant'}
    if not multi_tenant_enabled():
        return claims

    tenant = get_request_tenant(request)
    if tenant is not None and getattr(tenant, 'schema_name', None):
        public = getattr(settings, 'PUBLIC_SCHEMA_NAME', 'public')
        if tenant.schema_name != public:
            claims['tenant_id'] = str(tenant.pk)
            claims['schema_name'] = tenant.schema_name
            return claims

    schema = current_schema_name()
    if schema and schema != getattr(settings, 'PUBLIC_SCHEMA_NAME', 'public'):
        claims['schema_name'] = schema
    return claims


def assert_tenant_allows_login(request) -> None:
    """
    多租户开启时：必须在租户子域登录，且 Client.status=active。
    未开启时直接放行（兼容现网单库）。
    """
    if not multi_tenant_enabled():
        return

    tenant = get_request_tenant(request)
    public = getattr(settings, 'PUBLIC_SCHEMA_NAME', 'public')
    host = (
        (request.META.get('HTTP_HOST') or request.get_host() or '')
        .split(':')[0]
        .lower()
    )
    is_admin_host = host.startswith('admin.')

    if tenant is None:
        if is_admin_host:
            raise ValueError(
                '平台运营请打开 /platform/login，使用平台账号登录（不是租户登录页）'
            )
        raise ValueError('无法识别租户，请使用正确的子域名访问')

    if getattr(tenant, 'schema_name', None) == public:
        raise ValueError(
            '平台运营请打开 /platform/login 使用平台账号；业务后台请使用租户子域名（如 heyi.ld3.cc）'
        )

    status = getattr(tenant, 'status', None)
    if status != 'active':
        raise ValueError(f'租户当前不可登录（状态: {status}），请联系平台管理员')


def assert_tenant_active_for_api(request) -> None:
    """API 鉴权时：停用租户直接拒绝。"""
    if not multi_tenant_enabled():
        return
    tenant = get_request_tenant(request)
    if tenant is None:
        return
    public = getattr(settings, 'PUBLIC_SCHEMA_NAME', 'public')
    if getattr(tenant, 'schema_name', None) == public:
        return
    if getattr(tenant, 'status', None) != 'active':
        from ninja.errors import HttpError
        raise HttpError(403, '租户已停用或未开通')
