#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""平台认证与租户建档服务（T1：登录 + Client 落库；开户 migrate 在 T3）。"""
import logging
import re
from typing import Optional, Tuple

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from common.fu_auth import create_token
from saas.models import Client, Domain, Plan, PlatformAuditLog, PlatformUser, Subscription

logger = logging.getLogger(__name__)

_SLUG_RE = re.compile(r'^[a-z0-9]([a-z0-9-]*[a-z0-9])?$')


class PlatformAuthService:
    @staticmethod
    def authenticate(username: str, password: str, ip_address: str = '') -> PlatformUser:
        try:
            user = PlatformUser.objects.get(username=username)
        except PlatformUser.DoesNotExist as exc:
            raise ValueError('用户名或密码错误') from exc

        if not user.is_active or user.status == 0:
            raise ValueError('账户已被禁用')
        if user.status == 2:
            raise ValueError('账户已被锁定')
        if not user.check_password(password):
            raise ValueError('用户名或密码错误')

        user.last_login = timezone.now()
        user.last_login_ip = ip_address or ''
        user.save(update_fields=['last_login', 'last_login_ip', 'updated_at'])
        return user

    @staticmethod
    def create_token_response(user: PlatformUser) -> Tuple[str, str, int]:
        jwt_data = {
            'id': str(user.pk),
            'username': user.username,
            'name': user.name,
            'kind': 'platform',
            'is_superuser': user.is_superuser,
        }
        return create_token(data=jwt_data)

    @staticmethod
    def write_audit(
        *,
        actor: Optional[PlatformUser],
        action: str,
        target_type: str = '',
        target_id: str = '',
        detail: Optional[dict] = None,
        ip: str = '',
    ) -> None:
        try:
            PlatformAuditLog.objects.create(
                actor_id=str(actor.pk) if actor else '',
                actor_username=actor.username if actor else '',
                action=action,
                target_type=target_type,
                target_id=target_id,
                detail=detail or {},
                ip=ip or '',
            )
        except Exception:
            # 审计失败不应阻断登录/开户主流程（缺表或短暂 DB 故障）
            logger.exception('write_audit failed action=%s', action)


class TenantProvisionService:
    """T1：仅在 public 建 Client/Domain/Subscription；schema migrate 留给 T3。"""

    @staticmethod
    def create_client_draft(
        *,
        data,
        actor: Optional[PlatformUser] = None,
        ip: str = '',
    ) -> Client:
        slug = (data.slug or '').strip().lower()
        if not _SLUG_RE.match(slug):
            raise HttpError(400, 'slug 仅允许小写字母、数字与连字符')
        if slug in {'admin', 'www', 'api', 'static', 'media', 'public'}:
            raise HttpError(400, 'slug 为保留字')

        if Client.objects.filter(slug=slug).exists():
            raise HttpError(400, 'slug 已存在')

        schema_name = Client.schema_name_for_slug(slug)
        if Client.objects.filter(schema_name=schema_name).exists():
            raise HttpError(400, 'schema_name 已存在')

        base_domain = getattr(settings, 'TENANT_BASE_DOMAIN', 'localhost')
        primary_domain = (data.primary_domain or f'{slug}.{base_domain}').strip().lower()
        if Domain.objects.filter(domain=primary_domain).exists():
            raise HttpError(400, f'域名已存在: {primary_domain}')

        plan = None
        if data.plan_code:
            try:
                plan = Plan.objects.get(code=data.plan_code, is_active=True)
            except Plan.DoesNotExist as exc:
                raise HttpError(400, f'套餐不存在或未上架: {data.plan_code}') from exc

        with transaction.atomic():
            client = Client(
                name=data.name.strip(),
                slug=slug,
                schema_name=schema_name,
                status='draft',
                contact_name=data.contact_name or '',
                contact_email=data.contact_email or '',
                contact_mobile=data.contact_mobile or '',
                remark=data.remark or '',
            )
            # 草稿阶段不自动建 schema，等 T3 开户任务
            client.auto_create_schema = False
            client.save()

            Domain.objects.create(
                domain=primary_domain,
                tenant=client,
                is_primary=True,
            )

            if plan:
                Subscription.objects.create(
                    client=client,
                    plan=plan,
                    status='trial',
                    start_at=timezone.now(),
                )

            PlatformAuthService.write_audit(
                actor=actor,
                action='client.create_draft',
                target_type='client',
                target_id=str(client.pk),
                detail={
                    'slug': slug,
                    'schema_name': schema_name,
                    'domain': primary_domain,
                    'plan_code': data.plan_code,
                    'admin_username': data.admin_username,
                },
                ip=ip,
            )

        return client

    @staticmethod
    def provision_client(
        *,
        client_id: str,
        admin_username: str = 'admin',
        admin_password: Optional[str] = None,
        admin_name: str = '管理员',
        admin_email: str = '',
        force: bool = False,
        actor: Optional[PlatformUser] = None,
        ip: str = '',
    ) -> Client:
        """
        T3：CREATE SCHEMA → migrate TENANT_APPS → 创建首管 → active。
        需要 MULTI_TENANT_ENABLED=true 且 PostgreSQL。
        """
        if not getattr(settings, 'MULTI_TENANT_ENABLED', False):
            raise HttpError(
                400,
                '请先设置 MULTI_TENANT_ENABLED=true（并使用 PostgreSQL）后再开户',
            )

        try:
            client = Client.objects.get(pk=client_id)
        except Client.DoesNotExist as exc:
            raise HttpError(404, '租户不存在') from exc

        if client.status == 'active' and not force:
            return client
        if client.status == 'provisioning' and not force:
            raise HttpError(409, '租户正在开通中，请稍后')
        if client.status == 'deleted':
            raise HttpError(400, '已删除租户不可开通')
        if client.status == 'failed' and not force:
            raise HttpError(400, '上次开通失败，请带 force=true 重试')

        password = admin_password or getattr(settings, 'DEFAULT_PASSWORD', '123456')
        client.status = 'provisioning'
        client.provision_error = ''
        client.save(update_fields=['status', 'provision_error', 'updated_at'])

        try:
            # 1) 建 schema（幂等）
            client.create_schema(check_if_exists=True, sync_schema=True)

            # 2) 首管账号（租户 schema）
            from django_tenants.utils import schema_context
            from core.user.user_model import User

            with schema_context(client.schema_name):
                from django.contrib.auth.hashers import make_password

                user, created = User.objects.get_or_create(
                    username=admin_username,
                    defaults={
                        'name': admin_name or admin_username,
                        'email': admin_email or '',
                        'password': make_password(password),
                        'is_superuser': True,
                        'is_active': True,
                        'user_status': 1,
                    },
                )
                if not created and force:
                    user.set_password(password)
                    user.is_superuser = True
                    user.is_active = True
                    user.user_status = 1
                    if admin_name:
                        user.name = admin_name
                    if admin_email:
                        user.email = admin_email
                    user.save()
                elif created:
                    # defaults 已写入密码；再确保标志位
                    user.is_superuser = True
                    user.is_active = True
                    user.user_status = 1
                    user.save(update_fields=['is_superuser', 'is_active', 'user_status'])

            # 2.5) 菜单 / 角色种子
            from saas.seed import seed_tenant_schema

            seed_summary = seed_tenant_schema(
                client.schema_name,
                admin_username=admin_username,
            )
            logger.info('tenant seed done: %s', seed_summary)

            # 3) 订阅生效
            Subscription.objects.filter(client=client, status='trial').update(
                status='active',
            )

            client.status = 'active'
            client.provision_error = ''
            client.save(update_fields=['status', 'provision_error', 'updated_at'])

            PlatformAuthService.write_audit(
                actor=actor,
                action='client.provision',
                target_type='client',
                target_id=str(client.pk),
                detail={
                    'schema_name': client.schema_name,
                    'admin_username': admin_username,
                    'admin_created': True,
                    'seed': seed_summary,
                },
                ip=ip,
            )
            return client
        except Exception as exc:
            logger.exception('provision failed for %s', client.schema_name)
            client.status = 'failed'
            client.provision_error = str(exc)[:2000]
            client.save(update_fields=['status', 'provision_error', 'updated_at'])
            PlatformAuthService.write_audit(
                actor=actor,
                action='client.provision_failed',
                target_type='client',
                target_id=str(client.pk),
                detail={'error': str(exc)[:500]},
                ip=ip,
            )
            raise HttpError(500, f'开通失败: {exc}') from exc

    @staticmethod
    def set_client_status(
        *,
        client_id: str,
        status: str,
        remark: str = '',
        actor: Optional[PlatformUser] = None,
        ip: str = '',
    ) -> Client:
        if status not in {'active', 'suspended'}:
            raise HttpError(400, 'status 仅支持 active / suspended')
        try:
            client = Client.objects.get(pk=client_id)
        except Client.DoesNotExist as exc:
            raise HttpError(404, '租户不存在') from exc
        if client.status in {'draft', 'provisioning', 'failed', 'deleted'}:
            raise HttpError(400, f'当前状态 {client.status} 不可切换为 {status}')

        old = client.status
        client.status = status
        if remark:
            client.remark = remark
            client.save(update_fields=['status', 'remark', 'updated_at'])
        else:
            client.save(update_fields=['status', 'updated_at'])

        PlatformAuthService.write_audit(
            actor=actor,
            action=f'client.status.{status}',
            target_type='client',
            target_id=str(client.pk),
            detail={'from': old, 'to': status},
            ip=ip,
        )
        return client


class PlatformTenantInsightsService:
    """跨租户只读汇总：平台管理员查看各租户业务体量。"""

    @staticmethod
    def _portal_url(domain: str) -> str:
        if not domain:
            return ''
        return f'https://{domain}'

    @classmethod
    def list_overview(cls) -> list[dict]:
        from django_tenants.utils import schema_context

        rows: list[dict] = []
        public_name = getattr(settings, 'PUBLIC_SCHEMA_NAME', 'public')
        clients = (
            Client.objects.exclude(status='deleted')
            .exclude(schema_name=public_name)
            .prefetch_related('domains')
            .order_by('-created_at')
        )
        for client in clients:
            primary = next(
                (d.domain for d in client.domains.all() if d.is_primary),
                None,
            )
            if not primary:
                primary = next((d.domain for d in client.domains.all()), '') or ''

            item = {
                'id': str(client.pk),
                'name': client.name,
                'slug': client.slug,
                'schema_name': client.schema_name,
                'status': client.status,
                'primary_domain': primary,
                'portal_url': cls._portal_url(primary),
                'user_count': 0,
                'account_count': 0,
                'lead_count': 0,
                'opportunity_count': 0,
                'group_chat_count': 0,
                'error': '',
                'created_at': (
                    client.created_at.strftime('%Y-%m-%d %H:%M:%S') if client.created_at else None
                ),
            }

            if client.status not in {'active', 'suspended', 'failed'}:
                # draft / provisioning：schema 可能尚未就绪
                rows.append(item)
                continue

            errors: list[str] = []
            try:
                with schema_context(client.schema_name):
                    from core.crm.crm_model import (
                        CrmAccountProfile,
                        CrmLead,
                        CrmOpportunity,
                        CrmWecomGroupChat,
                    )
                    from core.user.user_model import User

                    def _safe_count(label: str, qs) -> int:
                        try:
                            return qs.count()
                        except Exception as exc:  # noqa: BLE001
                            errors.append(f'{label}:{exc}')
                            return 0

                    item['user_count'] = _safe_count(
                        'user', User.objects.filter(is_deleted=False)
                    )
                    item['account_count'] = _safe_count(
                        'account', CrmAccountProfile.objects.filter(is_deleted=False)
                    )
                    item['lead_count'] = _safe_count(
                        'lead', CrmLead.objects.filter(is_deleted=False)
                    )
                    item['opportunity_count'] = _safe_count(
                        'opportunity', CrmOpportunity.objects.filter(is_deleted=False)
                    )
                    item['group_chat_count'] = _safe_count(
                        'group', CrmWecomGroupChat.objects.filter(is_deleted=False)
                    )
            except Exception as exc:  # noqa: BLE001 — 单租户失败不影响其它行
                logger.warning('tenant overview failed schema=%s: %s', client.schema_name, exc)
                errors.append(str(exc))

            if errors:
                item['error'] = '; '.join(errors)[:200]
            rows.append(item)
        return rows
