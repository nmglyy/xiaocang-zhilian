#!/usr/bin/env python
# -*- coding: utf-8 -*-
from django.apps import AppConfig


class SaasConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'saas'
    verbose_name = 'SaaS 平台'
