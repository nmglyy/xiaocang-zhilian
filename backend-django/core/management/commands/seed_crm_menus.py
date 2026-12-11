#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
幂等写入 CRM 菜单。

用法:
  python manage.py seed_crm_menus
  python manage.py seed_crm_menus --assign-superadmin
  python manage.py seed_crm_menus --assign-superadmin --all-tenants
  python manage.py seed_crm_menus --dry-run
"""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from common.fu_cache import MenuCacheManager
from core.menu.menu_model import Menu


def _m(
    name,
    title,
    path,
    order,
    component="",
    icon="",
    type_="menu",
    children=None,
    hide_in_menu=False,
    no_basic_layout=False,
):
    return {
        "name": name,
        "title": title,
        "path": path,
        "type": type_,
        "component": component,
        "icon": icon,
        "order": order,
        "hideInMenu": hide_in_menu,
        "noBasicLayout": no_basic_layout,
        "children": children or [],
    }


# 方案 A（批发/项目销售）：CRM 菜单全部显示，便于一线与运营直接进入。
CRM_MENU_TREE = [
    _m(
        "CrmRoot",
        "客户关系",
        "/crm",
        2,
        type_="catalog",
        icon="lucide:handshake",
        children=[
            _m("CrmWorkbench", "今日待办", "/crm/workbench", 5, "/_core/crm/workbench/index", "lucide:calendar-check"),
            _m("CrmAccount", "客户", "/crm/account", 10, "/_core/crm/account/index", "lucide:users"),
            _m("CrmLead", "线索", "/crm/lead", 20, "/_core/crm/lead/index", "lucide:user-plus"),
            _m("CrmOpportunity", "商机", "/crm/opportunity", 30, "/_core/crm/opportunity/index", "lucide:funnel"),
            _m("CrmQuote", "报价", "/crm/quote", 35, "/_core/crm/quote/index", "lucide:file-text"),
            _m("CrmActivity", "跟进", "/crm/activity", 40, "/_core/crm/activity/index", "lucide:clipboard-list"),
            _m("CrmVisit", "拜访计划", "/crm/visit", 42, "/_core/crm/visit/index", "lucide:map-pin"),
            _m("CrmCollection", "催收工作台", "/crm/collection", 43, "/_core/crm/collection/index", "lucide:wallet"),
            _m("CrmPool", "公海", "/crm/pool", 45, "/_core/crm/pool/index", "lucide:waves"),
            _m("CrmTicket", "售后工单", "/crm/ticket", 48, "/_core/crm/ticket/index", "lucide:headset"),
            _m("CrmEngineer", "工程师上门", "/crm/engineer", 49, "/_core/crm/engineer/index", "lucide:wrench"),
            _m("CrmCustomer360", "客户360", "/crm/customer-360", 50, "/_core/crm/customer-360/index", "lucide:radar"),
            _m(
                "CrmDashboard",
                "主管驾驶舱",
                "/crm/dashboard",
                60,
                "/_core/crm/dashboard/index",
                "lucide:gauge",
            ),
            _m("CrmReport", "CRM报表", "/crm/report", 62, "/_core/crm/report/index", "lucide:chart-column"),
            _m("CrmSegment", "标签分群", "/crm/segment", 65, "/_core/crm/segment/index", "lucide:tags"),
            _m(
                "CrmAssignRule",
                "分配规则",
                "/crm/assign-rule",
                66,
                "/_core/crm/assign-rule/index",
                "lucide:git-branch",
            ),
            _m("CrmWecomOps", "企微运营", "/crm/wecom-ops", 67, "/_core/crm/wecom-ops/index", "lucide:megaphone"),
            _m(
                "CrmWecomMaterial",
                "企微素材",
                "/crm/wecom-material",
                68,
                "/_core/crm/wecom-material/index",
                "lucide:library",
            ),
            _m(
                "CrmWecomCorpTag",
                "企微标签",
                "/crm/wecom-corp-tag",
                68,
                "/_core/crm/wecom-corp-tag/index",
                "lucide:tag",
            ),
            _m(
                "CrmWecomTransfer",
                "客户继承",
                "/crm/wecom-transfer",
                68,
                "/_core/crm/wecom-transfer/index",
                "lucide:user-round-cog",
            ),
            _m(
                "CrmWecomGroupChat",
                "客户群",
                "/crm/wecom-group",
                68,
                "/_core/crm/wecom-group/index",
                "lucide:users",
            ),
            _m(
                "CrmWecomGroupJoinWay",
                "群活码",
                "/crm/wecom-group-join",
                68,
                "/_core/crm/wecom-group-join/index",
                "lucide:qr-code",
            ),
            _m(
                "CrmWecomMassTask",
                "群发助手",
                "/crm/wecom-mass",
                68,
                "/_core/crm/wecom-mass/index",
                "lucide:send",
            ),
            _m(
                "CrmWecomMomentTask",
                "朋友圈任务",
                "/crm/wecom-moment",
                68,
                "/_core/crm/wecom-moment/index",
                "lucide:images",
            ),
            _m("CrmContactWay", "企微活码", "/crm/contact-way", 69, "/_core/crm/contact-way/index", "lucide:qr-code"),
            _m("CrmNotify", "通知编排", "/crm/notify", 70, "/_core/crm/notify/index", "lucide:bell-ring"),
            _m(
                "CrmWecomSidebar",
                "企微侧边栏",
                "/crm/wecom-sidebar",
                71,
                "/_core/crm/wecom-sidebar/index",
                "lucide:panel-right",
                no_basic_layout=True,
            ),
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed CRM menus (idempotent)"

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
        parser.add_argument(
            "--all-tenants",
            action="store_true",
            help="对 public + 所有租户 schema 各执行一次（django-tenants）",
        )

    def handle(self, *args, **options):
        if options.get("all_tenants"):
            from django_tenants.utils import get_tenant_model, schema_context

            Tenant = get_tenant_model()
            schemas = ["public"] + list(
                Tenant.objects.exclude(schema_name="public").values_list("schema_name", flat=True)
            )
            # Avoid nested --all-tenants recursion.
            nested = {**options, "all_tenants": False}
            for schema in schemas:
                self.stdout.write(f"=== schema={schema}")
                with schema_context(schema):
                    self._seed_once(**nested)
            return

        self._seed_once(**options)

    @transaction.atomic
    def _seed_once(self, **options):
        dry_run = options["dry_run"]
        assign_superadmin = options["assign_superadmin"]
        created, updated, touched = [], [], []

        def upsert(node: dict, parent: Menu | None = None) -> Menu | None:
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
                "noBasicLayout": bool(node.get("noBasicLayout", False)),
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
                menu = existing
            else:
                created.append(f"{node['title']} ({node['path']})")
                if dry_run:
                    menu = None
                else:
                    menu = Menu.objects.create(**defaults, name=node["name"])
                    touched.append(menu)

            for child in node.get("children") or []:
                upsert(child, parent=menu)
            return menu

        for root in CRM_MENU_TREE:
            upsert(root, parent=None)

        if assign_superadmin and not dry_run:
            from core.role.role_model import Role
            from core.user.user_model import User

            menus = [m for m in touched if m and getattr(m, "pk", None)]
            role = (
                Role.objects.filter(code__iexact="superadmin").first()
                or Role.objects.filter(role_type=0, name__icontains="超级").first()
                or Role.objects.filter(role_type=0).order_by("priority").first()
                or Role.objects.filter(name__icontains="超级").first()
                or Role.objects.filter(code__iexact="normal_role").first()
                or Role.objects.order_by("priority", "name").first()
            )
            if role and menus:
                role.menu.add(*menus)
                self.stdout.write(self.style.SUCCESS(f"已授权角色: {role.name} (+{len(menus)} menus)"))
            else:
                self.stdout.write(self.style.WARNING("未找到可授权角色，跳过角色授权"))

            admin = User.objects.filter(username__iexact="superadmin").first()
            if admin and role is not None:
                admin.core_roles.add(role)
                self.stdout.write(self.style.SUCCESS(f"已修复用户授权: {admin.username}"))

        if not dry_run:
            try:
                MenuCacheManager.invalidate_menu_cache()
            except Exception as exc:  # noqa: BLE001 — Redis 不可用不阻断菜单写入
                self.stdout.write(self.style.WARNING(f"菜单缓存清理跳过: {exc}"))

        self.stdout.write(
            self.style.SUCCESS(f"created={len(created)} updated={len(updated)} dry_run={dry_run}")
        )
        for line in created:
            self.stdout.write(f"  + {line}")
        for line in updated:
            self.stdout.write(f"  ~ {line}")
