# -*- coding: utf-8 -*-
"""S108：应用 token 续期端点。

口径：续期 = **令牌轮换**——版本 +1，旧 token 立即失效，不是新旧并存到过期。
两个入口：
- `POST /api/appauth/me/renew`（AppBearerAuth）：应用自助续期；
- `POST /api/core/.../grants/{id}/renew`（用户身份）：应用管理页补发令牌，
  解决「token 只在授权弹窗展示一次，关掉就再也拿不到」的 UX 缺口。

测试沿用 S106 踩坑结论：
- Client 请求必须带租户域名 HTTP_HOST（django-tenants 按 Host 解析）；
- ALLOWED_HOSTS 须含测试域名；
- 请求结束中间件会把 search_path 重置回 public，finally 里恢复；
- 测试应用 code 与 0147 种子（ai-hr-expert）错开，避免撞唯一键。
"""
import jwt

from django.conf import settings
from django.db import connection
from django.test import Client, override_settings

from core.erp.app_auth_model import AppGrant, ConnectedApp
from core.erp.app_auth_service import authorize_app, revoke_grant
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


@override_settings(ALLOWED_HOSTS=['tenant.fast-test.com', 'testserver'])
class AppAuthRenewS108TestCase(TenantTestBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # 用户侧 API 过 assert_tenant_active_for_api（status 须 active），
        # TenantTestBase 建的租户默认 draft——本类内激活，退出恢复
        cls.tenant.status = 'active'
        cls.tenant.save(update_fields=['status'])

    @classmethod
    def tearDownClass(cls):
        cls.tenant.status = 'draft'
        cls.tenant.save(update_fields=['status'])
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        # is_superuser：用户侧续期端点走 BearerAuth 权限检查（ErpAppManager
        # 映射），测试不铺整套角色权限夹具，直接用超管旁路
        cls.user = User.objects.create(
            username='s108_user', password='secret', is_superuser=True
        )
        cls.app = ConnectedApp.objects.create(
            code='s108-test-app',
            name='续期测试应用',
            description='S108 测试应用',
            scopes=['todo:read'],
        )

    def setUp(self):
        AppGrant.objects.filter(user=self.user).delete()

    def _authorize(self):
        return authorize_app(self.user, 's108-test-app', ['todo:read'])

    def _user_token(self):
        from common.auth.jwt_utils import create_token

        # 多租户下用户 token 必须带租户声明（缺了会被鉴权拒：
        # 「令牌缺少租户信息」），TenantTestBase 的租户是 fast_test
        access, _, _ = create_token(
            {
                'id': str(self.user.id),
                'username': self.user.username,
                'kind': 'tenant',
                'schema_name': self.tenant.schema_name,
                'tenant_id': str(self.tenant.id),
            }
        )
        return access

    def _client_get(self, path, token):
        client = Client()
        try:
            return client.get(
                path,
                HTTP_AUTHORIZATION=f'Bearer {token}',
                HTTP_HOST='tenant.fast-test.com',
            )
        finally:
            connection.set_tenant(self.tenant)

    def _client_post(self, path, token):
        client = Client()
        try:
            return client.post(
                path,
                HTTP_AUTHORIZATION=f'Bearer {token}',
                HTTP_HOST='tenant.fast-test.com',
                content_type='application/json',
            )
        finally:
            connection.set_tenant(self.tenant)

    # ---------- 应用自助续期 ----------

    def test_renew_rotates_and_invalidates_old_token(self):
        old = self._authorize()
        self.assertEqual(
            self._client_get(
                '/api/appauth/me/todo', old['access_token']
            ).status_code,
            200,
        )

        resp = self._client_post('/api/appauth/me/renew', old['access_token'])
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertNotEqual(body['access_token'], old['access_token'])
        # 新 token 立即可用
        self.assertEqual(
            self._client_get(
                '/api/appauth/me/todo', body['access_token']
            ).status_code,
            200,
        )
        # 旧 token 立即失效——轮换不是并存。
        # 注意：resolve_app_grant 抛 BusinessException，项目渲染为 HTTP 400
        # （业务码 40100），只有 AppBearerAuth 的 ninja HttpError 才是真 401
        resp = self._client_get('/api/appauth/me/todo', old['access_token'])
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertIn('续期', resp.json().get('detail', ''))

    def test_renew_persists_version_bump(self):
        first = self._authorize()
        grant_id = first['grant'].id
        version_before = first['grant'].token_version
        second = self._client_post('/api/appauth/me/renew', first['access_token']).json()
        grant = AppGrant.objects.get(id=grant_id)
        self.assertEqual(grant.token_version, version_before + 1)
        self.assertIsNotNone(grant.last_auth_at)
        self.assertEqual(second['scopes'], ['todo:read'])

    def test_renew_rejected_after_revoke(self):
        first = self._authorize()
        revoke_grant(first['grant'], self.user, '测试撤销')
        resp = self._client_post('/api/appauth/me/renew', first['access_token'])
        self.assertEqual(resp.status_code, 400, resp.content)
        self.assertIn('撤销', resp.json().get('detail', ''))

    def test_authorize_does_not_rotate_version(self):
        """授权语义 = 再发一份同样授权：老 token 在过期前仍合法。"""
        first = self._authorize()
        second = self._authorize()
        self.assertEqual(first['grant'].token_version, second['grant'].token_version)
        self.assertEqual(
            self._client_get(
                '/api/appauth/me/todo', first['access_token']
            ).status_code,
            200,
        )

    # ---------- 应用管理页补发（用户身份） ----------

    def test_user_side_renew_reissues_token(self):
        first = self._authorize()
        grant_id = str(first['grant'].id)
        resp = self._client_post(
            f'/api/appauth/grants/{grant_id}/renew', self._user_token()
        )
        self.assertEqual(resp.status_code, 200, resp.content)
        body = resp.json()
        self.assertNotEqual(body['access_token'], first['access_token'])
        self.assertEqual(body['app_name'], '续期测试应用')
        # 补发后旧 token 同样立即失效（BusinessException → 400）
        self.assertEqual(
            self._client_get(
                '/api/appauth/me/todo', first['access_token']
            ).status_code,
            400,
        )

    def test_user_side_renew_rejects_other_users_grant(self):
        other = User.objects.create(username='s108_other', password='secret')
        first = authorize_app(other, 's108-test-app', ['todo:read'])
        resp = self._client_post(
            f"/api/appauth/grants/{first['grant'].id}/renew", self._user_token()
        )
        self.assertNotEqual(resp.status_code, 200)

    # ---------- 普通用户 token 不能用应用自助续期端点 ----------

    def test_user_token_cannot_call_app_renew(self):
        resp = self._client_post('/api/appauth/me/renew', self._user_token())
        self.assertEqual(resp.status_code, 401)

    # ---------- 兜底：手工构造 ver 不匹配的 token 也被拒 ----------

    def test_tampered_version_rejected(self):
        first = self._authorize()
        self._client_post('/api/appauth/me/renew', first['access_token'])
        # 用旧 payload 重签（ver 还是 0），模拟拿到旧令牌的攻击者
        stale_payload = {
            'kind': 'app',
            'grant_id': str(first['grant'].id),
            'app_code': 's108-test-app',
            'user_id': str(self.user.id),
            'scopes': ['todo:read'],
            'ver': 0,
            'type': 'access',
        }
        stale_token = jwt.encode(
            stale_payload, settings.JWT_ACCESS_SECRET_KEY,
            algorithm=settings.JWT_ALGORITHM,
        )
        self.assertEqual(
            self._client_get('/api/appauth/me/todo', stale_token).status_code,
            400,
        )
