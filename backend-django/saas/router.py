#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SaaS 平台 API：登录、当前用户、租户草稿、套餐列表。"""
import logging

from ninja import Router
from ninja.errors import HttpError

from common.utils.request_util import get_request_ip
from saas.models import Client, DemoLead, Plan, PlatformUser
from saas.schema import (
    ClientCreateIn,
    ClientOut,
    DemoLeadIn,
    DemoLeadOut,
    PlatformLoginIn,
    PlatformLoginOut,
    PlatformUserInfoOut,
    PlanOut,
    ProvisionAcceptedOut,
    TenantOverviewOut,
    TenantProvisionIn,
    TenantStatusIn,
)
from saas.service import (
    PlatformAuthService,
    PlatformTenantInsightsService,
    TenantProvisionService,
)

logger = logging.getLogger(__name__)

router = Router()


def _require_platform_user(request) -> PlatformUser:
    user = getattr(request, 'auth', None)
    if not isinstance(user, PlatformUser):
        raise HttpError(403, '需要平台管理员登录')
    return user


def _client_out(client: Client) -> ClientOut:
    created = client.created_at.strftime('%Y-%m-%d %H:%M:%S') if client.created_at else None
    return ClientOut(
        id=str(client.pk),
        name=client.name,
        slug=client.slug,
        schema_name=client.schema_name,
        status=client.status,
        contact_name=client.contact_name or '',
        contact_email=client.contact_email or '',
        contact_mobile=client.contact_mobile or '',
        remark=client.remark or '',
        created_at=created,
    )


@router.post('/auth/login', response=PlatformLoginOut, auth=None, summary='平台管理员登录')
def platform_login(request, data: PlatformLoginIn):
    ip_address = get_request_ip(request)
    try:
        user = PlatformAuthService.authenticate(data.username, data.password, ip_address)
        access_token, refresh_token, expire_time = PlatformAuthService.create_token_response(user)
        PlatformAuthService.write_audit(
            actor=user,
            action='platform.login',
            target_type='platform_user',
            target_id=str(user.pk),
            ip=ip_address,
        )
        return PlatformLoginOut(
            id=str(user.pk),
            accessToken=access_token,
            refreshToken=refresh_token,
            expireTime=expire_time,
            username=user.username,
            realName=user.name or user.username,
            kind='platform',
        )
    except ValueError as e:
        raise HttpError(401, str(e)) from e


@router.get('/auth/me', response=PlatformUserInfoOut, summary='当前平台用户')
def platform_me(request):
    user = _require_platform_user(request)
    return PlatformUserInfoOut(
        id=str(user.pk),
        username=user.username,
        realName=user.name or user.username,
        email=user.email or '',
        isSuperuser=user.is_superuser,
        kind='platform',
    )


@router.get('/plans', response=list[PlanOut], summary='套餐列表')
def list_plans(request):
    _require_platform_user(request)
    rows = Plan.objects.filter(is_active=True).order_by('sort', 'code')
    return [
        PlanOut(
            id=str(p.pk),
            code=p.code,
            name=p.name,
            description=p.description or '',
            max_users=p.max_users,
            max_storage_mb=p.max_storage_mb,
            features=p.features or {},
            is_active=p.is_active,
        )
        for p in rows
    ]


@router.get('/tenants', response=list[ClientOut], summary='租户列表')
def list_tenants(request):
    _require_platform_user(request)
    from django.conf import settings as dj_settings

    public_name = getattr(dj_settings, 'PUBLIC_SCHEMA_NAME', 'public')
    qs = (
        Client.objects.exclude(status='deleted')
        .exclude(schema_name=public_name)
        .order_by('-created_at')
    )
    return [_client_out(c) for c in qs]


@router.get(
    '/tenants/overview',
    response=list[TenantOverviewOut],
    summary='跨租户数据概览（用户/客户/线索/商机/客户群等只读汇总）',
)
def list_tenants_overview(request):
    _require_platform_user(request)
    return PlatformTenantInsightsService.list_overview()


@router.post('/tenants', response=ClientOut, summary='创建租户草稿（T1，不开 schema）')
def create_tenant(request, data: ClientCreateIn):
    actor = _require_platform_user(request)
    ip_address = get_request_ip(request)
    client = TenantProvisionService.create_client_draft(data=data, actor=actor, ip=ip_address)
    return _client_out(client)


@router.get('/tenants/{client_id}', response=ClientOut, summary='租户详情')
def get_tenant(request, client_id: str):
    _require_platform_user(request)
    try:
        client = Client.objects.get(pk=client_id)
    except Client.DoesNotExist as exc:
        raise HttpError(404, '租户不存在') from exc
    return _client_out(client)


@router.post(
    '/tenants/{client_id}/provision',
    response={200: ClientOut, 202: ProvisionAcceptedOut},
    summary='开通租户（默认异步：建 schema + migrate + 首管 + 菜单种子）',
)
def provision_tenant(request, client_id: str, data: TenantProvisionIn):
    actor = _require_platform_user(request)
    ip_address = get_request_ip(request)

    if data.async_mode:
        # 先置 provisioning，避免重复投递
        try:
            client = Client.objects.get(pk=client_id)
        except Client.DoesNotExist as exc:
            raise HttpError(404, '租户不存在') from exc
        if client.status == 'provisioning':
            raise HttpError(409, '租户正在开通中，请稍后')
        if client.status == 'active' and not data.force:
            return 200, _client_out(client)
        if client.status not in {'draft', 'failed', 'active'}:
            raise HttpError(400, f'当前状态 {client.status} 不可开通')

        client.status = 'provisioning'
        client.provision_error = ''
        client.save(update_fields=['status', 'provision_error', 'updated_at'])

        from saas.tasks import provision_tenant_task

        try:
            async_result = provision_tenant_task.delay(
                client_id=client_id,
                admin_username=data.admin_username,
                admin_password=data.admin_password,
                admin_name=data.admin_name,
                admin_email=data.admin_email,
                force=True,  # 任务承接已置为 provisioning 的 Client
                actor_id=str(actor.pk),
                ip=ip_address,
            )
        except Exception as exc:
            logger.warning('Celery 投递失败，回退同步开户: %s', exc)
            client = TenantProvisionService.provision_client(
                client_id=client_id,
                admin_username=data.admin_username,
                admin_password=data.admin_password,
                admin_name=data.admin_name,
                admin_email=data.admin_email,
                force=True,
                actor=actor,
                ip=ip_address,
            )
            return 200, _client_out(client)

        return 202, ProvisionAcceptedOut(
            id=str(client.pk),
            slug=client.slug,
            schema_name=client.schema_name,
            status=client.status,
            async_mode=True,
            task_id=str(async_result.id),
            message='已提交异步开户任务',
        )

    client = TenantProvisionService.provision_client(
        client_id=client_id,
        admin_username=data.admin_username,
        admin_password=data.admin_password,
        admin_name=data.admin_name,
        admin_email=data.admin_email,
        force=data.force,
        actor=actor,
        ip=ip_address,
    )
    return 200, _client_out(client)


@router.post(
    '/tenants/{client_id}/status',
    response=ClientOut,
    summary='启用/停用租户',
)
def set_tenant_status(request, client_id: str, data: TenantStatusIn):
    actor = _require_platform_user(request)
    ip_address = get_request_ip(request)
    client = TenantProvisionService.set_client_status(
        client_id=client_id,
        status=data.status,
        remark=data.remark,
        actor=actor,
        ip=ip_address,
    )
    return _client_out(client)


@router.post('/demo-leads', response=DemoLeadOut, auth=None, summary='门户预约演示（公开）')
def create_demo_lead(request, data: DemoLeadIn):
    """官网预约演示线索，无需登录。"""
    import re
    from datetime import timedelta

    from django.utils import timezone

    phone = (data.phone or '').strip()
    if not re.fullmatch(r'1\d{10}', phone):
        raise HttpError(400, '请输入有效的 11 位手机号')

    mode = (data.mode or 'saas').strip().lower()
    if mode not in {'saas', 'oem', 'private'}:
        raise HttpError(400, '需求类型无效')

    recent = DemoLead.objects.filter(
        phone=phone,
        created_at__gte=timezone.now() - timedelta(minutes=10),
    ).exists()
    if recent:
        raise HttpError(429, '您已提交过，请稍后再试或等待我们联系')

    lead = DemoLead.objects.create(
        name=data.name.strip(),
        company=data.company.strip(),
        phone=phone,
        mode=mode,
        note=(data.note or '').strip(),
        source='portal',
        ip=get_request_ip(request) or '',
        user_agent=(request.META.get('HTTP_USER_AGENT') or '')[:255],
    )
    logger.info('demo lead created: %s %s %s', lead.company, lead.name, lead.phone)
    return DemoLeadOut(
        id=str(lead.pk),
        name=lead.name,
        company=lead.company,
        phone=lead.phone,
        mode=lead.mode,
        note=lead.note or '',
        source=lead.source,
        status=lead.status,
        created_at=lead.created_at.strftime('%Y-%m-%d %H:%M:%S') if lead.created_at else None,
    )


@router.get('/demo-leads', response=list[DemoLeadOut], summary='演示预约列表')
def list_demo_leads(request):
    _require_platform_user(request)
    rows = DemoLead.objects.all()[:200]
    return [
        DemoLeadOut(
            id=str(r.pk),
            name=r.name,
            company=r.company,
            phone=r.phone,
            mode=r.mode,
            note=r.note or '',
            source=r.source,
            status=r.status,
            created_at=r.created_at.strftime('%Y-%m-%d %H:%M:%S') if r.created_at else None,
        )
        for r in rows
    ]
