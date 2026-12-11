# -*- coding: utf-8 -*-
"""
期初建账锁定
"""
from django.db import models
from django.utils import timezone

from common.fu_model import RootModel


class OpeningLock(RootModel):
    """期初锁定（按范围一行）"""

    SCOPE_INVENTORY = 'inventory'
    SCOPE_PARTNER = 'partner'
    SCOPE_ACCOUNT = 'account'
    SCOPE_CHOICES = [
        (SCOPE_INVENTORY, '库存期初'),
        (SCOPE_PARTNER, '往来期初'),
        (SCOPE_ACCOUNT, '账户期初'),
    ]

    scope = models.CharField(max_length=32, unique=True, choices=SCOPE_CHOICES, verbose_name='锁定范围')
    is_locked = models.BooleanField(default=False, verbose_name='已锁定')
    locked_at = models.DateTimeField(null=True, blank=True, verbose_name='锁定时间')
    locked_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='锁定人')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_opening_lock'
        verbose_name = '期初锁定'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.scope}:{"LOCK" if self.is_locked else "OPEN"}'

    def lock(self, username: str = '', remark: str = ''):
        self.is_locked = True
        self.locked_at = timezone.now()
        self.locked_by = username or None
        if remark:
            self.remark = remark
        self.save(update_fields=['is_locked', 'locked_at', 'locked_by', 'remark', 'sys_update_datetime'])

    def unlock(self, remark: str = ''):
        self.is_locked = False
        self.locked_at = None
        self.locked_by = None
        if remark:
            self.remark = remark
        self.save(update_fields=['is_locked', 'locked_at', 'locked_by', 'remark', 'sys_update_datetime'])
