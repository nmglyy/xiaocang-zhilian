#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
按「菜单 → 所用 API」幂等补齐权限：GET=查询(1)，写操作=按钮/操作(0)。

用法:
  python manage.py seed_menu_api_permissions
  python manage.py seed_menu_api_permissions --dry-run
  python manage.py seed_menu_api_permissions --assign-superadmin
  python manage.py seed_menu_api_permissions --menu ErpGoodsList
"""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from common.fu_cache import PermissionCacheManager
from core.menu.menu_model import Menu
from core.permission.menu_api_map import (
    MENU_API_PREFIXES,
    build_permission_code,
    match_menus_for_path,
)
from core.permission.permission_model import Permission
from core.permission.permission_service import PermissionGenerator


HTTP_METHOD_MAP = {
    "GET": 0,
    "POST": 1,
    "PUT": 2,
    "DELETE": 3,
    "PATCH": 4,
}


class Command(BaseCommand):
    help = "Seed API permissions for menus from OpenAPI routes (idempotent)"

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument(
            "--assign-superadmin",
            action="store_true",
            help="将新建/已有映射权限授予超级管理员角色",
        )
        parser.add_argument(
            "--menu",
            action="append",
            dest="menus",
            default=[],
            help="只处理指定 menu.name，可多次传入",
        )

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        assign_superadmin = options["assign_superadmin"]
        only_menus = set(options["menus"] or [])

        from application.main import api as ninja_api

        routes = PermissionGenerator.get_all_routes_from_ninja_api(ninja_api)
        self.stdout.write(f"OpenAPI routes: {len(routes)}")

        menus_by_name = {
            m.name: m
            for m in Menu.objects.filter(is_deleted=False, name__in=MENU_API_PREFIXES.keys())
        }
        if only_menus:
            menus_by_name = {k: v for k, v in menus_by_name.items() if k in only_menus}

        missing_menus = [
            name
            for name in MENU_API_PREFIXES
            if name not in menus_by_name and (not only_menus or name in only_menus)
        ]
        if missing_menus:
            self.stdout.write(
                self.style.WARNING(f"菜单不存在（跳过）: {', '.join(missing_menus[:20])}"
                                   + ("..." if len(missing_menus) > 20 else ""))
            )

        created = skipped = unmatched = 0
        touched_perm_ids = []

        with transaction.atomic():
            for route in routes:
                path = route.get("path") or ""
                method = (route.get("method") or "GET").upper()
                if not path.startswith("/api/"):
                    continue

                matched_list = match_menus_for_path(path)
                if not matched_list:
                    unmatched += 1
                    continue

                for menu_name, _prefix in matched_list:
                    if only_menus and menu_name not in only_menus:
                        continue
                    menu = menus_by_name.get(menu_name)
                    if not menu:
                        continue

                    http_method = HTTP_METHOD_MAP.get(method, 0)
                    code = build_permission_code(menu_name, method, path)
                    summary = route.get("summary") or f"{menu.title or menu.name} {method}"
                    from common.perm_name_i18n import chinese_name_for_storage

                    name = chinese_name_for_storage(summary or code)[:64]

                    # GET=查询(1)，写操作=按钮/操作(0)
                    perm_type = 1 if http_method == 0 else 0

                    exists = Permission.objects.filter(
                        menu_id=menu.id, api_path=path, http_method=http_method
                    ).first()
                    if exists:
                        update_fields = []
                        if not dry_run and exists.permission_type != perm_type:
                            exists.permission_type = perm_type
                            update_fields.append("permission_type")
                        if not dry_run and exists.name != name:
                            exists.name = name
                            update_fields.append("name")
                        if update_fields and not dry_run:
                            exists.save(update_fields=update_fields)
                        skipped += 1
                        touched_perm_ids.append(exists.id)
                        continue

                    final_code = code
                    if Permission.objects.filter(menu_id=menu.id, code=final_code).exists():
                        final_code = f"{code[:58]}_{http_method}"[:64]

                    if dry_run:
                        created += 1
                        self.stdout.write(
                            f"[dry-run] {menu_name} {method} {path} -> {final_code}"
                        )
                        continue

                    perm = Permission.objects.create(
                        menu_id=menu.id,
                        name=name,
                        code=final_code,
                        permission_type=perm_type,
                        api_path=path[:200],
                        http_method=http_method,
                        description=(summary or "")[:255],
                        is_active=True,
                    )
                    created += 1
                    touched_perm_ids.append(perm.id)

            if assign_superadmin and not dry_run and touched_perm_ids:
                from core.role.role_model import Role

                role = (
                    Role.objects.filter(code="superadmin").first()
                    or Role.objects.filter(name__icontains="超级").first()
                    or Role.objects.filter(name__icontains="super").first()
                )
                if role:
                    before = role.permission.count()
                    role.permission.add(*Permission.objects.filter(id__in=touched_perm_ids))
                    self.stdout.write(
                        self.style.SUCCESS(
                            f"已授权角色 {role.name}: permission {before} -> {role.permission.count()}"
                        )
                    )
                else:
                    self.stdout.write(self.style.WARNING("未找到超级管理员角色，跳过授权"))

        if created and not dry_run:
            PermissionCacheManager.invalidate_permission_cache()

        self.stdout.write(
            self.style.SUCCESS(
                f"done created={created} skipped={skipped} unmatched_routes={unmatched} dry_run={dry_run}"
            )
        )
