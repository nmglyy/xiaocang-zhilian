#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""系统配置项（按分组存储的 KV）"""
from django.db import models

from common.fu_model import RootModel


class SystemConfigItem(RootModel):
    """系统配置项"""

    group = models.CharField(max_length=64, db_index=True, help_text="配置分组")
    key = models.CharField(max_length=128, db_index=True, help_text="配置键")
    value = models.TextField(null=True, blank=True, help_text="配置值")
    is_secret = models.BooleanField(default=False, help_text="是否敏感字段")

    class Meta:
        db_table = "system_config_item"
        unique_together = [("group", "key")]
        ordering = ["group", "key"]
        verbose_name = "系统配置项"
        verbose_name_plural = verbose_name

    def __str__(self):
        return f"{self.group}.{self.key}"
