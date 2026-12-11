#!/usr/bin/env python
# -*- coding: utf-8 -*-
from django.core.management.base import BaseCommand

from saas.models import Plan, PlatformUser


class Command(BaseCommand):
    help = '初始化平台超级管理员与默认套餐（idempotent）'

    def add_arguments(self, parser):
        parser.add_argument('--username', default='platformadmin')
        parser.add_argument('--password', default='123456')
        parser.add_argument('--name', default='平台管理员')

    def handle(self, *args, **options):
        username = options['username']
        password = options['password']
        name = options['name']

        user, created = PlatformUser.objects.get_or_create(
            username=username,
            defaults={
                'name': name,
                'is_superuser': True,
                'is_active': True,
                'status': 1,
            },
        )
        if created:
            user.set_password(password)
            user.save(update_fields=['password', 'updated_at'])
            self.stdout.write(self.style.SUCCESS(f'已创建平台管理员: {username}'))
        else:
            self.stdout.write(f'平台管理员已存在: {username}')

        plan_defs = [
            (
                'free',
                '免费版',
                5,
                512,
                0,
                {
                    'max_account_books': 1,
                    'invoice': True,
                    'inventory_sync': True,
                    'fixed_asset': False,
                    'tax_estimate': False,
                },
            ),
            (
                'standard',
                '标准版',
                50,
                5120,
                10,
                {
                    'max_account_books': 3,
                    'invoice': True,
                    'inventory_sync': True,
                    'fixed_asset': True,
                    'tax_estimate': True,
                },
            ),
            (
                'enterprise',
                '企业版',
                500,
                51200,
                20,
                {
                    'max_account_books': 10,
                    'invoice': True,
                    'inventory_sync': True,
                    'fixed_asset': True,
                    'tax_estimate': True,
                },
            ),
        ]
        for code, plan_name, max_users, max_storage, sort, features in plan_defs:
            plan, p_created = Plan.objects.get_or_create(
                code=code,
                defaults={
                    'name': plan_name,
                    'max_users': max_users,
                    'max_storage_mb': max_storage,
                    'features': features,
                    'is_active': True,
                    'sort': sort,
                },
            )
            if p_created:
                self.stdout.write(self.style.SUCCESS(f'已创建套餐: {code}'))
            else:
                # 幂等补齐财务 features 缺省键，不覆盖已有自定义
                merged = dict(features)
                merged.update(plan.features or {})
                if merged != (plan.features or {}):
                    plan.features = merged
                    plan.save(update_fields=['features', 'updated_at'])
                    self.stdout.write(self.style.SUCCESS(f'已更新套餐 features: {code}'))
                else:
                    self.stdout.write(f'套餐已存在: {code}')
