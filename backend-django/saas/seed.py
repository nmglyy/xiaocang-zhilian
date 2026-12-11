#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
租户 schema 种子：
1) 从 db_init.json 导入菜单 + 权限（排除 user/dept/post/loginlog 等测试数据）
2) 再跑 ERP/CRM/工作流菜单幂等补齐
3) 按菜单映射补齐 API 权限（seed_menu_api_permissions）
4) 确保超级管理员角色，并把开户时创建的管理员挂上全部菜单
"""
from __future__ import annotations

import json
import logging
import tempfile
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.db import transaction

logger = logging.getLogger(__name__)

_SEED_COMMANDS = (
    'ensure_purchase_order_dept',
    'seed_erp_menus',
    'seed_crm_menus',
    'seed_workflow_menus',
    'seed_system_config_menus',
    'seed_menu_api_permissions',
)

# 仅系统基线；不含测试用户/部门/岗位/登录日志
_DB_INIT_MODELS = frozenset({'core.menu', 'core.permission'})


def _db_init_path() -> Path:
    return Path(settings.BASE_DIR) / 'db_init.json'


def _topo_sort_menus(menus: list[dict]) -> list[dict]:
    """父菜单先于子菜单，避免 loaddata 外键失败。"""
    by_pk = {m['pk']: m for m in menus}
    ordered: list[dict] = []
    visiting: set[str] = set()
    done: set[str] = set()

    def visit(pk: str) -> None:
        if pk in done or pk not in by_pk:
            return
        if pk in visiting:
            return
        visiting.add(pk)
        parent = by_pk[pk]['fields'].get('parent')
        if parent:
            visit(parent)
        visiting.discard(pk)
        done.add(pk)
        ordered.append(by_pk[pk])

    for pk in by_pk:
        visit(pk)
    return ordered


def build_tenant_bootstrap_objects() -> list[dict]:
    """从 db_init 抽出菜单+权限，清空指向测试用户的 creator。"""
    path = _db_init_path()
    if not path.exists():
        logger.warning('db_init.json 不存在: %s', path)
        return []

    raw = json.loads(path.read_text(encoding='utf-8'))
    menus: list[dict] = []
    perms: list[dict] = []

    for obj in raw:
        model = obj.get('model')
        if model not in _DB_INIT_MODELS:
            continue
        fields = dict(obj.get('fields') or {})
        fields['sys_creator'] = None
        fields['sys_modifier'] = None
        cleaned = {'model': model, 'pk': obj['pk'], 'fields': fields}
        if model == 'core.menu':
            menus.append(cleaned)
        else:
            perms.append(cleaned)

    return _topo_sort_menus(menus) + perms


def load_db_init_menus_and_permissions() -> dict:
    """loaddata 过滤后的菜单/权限（幂等：已存在 pk 会报错时改用 ignorenonexistent 不够，用 try）。"""
    objects = build_tenant_bootstrap_objects()
    if not objects:
        return {'loaded': 0, 'menus': 0, 'permissions': 0, 'skipped': True}

    menu_count = sum(1 for o in objects if o['model'] == 'core.menu')
    perm_count = sum(1 for o in objects if o['model'] == 'core.permission')

    # 已有菜单则跳过全量 loaddata，避免 pk 冲突（重开户 force 场景）
    from core.menu.menu_model import Menu

    if Menu.objects.exists():
        logger.info('租户已有菜单，跳过 db_init 菜单/权限导入')
        return {
            'loaded': 0,
            'menus': Menu.objects.count(),
            'permissions': 0,
            'skipped': True,
            'reason': 'menus_exist',
        }

    with tempfile.NamedTemporaryFile(
        mode='w',
        suffix='.json',
        encoding='utf-8',
        delete=False,
    ) as tmp:
        json.dump(objects, tmp, ensure_ascii=False)
        tmp_path = tmp.name

    try:
        call_command('loaddata', tmp_path, verbosity=0)
    finally:
        Path(tmp_path).unlink(missing_ok=True)

    return {
        'loaded': len(objects),
        'menus': menu_count,
        'permissions': perm_count,
        'skipped': False,
    }


def ensure_superadmin_role(admin_username: str = 'admin') -> None:
    """确保存在 superadmin 角色，并把当前租户管理员挂上全部菜单。"""
    from core.menu.menu_model import Menu
    from core.role.role_model import Role
    from core.user.user_model import User

    role, created = Role.objects.get_or_create(
        code='superadmin',
        defaults={
            'name': '超级管理员',
            'role_type': 0,
            'data_scope': 3,
            'status': True,
            'priority': 0,
        },
    )
    if created:
        logger.info('created role superadmin')

    menus = list(Menu.objects.all())
    if menus:
        role.menu.add(*menus)

    # 超管挂全部权限（操作 + 查询），避免角色页按钮/操作列空挂
    from core.permission.permission_model import Permission
    all_perms = list(Permission.objects.filter(is_active=True))
    if all_perms:
        role.permission.add(*all_perms)

    admin = User.objects.filter(username__iexact=admin_username).first()
    if admin is None:
        admin = User.objects.filter(is_superuser=True).order_by('sys_create_datetime').first()
    if admin is not None:
        admin.is_superuser = True
        admin.is_active = True
        if hasattr(admin, 'user_status'):
            admin.user_status = 1
        admin.save()
        admin.core_roles.add(role)


def seed_tenant_schema(schema_name: str, admin_username: str = 'admin') -> dict:
    """
    在指定租户 schema 内：
    db_init(菜单+权限) → seed_*_menus → superadmin 角色绑定开户管理员。
    """
    from django_tenants.utils import schema_context

    summary: dict = {'schema': schema_name, 'db_init': None, 'commands': [], 'role': None}

    with schema_context(schema_name):
        summary['db_init'] = load_db_init_menus_and_permissions()

        for cmd in _SEED_COMMANDS:
            try:
                call_command(cmd, assign_superadmin=True, verbosity=0)
                summary['commands'].append({'name': cmd, 'ok': True})
            except Exception as exc:
                logger.exception('seed command failed: %s', cmd)
                summary['commands'].append({'name': cmd, 'ok': False, 'error': str(exc)})

        with transaction.atomic():
            ensure_superadmin_role(admin_username=admin_username)
            summary['role'] = 'superadmin'
            from core.user.user_model import User
            from core.menu.menu_model import Menu

            summary['admin'] = admin_username
            summary['menu_total'] = Menu.objects.count()
            summary['admin_exists'] = User.objects.filter(username__iexact=admin_username).exists()

    return summary
