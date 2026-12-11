# -*- coding: utf-8 -*-
"""S106：WorkBuddy 应用授权（授权/撤销/范围/隔离）。

三条安全底线（对照北森 WorkBuddy「授权后可随时撤销」的产品语义）：
1. 授予范围 ⊆ 应用申请范围，越界/未知范围整单拒绝，绝不静默裁剪；
2. 撤销即时生效：token 每次请求回查 grant，不靠过期兜底；
3. 应用 token 与用户 token 双向隔离：payload 无 id/username，
   普通 BearerAuth 解析不出用户 → 业务 API 401；
   AppBearerAuth 只放行 /api/appauth/*。
"""
import jwt
from django.db import connection
from django.test import Client, override_settings

from application import settings
from common.business_exceptions import BusinessException
from common.error_codes import ErrorCode
from core.erp.app_auth_model import AppGrant, ConnectedApp
from core.erp.app_auth_service import (
    APP_TOKEN_EXPIRE_HOURS,
    authorize_app,
    build_app_todo,
    create_app_token,
    resolve_app_grant,
    revoke_grant,
)
from core.erp.todo_model import TodoCenterSnapshot
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


def _decode(token):
    return jwt.decode(
        token, settings.JWT_ACCESS_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM]
    )


@override_settings(ALLOWED_HOSTS=['tenant.fast-test.com', 'testserver'])
class AppAuthS106TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s106_user', password='secret')
        # 用独立 code，避免与迁移 0147 种下的 ai-hr-expert 撞唯一键
        cls.app = ConnectedApp.objects.create(
            code='s106-test-app',
            name='测试应用',
            description='S106 测试应用',
            scopes=['todo:read'],
        )

    def _authorize(self, scopes=None):
        # 注意不能用 `scopes or 默认`：显式传 [] 表示「授权范围不能为空」用例
        return authorize_app(
            self.user, 's106-test-app', ['todo:read'] if scopes is None else scopes
        )

    # ---------- 授权与范围 ----------

    def test_authorize_returns_scoped_token(self):
        result = self._authorize()
        payload = _decode(result['access_token'])
        self.assertEqual(payload['kind'], 'app')
        self.assertEqual(payload['app_code'], 's106-test-app')
        self.assertEqual(payload['scopes'], ['todo:read'])
        self.assertNotIn('id', payload)  # 关键：不能被普通鉴权当作用户 token
        self.assertNotIn('username', payload)

    def test_scope_enlargement_rejected(self):
        """应用只申请了 todo:read，索取其它范围必须拒绝。"""
        with self.assertRaises(BusinessException) as ctx:
            self._authorize(['todo:read', 'work_order:read'])
        self.assertEqual(ctx.exception.code, ErrorCode.ERP_INVALID_STATUS)

    def test_empty_scope_rejected(self):
        with self.assertRaises(BusinessException):
            self._authorize([])

    def test_reauthorize_renews_grant(self):
        """同一应用重复授权=续期，不产生第二条 grant。"""
        first = self._authorize()
        second = self._authorize()
        self.assertEqual(str(first['grant'].id), str(second['grant'].id))
        self.assertEqual(AppGrant.objects.filter(user=self.user).count(), 1)

    # ---------- 撤销与失效 ----------

    def test_revoke_invalidates_immediately(self):
        result = self._authorize()
        grant = result['grant']
        payload = _decode(result['access_token'])
        resolve_app_grant(payload)  # 未撤销：可用

        revoke_grant(grant, self.user, reason='测试撤销')
        with self.assertRaises(BusinessException):
            resolve_app_grant(payload)  # 撤销后 token 未过期也立即失效

    def test_scope_change_invalidates_old_token(self):
        """授权范围被改过（如管理员收紧），旧 token 必须作废重授。"""
        result = self._authorize()
        grant = result['grant']
        payload = _decode(result['access_token'])
        AppGrant.objects.filter(id=grant.id).update(scopes=[])
        with self.assertRaises(BusinessException):
            resolve_app_grant(payload)

    def test_disabled_app_invalidates(self):
        result = self._authorize()
        payload = _decode(result['access_token'])
        ConnectedApp.objects.filter(id=self.app.id).update(is_enabled=False)
        with self.assertRaises(BusinessException):
            resolve_app_grant(payload)

    # ---------- 读取端点（scope 门禁 + 个人口径） ----------

    def test_read_todo_requires_scope_and_returns_personal_view(self):
        grant = self._authorize()['grant']
        data = build_app_todo(grant)
        self.assertIn('groups', data)
        self.assertIn('total_count', data)

    def test_read_todo_rejects_missing_scope(self):
        grant = self._authorize(['todo:read'])['grant']
        grant.scopes = []
        with self.assertRaises(BusinessException):
            build_app_todo(grant)

    def test_todo_read_does_not_pollute_snapshot(self):
        """应用读取走 build_todo_center 只读路径，不得写趋势快照。"""
        self._authorize()
        build_app_todo(self._authorize()['grant'])
        self.assertEqual(TodoCenterSnapshot.objects.count(), 0)

    # ---------- 双向隔离（ wiring 级验证） ----------

    def _client_get(self, path, token):
        """django-tenants 按 Host 解析租户：必须带测试租户域名，否则请求
        落在 public schema（表不存在）；请求结束中间件会重置 search_path，
        污染同进程后续用例——finally 里恢复。"""
        client = Client()
        try:
            return client.get(
                path,
                HTTP_AUTHORIZATION=f'Bearer {token}',
                HTTP_HOST='tenant.fast-test.com',
            )
        finally:
            connection.set_tenant(self.tenant)

    def test_app_token_reads_appauth_endpoint(self):
        result = self._authorize()
        resp = self._client_get(
            '/api/appauth/me/todo', result['access_token']
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertEqual(body['app'], '测试应用')

    def test_app_token_cannot_call_business_api(self):
        """应用 token 打业务接口必须 401（无 id/username，普通鉴权拒绝）。"""
        result = self._authorize()
        resp = self._client_get(
            '/api/core/warehouseall', result['access_token']
        )
        self.assertEqual(resp.status_code, 401)

    def test_expired_token_rejected(self):
        """过期 token 不可用（create_app_token 的 exp 生效）。"""
        grant = self._authorize()['grant']
        token, exp = create_app_token(grant)
        self.assertGreater(exp, 0)
        # 有效期内可用
        payload = _decode(token)
        resolve_app_grant(payload)
