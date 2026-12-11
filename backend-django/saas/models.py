#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
SaaS / public schema models

- Client / Domain: django-tenants 标准租户与域名
- PlatformUser: 平台管理员（与租户 core.User 分离）
- Plan / Subscription: 套餐与订阅
- PlatformAuditLog: 开户/停用等审计
"""
import uuid

from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django_tenants.models import DomainMixin, TenantMixin


class Client(TenantMixin):
    """租户（一个 schema 对应一个 Client）。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('provisioning', '开通中'),
        ('active', '正常'),
        ('suspended', '停用'),
        ('failed', '开通失败'),
        ('deleted', '已删除'),
    ]

    id = models.CharField(
        primary_key=True,
        max_length=36,
        default=uuid.uuid4,
        editable=False,
        help_text='租户ID',
    )
    name = models.CharField(max_length=128, help_text='租户名称')
    slug = models.SlugField(
        max_length=63,
        unique=True,
        help_text='租户标识（用于子域名与 schema 名）',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='draft',
        db_index=True,
        help_text='租户状态',
    )
    contact_name = models.CharField(max_length=64, blank=True, default='', help_text='联系人')
    contact_email = models.EmailField(blank=True, default='', help_text='联系邮箱')
    contact_mobile = models.CharField(max_length=20, blank=True, default='', help_text='联系手机')
    remark = models.TextField(blank=True, default='', help_text='备注')
    provision_error = models.TextField(blank=True, default='', help_text='开通失败原因')
    created_at = models.DateTimeField(auto_now_add=True, help_text='创建时间')
    updated_at = models.DateTimeField(auto_now=True, help_text='更新时间')

    auto_create_schema = True
    auto_drop_schema = False

    class Meta:
        db_table = 'saas_client'
        verbose_name = '租户'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name}({self.schema_name})'

    @staticmethod
    def schema_name_for_slug(slug: str) -> str:
        return f'tenant_{slug}'.replace('-', '_')


class Domain(DomainMixin):
    """租户域名映射（如 acme.xxx.com）。"""

    class Meta:
        db_table = 'saas_domain'
        verbose_name = '租户域名'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.domain


class PlatformUser(models.Model):
    """平台管理员账号（仅 public，不进租户 schema）。"""

    STATUS_CHOICES = [
        (0, '禁用'),
        (1, '正常'),
        (2, '锁定'),
    ]

    id = models.CharField(
        primary_key=True,
        max_length=36,
        default=uuid.uuid4,
        editable=False,
        help_text='主键',
    )
    username = models.CharField(max_length=150, unique=True, db_index=True, help_text='用户名')
    password = models.CharField(max_length=128, help_text='密码（加密）')
    name = models.CharField(max_length=64, blank=True, default='', help_text='显示名')
    email = models.EmailField(blank=True, default='', help_text='邮箱')
    mobile = models.CharField(max_length=20, blank=True, default='', help_text='手机')
    is_superuser = models.BooleanField(default=False, help_text='平台超级管理员')
    is_active = models.BooleanField(default=True, help_text='是否启用')
    status = models.IntegerField(choices=STATUS_CHOICES, default=1, db_index=True, help_text='状态')
    last_login = models.DateTimeField(null=True, blank=True, help_text='最后登录')
    last_login_ip = models.CharField(max_length=64, blank=True, default='', help_text='最后登录IP')
    created_at = models.DateTimeField(auto_now_add=True, help_text='创建时间')
    updated_at = models.DateTimeField(auto_now=True, help_text='更新时间')

    class Meta:
        db_table = 'saas_platform_user'
        verbose_name = '平台用户'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.username

    def set_password(self, raw_password: str) -> None:
        self.password = make_password(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password(raw_password, self.password)


class Plan(models.Model):
    """套餐定义。"""

    id = models.CharField(
        primary_key=True,
        max_length=36,
        default=uuid.uuid4,
        editable=False,
    )
    code = models.CharField(max_length=64, unique=True, help_text='套餐编码')
    name = models.CharField(max_length=128, help_text='套餐名称')
    description = models.TextField(blank=True, default='', help_text='说明')
    max_users = models.IntegerField(default=10, help_text='最大用户数')
    max_storage_mb = models.IntegerField(default=1024, help_text='最大存储 MB')
    features = models.JSONField(default=dict, blank=True, help_text='功能开关 JSON')
    is_active = models.BooleanField(default=True, db_index=True, help_text='是否上架')
    sort = models.IntegerField(default=0, help_text='排序')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'saas_plan'
        verbose_name = '套餐'
        verbose_name_plural = verbose_name
        ordering = ['sort', 'code']

    def __str__(self):
        return f'{self.name}({self.code})'


class Subscription(models.Model):
    """租户订阅。"""

    STATUS_CHOICES = [
        ('trial', '试用'),
        ('active', '生效'),
        ('expired', '过期'),
        ('cancelled', '取消'),
    ]

    id = models.CharField(
        primary_key=True,
        max_length=36,
        default=uuid.uuid4,
        editable=False,
    )
    client = models.ForeignKey(
        Client,
        on_delete=models.CASCADE,
        related_name='subscriptions',
        db_constraint=False,
        help_text='租户',
    )
    plan = models.ForeignKey(
        Plan,
        on_delete=models.PROTECT,
        related_name='subscriptions',
        db_constraint=False,
        help_text='套餐',
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='trial',
        db_index=True,
    )
    start_at = models.DateTimeField(null=True, blank=True, help_text='开始时间')
    end_at = models.DateTimeField(null=True, blank=True, help_text='结束时间')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'saas_subscription'
        verbose_name = '订阅'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.client_id}:{self.plan_id}:{self.status}'


class PlatformAuditLog(models.Model):
    """平台操作审计。"""

    id = models.CharField(
        primary_key=True,
        max_length=36,
        default=uuid.uuid4,
        editable=False,
    )
    actor_id = models.CharField(max_length=36, blank=True, default='', db_index=True, help_text='操作人ID')
    actor_username = models.CharField(max_length=150, blank=True, default='', help_text='操作人用户名')
    action = models.CharField(max_length=64, db_index=True, help_text='动作')
    target_type = models.CharField(max_length=64, blank=True, default='', help_text='目标类型')
    target_id = models.CharField(max_length=64, blank=True, default='', help_text='目标ID')
    detail = models.JSONField(default=dict, blank=True, help_text='详情')
    ip = models.CharField(max_length=64, blank=True, default='', help_text='IP')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'saas_platform_audit_log'
        verbose_name = '平台审计'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']


class DemoLead(models.Model):
    """门户「预约演示」线索（public schema）。"""

    MODE_CHOICES = [
        ('saas', 'SaaS 订阅'),
        ('oem', 'OEM 白标'),
        ('private', '私有化部署'),
    ]
    STATUS_CHOICES = [
        ('new', '待处理'),
        ('contacted', '已联系'),
        ('closed', '已关闭'),
    ]

    id = models.CharField(
        primary_key=True,
        max_length=36,
        default=uuid.uuid4,
        editable=False,
    )
    name = models.CharField(max_length=64, help_text='联系人')
    company = models.CharField(max_length=128, help_text='公司')
    phone = models.CharField(max_length=20, db_index=True, help_text='手机')
    mode = models.CharField(
        max_length=20,
        choices=MODE_CHOICES,
        default='saas',
        db_index=True,
        help_text='需求类型',
    )
    note = models.TextField(blank=True, default='', help_text='补充说明')
    source = models.CharField(max_length=32, default='portal', help_text='来源')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='new',
        db_index=True,
    )
    ip = models.CharField(max_length=64, blank=True, default='', help_text='提交 IP')
    user_agent = models.CharField(max_length=255, blank=True, default='', help_text='UA')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'saas_demo_lead'
        verbose_name = '演示预约'
        verbose_name_plural = verbose_name
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.company}/{self.name}/{self.phone}'
