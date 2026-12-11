# -*- coding: utf-8 -*-
"""供应商门户鉴权：JWT + user_type=外部 + SupplierPortalUser 绑定。"""
from __future__ import annotations

import logging

from django.db import connection
from ninja.errors import HttpError
from ninja.security import HttpBearer

from application import settings
from common.auth.jwt_utils import verify_token
from env import IS_DEMO

logger = logging.getLogger(__name__)


class PortalBearerAuth(HttpBearer):
    """仅允许已绑定启用的供应商门户用户访问 /api/portal/*。"""

    def authenticate(self, request, token):
        try:
            payload = verify_token(token, token_type='access')
            if not payload:
                raise HttpError(401, '令牌无效或已过期')

            user_id = payload.get('id')
            if not user_id:
                raise HttpError(401, '令牌数据无效')

            if (payload.get('kind') or 'tenant') == 'platform':
                raise HttpError(403, '平台令牌不能访问供应商门户')

            if getattr(settings, 'MULTI_TENANT_ENABLED', False):
                from saas.tenant_context import assert_tenant_active_for_api

                assert_tenant_active_for_api(request)
                token_schema = payload.get('schema_name')
                current_schema = getattr(
                    getattr(request, 'tenant', None), 'schema_name', None
                ) or getattr(connection, 'schema_name', None)
                if token_schema and current_schema and token_schema != current_schema:
                    raise HttpError(403, '令牌与当前租户不匹配')

            from core.user.user_model import User
            from core.erp.portal_model import SupplierPortalUser

            try:
                user = User.objects.get(id=user_id)
            except User.DoesNotExist:
                raise HttpError(401, '用户不存在')

            if not user.is_active or user.user_status == 0:
                raise HttpError(403, '用户账户已被禁用')
            if user.user_type != 2:
                raise HttpError(403, '非供应商门户账号')

            binding = (
                SupplierPortalUser.objects.filter(user=user, is_deleted=False)
                .select_related('supplier')
                .first()
            )
            if not binding or not binding.is_active:
                raise HttpError(403, '门户账号未启用或未绑定供应商')
            if binding.supplier.is_deleted or not binding.supplier.is_active:
                raise HttpError(403, '绑定供应商不可用')

            if IS_DEMO and request.method != 'GET':
                raise HttpError(403, '演示环境不允许修改操作')

            request.portal_supplier_id = str(binding.supplier_id)
            request.portal_binding = binding
            return user
        except HttpError:
            raise
        except Exception as e:
            logger.error('门户认证失败: %s', e, exc_info=True)
            raise HttpError(401, '认证失败')
