#!/usr/bin/env python
# -*- coding: utf-8 -*-
from typing import Any, Optional

from ninja import Field, Schema


class PlatformLoginIn(Schema):
    username: str = Field(..., description='平台用户名', min_length=1)
    password: str = Field(..., description='密码', min_length=6)


class PlatformLoginOut(Schema):
    id: str = Field(..., description='用户ID')
    accessToken: str = Field(..., description='访问令牌')
    refreshToken: str = Field(..., description='刷新令牌')
    expireTime: int = Field(..., description='过期时间戳')
    username: str = Field(..., description='用户名')
    realName: str = Field(..., description='显示名')
    kind: str = Field('platform', description='令牌类型')


class PlatformUserInfoOut(Schema):
    id: str
    username: str
    realName: str
    email: str = ''
    isSuperuser: bool = False
    kind: str = 'platform'


class PlanOut(Schema):
    id: str
    code: str
    name: str
    description: str = ''
    max_users: int
    max_storage_mb: int
    features: dict[str, Any] = Field(default_factory=dict)
    is_active: bool


class ClientOut(Schema):
    id: str
    name: str
    slug: str
    schema_name: str
    status: str
    contact_name: str = ''
    contact_email: str = ''
    contact_mobile: str = ''
    remark: str = ''
    created_at: Optional[str] = None


class TenantOverviewOut(Schema):
    """平台侧跨租户数据概览（只读汇总，不混库写）。"""

    id: str
    name: str
    slug: str
    schema_name: str
    status: str
    primary_domain: str = ''
    portal_url: str = ''
    user_count: int = 0
    account_count: int = 0
    lead_count: int = 0
    opportunity_count: int = 0
    group_chat_count: int = 0
    error: str = ''
    created_at: Optional[str] = None


class ClientCreateIn(Schema):
    name: str = Field(..., min_length=1, max_length=128)
    slug: str = Field(..., min_length=2, max_length=63, pattern=r'^[a-z0-9]([a-z0-9-]*[a-z0-9])?$')
    plan_code: Optional[str] = Field(None, description='套餐编码，可选')
    contact_name: str = ''
    contact_email: str = ''
    contact_mobile: str = ''
    remark: str = ''
    primary_domain: Optional[str] = Field(
        None,
        description='主域名；缺省则用 {slug}.{TENANT_BASE_DOMAIN}',
    )
    admin_username: str = Field('admin', description='租户首管用户名（开户任务使用）')
    admin_password: Optional[str] = Field(None, description='租户首管密码；缺省用 DEFAULT_PASSWORD')
    admin_email: str = ''


class TenantProvisionIn(Schema):
    admin_username: str = Field('admin', description='租户首管用户名')
    admin_password: Optional[str] = Field(None, description='缺省 DEFAULT_PASSWORD')
    admin_name: str = Field('管理员', description='首管显示名')
    admin_email: str = ''
    force: bool = Field(False, description='failed 状态是否强制重试')
    async_mode: bool = Field(
        True,
        description='true=Celery 异步开户（返回 provisioning）；false=同步开户',
    )


class ProvisionAcceptedOut(Schema):
    id: str
    slug: str
    schema_name: str
    status: str
    async_mode: bool = True
    task_id: Optional[str] = None
    message: str = ''


class TenantStatusIn(Schema):
    status: str = Field(..., description='active | suspended')
    remark: str = ''


class DemoLeadIn(Schema):
    name: str = Field(..., min_length=1, max_length=64)
    company: str = Field(..., min_length=1, max_length=128)
    phone: str = Field(..., min_length=6, max_length=20)
    mode: str = Field('saas', description='saas | oem | private')
    note: str = ''


class DemoLeadOut(Schema):
    id: str
    name: str
    company: str
    phone: str
    mode: str
    note: str = ''
    source: str = 'portal'
    status: str = 'new'
    created_at: Optional[str] = None
