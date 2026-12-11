# -*- coding: utf-8 -*-
"""S106：WorkBuddy 应用授权 —— 数据模型。

参照北森 WorkBuddy 的应用接入模式：
- 应用（ConnectedApp）= 应用商店里的一项，声明它能读取什么（scopes）；
- 授权（AppGrant）= 用户对某应用的一次授权，撤销后应用立即失能。

与供应商门户（S69，user_type=2 子账号）不同：应用授权**不建子账号**，
token 直接代表「应用以某用户身份、按授权范围读数据」——
范围由 scopes 钉死，且撤销即时生效，不需要另管一套账号密码。
"""
from django.db import models

from core.erp.base_model import RootModel


class ConnectedApp(RootModel):
    """可接入 ERP 的应用（如「AI·HR 专家」）。"""

    code = models.CharField(max_length=64, unique=True, verbose_name='应用编码')
    name = models.CharField(max_length=128, verbose_name='应用名称')
    description = models.CharField(
        max_length=512, blank=True, default='', verbose_name='应用描述'
    )
    icon = models.CharField(
        max_length=128, blank=True, default='', verbose_name='图标（lucide 名）'
    )
    # 应用**申请**的范围全集；用户实际授予的只能是其子集
    scopes = models.JSONField(default=list, verbose_name='申请权限范围')
    is_enabled = models.BooleanField(default=True, verbose_name='是否开放接入')

    class Meta:
        db_table = 'erp_connected_app'
        ordering = ('code',)
        verbose_name = '接入应用'
        verbose_name_plural = verbose_name


class AppGrant(RootModel):
    """用户对应用的授权。一个用户对一个应用只有一条（重复授权=续期）。

    每次请求都要回查 status='active'——撤销不用等 token 过期。
    """

    STATUS_CHOICES = [
        ('active', '授权中'),
        ('revoked', '已撤销'),
    ]

    app = models.ForeignKey(
        ConnectedApp,
        on_delete=models.CASCADE,
        related_name='grants',
        verbose_name='应用',
    )
    user = models.ForeignKey(
        'core.User',
        on_delete=models.CASCADE,
        related_name='app_grants',
        verbose_name='授权用户',
    )
    # 实际授予范围 ⊆ app.scopes；token 里也带一份，请求时校验
    scopes = models.JSONField(default=list, verbose_name='授予范围')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='active', verbose_name='状态'
    )
    last_auth_at = models.DateTimeField(null=True, blank=True, verbose_name='最近授权时间')
    # S108 令牌轮换：续期时 +1，payload 里的 ver 与之不匹配的旧 token 立即失效——
    # 续期不是「新旧并存到旧 token 过期」，而是直接换锁
    token_version = models.IntegerField(default=0, verbose_name='令牌版本')
    revoked_at = models.DateTimeField(null=True, blank=True, verbose_name='撤销时间')
    revoke_reason = models.CharField(
        max_length=256, blank=True, default='', verbose_name='撤销原因'
    )

    class Meta:
        db_table = 'erp_app_grant'
        ordering = ('-sys_create_datetime',)
        constraints = [
            models.UniqueConstraint(
                fields=['app', 'user'], name='uniq_erp_app_grant_user'
            ),
        ]
        verbose_name = '应用授权'
        verbose_name_plural = verbose_name
