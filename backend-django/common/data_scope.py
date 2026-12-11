# -*- coding: utf-8 -*-
"""
企业级行级数据权限（Data Scope）

配置在角色 Role.data_scope，查询侧统一 apply_data_scope 强制过滤。
多角色取并集（最宽）：任一角色为「全部」则不加行过滤。
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Set

from django.core.cache import cache
from django.db.models import Q, QuerySet
from ninja.errors import HttpError

logger = logging.getLogger(__name__)


class DataScope:
    """与 Role.DATA_SCOPE_CHOICES 保持一致。"""

    SELF = 0
    DEPT = 1
    DEPT_AND_SUB = 2
    ALL = 3
    CUSTOM = 4


@dataclass
class DataScopeContext:
    mode: str = "FILTER"  # ALL | FILTER
    user_ids: Set[str] = field(default_factory=set)
    dept_ids: Set[str] = field(default_factory=set)

    @property
    def is_all(self) -> bool:
        return self.mode == "ALL"


@dataclass
class ResourceScopeSpec:
    """资源归属字段声明。"""

    owner_field: Optional[str] = None  # 经手人/负责人，如 handler / owner_id
    dept_field: Optional[str] = None  # 部门快照，如 dept_id / purchase_order__dept_id
    creator_field: Optional[str] = "sys_creator_id"
    # 额外 OR 条件：fn(user, ctx) -> Q | None
    extra_q: Optional[Callable[[Any, "DataScopeContext"], Optional[Q]]] = None


# 资源注册表：业务 API 用 resource_key 引用
RESOURCE_REGISTRY: dict[str, ResourceScopeSpec] = {}


def register_resource(key: str, spec: ResourceScopeSpec) -> None:
    RESOURCE_REGISTRY[key] = spec


def _cache_key(user_id: str, org_ext: bool) -> str:
    from common.fu_cache import CacheKeyPrefix
    from saas.tenant_context import cache_scope

    suffix = "org1" if org_ext else "org0"
    return f"{CacheKeyPrefix.USER_DATA_SCOPE}:{cache_scope()}:{user_id}:{suffix}"


def invalidate_data_scope_cache(user_id: str) -> None:
    """清除用户数据范围缓存（两种 org 扩展模式）。"""
    from common.fu_cache import CacheKeyPrefix
    from saas.tenant_context import cache_scope

    scope = cache_scope()
    for suffix in ("org0", "org1"):
        cache.delete(f"{CacheKeyPrefix.USER_DATA_SCOPE}:{scope}:{user_id}:{suffix}")


def invalidate_data_scope_for_role(role) -> None:
    """角色变更后，清除挂靠该角色的全部用户缓存。"""
    try:
        for uid in role.core_users.values_list("id", flat=True):
            invalidate_data_scope_cache(str(uid))
    except Exception:
        logger.exception("invalidate_data_scope_for_role failed")


def _collect_descendant_dept_ids(root_dept_id: str) -> Set[str]:
    from core.dept.dept_model import Dept

    root = Dept.objects.filter(id=root_dept_id, is_deleted=False).first()
    if not root:
        return set()
    ids = {str(root.id)}
    if root.path:
        prefix = root.path if root.path.endswith("/") else f"{root.path}/"
        for d in (
            Dept.objects.filter(is_deleted=False, path__startswith=prefix)
            .exclude(id=root.id)
            .only("id")
        ):
            ids.add(str(d.id))
        return ids
    queue = [root]
    while queue:
        cur = queue.pop(0)
        for child in Dept.objects.filter(parent_id=cur.id, is_deleted=False).only(
            "id", "parent_id"
        ):
            cid = str(child.id)
            if cid not in ids:
                ids.add(cid)
                queue.append(child)
    return ids


def _user_ids_in_depts(dept_ids: Set[str]) -> Set[str]:
    if not dept_ids:
        return set()
    from core.user.user_model import User

    return {
        str(uid)
        for uid in User.objects.filter(
            dept_id__in=list(dept_ids),
            is_deleted=False,
            is_active=True,
        ).values_list("id", flat=True)
    }


def _apply_org_extension(user, ctx: DataScopeContext) -> None:
    """组织视角增强：直属下级 + 部门领导管辖范围（兼容 CRM 旧行为）。"""
    from core.dept.dept_model import Dept
    from core.user.user_model import User

    uid = str(user.id)
    ctx.user_ids.add(uid)
    for sub_id in User.objects.filter(
        manager_id=user.id, is_deleted=False, is_active=True
    ).values_list("id", flat=True):
        ctx.user_ids.add(str(sub_id))

    leading = Dept.objects.filter(lead_id=user.id, is_deleted=False, status=True).only(
        "id", "path"
    )
    lead_depts: Set[str] = set()
    for d in leading:
        lead_depts |= _collect_descendant_dept_ids(str(d.id))
    if lead_depts:
        ctx.dept_ids |= lead_depts
        ctx.user_ids |= _user_ids_in_depts(lead_depts)


def resolve_data_scope(
    user,
    *,
    include_org_extension: bool = False,
    use_cache: bool = True,
) -> DataScopeContext:
    """
    解析用户有效数据范围（多角色并集最宽）。
    """
    if not user:
        return DataScopeContext(mode="FILTER", user_ids=set(), dept_ids=set())

    if getattr(user, "is_superuser", False):
        return DataScopeContext(mode="ALL")

    user_id = str(user.id)
    if use_cache:
        cached = cache.get(_cache_key(user_id, include_org_extension))
        if cached is not None:
            return cached

    roles = list(
        user.core_roles.filter(status=True).prefetch_related("dept").only(
            "id", "data_scope", "status"
        )
    )
    if not roles:
        # 无角色：仅本人
        ctx = DataScopeContext(mode="FILTER", user_ids={user_id}, dept_ids=set())
        if include_org_extension:
            _apply_org_extension(user, ctx)
        if use_cache:
            cache.set(_cache_key(user_id, include_org_extension), ctx, 600)
        return ctx

    scopes = [int(getattr(r, "data_scope", DataScope.SELF) or DataScope.SELF) for r in roles]
    if DataScope.ALL in scopes:
        ctx = DataScopeContext(mode="ALL")
        if use_cache:
            cache.set(_cache_key(user_id, include_org_extension), ctx, 600)
        return ctx

    ctx = DataScopeContext(mode="FILTER", user_ids={user_id}, dept_ids=set())
    user_dept_id = getattr(user, "dept_id", None)
    user_dept_id = str(user_dept_id) if user_dept_id else None

    for role, scope in zip(roles, scopes):
        if scope == DataScope.SELF:
            continue
        if scope == DataScope.DEPT:
            if user_dept_id:
                ctx.dept_ids.add(user_dept_id)
        elif scope == DataScope.DEPT_AND_SUB:
            if user_dept_id:
                ctx.dept_ids |= _collect_descendant_dept_ids(user_dept_id)
        elif scope == DataScope.CUSTOM:
            for did in role.dept.values_list("id", flat=True):
                ctx.dept_ids.add(str(did))

    if ctx.dept_ids:
        ctx.user_ids |= _user_ids_in_depts(ctx.dept_ids)

    if include_org_extension:
        _apply_org_extension(user, ctx)

    if use_cache:
        cache.set(_cache_key(user_id, include_org_extension), ctx, 600)
    return ctx


def _build_filter_q(spec: ResourceScopeSpec, user, ctx: DataScopeContext) -> Q:
    uid = str(user.id)
    q = Q()
    if spec.owner_field and ctx.user_ids:
        q |= Q(**{f"{spec.owner_field}__in": list(ctx.user_ids)})
    if spec.creator_field:
        # 本人创建的单据始终可见（在 FILTER 模式下）
        q |= Q(**{spec.creator_field: uid})
    if spec.dept_field and ctx.dept_ids:
        q |= Q(**{f"{spec.dept_field}__in": list(ctx.dept_ids)})
    if spec.extra_q:
        extra = spec.extra_q(user, ctx)
        if extra is not None:
            q |= extra
    return q


def get_resource_spec(resource_key: str) -> ResourceScopeSpec:
    spec = RESOURCE_REGISTRY.get(resource_key)
    if spec is None:
        raise KeyError(f"Unknown data-scope resource: {resource_key}")
    return spec


def apply_data_scope(
    qs: QuerySet,
    user,
    resource_key: Optional[str] = None,
    *,
    spec: Optional[ResourceScopeSpec] = None,
    include_org_extension: bool = False,
    ctx: Optional[DataScopeContext] = None,
) -> QuerySet:
    """
    对 QuerySet 施加行级数据权限过滤。
    """
    if not user:
        return qs.none()

    if spec is None:
        if not resource_key:
            raise ValueError("resource_key or spec is required")
        spec = get_resource_spec(resource_key)

    if ctx is None:
        ctx = resolve_data_scope(user, include_org_extension=include_org_extension)

    if ctx.is_all:
        return qs

    q = _build_filter_q(spec, user, ctx)
    if q == Q():
        return qs.none()
    return qs.filter(q).distinct()


def object_in_scope(
    obj,
    user,
    resource_key: Optional[str] = None,
    *,
    spec: Optional[ResourceScopeSpec] = None,
    include_org_extension: bool = False,
    ctx: Optional[DataScopeContext] = None,
) -> bool:
    if not user or not obj:
        return False
    if getattr(user, "is_superuser", False):
        return True

    if spec is None:
        if not resource_key:
            raise ValueError("resource_key or spec is required")
        spec = get_resource_spec(resource_key)

    if ctx is None:
        ctx = resolve_data_scope(user, include_org_extension=include_org_extension)
    if ctx.is_all:
        return True

    model = obj.__class__
    q = _build_filter_q(spec, user, ctx)
    if q == Q():
        return False
    return model.objects.filter(pk=obj.pk).filter(q).exists()


def assert_object_in_scope(
    obj,
    user,
    resource_key: Optional[str] = None,
    *,
    spec: Optional[ResourceScopeSpec] = None,
    include_org_extension: bool = False,
) -> None:
    if not object_in_scope(
        obj,
        user,
        resource_key,
        spec=spec,
        include_org_extension=include_org_extension,
    ):
        raise HttpError(403, "无权访问该数据")


def _crm_profile_extra_q(user, ctx: DataScopeContext) -> Optional[Q]:
    uid = str(user.id)
    return Q(collaborator_ids__contains=[uid]) | Q(collaborator_ids__contains=uid)


def register_default_resources() -> None:
    """注册一期 / 二期默认资源（幂等）。"""
    register_resource(
        "purchase_order",
        ResourceScopeSpec(owner_field="handler", dept_field="dept_id"),
    )
    register_resource(
        "purchase_in",
        ResourceScopeSpec(
            owner_field="purchase_order__handler",
            dept_field="purchase_order__dept_id",
            creator_field="sys_creator_id",
        ),
    )
    register_resource(
        "purchase_return",
        ResourceScopeSpec(
            owner_field="purchase_in__purchase_order__handler",
            dept_field="purchase_in__purchase_order__dept_id",
            creator_field="sys_creator_id",
        ),
    )
    register_resource(
        "sales_order",
        ResourceScopeSpec(owner_field="handler", dept_field="dept_id"),
    )
    register_resource(
        "sales_out",
        ResourceScopeSpec(
            owner_field="sales_order__handler",
            dept_field="sales_order__dept_id",
            creator_field="sys_creator_id",
        ),
    )
    register_resource(
        "sales_return",
        ResourceScopeSpec(
            owner_field="sales_out__sales_order__handler",
            dept_field="sales_out__sales_order__dept_id",
            creator_field="sys_creator_id",
        ),
    )
    register_resource(
        "payment",
        ResourceScopeSpec(owner_field="handler", dept_field="dept_id"),
    )
    register_resource(
        "receipt",
        ResourceScopeSpec(owner_field="handler", dept_field="dept_id"),
    )
    register_resource(
        "stock_check_order",
        ResourceScopeSpec(owner_field="handler", dept_field="dept_id"),
    )
    # S28 RFQ：无 handler/dept，按创建人做本部门/本人范围
    register_resource(
        "rfq_order",
        ResourceScopeSpec(creator_field="sys_creator_id"),
    )
    register_resource(
        "crm_account",
        ResourceScopeSpec(
            owner_field="owner_id",
            creator_field="sys_creator_id",
            extra_q=_crm_profile_extra_q,
        ),
    )
    register_resource(
        "crm_owner",
        ResourceScopeSpec(owner_field="owner_id", creator_field="sys_creator_id"),
    )
    # S111 审计#34：税票对象级数据范围——此前 13 个资源没有 tax_invoice，
    # 详情/更新/认证/删除按 ID 直取，任何人拿到 invoice_id 即可越权操作。
    # 税票没有自己的 handler/dept，归属沿两条业务链追溯：
    # - 销项：sales_out -> sales_order 的 handler/dept；
    # - 进项：purchase_in -> purchase_order 的 handler/dept（extra_q 并入）。
    # 申报底稿 vat_summary 是账套级汇总口径（同总账报表），不做对象级过滤。
    register_resource(
        "tax_invoice",
        ResourceScopeSpec(
            owner_field="sales_out__sales_order__handler",
            dept_field="sales_out__sales_order__dept_id",
            creator_field="sys_creator_id",
            extra_q=_tax_invoice_purchase_side_q,
        ),
    )


def _tax_invoice_purchase_side_q(user, ctx: DataScopeContext) -> Optional[Q]:
    """进项税票的归属链：purchase_in -> purchase_order 的 handler/dept。"""
    q = Q()
    if ctx.user_ids:
        q |= Q(purchase_in__purchase_order__handler__in=list(ctx.user_ids))
    if ctx.dept_ids:
        q |= Q(purchase_in__purchase_order__dept_id__in=list(ctx.dept_ids))
    return q if q else None


register_default_resources()
