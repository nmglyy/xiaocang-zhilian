#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
幂等写入审批流程配置菜单（挂到系统管理下）。

用法:
  python manage.py seed_workflow_menus
  python manage.py seed_workflow_menus --assign-superadmin
  python manage.py seed_workflow_menus --dry-run
"""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from common.fu_cache import MenuCacheManager
from core.menu.menu_model import Menu


WORKFLOW_MENUS = [
    {
        "name": "SystemWorkflow",
        "title": "menu-title.approvalProcess",
        "path": "/system/workflow",
        "type": "menu",
        "component": "/_core/workflow/workflow-list",
        "icon": "lucide:git-branch",
        "order": 15,
        "hideInMenu": False,
    },
]


class Command(BaseCommand):
    help = "Seed workflow/approval process menus under system management (idempotent)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--assign-superadmin",
            action="store_true",
            help="将本次涉及菜单授权给超级管理员角色（若存在）",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="仅打印将要创建/更新的菜单，不写库",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        assign_superadmin = options["assign_superadmin"]
        created, updated, touched = [], [], []

        parent = (
            Menu.objects.filter(is_deleted=False, path="/core", type="catalog").first()
            or Menu.objects.filter(is_deleted=False, name__icontains="systemManagement").first()
            or Menu.objects.filter(is_deleted=False, title__icontains="systemManagement").first()
        )
        if not parent:
            self.stdout.write(self.style.ERROR("未找到系统管理父菜单 (/core)，请先初始化系统菜单"))
            return

        for node in WORKFLOW_MENUS:
            existing = Menu.objects.filter(name=node["name"]).first()
            if not existing and node.get("component"):
                existing = Menu.objects.filter(component=node["component"]).first()
            if not existing:
                existing = Menu.objects.filter(path=node["path"]).first()

            defaults = {
                "title": node["title"],
                "path": node["path"],
                "type": node["type"],
                "component": node.get("component") or None,
                "icon": node.get("icon") or None,
                "order": node.get("order", 0),
                "parent": parent,
                "hideInMenu": bool(node.get("hideInMenu", False)),
                "keepAlive": False,
            }

            if existing:
                changed = False
                for key, value in defaults.items():
                    if getattr(existing, key) != value:
                        setattr(existing, key, value)
                        changed = True
                if changed:
                    if not dry_run:
                        existing.save()
                    updated.append(f"{node['title']} ({node['path']})")
                touched.append(existing)
            else:
                created.append(f"{node['title']} ({node['path']})")
                if not dry_run:
                    menu = Menu.objects.create(**defaults, name=node["name"])
                    touched.append(menu)

        if assign_superadmin and not dry_run:
            from core.role.role_model import Role
            from core.user.user_model import User

            menus = [m for m in touched if m and getattr(m, "pk", None)]
            role = (
                Role.objects.filter(code__iexact="superadmin").first()
                or Role.objects.filter(role_type=0, name__icontains="超级").first()
                or Role.objects.filter(role_type=0).order_by("priority").first()
                or Role.objects.filter(name__icontains="超级").first()
                or Role.objects.order_by("priority", "name").first()
            )
            if role and menus:
                role.menu.add(*menus)
                self.stdout.write(
                    self.style.SUCCESS(f"已授权角色: {role.name} (+{len(menus)} menus)")
                )
            else:
                self.stdout.write(self.style.WARNING("未找到可授权角色，跳过角色授权"))

            admin = User.objects.filter(username__iexact="superadmin").first()
            if admin and role is not None:
                admin.core_roles.add(role)
                self.stdout.write(self.style.SUCCESS(f"已修复用户授权: {admin.username}"))

        if not dry_run:
            try:
                MenuCacheManager.invalidate_menu_cache()
            except Exception as exc:  # noqa: BLE001
                self.stdout.write(self.style.WARNING(f"菜单缓存清理跳过: {exc}"))

        self.stdout.write(
            self.style.SUCCESS(
                f"parent={parent.path} created={len(created)} updated={len(updated)} dry_run={dry_run}"
            )
        )
        for line in created:
            self.stdout.write(f"  + {line}")
        for line in updated:
            self.stdout.write(f"  ~ {line}")
