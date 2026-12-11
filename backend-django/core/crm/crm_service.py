#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 业务逻辑：默认阶段、线索转化、客户 360、活动回写。"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Optional

from django.db import transaction
from django.db.models import Q, QuerySet
from django.utils import timezone
from ninja.errors import HttpError

from core.crm.crm_model import (
    CrmAccountProfile,
    CrmActivity,
    CrmContact,
    CrmLead,
    CrmLostReason,
    CrmOpportunity,
    CrmOpportunityStage,
    CrmOwnerTarget,
    CrmQuote,
    CrmTicket,
    CrmWecomContactWay,
)
from core.erp.base_model import Client
from core.erp.finance_model import Receipt
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn
from core.pos.pos_model import PosCustomer, PosOrder, PosRefund
from core.user.user_model import User


DEFAULT_STAGES = [
    {"code": "qualify", "name": "需求确认", "win_rate": Decimal("10"), "sort": 100, "is_won": False, "is_lost": False},
    {"code": "proposal", "name": "方案报价", "win_rate": Decimal("30"), "sort": 80, "is_won": False, "is_lost": False},
    {"code": "negotiate", "name": "谈判", "win_rate": Decimal("60"), "sort": 60, "is_won": False, "is_lost": False},
    {"code": "won", "name": "赢单", "win_rate": Decimal("100"), "sort": 40, "is_won": True, "is_lost": False},
    {"code": "lost", "name": "输单", "win_rate": Decimal("0"), "sort": 20, "is_won": False, "is_lost": True},
]


def _today() -> date:
    """当前日期。项目 USE_TZ=False，不能用 timezone.localdate()。"""
    return timezone.now().date()


def _day_bounds(day: date) -> tuple[datetime, datetime]:
    """指定日的起止 datetime（与 USE_TZ 设置兼容）。"""
    from django.conf import settings

    start = datetime.combine(day, datetime.min.time())
    end = start + timedelta(days=1)
    if settings.USE_TZ:
        start = timezone.make_aware(start)
        end = timezone.make_aware(end)
    return start, end


def ensure_default_stages(request=None) -> list[CrmOpportunityStage]:
    """幂等写入默认商机阶段。"""
    creator_id = getattr(getattr(request, "auth", None), "id", None)
    stages = []
    for item in DEFAULT_STAGES:
        stage, created = CrmOpportunityStage.objects.get_or_create(
            code=item["code"],
            defaults={
                "name": item["name"],
                "win_rate": item["win_rate"],
                "sort": item["sort"],
                "is_won": item["is_won"],
                "is_lost": item["is_lost"],
                "is_active": True,
                "sys_creator_id": creator_id,
            },
        )
        if not created and (stage.name != item["name"] or stage.sort != item["sort"]):
            # 仅补齐缺失字段，不强制覆盖运营已改名称
            pass
        stages.append(stage)
    return stages


def get_default_open_stage() -> CrmOpportunityStage:
    ensure_default_stages()
    stage = (
        CrmOpportunityStage.objects.filter(is_active=True, is_won=False, is_lost=False, is_deleted=False)
        .order_by("-sort", "sys_create_datetime")
        .first()
    )
    if not stage:
        raise HttpError(400, "未配置可用商机阶段，请先初始化阶段")
    return stage


def _collect_descendant_dept_ids(root_dept_id: str) -> set[str]:
    """本部门及下级部门 ID（优先 path 前缀，否则递归 children）。"""
    from core.dept.dept_model import Dept

    root = Dept.objects.filter(id=root_dept_id, is_deleted=False).first()
    if not root:
        return set()
    ids = {str(root.id)}
    if root.path:
        # path 形如 /a/b/c/ ，下级 path 以该前缀开头
        prefix = root.path if root.path.endswith("/") else f"{root.path}/"
        for d in Dept.objects.filter(is_deleted=False, path__startswith=prefix).exclude(id=root.id).only("id"):
            ids.add(str(d.id))
        return ids
    # fallback BFS
    queue = [root]
    while queue:
        cur = queue.pop(0)
        for child in Dept.objects.filter(parent_id=cur.id, is_deleted=False).only("id", "parent_id"):
            cid = str(child.id)
            if cid not in ids:
                ids.add(cid)
                queue.append(child)
    return ids


def get_visible_owner_ids(user) -> set[str] | None:
    """
    返回当前用户可见的「负责人」ID 集合。
    None = 全部（超管 / 角色 data_scope=全部）。

    统一走 DataScopeResolver；CRM 开启组织扩展（直属下级 + 部门领导）。
    """
    from common.data_scope import resolve_data_scope

    if not user:
        return set()
    ctx = resolve_data_scope(user, include_org_extension=True)
    if ctx.is_all:
        return None
    return set(ctx.user_ids)


def apply_owner_scope(qs: QuerySet, request, owner_field: str = "owner_id") -> QuerySet:
    """
    CRM 行级数据权限：委托统一 DataScope（含组织扩展）。
    CrmAccountProfile 额外：协作人可见。
    """
    from common.data_scope import ResourceScopeSpec, apply_data_scope

    user = getattr(request, "auth", None)
    if not user:
        return qs.none()

    model = qs.model
    is_profile = (
        model.__name__ == "CrmAccountProfile"
        or (getattr(model, "_meta", None) and model._meta.db_table == "crm_account_profile")
    )
    if is_profile:
        return apply_data_scope(
            qs,
            user,
            "crm_account",
            include_org_extension=True,
        )

    creator_field = "sys_creator_id"
    if not hasattr(model, "sys_creator_id") and not hasattr(model, "sys_creator"):
        creator_field = None

    return apply_data_scope(
        qs,
        user,
        spec=ResourceScopeSpec(owner_field=owner_field, creator_field=creator_field),
        include_org_extension=True,
    )


def user_can_access_profile(user, profile: CrmAccountProfile) -> bool:
    if not user or not profile:
        return False
    from common.data_scope import object_in_scope

    if object_in_scope(profile, user, "crm_account", include_org_extension=True):
        return True
    return False


def user_can_access_client(user, client_id: str) -> bool:
    profile = CrmAccountProfile.objects.filter(client_id=client_id, is_deleted=False).first()
    if not profile:
        return bool(user and getattr(user, "is_superuser", False))
    return user_can_access_profile(user, profile)


def set_profile_collaborators(profile: CrmAccountProfile, collaborator_ids: list[str] | None) -> CrmAccountProfile:
    ids = []
    for x in collaborator_ids or []:
        s = str(x).strip()
        if s and s not in ids:
            ids.append(s)
    # 负责人不应出现在协作人里
    if profile.owner_id:
        ids = [i for i in ids if i != str(profile.owner_id)]
    profile.collaborator_ids = ids
    profile.save(update_fields=["collaborator_ids", "sys_update_datetime"])
    return profile


def resolve_collaborator_names(collaborator_ids: list | None) -> list[str]:
    ids = [str(x) for x in (collaborator_ids or []) if x]
    if not ids:
        return []
    from core.user.user_model import User

    users = User.objects.filter(id__in=ids, is_deleted=False).only("id", "name", "username")
    name_map = {str(u.id): (u.name or u.username) for u in users}
    return [name_map.get(i, i[:8]) for i in ids]


def get_or_create_profile(client: Client, owner_id: Optional[str] = None, source: str = "manual") -> CrmAccountProfile:
    profile = getattr(client, "crm_profile", None)
    if profile and not profile.is_deleted:
        return profile
    existing = CrmAccountProfile.objects.filter(client_id=client.id, is_deleted=False).first()
    if existing:
        return existing
    return CrmAccountProfile.objects.create(
        client=client,
        owner_id=owner_id,
        source=source,
        stage="prospect",
        pool_status="private",
    )


def sync_related_follow_times(
    related_type: str,
    related_id: str,
    *,
    last_follow_at: Optional[datetime] = None,
    next_follow_at: Optional[datetime] = None,
) -> None:
    """活动写入后回写线索/客户/商机跟进时间。"""
    now = last_follow_at or timezone.now()
    updates = {"last_follow_at": now}
    if next_follow_at is not None:
        updates["next_follow_at"] = next_follow_at

    if related_type == "lead":
        CrmLead.objects.filter(id=related_id, is_deleted=False).update(**updates)
    elif related_type == "opportunity":
        CrmOpportunity.objects.filter(id=related_id, is_deleted=False).update(**updates)
        opp = CrmOpportunity.objects.filter(id=related_id).first()
        if opp and opp.client_id:
            CrmAccountProfile.objects.filter(client_id=opp.client_id, is_deleted=False).update(**updates)
    elif related_type == "client":
        CrmAccountProfile.objects.filter(client_id=related_id, is_deleted=False).update(**updates)


@transaction.atomic
def convert_lead(request, lead: CrmLead, data) -> dict[str, Any]:
    """线索转客户（可选建商机、写入联系人）。"""
    if lead.status != "open":
        raise HttpError(400, "仅跟进中的线索可转化")

    user = request.auth
    client = None
    if data.client_id:
        client = Client.objects.filter(id=data.client_id, is_deleted=False).first()
        if not client:
            raise HttpError(404, "指定客户不存在")
    else:
        # 按手机号去重合并
        if lead.phone:
            client = Client.objects.filter(phone=lead.phone, is_deleted=False).first()
        if not client:
            number = Client.get_number()
            client = Client.objects.create(
                number=number,
                name=lead.company or lead.name,
                contact=lead.name,
                phone=lead.phone,
                email=lead.email,
                remark=lead.remark,
                sys_creator_id=user.id,
            )

    profile = get_or_create_profile(client, owner_id=lead.owner_id or user.id, source=lead.source or "manual")
    if lead.owner_id and not profile.owner_id:
        profile.owner_id = lead.owner_id
        profile.save(update_fields=["owner_id", "sys_update_datetime"])

    contact = None
    if getattr(data, "create_contact", True):
        contact = upsert_contact_from_lead(
            request,
            client=client,
            lead=lead,
            role=getattr(data, "contact_role", None) or "other",
            as_primary=bool(getattr(data, "contact_as_primary", True)),
        )

    lead.status = "converted"
    lead.client = client
    lead.save(update_fields=["status", "client", "sys_update_datetime"])

    opportunity = None
    if data.create_opportunity:
        stage = None
        if data.stage_id:
            stage = CrmOpportunityStage.objects.filter(id=data.stage_id, is_deleted=False).first()
            if not stage:
                raise HttpError(404, "商机阶段不存在")
        else:
            stage = get_default_open_stage()

        opportunity = CrmOpportunity.objects.create(
            name=data.opportunity_name or f"{client.name}-商机",
            client=client,
            lead=lead,
            stage=stage,
            owner_id=lead.owner_id or user.id,
            amount=data.amount or lead.budget or Decimal("0"),
            win_rate=stage.win_rate,
            status="open",
            sys_creator_id=user.id,
        )

    return {
        "lead": lead,
        "client": client,
        "profile": profile,
        "opportunity": opportunity,
        "contact": contact,
    }


def sync_primary_contact_to_client(client: Client, contact: CrmContact) -> None:
    """主联系人回写 ERP Client 单联系人字段（兼容旧页面）。"""
    update_fields = []
    if client.contact != contact.name:
        client.contact = contact.name
        update_fields.append("contact")
    phone = contact.phone or ""
    if (client.phone or "") != phone:
        client.phone = contact.phone
        update_fields.append("phone")
    email = contact.email or ""
    if (client.email or "") != email and contact.email:
        client.email = contact.email
        update_fields.append("email")
    if update_fields:
        update_fields.append("sys_update_datetime")
        client.save(update_fields=update_fields)


def clear_other_primary(client_id: str, keep_id: Optional[str] = None) -> None:
    qs = CrmContact.objects.filter(client_id=client_id, is_deleted=False, is_primary=True)
    if keep_id:
        qs = qs.exclude(id=keep_id)
    qs.update(is_primary=False)


@transaction.atomic
def create_contact(request, data) -> CrmContact:
    client = Client.objects.filter(id=data.client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "联系人姓名不能为空")
    role = data.role if data.role in dict(CrmContact.ROLE_CHOICES) else "other"
    is_primary = bool(data.is_primary)
    # 首个联系人自动设为主联系人
    existing_count = CrmContact.objects.filter(client_id=client.id, is_deleted=False).count()
    if existing_count == 0:
        is_primary = True
    if is_primary:
        clear_other_primary(str(client.id))

    contact = CrmContact.objects.create(
        client=client,
        name=name,
        phone=(data.phone or None),
        email=(data.email or None),
        title=(data.title or None),
        role=role,
        is_primary=is_primary,
        wecom_external_userid=(data.wecom_external_userid or None),
        remark=(data.remark or None),
        sys_creator_id=getattr(request.auth, "id", None),
    )
    if contact.is_primary:
        sync_primary_contact_to_client(client, contact)
    return contact


@transaction.atomic
def update_contact(request, contact: CrmContact, data) -> CrmContact:
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "联系人姓名不能为空")
    if str(data.client_id) != str(contact.client_id):
        raise HttpError(400, "不可更改联系人所属客户")

    role = data.role if data.role in dict(CrmContact.ROLE_CHOICES) else contact.role
    is_primary = bool(data.is_primary)
    if is_primary:
        clear_other_primary(str(contact.client_id), keep_id=str(contact.id))
    elif contact.is_primary and not is_primary:
        # 取消主联系人时，若还有其他人则要求另设；否则保持主联系人
        others = CrmContact.objects.filter(
            client_id=contact.client_id, is_deleted=False
        ).exclude(id=contact.id)
        if others.exists():
            raise HttpError(400, "请先将其他联系人设为主联系人")
        is_primary = True

    contact.name = name
    contact.phone = data.phone or None
    contact.email = data.email or None
    contact.title = data.title or None
    contact.role = role
    contact.is_primary = is_primary
    contact.wecom_external_userid = data.wecom_external_userid or None
    contact.remark = data.remark or None
    contact.sys_modifier_id = getattr(request.auth, "id", None)
    contact.save()
    if contact.is_primary:
        sync_primary_contact_to_client(contact.client, contact)
    return contact


@transaction.atomic
def set_primary_contact(request, contact: CrmContact) -> CrmContact:
    if contact.is_deleted:
        raise HttpError(404, "联系人不存在")
    clear_other_primary(str(contact.client_id), keep_id=str(contact.id))
    contact.is_primary = True
    contact.sys_modifier_id = getattr(request.auth, "id", None)
    contact.save(update_fields=["is_primary", "sys_modifier_id", "sys_update_datetime"])
    sync_primary_contact_to_client(contact.client, contact)
    return contact


@transaction.atomic
def delete_contact(contact: CrmContact) -> CrmContact:
    was_primary = contact.is_primary
    client_id = contact.client_id
    contact.is_deleted = True
    contact.is_primary = False
    contact.save(update_fields=["is_deleted", "is_primary", "sys_update_datetime"])
    if was_primary:
        nxt = (
            CrmContact.objects.filter(client_id=client_id, is_deleted=False)
            .order_by("sys_create_datetime")
            .first()
        )
        if nxt:
            nxt.is_primary = True
            nxt.save(update_fields=["is_primary", "sys_update_datetime"])
            sync_primary_contact_to_client(nxt.client, nxt)
    return contact


def upsert_contact_from_lead(
    request,
    *,
    client: Client,
    lead: CrmLead,
    role: str = "other",
    as_primary: bool = True,
) -> Optional[CrmContact]:
    """线索转化时写入/合并联系人（按手机号优先匹配）。"""
    name = (lead.name or "").strip()
    if not name:
        return None
    role = role if role in dict(CrmContact.ROLE_CHOICES) else "other"
    existing = None
    if lead.phone:
        existing = CrmContact.objects.filter(
            client_id=client.id, phone=lead.phone, is_deleted=False
        ).first()
    if not existing:
        existing = CrmContact.objects.filter(
            client_id=client.id, name=name, is_deleted=False
        ).first()

    if existing:
        changed = False
        if lead.email and existing.email != lead.email:
            existing.email = lead.email
            changed = True
        if lead.phone and existing.phone != lead.phone:
            existing.phone = lead.phone
            changed = True
        if as_primary and not existing.is_primary:
            clear_other_primary(str(client.id), keep_id=str(existing.id))
            existing.is_primary = True
            changed = True
        if changed:
            existing.sys_modifier_id = getattr(request.auth, "id", None)
            existing.save()
            if existing.is_primary:
                sync_primary_contact_to_client(client, existing)
        return existing

    if as_primary:
        clear_other_primary(str(client.id))
    elif not CrmContact.objects.filter(client_id=client.id, is_deleted=False).exists():
        as_primary = True

    contact = CrmContact.objects.create(
        client=client,
        name=name,
        phone=lead.phone,
        email=lead.email,
        role=role,
        is_primary=as_primary,
        remark=lead.remark,
        sys_creator_id=getattr(request.auth, "id", None),
    )
    if contact.is_primary:
        sync_primary_contact_to_client(client, contact)
    return contact


def list_contacts_for_client(client_id: str) -> list[CrmContact]:
    return list(
        CrmContact.objects.filter(client_id=client_id, is_deleted=False)
        .select_related("client")
        .order_by("-is_primary", "sys_create_datetime")
    )


def filter_contacts(qs: QuerySet, filters) -> QuerySet:
    keyword = getattr(filters, "keyword", None)
    if keyword:
        kw = keyword.strip()
        if kw:
            qs = qs.filter(Q(name__icontains=kw) | Q(phone__icontains=kw) | Q(email__icontains=kw))
    return qs


@transaction.atomic
def move_opportunity(opportunity: CrmOpportunity, stage_id: str) -> CrmOpportunity:
    stage = CrmOpportunityStage.objects.filter(id=stage_id, is_deleted=False, is_active=True).first()
    if not stage:
        raise HttpError(404, "商机阶段不存在或未启用")
    # 阶段门槛
    amount = opportunity.amount or Decimal("0")
    if stage.require_amount and amount <= 0:
        raise HttpError(400, f"进入「{stage.name}」需填写预计金额")
    if stage.min_amount is not None and amount < stage.min_amount:
        raise HttpError(400, f"进入「{stage.name}」金额需 ≥ {stage.min_amount}")
    if stage.require_next_follow and not opportunity.next_follow_at:
        raise HttpError(400, f"进入「{stage.name}」需设置下次跟进时间")

    opportunity.stage = stage
    opportunity.win_rate = stage.win_rate
    opportunity.stage_entered_at = timezone.now()
    if stage.is_won:
        opportunity.status = "won"
    elif stage.is_lost:
        opportunity.status = "lost"
    else:
        opportunity.status = "open"
        opportunity.lost_reason = None
    opportunity.save()
    return opportunity


@transaction.atomic
def win_opportunity(request, opportunity: CrmOpportunity, data) -> CrmOpportunity:
    won_stage = CrmOpportunityStage.objects.filter(is_won=True, is_active=True, is_deleted=False).first()
    if not won_stage:
        ensure_default_stages(request)
        won_stage = CrmOpportunityStage.objects.filter(is_won=True, is_active=True, is_deleted=False).first()

    quote_id = getattr(data, "quote_id", None)
    if quote_id:
        from core.crm import crm_quote_service as quote_svc
        from core.crm.crm_model import CrmQuote

        quote = CrmQuote.objects.filter(id=quote_id, is_deleted=False).first()
        if not quote:
            raise HttpError(404, "报价单不存在")
        if str(quote.client_id) != str(opportunity.client_id):
            raise HttpError(400, "报价客户与商机不一致")
        if quote.opportunity_id and str(quote.opportunity_id) != str(opportunity.id):
            raise HttpError(400, "报价未关联本商机")
        if not quote.opportunity_id:
            quote.opportunity = opportunity
            quote.save(update_fields=["opportunity", "sys_update_datetime"])
        if not data.warehouse_id and not quote.sales_order_id:
            raise HttpError(400, "报价转销售单需要 warehouse_id")
        if not quote.sales_order_id:
            result = quote_svc.convert_quote_to_sales_order(request, quote, data.warehouse_id)
            opportunity.sales_order_id = result["sales_order_id"]
            opportunity.amount = result["quote"].amount
        else:
            opportunity.sales_order_id = quote.sales_order_id
            opportunity.amount = quote.amount or opportunity.amount
    elif data.sales_order_id:
        order = SalesOrder.objects.filter(id=data.sales_order_id, is_deleted=False).first()
        if not order:
            raise HttpError(404, "销售订单不存在")
        if str(order.client_id) != str(opportunity.client_id):
            raise HttpError(400, "销售订单客户与商机不一致")
        opportunity.sales_order = order
        # S117/审计#19：赢单金额以实际订单为准，CRM/ERP 对账同源——
        # 原实现保留商机自报 amount（自注「仅参考」），与 ERP 对账恒有差
        if order.total_amount:
            opportunity.amount = order.total_amount
    elif data.create_draft_order:
        if not data.warehouse_id:
            raise HttpError(400, "创建草稿销售单需要 warehouse_id")
        from core.erp.base_model import Warehouse

        warehouse = Warehouse.objects.filter(id=data.warehouse_id, is_deleted=False).first()
        if not warehouse:
            raise HttpError(404, "仓库不存在")
        number = SalesOrder.get_number() if hasattr(SalesOrder, "get_number") else f"SO{timezone.now().strftime('%Y%m%d%H%M%S')}"
        order = SalesOrder.objects.create(
            number=number,
            client_id=opportunity.client_id,
            warehouse_id=data.warehouse_id,
            contact=opportunity.client.contact,
            phone=opportunity.client.phone,
            order_date=date.today(),
            total_amount=opportunity.amount or Decimal("0"),
            status="draft",
            remark=f"CRM商机赢单自动创建: {opportunity.name}",
            sys_creator_id=request.auth.id,
        )
        opportunity.sales_order = order
    else:
        # S114 审计#18：三个分支全空时原实现直接标 won——商机可以
        # 无任何销售订单凭空赢单，销售漏斗失真。赢单必须有订单来源。
        raise HttpError(
            400,
            "赢单必须关联销售订单：请提供报价单（quote_id）、"
            "销售订单（sales_order_id）或选择创建草稿订单（create_draft_order）",
        )

    if won_stage:
        opportunity.stage = won_stage
        opportunity.win_rate = won_stage.win_rate
    opportunity.status = "won"
    opportunity.save()

    CrmAccountProfile.objects.filter(client_id=opportunity.client_id, is_deleted=False).update(
        stage="won",
        last_follow_at=timezone.now(),
    )
    return opportunity


@transaction.atomic
def lose_opportunity(opportunity: CrmOpportunity, lost_reason: str = "", lost_reason_code: str | None = None) -> CrmOpportunity:
    code = (lost_reason_code or "").strip()
    text = (lost_reason or "").strip()
    if code:
        reason = CrmLostReason.objects.filter(code=code, is_deleted=False, is_active=True).first()
        if not reason:
            raise HttpError(400, "输单原因不存在或未启用")
        text = reason.name if not text else f"{reason.name}：{text}"
        opportunity.lost_reason_code = code
    elif not text:
        raise HttpError(400, "请选择或填写输单原因")
    else:
        opportunity.lost_reason_code = None
    lost_stage = CrmOpportunityStage.objects.filter(is_lost=True, is_active=True, is_deleted=False).first()
    if lost_stage:
        opportunity.stage = lost_stage
        opportunity.win_rate = lost_stage.win_rate
    opportunity.status = "lost"
    opportunity.lost_reason = text[:256]
    opportunity.save()
    return opportunity


def _iso_at(value) -> Optional[str]:
    if value is None:
        return None
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _timeline_item(
    *,
    type_: str,
    id_: str,
    title: str,
    occurred_at=None,
    phase: Optional[str] = None,
    amount=None,
    status: Optional[str] = None,
    stage: Optional[str] = None,
    subtitle: Optional[str] = None,
    ref_no: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "type": type_,
        "id": str(id_),
        "title": title,
        "subtitle": subtitle,
        "phase": phase,
        "amount": amount,
        "status": status,
        "stage": stage,
        "ref_no": ref_no,
        "occurred_at": _iso_at(occurred_at),
    }


def build_customer_360(client_id: str) -> dict[str, Any]:
    """客户 360：档案 + 线索→报价→订单→出库→收款全链路时间线。"""
    client = Client.objects.filter(id=client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")

    profile = CrmAccountProfile.objects.filter(client_id=client_id, is_deleted=False).select_related("owner").first()
    pos_customer = PosCustomer.objects.filter(client_id=client_id, is_deleted=False).first()

    leads = list(
        CrmLead.objects.filter(client_id=client_id, is_deleted=False)
        .select_related("owner")
        .order_by("-sys_create_datetime")[:20]
    )
    quotes = list(
        CrmQuote.objects.filter(client_id=client_id, is_deleted=False)
        .select_related("opportunity", "owner")
        .order_by("-sys_create_datetime")[:20]
    )
    sales_orders = list(
        SalesOrder.objects.filter(client_id=client_id, is_deleted=False)
        .order_by("-order_date", "-sys_create_datetime")[:20]
        .values("id", "number", "order_date", "total_amount", "status", "sys_create_datetime")
    )
    sales_outs = list(
        SalesOut.objects.filter(client_id=client_id, is_deleted=False)
        .order_by("-out_date", "-sys_create_datetime")[:20]
        .values("id", "number", "out_date", "total_amount", "status", "sales_order_id", "sys_create_datetime")
    )
    receipts = list(
        Receipt.objects.filter(client_id=client_id, is_deleted=False)
        .order_by("-receipt_date", "-sys_create_datetime")[:20]
        .values("id", "number", "receipt_date", "total_amount", "status", "sys_create_datetime")
    )
    pos_orders = list(
        PosOrder.objects.filter(client_id=client_id, is_deleted=False)
        .order_by("-order_date", "-sys_create_datetime")[:20]
        .values("id", "number", "order_date", "total_amount", "order_status", "sys_create_datetime")
    )
    opportunities = list(
        CrmOpportunity.objects.filter(client_id=client_id, is_deleted=False)
        .select_related("stage", "owner")
        .order_by("-sys_create_datetime")[:20]
    )
    tickets = list(
        CrmTicket.objects.filter(client_id=client_id, is_deleted=False)
        .select_related("assignee")
        .order_by("-sys_create_datetime")[:20]
    )
    activities = list(
        CrmActivity.objects.filter(related_type="client", related_id=str(client_id), is_deleted=False)
        .select_related("owner")
        .order_by("-sys_create_datetime")[:30]
    )
    # 也带上该客户商机 / 线索上的活动
    opp_ids = [str(o.id) for o in opportunities]
    lead_ids = [str(x.id) for x in leads]
    extra_related = []
    if opp_ids:
        extra_related.append(("opportunity", opp_ids))
    if lead_ids:
        extra_related.append(("lead", lead_ids))
    for related_type, ids in extra_related:
        activities.extend(
            list(
                CrmActivity.objects.filter(
                    related_type=related_type, related_id__in=ids, is_deleted=False
                )
                .select_related("owner")
                .order_by("-sys_create_datetime")[:20]
            )
        )

    timeline: list[dict[str, Any]] = []

    for lead in leads:
        timeline.append(
            _timeline_item(
                type_="lead",
                id_=str(lead.id),
                title=f"线索 {lead.name}",
                occurred_at=lead.sys_create_datetime,
                phase="lead",
                status=lead.status,
                subtitle=lead.company or lead.source,
                ref_no=None,
            )
        )
        if lead.status == "converted":
            timeline.append(
                _timeline_item(
                    type_="lead_converted",
                    id_=f"{lead.id}-converted",
                    title=f"线索转化：{lead.name}",
                    occurred_at=lead.sys_update_datetime or lead.sys_create_datetime,
                    phase="qualify",
                    status="converted",
                    subtitle="转为客户/商机",
                )
            )

    for opp in opportunities:
        timeline.append(
            _timeline_item(
                type_="opportunity",
                id_=str(opp.id),
                title=opp.name,
                occurred_at=opp.sys_create_datetime,
                phase="qualify",
                amount=opp.amount,
                status=opp.status,
                stage=opp.stage.name if opp.stage_id else None,
                subtitle=(opp.owner.name or opp.owner.username) if opp.owner_id else None,
            )
        )
        if opp.status in ("won", "lost") and opp.sys_update_datetime:
            timeline.append(
                _timeline_item(
                    type_="opportunity_closed",
                    id_=f"{opp.id}-{opp.status}",
                    title=f"{'赢单' if opp.status == 'won' else '输单'}：{opp.name}",
                    occurred_at=opp.sys_update_datetime,
                    phase="contract" if opp.status == "won" else "qualify",
                    amount=opp.amount,
                    status=opp.status,
                    stage=opp.stage.name if opp.stage_id else None,
                )
            )

    for q in quotes:
        when = q.accepted_at or q.sent_at or q.sys_create_datetime
        phase = "proposal"
        if q.status == "accepted":
            phase = "negotiate"
        timeline.append(
            _timeline_item(
                type_="quote",
                id_=str(q.id),
                title=f"报价 {q.quote_no}",
                occurred_at=when,
                phase=phase,
                amount=q.amount,
                status=q.status,
                subtitle=q.name,
                ref_no=q.quote_no,
            )
        )

    for so in sales_orders:
        timeline.append(
            _timeline_item(
                type_="sales_order",
                id_=str(so["id"]),
                title=f"销售单 {so['number']}",
                occurred_at=so["order_date"] or so["sys_create_datetime"],
                phase="contract",
                amount=so["total_amount"],
                status=so["status"],
                ref_no=so["number"],
            )
        )

    for sout in sales_outs:
        timeline.append(
            _timeline_item(
                type_="sales_out",
                id_=str(sout["id"]),
                title=f"销售出库 {sout['number']}",
                occurred_at=sout["out_date"] or sout["sys_create_datetime"],
                phase="delivery",
                amount=sout["total_amount"],
                status=sout["status"],
                ref_no=sout["number"],
            )
        )

    for rec in receipts:
        timeline.append(
            _timeline_item(
                type_="receipt",
                id_=str(rec["id"]),
                title=f"收款 {rec['number']}",
                occurred_at=rec["receipt_date"] or rec["sys_create_datetime"],
                phase="collection",
                amount=rec["total_amount"],
                status=rec["status"],
                ref_no=rec["number"],
            )
        )

    for po in pos_orders:
        timeline.append(
            _timeline_item(
                type_="pos_order",
                id_=str(po["id"]),
                title=f"POS单 {po['number']}",
                occurred_at=po["order_date"] or po["sys_create_datetime"],
                phase="collection",
                amount=po["total_amount"],
                status=po["order_status"],
                ref_no=po["number"],
            )
        )

    for act in activities:
        act_type = act.activity_type or "activity"
        phase = "qualify"
        if act_type == "collection":
            phase = "collection"
        elif act_type == "visit":
            phase = "qualify"
        timeline.append(
            _timeline_item(
                type_=act_type if act_type in ("follow", "visit", "task", "collection") else "activity",
                id_=str(act.id),
                title=act.title,
                occurred_at=act.done_at or act.sys_create_datetime,
                phase=phase,
                status=act.status,
                subtitle=(act.owner.name or act.owner.username) if act.owner_id else None,
            )
        )

    for tk in tickets:
        timeline.append(
            _timeline_item(
                type_="ticket",
                id_=str(tk.id),
                title=f"{tk.ticket_no} {tk.subject}",
                occurred_at=tk.sys_create_datetime,
                phase="delivery",
                status=tk.status,
                subtitle=tk.ticket_type,
                ref_no=tk.ticket_no,
            )
        )

    timeline.sort(key=lambda x: x.get("occurred_at") or "", reverse=True)

    # 去重：同一 id+type 只留一条（活动可能重复拉取）
    seen = set()
    deduped = []
    for item in timeline:
        key = (item.get("type"), item.get("id"))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    timeline = deduped

    contacts = list_contacts_for_client(client_id)

    phase_summary = {
        "lead": sum(1 for x in timeline if x.get("phase") == "lead"),
        "qualify": sum(1 for x in timeline if x.get("phase") == "qualify"),
        "proposal": sum(1 for x in timeline if x.get("phase") == "proposal"),
        "negotiate": sum(1 for x in timeline if x.get("phase") == "negotiate"),
        "contract": sum(1 for x in timeline if x.get("phase") == "contract"),
        "delivery": sum(1 for x in timeline if x.get("phase") == "delivery"),
        "collection": sum(1 for x in timeline if x.get("phase") == "collection"),
    }

    return {
        "client": {
            "id": str(client.id),
            "number": client.number,
            "name": client.name,
            "phone": client.phone,
            "email": client.email,
            "contact": client.contact,
            "level": client.level,
            "address": client.address,
            "arrears_amount": client.arrears_amount,
            "credit_limit": client.credit_limit,
        },
        "finance": _client_finance_summary(client),
        "contacts": [
            {
                "id": str(c.id),
                "name": c.name,
                "phone": c.phone,
                "email": c.email,
                "title": c.title,
                "role": c.role,
                "is_primary": c.is_primary,
                "remark": c.remark,
            }
            for c in contacts
        ],
        "profile": {
            "id": str(profile.id) if profile else None,
            "owner_id": str(profile.owner_id) if profile and profile.owner_id else None,
            "owner_name": (profile.owner.name or profile.owner.username) if profile and profile.owner_id else None,
            "source": profile.source if profile else None,
            "stage": profile.stage if profile else None,
            "pool_status": profile.pool_status if profile else None,
            "tags": profile.tags if profile else [],
            "collaborator_ids": [str(x) for x in (profile.collaborator_ids or []) if x] if profile else [],
            "collaborator_names": resolve_collaborator_names(
                profile.collaborator_ids if profile else None
            ),
            "wecom_external_userid": profile.wecom_external_userid if profile else None,
            "last_follow_at": profile.last_follow_at.isoformat() if profile and profile.last_follow_at else None,
            "next_follow_at": profile.next_follow_at.isoformat() if profile and profile.next_follow_at else None,
            "remark": profile.remark if profile else None,
        }
        if profile
        else None,
        "pos_customer": {
            "id": str(pos_customer.id),
            "total_consumption": pos_customer.total_consumption,
            "total_orders": pos_customer.total_orders,
            "total_points": pos_customer.total_points,
            "balance": getattr(pos_customer, "balance", None),
        }
        if pos_customer
        else None,
        "leads": [
            {
                "id": str(x.id),
                "name": x.name,
                "status": x.status,
                "source": x.source,
                "company": x.company,
                "owner_name": (x.owner.name or x.owner.username) if x.owner_id else None,
            }
            for x in leads
        ],
        "quotes": [
            {
                "id": str(q.id),
                "quote_no": q.quote_no,
                "name": q.name,
                "status": q.status,
                "amount": q.amount,
                "opportunity_id": str(q.opportunity_id) if q.opportunity_id else None,
            }
            for q in quotes
        ],
        "opportunities": [
            {
                "id": str(o.id),
                "name": o.name,
                "amount": o.amount,
                "status": o.status,
                "stage_name": o.stage.name if o.stage_id else None,
                "owner_name": (o.owner.name or o.owner.username) if o.owner_id else None,
            }
            for o in opportunities
        ],
        "tickets": [
            {
                "id": str(t.id),
                "ticket_no": t.ticket_no,
                "subject": t.subject,
                "ticket_type": t.ticket_type,
                "status": t.status,
                "priority": t.priority,
                "assignee_name": (t.assignee.name or t.assignee.username) if t.assignee_id else None,
            }
            for t in tickets
        ],
        "sales_orders": [
            {
                "id": str(s["id"]),
                "number": s["number"],
                "order_date": s["order_date"].isoformat() if s["order_date"] else None,
                "total_amount": s["total_amount"],
                "status": s["status"],
            }
            for s in sales_orders
        ],
        "sales_outs": [
            {
                "id": str(s["id"]),
                "number": s["number"],
                "out_date": s["out_date"].isoformat() if s["out_date"] else None,
                "total_amount": s["total_amount"],
                "status": s["status"],
            }
            for s in sales_outs
        ],
        "receipts": [
            {
                "id": str(r["id"]),
                "number": r["number"],
                "receipt_date": r["receipt_date"].isoformat() if r["receipt_date"] else None,
                "total_amount": r["total_amount"],
                "status": r["status"],
            }
            for r in receipts
        ],
        "pos_orders": [
            {
                "id": str(p["id"]),
                "number": p["number"],
                "order_date": p["order_date"].isoformat() if p["order_date"] else None,
                "total_amount": p["total_amount"],
                "order_status": p["order_status"],
            }
            for p in pos_orders
        ],
        "journey_phases": [
            {"key": "lead", "name": "线索"},
            {"key": "qualify", "name": "商机确认"},
            {"key": "proposal", "name": "方案报价"},
            {"key": "negotiate", "name": "谈判"},
            {"key": "contract", "name": "签约/销售单"},
            {"key": "delivery", "name": "交付出库"},
            {"key": "collection", "name": "回款"},
        ],
        "phase_summary": phase_summary,
        "timeline": timeline[:80],
    }


def filter_accounts(qs: QuerySet, filters) -> QuerySet:
    keyword = getattr(filters, "keyword", None)
    if keyword:
        qs = qs.filter(
            Q(client__name__icontains=keyword)
            | Q(client__phone__icontains=keyword)
            | Q(client__number__icontains=keyword)
            | Q(remark__icontains=keyword)
        )
    return qs


def filter_leads(qs: QuerySet, filters) -> QuerySet:
    keyword = getattr(filters, "keyword", None)
    if keyword:
        qs = qs.filter(
            Q(name__icontains=keyword)
            | Q(company__icontains=keyword)
            | Q(phone__icontains=keyword)
            | Q(remark__icontains=keyword)
        )
    return qs


def filter_opportunities(qs: QuerySet, filters) -> QuerySet:
    keyword = getattr(filters, "keyword", None)
    if keyword:
        qs = qs.filter(Q(name__icontains=keyword) | Q(client__name__icontains=keyword) | Q(remark__icontains=keyword))
    return qs


# ---------- 公海池 C-09 ----------
# 默认规则（后续可迁入 SystemConfig）
POOL_RECLAIM_DAYS_DEFAULT = 30
POOL_RECLAIM_DAYS_BY_LEVEL = {
    "normal": 30,
    "silver": 45,
    "gold": 60,
    "platinum": 90,
    "diamond": None,  # None = 免入公海
}
POOL_CLAIM_DAILY_LIMIT = 20
POOL_PRIVATE_LIMIT = 100
POOL_PROTECT_DAYS = 7


def get_pool_rules() -> dict:
    """公海规则：默认值 + system_config 覆盖。"""
    import json

    from core.system_config.system_config_model import SystemConfigItem

    rules = {
        "reclaim_days_default": POOL_RECLAIM_DAYS_DEFAULT,
        "reclaim_days_by_level": dict(POOL_RECLAIM_DAYS_BY_LEVEL),
        "claim_daily_limit": POOL_CLAIM_DAILY_LIMIT,
        "private_limit": POOL_PRIVATE_LIMIT,
        "protect_days": POOL_PROTECT_DAYS,
        "skip_open_opportunity": True,
    }
    item = SystemConfigItem.objects.filter(group="crm", key="pool_rules", is_deleted=False).first()
    if item and item.value:
        try:
            stored = json.loads(item.value)
        except (TypeError, ValueError):
            stored = {}
        if isinstance(stored, dict):
            for key in (
                "reclaim_days_default",
                "claim_daily_limit",
                "private_limit",
                "protect_days",
                "skip_open_opportunity",
            ):
                if key in stored and stored[key] is not None:
                    rules[key] = stored[key]
            if isinstance(stored.get("reclaim_days_by_level"), dict):
                rules["reclaim_days_by_level"].update(stored["reclaim_days_by_level"])
    days = int(rules["reclaim_days_default"] or 0)
    protect = int(rules["protect_days"] or 0)
    claim_limit = int(rules["claim_daily_limit"] or 0)
    private_limit = int(rules["private_limit"] or 0)
    skip = "不会" if rules.get("skip_open_opportunity") else "仍会"
    rules["summary"] = (
        f"私海客户超过 {days} 天未跟进会进入公海。"
        f"领取后 {protect} 天保护期内不会被回收。"
        f"每人每天最多领取 {claim_limit} 个，私海最多持有 {private_limit} 个。"
        f"有进行中商机的客户{skip}被自动回收。"
        "钻石等级默认免入公海。"
    )
    return rules


def update_pool_rules(request, data) -> dict:
    import json

    from core.system_config.system_config_model import SystemConfigItem

    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可修改公海规则")

    def _pos(name, value, lo=1, hi=3650):
        try:
            n = int(value)
        except (TypeError, ValueError):
            raise HttpError(400, f"{name} 必须是整数")
        if n < lo or n > hi:
            raise HttpError(400, f"{name} 需在 {lo}-{hi} 之间")
        return n

    payload = {
        "reclaim_days_default": _pos("未跟进天数", data.reclaim_days_default, 1, 365),
        "protect_days": _pos("保护期天数", data.protect_days, 0, 365),
        "claim_daily_limit": _pos("每日领取上限", data.claim_daily_limit, 1, 500),
        "private_limit": _pos("私海上限", data.private_limit, 1, 5000),
        "skip_open_opportunity": bool(data.skip_open_opportunity),
    }
    item = SystemConfigItem.objects.filter(group="crm", key="pool_rules").first()
    if item:
        item.value = json.dumps(payload, ensure_ascii=False)
        item.is_deleted = False
        item.sys_modifier_id = request.auth.id
        item.save(update_fields=["value", "is_deleted", "sys_modifier_id", "sys_update_datetime"])
    else:
        SystemConfigItem.objects.create(
            group="crm",
            key="pool_rules",
            value=json.dumps(payload, ensure_ascii=False),
            sys_creator_id=request.auth.id,
        )
    return get_pool_rules()


def _reclaim_days_for_client(client: Client) -> Optional[int]:
    rules = get_pool_rules()
    level = (client.level or "normal").lower()
    mapping = rules.get("reclaim_days_by_level") or {}
    if level in mapping:
        return mapping[level]
    return int(rules["reclaim_days_default"])


def _anchor_follow_time(profile: CrmAccountProfile) -> datetime:
    return profile.last_follow_at or profile.sys_create_datetime or timezone.now()


def release_to_public(profile: CrmAccountProfile, *, reason: str = "reclaim", operator_id: Optional[str] = None) -> CrmAccountProfile:
    now = timezone.now()
    profile.pool_status = "public"
    profile.owner_id = None
    profile.pool_entered_at = now
    profile.sys_modifier_id = operator_id
    profile.save(
        update_fields=[
            "pool_status",
            "owner_id",
            "pool_entered_at",
            "sys_modifier_id",
            "sys_update_datetime",
        ]
    )
    CrmActivity.objects.create(
        activity_type="follow",
        related_type="client",
        related_id=str(profile.client_id),
        title="进入公海",
        content=reason,
        status="done",
        done_at=now,
        channel="pool",
        owner_id=operator_id,
        sys_creator_id=operator_id,
    )
    return profile


def take_from_public(
    profile: CrmAccountProfile,
    owner_id: str,
    *,
    reason: str = "claim",
    operator_id: Optional[str] = None,
) -> CrmAccountProfile:
    now = timezone.now()
    protect_days = int(get_pool_rules().get("protect_days") or POOL_PROTECT_DAYS)
    protect_until = now + timedelta(days=protect_days)
    profile.pool_status = "private"
    profile.owner_id = owner_id
    profile.last_claimed_at = now
    profile.pool_protected_until = protect_until
    profile.pool_entered_at = None
    profile.sys_modifier_id = operator_id or owner_id
    profile.save(
        update_fields=[
            "pool_status",
            "owner_id",
            "last_claimed_at",
            "pool_protected_until",
            "pool_entered_at",
            "sys_modifier_id",
            "sys_update_datetime",
        ]
    )
    CrmActivity.objects.create(
        activity_type="follow",
        related_type="client",
        related_id=str(profile.client_id),
        title="公海领取" if reason == "claim" else "公海分配",
        content=reason,
        status="done",
        done_at=now,
        channel="pool",
        owner_id=owner_id,
        sys_creator_id=operator_id or owner_id,
    )
    return profile


def count_private_owned(owner_id: str) -> int:
    return CrmAccountProfile.objects.filter(
        is_deleted=False, pool_status="private", owner_id=owner_id
    ).count()


def count_claimed_today(owner_id: str) -> int:
    now = timezone.now()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return CrmAccountProfile.objects.filter(
        is_deleted=False,
        owner_id=owner_id,
        last_claimed_at__gte=today_start,
    ).count()


def reclaim_stale_accounts(*, dry_run: bool = False) -> dict:
    """按跟进逾期回收私海客户入公海。"""
    from core.crm.crm_notify_service import notify_by_intent

    now = timezone.now()
    qs = (
        CrmAccountProfile.objects.filter(is_deleted=False, pool_status="private")
        .select_related("client")
        .exclude(pool_protected_until__gt=now)
    )
    reclaimed_ids: list[str] = []
    items: list[dict] = []
    skipped = 0
    skipped_open = 0
    rules = get_pool_rules()
    skip_open = bool(rules.get("skip_open_opportunity"))
    for profile in qs.iterator():
        days = _reclaim_days_for_client(profile.client)
        if days is None:
            skipped += 1
            continue
        if skip_open and CrmOpportunity.objects.filter(
            client_id=profile.client_id, status="open", is_deleted=False
        ).exists():
            skipped_open += 1
            continue
        anchor = _anchor_follow_time(profile)
        idle = (now - anchor).days
        if idle < days:
            continue
        reason = f"超过 {days} 天未跟进（已 {idle} 天）"
        items.append(
            {
                "id": str(profile.id),
                "client_name": getattr(profile.client, "name", "") or "",
                "reason": reason,
            }
        )
        if dry_run:
            reclaimed_ids.append(str(profile.id))
            continue
        prev_owner = str(profile.owner_id) if profile.owner_id else None
        client_name = getattr(profile.client, "name", "") or str(profile.client_id)
        release_to_public(profile, reason=reason)
        reclaimed_ids.append(str(profile.id))
        if prev_owner:
            try:
                notify_by_intent(
                    "crm_pool_reclaim",
                    recipient_ids=[prev_owner],
                    title="客户已回收至公海",
                    content=f"客户「{client_name}」因超过 {days} 天未跟进已进入公海。",
                    link_type="crm_account",
                    link_id=str(profile.id),
                )
            except Exception:  # noqa: BLE001
                pass
    return {
        "count": len(reclaimed_ids),
        "ids": reclaimed_ids,
        "items": items,
        "skipped_exempt": skipped,
        "skipped_open_opportunity": skipped_open,
        "dry_run": dry_run,
        "summary": rules.get("summary"),
    }


def claim_account(request, profile_id: str) -> CrmAccountProfile:
    user = request.auth
    profile = (
        CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False, pool_status="public")
        .select_related("client")
        .first()
    )
    if not profile:
        raise HttpError(404, "公海客户不存在")

    rules = get_pool_rules()
    if count_claimed_today(str(user.id)) >= int(rules["claim_daily_limit"]):
        raise HttpError(400, f"今日领取已达上限（{rules['claim_daily_limit']}）。{rules['summary']}")
    if count_private_owned(str(user.id)) >= int(rules["private_limit"]):
        raise HttpError(400, f"私海上限已满（{rules['private_limit']}）。{rules['summary']}")

    return take_from_public(profile, str(user.id), reason="claim", operator_id=str(user.id))


def assign_accounts(request, profile_ids: list[str], owner_id: str) -> dict:
    user = request.auth
    if not getattr(user, "is_superuser", False):
        raise HttpError(403, "仅管理员可批量分配公海客户")
    if not profile_ids:
        raise HttpError(400, "请选择客户")
    if not owner_id:
        raise HttpError(400, "请指定负责人")

    rules = get_pool_rules()
    remain_slots = int(rules["private_limit"]) - count_private_owned(owner_id)
    if remain_slots <= 0:
        raise HttpError(400, f"目标用户私海上限已满（{rules['private_limit']}）")

    assigned = []
    for pid in profile_ids[:remain_slots]:
        profile = CrmAccountProfile.objects.filter(
            id=pid, is_deleted=False, pool_status="public"
        ).first()
        if not profile:
            continue
        take_from_public(profile, owner_id, reason="assign", operator_id=str(user.id))
        assigned.append(str(profile.id))
    return {"count": len(assigned), "ids": assigned}


def release_account(request, profile_id: str, reason: str = "manual_release") -> CrmAccountProfile:
    """负责人或超管主动释放到公海。"""
    user = request.auth
    profile = CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False).first()
    if not profile:
        raise HttpError(404, "档案不存在")
    if profile.pool_status == "public":
        return profile
    if not getattr(user, "is_superuser", False) and str(profile.owner_id) != str(user.id):
        raise HttpError(403, "无权释放该客户")
    return release_to_public(profile, reason=reason, operator_id=str(user.id))


# ---------- C-12 逾期任务推送 ----------
def notify_overdue_activities(channels: list[str] | None = None) -> dict[str, Any]:
    """扫描未完成且已逾期的任务，经通知编排推送（幂等：已通知过则跳过）。"""
    from core.crm.crm_notify_service import notify_by_intent

    now = timezone.now()
    qs = (
        CrmActivity.objects.filter(
            is_deleted=False,
            activity_type__in=["task", "collection"],
            status="open",
            due_at__lt=now,
            overdue_notified_at__isnull=True,
            owner_id__isnull=False,
        )
        .select_related("owner")
        .order_by("due_at")[:200]
    )
    notified = 0
    failed = 0
    for act in qs:
        title = f"CRM待办逾期：{act.title}"
        content = f"任务已逾期，截止时间 {(act.due_at.isoformat() if act.due_at else '')}。请尽快处理。"
        try:
            result = notify_by_intent(
                "crm_activity_overdue",
                recipient_ids=[str(act.owner_id)],
                title=title,
                content=content,
                link_type="crm_activity",
                link_id=str(act.id),
                force_channels=channels,
            )
            if result.get("success") or result.get("skipped") != "no_recipients":
                act.overdue_notified_at = now
                act.save(update_fields=["overdue_notified_at", "sys_update_datetime"])
                notified += 1
            else:
                failed += 1
        except Exception:  # noqa: BLE001
            failed += 1
    return {"notified": notified, "failed": failed, "scanned": notified + failed}


def notify_activity_assigned(activity: CrmActivity) -> None:
    """新建待办时经通知编排通知负责人。"""
    if not activity.owner_id or activity.activity_type != "task":
        return
    from core.crm.crm_notify_service import notify_by_intent

    try:
        notify_by_intent(
            "crm_activity_assigned",
            recipient_ids=[str(activity.owner_id)],
            title=f"新的CRM待办：{activity.title}",
            content=activity.content or "您有一条新的跟进待办，请按时完成。",
            link_type="crm_activity",
            link_id=str(activity.id),
        )
    except Exception:  # noqa: BLE001
        pass


# ---------- C-13 售后工单 ----------
# 优先级 → (首响小时, 解决小时)
SLA_HOURS = {
    "urgent": (1, 8),
    "high": (4, 24),
    "medium": (8, 48),
    "low": (24, 72),
}

TICKET_OPEN_STATUSES = {
    "new",
    "assigned",
    "processing",
    "pending_visit",
    "visiting",
    "pending_parts",
    "pending_return",
    "pending_confirm",
    "escalated",
}

VISIT_TICKET_TYPES = {"repair", "install", "maintenance", "pickup"}
DEFAULT_WARRANTY_MONTHS = 12


def compute_ticket_sla(priority: str, created_at: datetime | None = None) -> tuple[datetime, datetime]:
    now = created_at or timezone.now()
    first_h, resolve_h = SLA_HOURS.get(priority) or SLA_HOURS["medium"]
    return now + timedelta(hours=first_h), now + timedelta(hours=resolve_h)


def create_ticket(request, data) -> CrmTicket:
    client = Client.objects.filter(id=data.client_id, is_deleted=False).first()
    if not client:
        raise HttpError(400, "客户不存在")
    priority = getattr(data, "priority", None) or "medium"
    sla_first, sla_resolve = compute_ticket_sla(priority)
    assignee_id = getattr(data, "assignee_id", None) or str(request.auth.id)
    status = "assigned" if assignee_id else "new"
    ticket = CrmTicket.objects.create(
        ticket_no=CrmTicket.get_number(),
        ticket_type=getattr(data, "ticket_type", None) or "consult",
        priority=priority,
        status=status,
        channel=getattr(data, "channel", None) or "manual",
        client_id=client.id,
        contact_name=getattr(data, "contact_name", None) or client.name,
        contact_phone=getattr(data, "contact_phone", None) or client.phone,
        subject=data.subject,
        description=getattr(data, "description", None),
        order_ref_type=getattr(data, "order_ref_type", None) or "none",
        order_ref_id=getattr(data, "order_ref_id", None),
        order_ref_no=getattr(data, "order_ref_no", None),
        goods_name=getattr(data, "goods_name", None),
        serial_no=getattr(data, "serial_no", None),
        warranty_status=getattr(data, "warranty_status", None) or "unknown",
        assignee_id=assignee_id,
        appointment_at=getattr(data, "appointment_at", None),
        address=getattr(data, "address", None) or client.address,
        sla_first_response_at=sla_first,
        sla_resolve_at=sla_resolve,
        remark=getattr(data, "remark", None),
        sys_creator_id=request.auth.id,
    )
    _notify_ticket(ticket, "新售后工单", f"工单 {ticket.ticket_no}：{ticket.subject}")
    return ticket


def assign_ticket(request, ticket: CrmTicket, assignee_id: str) -> CrmTicket:
    if not assignee_id:
        raise HttpError(400, "请指定处理人")
    ticket.assignee_id = assignee_id
    if ticket.status == "new":
        ticket.status = "assigned"
    ticket.sys_modifier_id = request.auth.id
    ticket.save(update_fields=["assignee_id", "status", "sys_modifier_id", "sys_update_datetime"])
    _notify_ticket(ticket, "工单已分派", f"工单 {ticket.ticket_no} 已分派给您：{ticket.subject}")
    return ticket


def transition_ticket(request, ticket: CrmTicket, to_status: str, *, note: str | None = None) -> CrmTicket:
    allowed = {
        "new": {"assigned", "processing", "pending_visit", "escalated", "closed"},
        "assigned": {"processing", "pending_visit", "pending_return", "pending_parts", "escalated", "closed"},
        "processing": {"pending_visit", "pending_return", "pending_parts", "pending_confirm", "escalated", "closed"},
        "pending_visit": {"visiting", "processing", "pending_parts", "pending_confirm", "escalated", "closed"},
        "visiting": {"pending_confirm", "processing", "pending_visit", "pending_parts", "escalated", "closed"},
        "pending_parts": {"processing", "pending_visit", "visiting", "pending_confirm", "escalated", "closed"},
        "pending_return": {"processing", "pending_confirm", "closed", "escalated"},
        "pending_confirm": {"closed", "processing", "escalated"},
        "escalated": {"processing", "assigned", "pending_visit", "closed"},
        "closed": set(),
    }
    if to_status not in allowed.get(ticket.status, set()):
        raise HttpError(400, f"状态不可从 {ticket.status} 变更为 {to_status}")

    # 上门类结案需签到+纪要（管理员仍可强制，见 require_visit_gate=False）
    if to_status == "closed" and ticket.ticket_type in VISIT_TICKET_TYPES:
        if not ticket.checkin_at or not (ticket.service_note or "").strip():
            if not getattr(request.auth, "is_superuser", False):
                raise HttpError(400, "上门工单结案前需完成签到并填写服务纪要")

    now = timezone.now()
    if ticket.first_responded_at is None and to_status in {
        "processing",
        "pending_visit",
        "visiting",
        "pending_return",
        "pending_confirm",
        "closed",
    }:
        ticket.first_responded_at = now

    ticket.status = to_status
    if note:
        ticket.result_note = note
    if to_status == "closed":
        ticket.resolved_at = now
        if note:
            ticket.close_reason = note[:256]
    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    return ticket


def _assert_ticket_engineer(request, ticket: CrmTicket) -> None:
    user = getattr(request, "auth", None)
    if not user:
        raise HttpError(401, "未登录")
    if getattr(user, "is_superuser", False):
        return
    if str(ticket.assignee_id or "") != str(user.id):
        raise HttpError(403, "仅派工工程师可操作")


def dispatch_visit(
    request,
    ticket: CrmTicket,
    *,
    assignee_id: str,
    appointment_at: datetime | None = None,
    address: str | None = None,
) -> CrmTicket:
    """客服派工上门：指定工程师 + 预约时间/地址 → pending_visit。"""
    if ticket.status == "closed":
        raise HttpError(400, "已结案工单不可派工")
    if not assignee_id:
        raise HttpError(400, "请指定工程师")
    ticket.assignee_id = assignee_id
    if appointment_at is not None:
        ticket.appointment_at = appointment_at
    if address is not None:
        ticket.address = address.strip() or ticket.address
    ticket.status = "pending_visit"
    ticket.accepted_at = None
    ticket.exception_code = None
    ticket.exception_note = None
    if ticket.first_responded_at is None:
        ticket.first_responded_at = timezone.now()
    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    _notify_ticket(
        ticket,
        "上门派工",
        f"工单 {ticket.ticket_no} 已预约上门"
        + (f"：{ticket.appointment_at}" if ticket.appointment_at else ""),
    )
    return ticket


def accept_visit(request, ticket: CrmTicket) -> CrmTicket:
    """工程师接单。"""
    _assert_ticket_engineer(request, ticket)
    if ticket.status not in ("pending_visit", "assigned"):
        raise HttpError(400, "当前状态不可接单")
    ticket.accepted_at = timezone.now()
    if ticket.status == "assigned":
        ticket.status = "pending_visit"
    if ticket.first_responded_at is None:
        ticket.first_responded_at = ticket.accepted_at
    ticket.sys_modifier_id = request.auth.id
    ticket.save(update_fields=["accepted_at", "status", "first_responded_at", "sys_modifier_id", "sys_update_datetime"])
    return ticket


def checkin_visit(
    request,
    ticket: CrmTicket,
    *,
    lat: Decimal | float | None = None,
    lng: Decimal | float | None = None,
    address: str | None = None,
) -> CrmTicket:
    """上门签到 → visiting。"""
    _assert_ticket_engineer(request, ticket)
    if ticket.status not in ("pending_visit", "assigned", "processing"):
        raise HttpError(400, "当前状态不可签到")
    now = timezone.now()
    ticket.checkin_at = now
    if lat is not None:
        ticket.checkin_lat = Decimal(str(lat))
    if lng is not None:
        ticket.checkin_lng = Decimal(str(lng))
    if address:
        ticket.checkin_address = address[:256]
    ticket.status = "visiting"
    if ticket.accepted_at is None:
        ticket.accepted_at = now
    if ticket.first_responded_at is None:
        ticket.first_responded_at = now
    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    return ticket


def save_service_note(
    request,
    ticket: CrmTicket,
    *,
    service_note: str | None = None,
    fault_phenomenon: str | None = None,
    treatment_measures: str | None = None,
    parts_replaced: str | None = None,
) -> CrmTicket:
    _assert_ticket_engineer(request, ticket)
    if ticket.status not in ("visiting", "pending_visit", "processing", "pending_confirm"):
        raise HttpError(400, "当前状态不可写纪要")
    if service_note is not None:
        ticket.service_note = service_note
    if fault_phenomenon is not None:
        ticket.fault_phenomenon = fault_phenomenon[:256]
    if treatment_measures is not None:
        ticket.treatment_measures = treatment_measures[:512]
    if parts_replaced is not None:
        ticket.parts_replaced = parts_replaced[:256]
    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    return ticket


def complete_visit(
    request,
    ticket: CrmTicket,
    *,
    service_note: str | None = None,
    fault_phenomenon: str | None = None,
    treatment_measures: str | None = None,
    parts_replaced: str | None = None,
    close_directly: bool = False,
) -> CrmTicket:
    """签退并完成上门 → pending_confirm（或直接结案）。"""
    _assert_ticket_engineer(request, ticket)
    if ticket.status != "visiting" and not ticket.checkin_at:
        raise HttpError(400, "请先签到后再完成上门")
    if service_note:
        ticket.service_note = service_note
    if fault_phenomenon is not None:
        ticket.fault_phenomenon = fault_phenomenon[:256]
    if treatment_measures is not None:
        ticket.treatment_measures = treatment_measures[:512]
    if parts_replaced is not None:
        ticket.parts_replaced = parts_replaced[:256]
    if not (ticket.service_note or "").strip():
        raise HttpError(400, "请填写服务纪要")
    now = timezone.now()
    ticket.checkout_at = now
    ticket.result_note = ticket.service_note
    if close_directly:
        ticket.status = "closed"
        ticket.resolved_at = now
        ticket.close_reason = (ticket.service_note or "")[:256]
    else:
        ticket.status = "pending_confirm"
    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    _notify_ticket(ticket, "上门服务完成", f"工单 {ticket.ticket_no} 已完成上门，待确认")
    return ticket


def report_visit_exception(
    request,
    ticket: CrmTicket,
    *,
    exception_code: str,
    exception_note: str | None = None,
    reschedule_at: datetime | None = None,
) -> CrmTicket:
    """客户不在 / 拒修 / 改约。"""
    _assert_ticket_engineer(request, ticket)
    if ticket.status not in ("pending_visit", "visiting", "assigned"):
        raise HttpError(400, "当前状态不可登记异常")
    valid = {c[0] for c in CrmTicket.EXCEPTION_CHOICES}
    if exception_code not in valid:
        raise HttpError(400, "异常类型无效")
    ticket.exception_code = exception_code
    ticket.exception_note = (exception_note or "")[:256] or None
    if exception_code == "reschedule":
        ticket.status = "pending_visit"
        if reschedule_at:
            ticket.appointment_at = reschedule_at
        ticket.checkin_at = None
        ticket.checkin_lat = None
        ticket.checkin_lng = None
        ticket.checkin_address = None
    elif exception_code == "refuse_repair":
        ticket.status = "pending_confirm"
        ticket.result_note = ticket.exception_note or "客户拒修"
    else:
        ticket.status = "processing"
    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    _notify_ticket(
        ticket,
        "上门异常",
        f"工单 {ticket.ticket_no}：{dict(CrmTicket.EXCEPTION_CHOICES).get(exception_code, exception_code)}"
        + (f" — {exception_note}" if exception_note else ""),
    )
    return ticket


def list_engineer_pool(request, *, today_only: bool = False) -> list[CrmTicket]:
    """工程师接单池：待上门 / 上门中（本人）；超管看全部上门单。"""
    user = getattr(request, "auth", None)
    if not user:
        return []
    qs = CrmTicket.objects.filter(
        is_deleted=False, status__in=["pending_visit", "visiting"]
    ).select_related("client", "assignee")
    if not getattr(user, "is_superuser", False):
        qs = qs.filter(assignee_id=user.id)
    if today_only:
        today = _today()
        qs = qs.filter(Q(appointment_at__date=today) | Q(appointment_at__isnull=True, status="pending_visit"))
    return list(qs.order_by("appointment_at", "-sys_create_datetime")[:100])


# ---------- C-19 质保 / 备件 ----------
def _add_months(d: date, months: int) -> date:
    y = d.year + (d.month - 1 + months) // 12
    m = (d.month - 1 + months) % 12 + 1
    # clamp day
    from calendar import monthrange

    last = monthrange(y, m)[1]
    return date(y, m, min(d.day, last))


def resolve_warranty_anchor(ticket: CrmTicket) -> dict[str, Any]:
    """按关联单据推断质保起算日（销售出库优先，其次 POS 订单）。"""
    from core.erp.sales_model import SalesOut
    from core.pos.pos_model import PosOrder

    if ticket.order_ref_type == "sales_out" and (ticket.order_ref_id or ticket.order_ref_no):
        qs = SalesOut.objects.filter(is_deleted=False)
        so = None
        if ticket.order_ref_id:
            so = qs.filter(id=ticket.order_ref_id).first()
        if not so and ticket.order_ref_no:
            so = qs.filter(number=ticket.order_ref_no).first()
        if so and so.out_date:
            return {
                "start_date": so.out_date,
                "source": "sales_out",
                "ref_id": str(so.id),
                "ref_no": so.number,
            }

    if ticket.order_ref_type == "pos_order" and (ticket.order_ref_id or ticket.order_ref_no):
        qs = PosOrder.objects.filter(is_deleted=False)
        po = None
        if ticket.order_ref_id:
            po = qs.filter(id=ticket.order_ref_id).first()
        if not po and ticket.order_ref_no:
            po = qs.filter(number=ticket.order_ref_no).first()
        if po and po.order_date:
            return {
                "start_date": po.order_date.date() if hasattr(po.order_date, "date") else po.order_date,
                "source": "pos_order",
                "ref_id": str(po.id),
                "ref_no": po.number,
            }

    # 兜底：同客户最近一笔已完成出库 / POS 成交
    so = (
        SalesOut.objects.filter(client_id=ticket.client_id, is_deleted=False, status__in=["approved", "completed"])
        .order_by("-out_date", "-sys_create_datetime")
        .first()
    )
    if so and so.out_date:
        return {
            "start_date": so.out_date,
            "source": "sales_out_fallback",
            "ref_id": str(so.id),
            "ref_no": so.number,
        }

    po = (
        PosOrder.objects.filter(client_id=ticket.client_id, is_deleted=False)
        .order_by("-order_date")
        .first()
    )
    if po and po.order_date:
        return {
            "start_date": po.order_date.date() if hasattr(po.order_date, "date") else po.order_date,
            "source": "pos_order_fallback",
            "ref_id": str(po.id),
            "ref_no": po.number,
        }

    return {"start_date": None, "source": None, "ref_id": None, "ref_no": None}


def evaluate_warranty(
    request,
    ticket: CrmTicket,
    *,
    warranty_months: int | None = None,
    start_date: date | None = None,
    force_status: str | None = None,
) -> dict[str, Any]:
    """计算并回写质保状态。force_status=in/out/unknown 可手工覆盖。"""
    months = int(warranty_months if warranty_months is not None else (ticket.warranty_months or DEFAULT_WARRANTY_MONTHS))
    months = max(1, min(months, 120))

    if force_status in ("in", "out", "unknown"):
        ticket.warranty_status = force_status
        if start_date:
            ticket.warranty_start_date = start_date
            ticket.warranty_source = "manual"
        ticket.warranty_months = months
        ticket.sys_modifier_id = request.auth.id
        ticket.save(
            update_fields=[
                "warranty_status",
                "warranty_start_date",
                "warranty_source",
                "warranty_months",
                "sys_modifier_id",
                "sys_update_datetime",
            ]
        )
        return {
            "ticket_id": str(ticket.id),
            "warranty_status": ticket.warranty_status,
            "warranty_start_date": ticket.warranty_start_date.isoformat() if ticket.warranty_start_date else None,
            "warranty_end_date": None,
            "warranty_months": months,
            "source": ticket.warranty_source,
            "message": "已手工覆盖质保状态",
        }

    anchor = resolve_warranty_anchor(ticket)
    resolved_start = start_date or anchor.get("start_date") or ticket.warranty_start_date
    if not resolved_start:
        ticket.warranty_status = "unknown"
        ticket.warranty_months = months
        ticket.warranty_source = None
        ticket.sys_modifier_id = request.auth.id
        ticket.save(
            update_fields=["warranty_status", "warranty_months", "warranty_source", "sys_modifier_id", "sys_update_datetime"]
        )
        return {
            "ticket_id": str(ticket.id),
            "warranty_status": "unknown",
            "warranty_start_date": None,
            "warranty_end_date": None,
            "warranty_months": months,
            "source": None,
            "message": "未找到销售出库/POS成交日，请手工指定起算日",
        }

    end_date = _add_months(resolved_start, months)
    today = _today()
    status = "in" if today <= end_date else "out"
    ticket.warranty_status = status
    ticket.warranty_start_date = resolved_start
    ticket.warranty_months = months
    ticket.warranty_source = "manual" if start_date else (anchor.get("source") or "inferred")
    ticket.sys_modifier_id = request.auth.id
    ticket.save(
        update_fields=[
            "warranty_status",
            "warranty_start_date",
            "warranty_months",
            "warranty_source",
            "sys_modifier_id",
            "sys_update_datetime",
        ]
    )
    return {
        "ticket_id": str(ticket.id),
        "warranty_status": status,
        "warranty_start_date": resolved_start.isoformat(),
        "warranty_end_date": end_date.isoformat(),
        "warranty_months": months,
        "source": ticket.warranty_source,
        "ref_id": anchor.get("ref_id"),
        "ref_no": anchor.get("ref_no"),
        "message": "保内" if status == "in" else "保外",
    }


def register_ticket_parts(
    request,
    ticket: CrmTicket,
    *,
    items: list[dict[str, Any]],
    related_other_out_id: str | None = None,
    related_other_out_no: str | None = None,
    hang_pending_parts: bool = False,
) -> CrmTicket:
    """
    登记备件耗用（不改库存）。可关联 ERP 其他出库/维修出库单号。
    hang_pending_parts=True 时工单进入「待备件」。
    """
    if ticket.status == "closed":
        raise HttpError(400, "已结案工单不可登记备件")
    cleaned = []
    for raw in items or []:
        name = str(raw.get("name") or raw.get("goods_name") or "").strip()
        if not name:
            continue
        qty = raw.get("qty") or raw.get("quantity") or 1
        try:
            qty = float(qty)
        except (TypeError, ValueError):
            qty = 1
        cleaned.append(
            {
                "name": name[:128],
                "qty": qty,
                "goods_id": str(raw.get("goods_id") or "") or None,
                "unit": (raw.get("unit") or "")[:16] or None,
                "remark": (raw.get("remark") or "")[:128] or None,
            }
        )
    if not cleaned and not (related_other_out_id or related_other_out_no):
        raise HttpError(400, "请填写备件明细或关联出库单")

    # 校验其他出库单（可选）
    other_out = None
    if related_other_out_id or related_other_out_no:
        from core.erp.stock_operation_model import OtherOut

        qs = OtherOut.objects.filter(is_deleted=False)
        if related_other_out_id:
            other_out = qs.filter(id=related_other_out_id).first()
        if not other_out and related_other_out_no:
            other_out = qs.filter(number=related_other_out_no).first()
        if not other_out:
            raise HttpError(404, "其他出库单不存在")

    existing = list(ticket.parts_items or [])
    existing.extend(cleaned)
    ticket.parts_items = existing
    if cleaned:
        summary = "、".join(f"{i['name']}x{i['qty']}" for i in cleaned)[:256]
        ticket.parts_replaced = summary
    if other_out:
        ticket.related_other_out_id = str(other_out.id)
        ticket.related_other_out_no = other_out.number
    elif related_other_out_no:
        ticket.related_other_out_no = related_other_out_no[:64]
    if hang_pending_parts:
        ticket.status = "pending_parts"
    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    return ticket


def resume_from_parts(request, ticket: CrmTicket, to_status: str = "processing") -> CrmTicket:
    """备件到货后恢复工单。"""
    if ticket.status != "pending_parts":
        raise HttpError(400, "仅待备件工单可恢复")
    if to_status not in ("processing", "pending_visit", "visiting", "pending_confirm"):
        raise HttpError(400, "恢复目标状态无效")
    return transition_ticket(request, ticket, to_status, note="备件已到货")


def filter_tickets(qs: QuerySet, filters) -> QuerySet:
    keyword = getattr(filters, "keyword", None)
    if keyword:
        qs = qs.filter(
            Q(ticket_no__icontains=keyword)
            | Q(subject__icontains=keyword)
            | Q(contact_name__icontains=keyword)
            | Q(contact_phone__icontains=keyword)
            | Q(client__name__icontains=keyword)
        )
    return qs


def apply_ticket_scope(qs: QuerySet, request) -> QuerySet:
    user = getattr(request, "auth", None)
    if not user:
        return qs.none()
    if getattr(user, "is_superuser", False):
        return qs
    return qs.filter(Q(assignee_id=user.id) | Q(sys_creator_id=user.id))


# ---------- C-14 退换货协同（只关联/跟踪，不改库存不退款） ----------

ERP_RETURN_DONE = {"completed"}
ERP_RETURN_FAIL = {"cancelled"}
POS_REFUND_DONE = {"completed"}
POS_REFUND_FAIL = {"rejected"}
ERP_RETURN_STATUS_LABEL = dict(SalesReturn.STATUS_CHOICES)
POS_REFUND_STATUS_LABEL = {
    "pending": "待处理",
    "approved": "已批准",
    "rejected": "已拒绝",
    "completed": "已完成",
}


def resolve_erp_return_info(return_id: str | None) -> dict[str, Any] | None:
    if not return_id:
        return None
    obj = SalesReturn.objects.filter(id=return_id, is_deleted=False).first()
    if not obj:
        return None
    return {
        "id": str(obj.id),
        "number": obj.number,
        "status": obj.status,
        "status_label": ERP_RETURN_STATUS_LABEL.get(obj.status, obj.status),
        "amount": obj.total_amount,
        "client_id": str(obj.client_id) if obj.client_id else None,
    }


def resolve_pos_refund_info(refund_id: str | None) -> dict[str, Any] | None:
    if not refund_id:
        return None
    obj = (
        PosRefund.objects.filter(id=refund_id, is_deleted=False)
        .select_related("pos_order")
        .first()
    )
    if not obj:
        return None
    client_id = str(obj.pos_order.client_id) if obj.pos_order_id and obj.pos_order.client_id else None
    return {
        "id": str(obj.id),
        "number": obj.refund_number,
        "status": obj.refund_status,
        "status_label": POS_REFUND_STATUS_LABEL.get(obj.refund_status, obj.refund_status),
        "amount": obj.refund_amount,
        "client_id": client_id,
    }


def _find_erp_return(*, return_id: str | None = None, return_no: str | None = None) -> SalesReturn:
    qs = SalesReturn.objects.filter(is_deleted=False)
    obj = None
    if return_id:
        obj = qs.filter(id=return_id).first()
    if not obj and return_no:
        obj = qs.filter(number=return_no.strip()).first()
    if not obj:
        raise HttpError(404, "ERP退货单不存在")
    return obj


def _find_pos_refund(*, refund_id: str | None = None, refund_no: str | None = None) -> PosRefund:
    qs = PosRefund.objects.filter(is_deleted=False).select_related("pos_order")
    obj = None
    if refund_id:
        obj = qs.filter(id=refund_id).first()
    if not obj and refund_no:
        obj = qs.filter(refund_number=refund_no.strip()).first()
    if not obj:
        raise HttpError(404, "POS退款单不存在")
    return obj


def link_ticket_return(request, ticket: CrmTicket, data) -> CrmTicket:
    """关联 ERP 退货 / POS 退款；校验客户一致；进入 pending_return。"""
    erp_id = getattr(data, "related_erp_return_id", None)
    erp_no = getattr(data, "related_erp_return_no", None)
    pos_id = getattr(data, "related_pos_refund_id", None)
    pos_no = getattr(data, "related_pos_refund_no", None)

    if not any([erp_id, erp_no, pos_id, pos_no]):
        raise HttpError(400, "请提供 ERP 退货单或 POS 退款单（ID 或单号）")

    client_id = str(ticket.client_id)
    updates: list[str] = []

    if erp_id or erp_no:
        erp = _find_erp_return(return_id=erp_id, return_no=erp_no)
        if str(erp.client_id) != client_id:
            raise HttpError(400, f"ERP退货单客户与工单不一致（{erp.number}）")
        ticket.related_erp_return_id = str(erp.id)
        updates.append(f"ERP退货 {erp.number}")

    if pos_id or pos_no:
        refund = _find_pos_refund(refund_id=pos_id, refund_no=pos_no)
        refund_client = (
            str(refund.pos_order.client_id)
            if refund.pos_order_id and refund.pos_order.client_id
            else None
        )
        if refund_client and refund_client != client_id:
            raise HttpError(400, f"POS退款单客户与工单不一致（{refund.refund_number}）")
        ticket.related_pos_refund_id = str(refund.id)
        updates.append(f"POS退款 {refund.refund_number}")

    if ticket.status in ("new", "assigned", "processing", "pending_visit"):
        ticket.status = "pending_return"
        if ticket.first_responded_at is None:
            ticket.first_responded_at = timezone.now()

    note_bits = "；".join(updates)
    if note_bits:
        prefix = (ticket.result_note or "").strip()
        line = f"[退换货关联] {note_bits}"
        ticket.result_note = f"{prefix}\n{line}".strip() if prefix else line

    ticket.sys_modifier_id = request.auth.id
    ticket.save()
    _notify_ticket(ticket, "工单已关联退换货", f"工单 {ticket.ticket_no} 已关联：{note_bits}")
    return ticket


def list_ticket_return_candidates(ticket: CrmTicket, *, limit: int = 20) -> list[dict[str, Any]]:
    """列出该客户近期 ERP 退货 / POS 退款，供客服勾选关联（不创建单据）。"""
    client_id = ticket.client_id
    items: list[dict[str, Any]] = []

    for obj in (
        SalesReturn.objects.filter(client_id=client_id, is_deleted=False)
        .order_by("-sys_create_datetime")[:limit]
    ):
        items.append(
            {
                "source": "erp_return",
                "id": str(obj.id),
                "number": obj.number,
                "status": obj.status,
                "status_label": ERP_RETURN_STATUS_LABEL.get(obj.status, obj.status),
                "amount": obj.total_amount,
                "client_id": str(obj.client_id),
                "created_at": obj.sys_create_datetime,
                "jump_hint": f"/erp/sales/return?id={obj.id}",
            }
        )

    for refund in (
        PosRefund.objects.filter(pos_order__client_id=client_id, is_deleted=False)
        .select_related("pos_order")
        .order_by("-sys_create_datetime")[:limit]
    ):
        items.append(
            {
                "source": "pos_refund",
                "id": str(refund.id),
                "number": refund.refund_number,
                "status": refund.refund_status,
                "status_label": POS_REFUND_STATUS_LABEL.get(refund.refund_status, refund.refund_status),
                "amount": refund.refund_amount,
                "client_id": str(refund.pos_order.client_id) if refund.pos_order.client_id else None,
                "created_at": refund.sys_create_datetime,
                "jump_hint": f"/pos/refund?id={refund.id}",
            }
        )

    items.sort(key=lambda x: x.get("created_at") or timezone.now(), reverse=True)
    return items[:limit]


def sync_ticket_return_status(request, ticket: CrmTicket) -> dict[str, Any]:
    """根据已关联退货/退款状态回写工单：完成→待客户确认；失败→回处理中。"""
    erp_info = resolve_erp_return_info(ticket.related_erp_return_id)
    pos_info = resolve_pos_refund_info(ticket.related_pos_refund_id)

    if not erp_info and not pos_info and not (ticket.related_erp_return_id or ticket.related_pos_refund_id):
        return {
            "ticket_id": str(ticket.id),
            "ticket_status": ticket.status,
            "changed": False,
            "erp_return": None,
            "pos_refund": None,
            "message": "未关联退货/退款单",
        }

    linked_done: list[bool] = []
    linked_fail: list[bool] = []
    if ticket.related_erp_return_id:
        if not erp_info:
            raise HttpError(404, "关联的 ERP 退货单已不存在")
        linked_done.append(erp_info["status"] in ERP_RETURN_DONE)
        linked_fail.append(erp_info["status"] in ERP_RETURN_FAIL)
    if ticket.related_pos_refund_id:
        if not pos_info:
            raise HttpError(404, "关联的 POS 退款单已不存在")
        linked_done.append(pos_info["status"] in POS_REFUND_DONE)
        linked_fail.append(pos_info["status"] in POS_REFUND_FAIL)

    changed = False
    message = "状态无变化"
    old_status = ticket.status

    if linked_fail and any(linked_fail) and ticket.status == "pending_return":
        ticket.status = "processing"
        ticket.result_note = ((ticket.result_note or "") + "\n[退换货协同] 关联单据已取消/拒绝，工单回处理中").strip()
        changed = True
        message = "关联单据失败，工单回处理中"
    elif linked_done and all(linked_done) and ticket.status == "pending_return":
        ticket.status = "pending_confirm"
        ticket.result_note = ((ticket.result_note or "") + "\n[退换货协同] 关联单据已完成，待客户确认").strip()
        changed = True
        message = "关联单据已完成，进入待客户确认"

    if changed:
        ticket.sys_modifier_id = getattr(getattr(request, "auth", None), "id", None) or ticket.sys_modifier_id
        ticket.save()
        _notify_ticket(
            ticket,
            "退换货状态已回写",
            f"工单 {ticket.ticket_no}：{old_status} → {ticket.status}（{message}）",
        )

    return {
        "ticket_id": str(ticket.id),
        "ticket_status": ticket.status,
        "changed": changed,
        "erp_return": erp_info,
        "pos_refund": pos_info,
        "message": message,
    }


def sync_pending_return_tickets(limit: int = 100) -> dict[str, Any]:
    """调度器用：批量回写 pending_return 工单。"""
    qs = (
        CrmTicket.objects.filter(is_deleted=False, status="pending_return")
        .filter(
            Q(related_erp_return_id__isnull=False) & ~Q(related_erp_return_id="")
            | Q(related_pos_refund_id__isnull=False) & ~Q(related_pos_refund_id="")
        )[:limit]
    )
    synced = 0
    changed = 0
    class _Req:
        auth = None

    for ticket in qs:
        try:
            result = sync_ticket_return_status(_Req(), ticket)
            synced += 1
            if result.get("changed"):
                changed += 1
        except Exception:  # noqa: BLE001
            continue
    return {"synced": synced, "changed": changed}


def notify_ticket_sla_breach(channels: list[str] | None = None) -> dict[str, Any]:
    """SLA 超时通知（首响或解决超时）。"""
    now = timezone.now()
    qs = (
        CrmTicket.objects.filter(is_deleted=False, status__in=list(TICKET_OPEN_STATUSES), sla_notified_at__isnull=True)
        .filter(Q(sla_first_response_at__lt=now) | Q(sla_resolve_at__lt=now))
        .select_related("assignee")[:100]
    )
    notified = 0
    for ticket in qs:
        reason = []
        if ticket.sla_first_response_at and ticket.sla_first_response_at < now and not ticket.first_responded_at:
            reason.append("首响超时")
        if ticket.sla_resolve_at and ticket.sla_resolve_at < now:
            reason.append("解决超时")
        if not reason:
            # 已首响但解决未超时等情况
            if ticket.sla_resolve_at and ticket.sla_resolve_at < now:
                reason.append("解决超时")
            else:
                continue
        _notify_ticket(
            ticket,
            f"工单SLA超时：{'/'.join(reason)}",
            f"工单 {ticket.ticket_no} {ticket.subject} — {', '.join(reason)}",
            channels=channels,
            intent="crm_ticket_sla",
        )
        ticket.sla_notified_at = now
        ticket.save(update_fields=["sla_notified_at", "sys_update_datetime"])
        notified += 1
    return {"notified": notified}


def _notify_ticket(
    ticket: CrmTicket,
    title: str,
    content: str,
    channels: list[str] | None = None,
    *,
    intent: str = "crm_ticket_event",
) -> None:
    if not ticket.assignee_id:
        return
    from core.crm.crm_notify_service import notify_by_intent

    try:
        notify_by_intent(
            intent,
            recipient_ids=[str(ticket.assignee_id)],
            title=title,
            content=content,
            link_type="crm_ticket",
            link_id=str(ticket.id),
            force_channels=channels,
        )
    except Exception:  # noqa: BLE001
        pass


# ---------- C-17 基础报表 / 销售漏斗报告 ----------
def _pct_change(curr: float, prev: float) -> float | None:
    if prev == 0:
        return None if curr == 0 else 100.0
    return round(((curr - prev) / prev) * 100, 1)


def _avg_dwell_days(opps, now) -> float | None:
    samples = []
    for opp in opps:
        start = getattr(opp, "stage_entered_at", None) or opp.sys_create_datetime
        if not start:
            continue
        samples.append(max((now - start).total_seconds(), 0) / 86400)
    if not samples:
        return None
    return round(sum(samples) / len(samples), 1)


def build_sales_funnel_report(request, days: int = 30) -> dict[str, Any]:
    """
    销售漏斗报告：规模 / 转化 / 停留 / 商机质量。
    合同签署暂以赢单近似（尚无独立合同实体）。
    """
    from django.db.models import Avg, Sum

    days = max(1, min(int(days or 30), 365))
    now = timezone.now()
    since = now - timedelta(days=days)
    prev_since = since - timedelta(days=days)
    user = getattr(request, "auth", None)
    is_admin = bool(user and getattr(user, "is_superuser", False))

    ensure_default_stages()
    stage_by_code = {
        s.code: s
        for s in CrmOpportunityStage.objects.filter(is_deleted=False, is_active=True)
    }

    lead_qs = CrmLead.objects.filter(is_deleted=False)
    opp_qs = CrmOpportunity.objects.filter(is_deleted=False)
    if not is_admin and user:
        lead_qs = lead_qs.filter(owner_id=user.id)
        opp_qs = opp_qs.filter(owner_id=user.id)

    # 当前快照 + 周期内赢单
    lead_count = lead_qs.filter(status="open").count()
    lead_amount = Decimal("0")  # 线索无金额

    def _open_stage(code: str):
        stage = stage_by_code.get(code)
        if not stage:
            return opp_qs.none()
        return opp_qs.filter(status="open", stage_id=stage.id)

    def _stage_snapshot(code: str):
        qs = _open_stage(code)
        count = qs.count()
        amount = qs.aggregate(s=Sum("amount"))["s"] or Decimal("0")
        dwell = _avg_dwell_days(
            list(qs.only("stage_entered_at", "sys_create_datetime")[:800]),
            now,
        )
        # 环比：上一周期末的同阶段 open 近似用「上一周期创建且仍 open」不足，改用创建时间窗口对比
        prev_count = qs.filter(sys_create_datetime__lt=since).count()
        return count, amount, dwell, prev_count

    q_count, q_amount, q_dwell, q_prev = _stage_snapshot("qualify")
    p_count, p_amount, p_dwell, p_prev = _stage_snapshot("proposal")
    n_count, n_amount, n_dwell, n_prev = _stage_snapshot("negotiate")

    won_qs = opp_qs.filter(status="won", sys_update_datetime__gte=since)
    won_count = won_qs.count()
    won_amount = won_qs.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    won_prev = opp_qs.filter(
        status="won",
        sys_update_datetime__gte=prev_since,
        sys_update_datetime__lt=since,
    ).count()
    # 赢单停留：从进入赢单阶段 / 创建到更新
    won_dwell_samples = []
    for opp in won_qs.only("stage_entered_at", "sys_create_datetime", "sys_update_datetime")[:500]:
        start = opp.stage_entered_at or opp.sys_create_datetime
        end = opp.sys_update_datetime or now
        if start and end:
            won_dwell_samples.append(max((end - start).total_seconds(), 0) / 86400)
    won_dwell = round(sum(won_dwell_samples) / len(won_dwell_samples), 1) if won_dwell_samples else None

    # 线索环比：本周期新建 vs 上周期新建
    lead_period = lead_qs.filter(sys_create_datetime__gte=since).count()
    lead_prev_period = lead_qs.filter(
        sys_create_datetime__gte=prev_since, sys_create_datetime__lt=since
    ).count()

    raw_steps = [
        {
            "key": "lead",
            "code": "lead",
            "name": "线索",
            "seq": "01",
            "count": lead_count,
            "amount": lead_amount,
            "avg_dwell_days": None,
            "mom_count_change": _pct_change(float(lead_period), float(lead_prev_period)),
            "note": "当前跟进中线索；环比为周期内新建线索",
        },
        {
            "key": "qualify",
            "code": "qualify",
            "name": "有效商机",
            "seq": "02",
            "count": q_count,
            "amount": q_amount,
            "avg_dwell_days": q_dwell,
            "mom_count_change": _pct_change(float(q_count), float(q_prev)),
        },
        {
            "key": "proposal",
            "code": "proposal",
            "name": "方案报价",
            "seq": "03",
            "count": p_count,
            "amount": p_amount,
            "avg_dwell_days": p_dwell,
            "mom_count_change": _pct_change(float(p_count), float(p_prev)),
        },
        {
            "key": "negotiate",
            "code": "negotiate",
            "name": "商务谈判",
            "seq": "04",
            "count": n_count,
            "amount": n_amount,
            "avg_dwell_days": n_dwell,
            "mom_count_change": _pct_change(float(n_count), float(n_prev)),
        },
        {
            "key": "contract",
            "code": "won",
            "name": "合同签署",
            "seq": "05",
            "count": won_count,
            "amount": won_amount,
            "avg_dwell_days": won_dwell,
            "mom_count_change": _pct_change(float(won_count), float(won_prev)),
            "note": "暂以赢单近似合同签署",
        },
    ]

    # 转化率：相对上一节点数量（线索→商机用「本周期转化线索 / 本周期线索」更合理，这里用快照漏斗）
    steps = []
    for i, step in enumerate(raw_steps):
        prev_count = raw_steps[i - 1]["count"] if i > 0 else None
        if i == 0:
            # 线索→有效商机：本周期转化 / 本周期新建线索
            converted = lead_qs.filter(status="converted", sys_update_datetime__gte=since).count()
            conv = round((converted / lead_period) * 100, 1) if lead_period else None
        elif prev_count:
            conv = round((step["count"] / prev_count) * 100, 1)
        else:
            conv = None
        amount_wan = float(step["amount"] or 0) / 10000.0
        steps.append(
            {
                **step,
                "amount": step["amount"],
                "amount_wan": round(amount_wan, 2),
                "conversion_rate": conv,
            }
        )

    # 停留分布（当前 open 商机，按进入当前阶段天数）
    open_opps = list(
        opp_qs.filter(status="open").only("stage_entered_at", "sys_create_datetime", "amount", "win_rate")[:2000]
    )
    buckets = {"0_30": 0, "31_60": 0, "61_90": 0, "gt_90": 0}
    for opp in open_opps:
        start = opp.stage_entered_at or opp.sys_create_datetime
        if not start:
            continue
        d = max((now - start).total_seconds(), 0) / 86400
        if d <= 30:
            buckets["0_30"] += 1
        elif d <= 60:
            buckets["31_60"] += 1
        elif d <= 90:
            buckets["61_90"] += 1
        else:
            buckets["gt_90"] += 1
    dwell_dist = [
        {"key": "0_30", "label": "0-30天", "hint": "新鲜商机，快速推进", "count": buckets["0_30"]},
        {"key": "31_60", "label": "31-60天", "hint": "正常跟进，持续推动", "count": buckets["31_60"]},
        {"key": "61_90", "label": "61-90天", "hint": "需要关注，加强干预", "count": buckets["61_90"]},
        {"key": "gt_90", "label": ">90天", "hint": "高风险，优先处理", "count": buckets["gt_90"]},
    ]
    open_total = sum(buckets.values()) or 1
    aging_ratio = round((buckets["gt_90"] / open_total) * 100, 1)

    # 销售速度
    open_all = opp_qs.filter(status="open")
    opp_num = open_all.count()
    avg_deal = open_all.aggregate(a=Avg("amount"))["a"] or Decimal("0")
    closed = opp_qs.filter(status__in=["won", "lost"], sys_update_datetime__gte=since)
    closed_n = closed.count()
    won_n = closed.filter(status="won").count()
    win_rate_pct = round((won_n / closed_n) * 100, 1) if closed_n else 0.0
    cycle_samples = []
    for opp in won_qs.only("sys_create_datetime", "sys_update_datetime")[:500]:
        if opp.sys_create_datetime and opp.sys_update_datetime:
            cycle_samples.append(
                max((opp.sys_update_datetime - opp.sys_create_datetime).total_seconds(), 0) / 86400
            )
    sales_cycle = round(sum(cycle_samples) / len(cycle_samples), 1) if cycle_samples else None
    win_rate_frac = (win_rate_pct / 100.0) if win_rate_pct else 0.0
    if sales_cycle and sales_cycle > 0:
        velocity = float(opp_num) * float(avg_deal) * win_rate_frac / sales_cycle
    else:
        velocity = None

    # 上周期赢率对比
    prev_closed = opp_qs.filter(
        status__in=["won", "lost"],
        sys_update_datetime__gte=prev_since,
        sys_update_datetime__lt=since,
    )
    prev_closed_n = prev_closed.count()
    prev_won_n = prev_closed.filter(status="won").count()
    prev_win_rate = round((prev_won_n / prev_closed_n) * 100, 1) if prev_closed_n else None

    open_amount = open_all.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    health = []
    if lead_count < 5 or q_count < 3:
        health.append(
            {
                "code": "coverage_low",
                "level": "warn",
                "title": "覆盖不足",
                "detail": f"跟进中线索 {lead_count}、有效商机 {q_count}，低于常见覆盖水位，未来业绩可能断档。",
            }
        )
    bottleneck_stages = [
        s for s in steps[1:4] if (s.get("avg_dwell_days") or 0) >= 45 or (s.get("conversion_rate") is not None and s["conversion_rate"] < 20)
    ]
    if bottleneck_stages:
        names = "、".join(s["name"] for s in bottleneck_stages)
        health.append(
            {
                "code": "bottleneck",
                "level": "warn",
                "title": "阶段堵塞",
                "detail": f"{names} 停留偏长或向下转化偏低，建议逐单复盘。",
            }
        )
    if float(open_amount) >= 500000 and win_rate_pct < 20 and opp_num >= 5:
        health.append(
            {
                "code": "inflated",
                "level": "danger",
                "title": "商机虚胖",
                "detail": f"管道金额约 {round(float(open_amount)/10000,1)} 万、赢率仅 {win_rate_pct}%，需核查预算与决策人。",
            }
        )
    if aging_ratio >= 25:
        health.append(
            {
                "code": "aging",
                "level": "danger",
                "title": "老化严重",
                "detail": f"当前阶段停留 >90 天占比 {aging_ratio}%，优先清理僵死商机。",
            }
        )
    if prev_win_rate is not None and win_rate_pct < prev_win_rate - 5:
        health.append(
            {
                "code": "win_rate_drop",
                "level": "warn",
                "title": "赢率下降",
                "detail": f"本期赢率 {win_rate_pct}% vs 上期 {prev_win_rate}%，关注价格与竞品。",
            }
        )
    if not health:
        health.append(
            {
                "code": "ok",
                "level": "ok",
                "title": "漏斗健康",
                "detail": "未触发覆盖不足、堵塞、虚胖、老化或赢率下滑信号。",
            }
        )

    return {
        "days": days,
        "since": since.isoformat(),
        "process": steps,
        "metrics": steps,
        "dwell_distribution": dwell_dist,
        "velocity": {
            "opp_count": opp_num,
            "avg_deal_amount": avg_deal,
            "win_rate": win_rate_pct,
            "sales_cycle_days": sales_cycle,
            "value": round(velocity, 2) if velocity is not None else None,
            "formula": "销售速度 = (商机数量 × 平均客单价 × 赢率) ÷ 销售周期",
        },
        "health_signals": health,
        "conclusion": "不能只看漏斗金额，阶段效率和商机真实性决定收入兑现速度。",
        "contract_note": "合同签署节点暂以「赢单」近似；上线合同实体后可替换为签约数。",
    }


def build_crm_report_summary(request, days: int = 30) -> dict[str, Any]:
    """漏斗转化 / 人效跟进 / 工单量与及时率。"""
    from django.db.models import Count, Sum

    days = max(1, min(int(days or 30), 365))
    since = timezone.now() - timedelta(days=days)
    user = getattr(request, "auth", None)
    is_admin = bool(user and getattr(user, "is_superuser", False))

    lead_qs = CrmLead.objects.filter(is_deleted=False, sys_create_datetime__gte=since)
    opp_qs = CrmOpportunity.objects.filter(is_deleted=False, sys_create_datetime__gte=since)
    act_qs = CrmActivity.objects.filter(is_deleted=False, sys_create_datetime__gte=since)
    ticket_qs = CrmTicket.objects.filter(is_deleted=False, sys_create_datetime__gte=since)

    if not is_admin and user:
        lead_qs = lead_qs.filter(owner_id=user.id)
        opp_qs = opp_qs.filter(owner_id=user.id)
        act_qs = act_qs.filter(owner_id=user.id)
        ticket_qs = ticket_qs.filter(Q(assignee_id=user.id) | Q(sys_creator_id=user.id))

    lead_total = lead_qs.count()
    lead_converted = lead_qs.filter(status="converted").count()
    lead_discarded = lead_qs.filter(status="discarded").count()
    lead_open = lead_qs.filter(status="open").count()
    convert_rate = round((lead_converted / lead_total) * 100, 2) if lead_total else 0.0

    # 商机阶段漏斗（含历史创建的 open + 周期内赢/输）
    ensure_default_stages()
    stages = list(
        CrmOpportunityStage.objects.filter(is_deleted=False, is_active=True).order_by("-sort", "sys_create_datetime")
    )
    funnel_opp_qs = CrmOpportunity.objects.filter(is_deleted=False)
    if not is_admin and user:
        funnel_opp_qs = funnel_opp_qs.filter(owner_id=user.id)
    funnel = []
    for stage in stages:
        stage_qs = funnel_opp_qs.filter(stage_id=stage.id)
        if stage.is_won or stage.is_lost:
            stage_qs = stage_qs.filter(sys_update_datetime__gte=since)
        else:
            stage_qs = stage_qs.filter(status="open")
        funnel.append(
            {
                "stage_id": str(stage.id),
                "code": stage.code,
                "name": stage.name,
                "is_won": stage.is_won,
                "is_lost": stage.is_lost,
                "count": stage_qs.count(),
                "amount": stage_qs.aggregate(s=Sum("amount"))["s"] or Decimal("0"),
            }
        )

    won_qs = funnel_opp_qs.filter(status="won", sys_update_datetime__gte=since)
    won_count = won_qs.count()
    won_amount = won_qs.aggregate(s=Sum("amount"))["s"] or Decimal("0")
    lost_count = funnel_opp_qs.filter(status="lost", sys_update_datetime__gte=since).count()
    win_rate = round((won_count / (won_count + lost_count)) * 100, 2) if (won_count + lost_count) else 0.0

    # 人效：跟进/任务完成数
    follow_done = act_qs.filter(activity_type__in=["follow", "visit"]).count()
    task_done = act_qs.filter(activity_type="task", status="done").count()
    overdue_open = (
        CrmActivity.objects.filter(
            is_deleted=False,
            activity_type="task",
            status="open",
            due_at__lt=timezone.now(),
        )
    )
    if not is_admin and user:
        overdue_open = overdue_open.filter(owner_id=user.id)
    overdue_count = overdue_open.count()

    owner_stats = list(
        act_qs.values("owner_id")
        .annotate(total=Count("id"))
        .order_by("-total")[:20]
    )
    owner_ids = [r["owner_id"] for r in owner_stats if r["owner_id"]]
    owner_map = {
        str(u.id): (u.name or u.username)
        for u in User.objects.filter(id__in=owner_ids)
    } if owner_ids else {}
    activity_by_owner = [
        {
            "owner_id": str(r["owner_id"]) if r["owner_id"] else None,
            "owner_name": owner_map.get(str(r["owner_id"])) if r["owner_id"] else "未分配",
            "count": r["total"],
        }
        for r in owner_stats
    ]

    # 工单
    ticket_total = ticket_qs.count()
    ticket_by_status = list(ticket_qs.values("status").annotate(count=Count("id")).order_by("-count"))
    ticket_by_type = list(ticket_qs.values("ticket_type").annotate(count=Count("id")).order_by("-count"))
    closed_qs = ticket_qs.filter(status="closed")
    closed_count = closed_qs.count()
    # 及时结案：解决时间 ≤ sla_resolve_at（或无 SLA）
    on_time = 0
    for tk in closed_qs.only("resolved_at", "sla_resolve_at", "sys_update_datetime")[:500]:
        closed_at = tk.resolved_at or tk.sys_update_datetime
        if not tk.sla_resolve_at or (closed_at and closed_at <= tk.sla_resolve_at):
            on_time += 1
    on_time_rate = round((on_time / closed_count) * 100, 2) if closed_count else 0.0

    now = timezone.now()
    sla_breach_qs = CrmTicket.objects.filter(
        is_deleted=False,
        status__in=list(TICKET_OPEN_STATUSES),
    ).filter(Q(sla_first_response_at__lt=now) | Q(sla_resolve_at__lt=now))
    if not is_admin and user:
        sla_breach_qs = sla_breach_qs.filter(Q(assignee_id=user.id) | Q(sys_creator_id=user.id))
    sla_breach = sla_breach_qs.count()

    wecom_bound = CrmAccountProfile.objects.filter(
        is_deleted=False, wecom_external_userid__isnull=False
    ).exclude(wecom_external_userid="")
    if not is_admin and user:
        wecom_bound = wecom_bound.filter(owner_id=user.id)

    funnel_report = build_sales_funnel_report(request, days=days)

    return {
        "days": days,
        "since": since.isoformat(),
        "funnel": {
            "leads": {
                "total": lead_total,
                "open": lead_open,
                "converted": lead_converted,
                "discarded": lead_discarded,
                "convert_rate": convert_rate,
            },
            "stages": funnel,
            "won_count": won_count,
            "won_amount": won_amount,
            "lost_count": lost_count,
            "win_rate": win_rate,
        },
        "funnel_report": funnel_report,
        "activity": {
            "follow_or_visit": follow_done,
            "task_done": task_done,
            "overdue_open": overdue_count,
            "by_owner": activity_by_owner,
        },
        "ticket": {
            "total": ticket_total,
            "by_status": ticket_by_status,
            "by_type": ticket_by_type,
            "closed": closed_count,
            "on_time_closed": on_time,
            "on_time_rate": on_time_rate,
            "sla_breach_open": sla_breach,
        },
        "wecom": {
            "bound_accounts": wecom_bound.count(),
            "active_friends": wecom_bound.filter(wecom_friend_status="active").count(),
            "lost_friends": wecom_bound.filter(wecom_friend_status="lost").count(),
        },
    }


DEFAULT_LOST_REASONS = [
    ("price", "价格"),
    ("competitor", "竞品"),
    ("no_budget", "无预算"),
    ("no_need", "需求不匹配"),
    ("timing", "时机不对"),
    ("other", "其他"),
]


def ensure_default_lost_reasons(request=None) -> list[CrmLostReason]:
    creator_id = getattr(getattr(request, "auth", None), "id", None)
    rows = []
    for idx, (code, name) in enumerate(DEFAULT_LOST_REASONS):
        row, _ = CrmLostReason.objects.get_or_create(
            code=code,
            defaults={"name": name, "is_active": True, "sort": 100 - idx, "sys_creator_id": creator_id},
        )
        rows.append(row)
    return rows


def build_sales_performance(request, *, since, days: int) -> dict[str, Any]:
    """人效：跟进/赢单/加权管道、阶段停留、输单原因。"""
    from django.db.models import Count

    ensure_default_lost_reasons(request)
    user = getattr(request, "auth", None)
    is_admin = bool(user and getattr(user, "is_superuser", False))
    opp_qs = CrmOpportunity.objects.filter(is_deleted=False)
    act_qs = CrmActivity.objects.filter(is_deleted=False, sys_create_datetime__gte=since)
    if not is_admin and user:
        opp_qs = opp_qs.filter(owner_id=user.id)
        act_qs = act_qs.filter(owner_id=user.id)

    open_qs = opp_qs.filter(status="open")
    won_qs = opp_qs.filter(status="won", sys_update_datetime__gte=since)
    lost_qs = opp_qs.filter(status="lost", sys_update_datetime__gte=since)

    people: dict[str, dict] = {}

    def bucket(owner_id):
        key = str(owner_id) if owner_id else ""
        if key not in people:
            people[key] = {
                "owner_id": key or None,
                "follow_count": 0,
                "won_count": 0,
                "won_amount": Decimal("0"),
                "weighted_pipeline": Decimal("0"),
            }
        return people[key]

    for row in act_qs.values("owner_id").annotate(c=Count("id")):
        bucket(row["owner_id"])["follow_count"] = row["c"]
    for opp in won_qs.only("owner_id", "amount"):
        b = bucket(opp.owner_id)
        b["won_count"] += 1
        b["won_amount"] += opp.amount or Decimal("0")

    weighted_total = Decimal("0")
    for opp in open_qs.only("owner_id", "amount", "win_rate"):
        weight = (opp.amount or Decimal("0")) * (opp.win_rate or Decimal("0")) / Decimal("100")
        weighted_total += weight
        bucket(opp.owner_id)["weighted_pipeline"] += weight

    today = _today()
    target_map = {
        str(t.owner_id): t.amount_target
        for t in CrmOwnerTarget.objects.filter(is_deleted=False, year=today.year, month=today.month)
    }
    owner_ids = [k for k in people if k]
    name_map = {
        str(u.id): (u.name or u.username)
        for u in User.objects.filter(id__in=owner_ids)
    } if owner_ids else {}
    factor = Decimal(str(days)) / Decimal("30")
    rows = []
    for key, item in people.items():
        target = target_map.get(key) or Decimal("0")
        expected = (target * factor) if target else Decimal("0")
        rate = float((item["won_amount"] / expected) * 100) if expected else 0.0
        rows.append(
            {
                "owner_id": item["owner_id"],
                "owner_name": name_map.get(key, "未分配") if key else "未分配",
                "follow_count": item["follow_count"],
                "won_count": item["won_count"],
                "won_amount": item["won_amount"],
                "weighted_pipeline": item["weighted_pipeline"],
                "month_target": target,
                "expected_target": expected,
                "achieve_rate": round(rate, 1),
            }
        )
    rows.sort(key=lambda x: x["won_amount"], reverse=True)

    now = timezone.now()
    dwell_acc: dict[str, list] = {}

    def _add_dwell(opp, end):
        start = opp.stage_entered_at or opp.sys_create_datetime
        if not start or not opp.stage_id:
            return
        days_spent = max((end - start).total_seconds(), 0) / 86400
        dwell_acc.setdefault(str(opp.stage_id), []).append((opp.stage.name if opp.stage_id else "", days_spent))

    for opp in open_qs.select_related("stage").only(
        "stage_id", "stage_entered_at", "sys_create_datetime", "stage"
    )[:500]:
        _add_dwell(opp, now)
    for opp in (
        opp_qs.filter(status__in=["won", "lost"], sys_update_datetime__gte=since)
        .select_related("stage")
        .only("stage_id", "stage_entered_at", "sys_create_datetime", "sys_update_datetime", "stage")[:500]
    ):
        _add_dwell(opp, opp.sys_update_datetime or now)
    stage_dwell = []
    for sid, samples in dwell_acc.items():
        avg = sum(x[1] for x in samples) / len(samples)
        stage_dwell.append(
            {"stage_id": sid, "name": samples[0][0], "avg_days": round(avg, 1), "sample": len(samples)}
        )
    stage_dwell.sort(key=lambda x: x["avg_days"], reverse=True)

    reason_name = {r.code: r.name for r in CrmLostReason.objects.filter(is_deleted=False)}
    lost_counter: dict[str, int] = {}
    for opp in lost_qs.only("lost_reason_code", "lost_reason"):
        key = opp.lost_reason_code or (opp.lost_reason or "未填写")
        lost_counter[key] = lost_counter.get(key, 0) + 1
    lost_reasons = [
        {"code": k, "name": reason_name.get(k, k), "count": c}
        for k, c in sorted(lost_counter.items(), key=lambda x: -x[1])
    ][:10]

    return {
        "weighted_pipeline": weighted_total,
        "people": rows[:30],
        "stage_dwell": stage_dwell,
        "lost_reasons": lost_reasons,
    }


def build_crm_dashboard(request, days: int = 30) -> dict[str, Any]:
    """
    主管驾驶舱（C-22）：在基础报表上叠加客户生命周期、公海、企微活码、
    工程师人效、备件/退换货占比，以及 CRM 赢单 vs ERP/POS 对账。
    """
    from django.db.models import Count, Sum

    from core.erp.sales_model import SalesOrder
    from core.pos.pos_model import PosOrder

    base = build_crm_report_summary(request, days=days)
    days = base["days"]
    since = timezone.now() - timedelta(days=days)
    since_date = _today() - timedelta(days=days)
    user = getattr(request, "auth", None)
    is_admin = bool(user and getattr(user, "is_superuser", False))

    profile_qs = CrmAccountProfile.objects.filter(is_deleted=False)
    if not is_admin and user:
        profile_qs = profile_qs.filter(owner_id=user.id)

    stage_counts = {
        row["stage"]: row["c"]
        for row in profile_qs.values("stage").annotate(c=Count("id"))
    }
    new_profiles = profile_qs.filter(sys_create_datetime__gte=since).count()
    pool_public = profile_qs.filter(pool_status="public").count()
    pool_entered = profile_qs.filter(pool_entered_at__gte=since).count()
    pool_claimed = profile_qs.filter(last_claimed_at__gte=since).count()

    # 活跃：周期内有跟进
    active = profile_qs.filter(last_follow_at__gte=since).count()

    contact_ways = list(
        CrmWecomContactWay.objects.filter(is_deleted=False)
        .order_by("-lead_count", "-sys_create_datetime")[:20]
        .values("id", "name", "code", "lead_count", "last_lead_at", "is_active")
    )
    for item in contact_ways:
        item["id"] = str(item["id"])
        if item.get("last_lead_at"):
            item["last_lead_at"] = item["last_lead_at"].isoformat()

    wecom_leads = CrmLead.objects.filter(
        is_deleted=False, source="wecom", sys_create_datetime__gte=since
    )
    if not is_admin and user:
        wecom_leads = wecom_leads.filter(owner_id=user.id)

    # 工程师人效（上门类工单）
    visit_qs = CrmTicket.objects.filter(
        is_deleted=False,
        ticket_type__in=list(VISIT_TICKET_TYPES),
        sys_create_datetime__gte=since,
    )
    if not is_admin and user:
        visit_qs = visit_qs.filter(Q(assignee_id=user.id) | Q(sys_creator_id=user.id))

    engineer_rows = list(
        visit_qs.exclude(assignee_id__isnull=True)
        .values("assignee_id")
        .annotate(total=Count("id"), closed=Count("id", filter=Q(status="closed")))
        .order_by("-total")[:20]
    )
    eng_ids = [r["assignee_id"] for r in engineer_rows if r["assignee_id"]]
    eng_map = {
        str(u.id): (u.name or u.username)
        for u in User.objects.filter(id__in=eng_ids)
    } if eng_ids else {}
    engineer_stats = [
        {
            "assignee_id": str(r["assignee_id"]),
            "assignee_name": eng_map.get(str(r["assignee_id"]), "未知"),
            "total": r["total"],
            "closed": r["closed"],
        }
        for r in engineer_rows
    ]

    ticket_period = CrmTicket.objects.filter(is_deleted=False, sys_create_datetime__gte=since)
    if not is_admin and user:
        ticket_period = ticket_period.filter(Q(assignee_id=user.id) | Q(sys_creator_id=user.id))
    ticket_total = ticket_period.count() or 0
    return_like = ticket_period.filter(ticket_type__in=["return", "exchange"]).count()
    parts_tickets = 0
    for tk in ticket_period.only("parts_items", "parts_replaced")[:2000]:
        if (isinstance(tk.parts_items, list) and len(tk.parts_items) > 0) or (tk.parts_replaced or "").strip():
            parts_tickets += 1
    return_ratio = round((return_like / ticket_total) * 100, 2) if ticket_total else 0.0

    # 经营对账
    erp_qs = SalesOrder.objects.filter(
        is_deleted=False,
        status__in=["approved", "processing", "completed"],
        sys_create_datetime__gte=since,
    )
    erp_amount = erp_qs.aggregate(s=Sum("total_amount"))["s"] or Decimal("0")
    erp_count = erp_qs.count()

    pos_qs = PosOrder.objects.filter(
        is_deleted=False,
        order_status__in=["paid", "completed"],
        order_date__gte=since,
    )
    pos_amount = pos_qs.aggregate(s=Sum("total_amount"))["s"] or Decimal("0")
    pos_count = pos_qs.count()

    crm_won = Decimal(str(base["funnel"].get("won_amount") or 0))
    # 差额仅作对齐参考，不强制相等
    gap_erp = crm_won - Decimal(str(erp_amount))
    gap_pos = crm_won - Decimal(str(pos_amount))

    base["customer"] = {
        "new": new_profiles,
        "active": active,
        "by_stage": {
            "prospect": stage_counts.get("prospect", 0),
            "intent": stage_counts.get("intent", 0),
            "won": stage_counts.get("won", 0),
            "dormant": stage_counts.get("dormant", 0),
            "lost": stage_counts.get("lost", 0),
        },
        "pool_public": pool_public,
        "pool_entered": pool_entered,
        "pool_claimed": pool_claimed,
    }
    base["wecom"] = {
        **base.get("wecom", {}),
        "leads_period": wecom_leads.count(),
        "contact_ways": contact_ways,
        "contact_way_leads_total": sum(int(x.get("lead_count") or 0) for x in contact_ways),
    }
    base["service"] = {
        "visit_tickets": visit_qs.count(),
        "engineer_stats": engineer_stats,
        "parts_tickets": parts_tickets,
        "return_exchange": return_like,
        "return_ratio": return_ratio,
    }
    base["reconcile"] = {
        "crm_won_amount": crm_won,
        "crm_won_count": base["funnel"].get("won_count", 0),
        "erp_sales_amount": erp_amount,
        "erp_sales_count": erp_count,
        "pos_sales_amount": pos_amount,
        "pos_sales_count": pos_count,
        "gap_crm_vs_erp": gap_erp,
        "gap_crm_vs_pos": gap_pos,
        "note": "CRM赢单金额与ERP/POS销售额口径不同，仅作对账参考",
        "since_date": since_date.isoformat(),
    }
    base["outbound"] = {
        "enabled": False,
        "note": "ai_voip 外呼预留，本期不统计",
    }
    try:
        from core.crm.crm_collection_service import collection_dashboard_stats

        base["collection"] = collection_dashboard_stats(request, days=days)
    except Exception:  # noqa: BLE001
        base["collection"] = {
            "open_tasks": 0,
            "done_period": 0,
            "created_period": 0,
            "done_rate": 0,
            "ar_clients": 0,
        }
    base["performance"] = build_sales_performance(request, since=since, days=days)
    return base


def _client_finance_summary(client: Client) -> dict[str, Any]:
    """客户信用/欠款摘要（供 360 / 工作台露出）。"""
    from core.crm.crm_collection_service import compute_client_aging

    aging = compute_client_aging(client)
    arrears = Decimal(str(aging["arrears_amount"] or 0))
    credit = Decimal(str(client.credit_limit or 0))
    over_credit = bool(credit > 0 and arrears >= credit)
    usage = None
    if credit > 0:
        usage = float((arrears / credit * Decimal("100")).quantize(Decimal("0.01")))
    return {
        "arrears_amount": arrears,
        "credit_limit": credit,
        "over_credit": over_credit,
        "credit_usage_pct": usage,
        "aging_bucket": aging.get("aging_bucket"),
        "aging_bucket_label": aging.get("aging_bucket_label"),
        "aging_days": aging.get("aging_days"),
    }


def _activity_row(a: CrmActivity, *, client_name: str | None = None, arrears_amount=None) -> dict[str, Any]:
    return {
        "id": str(a.id),
        "activity_type": a.activity_type,
        "title": a.title,
        "related_type": a.related_type,
        "related_id": a.related_id,
        "due_at": a.due_at.isoformat() if a.due_at else None,
        "owner_id": str(a.owner_id) if a.owner_id else None,
        "owner_name": (a.owner.name or a.owner.username) if a.owner_id else None,
        "checkin_at": a.checkin_at.isoformat() if a.checkin_at else None,
        "channel": a.channel,
        "status": a.status,
        "client_name": client_name,
        "arrears_amount": arrears_amount,
    }


def _resolve_client_meta(related_type: str, related_id: str) -> tuple[str | None, Any]:
    if related_type != "client" or not related_id:
        return None, None
    client = (
        Client.objects.filter(id=related_id, is_deleted=False)
        .only("id", "name", "arrears_amount")
        .first()
    )
    if not client:
        return None, None
    return client.name, client.arrears_amount


PROMISE_TYPE_LABELS = {
    "payment": "回款",
    "order": "下单",
    "visit": "拜访",
    "other": "其他",
}


def create_promise_task_from_follow(
    request,
    *,
    related_type: str,
    related_id: str,
    owner_id,
    promise_type: str | None,
    promise_due_at: datetime,
    promise_note: str | None,
    follow_title: str | None = None,
) -> CrmActivity:
    """跟进承诺 → 生成到期待办任务。"""
    label = PROMISE_TYPE_LABELS.get((promise_type or "other").strip(), "其他")
    note = (promise_note or "").strip() or (follow_title or "").strip() or label
    title = f"承诺{label}：{note}"[:128]
    act = CrmActivity.objects.create(
        activity_type="task",
        related_type=related_type,
        related_id=related_id,
        title=title,
        content=f"由跟进承诺自动生成（{label}）",
        owner_id=owner_id,
        status="open",
        due_at=promise_due_at,
        channel="promise",
        sys_creator_id=getattr(getattr(request, "auth", None), "id", None),
    )
    notify_activity_assigned(act)
    return act


def build_calendar_day(
    request,
    day: date | None = None,
    *,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict[str, Any]:
    """业务员日历：指定日或区间内待跟进 / 待拜访 / 待办。"""
    user = request.auth
    if date_from and date_to:
        if date_to < date_from:
            raise HttpError(400, "结束日期不能早于开始日期")
        if (date_to - date_from).days > 31:
            raise HttpError(400, "日期区间最多 31 天")
        start, _ = _day_bounds(date_from)
        _, end = _day_bounds(date_to)
        target = date_from
        range_mode = True
    else:
        target = day or _today()
        start, end = _day_bounds(target)
        range_mode = False

    qs = CrmActivity.objects.filter(
        is_deleted=False,
        status="open",
        due_at__gte=start,
        due_at__lt=end,
    ).select_related("owner")
    qs = apply_owner_scope(qs, request)
    items = list(qs.order_by("due_at")[:500 if range_mode else 200])

    rows = []
    for a in items:
        cname, arrears = _resolve_client_meta(a.related_type, a.related_id)
        rows.append(_activity_row(a, client_name=cname, arrears_amount=arrears))

    follows = [r for r in rows if r["activity_type"] == "follow"]
    visits = [r for r in rows if r["activity_type"] == "visit"]
    tasks = [r for r in rows if r["activity_type"] in ("task", "collection")]
    return {
        "date": target.isoformat(),
        "date_from": (date_from or target).isoformat(),
        "date_to": (date_to or target).isoformat(),
        "user_id": str(user.id) if user else None,
        "summary": {
            "total": len(rows),
            "follow": len(follows),
            "visit": len(visits),
            "task": len(tasks),
        },
        "follow": follows,
        "visit": visits,
        "task": tasks,
        "items": rows,
    }


def build_workbench_today(request, day: date | None = None) -> dict[str, Any]:
    """今日待办：到期活动 + 计划跟进 + 逾期任务 + 欠款预警数。"""
    user = request.auth
    target = day or _today()
    start, end = _day_bounds(target)

    cal = build_calendar_day(request, target)
    follow = list(cal.get("follow") or [])
    visit = list(cal.get("visit") or [])
    task = list(cal.get("task") or [])

    profile_qs = CrmAccountProfile.objects.filter(
        is_deleted=False,
        next_follow_at__gte=start,
        next_follow_at__lt=end,
    ).select_related("client", "owner")
    profile_qs = apply_owner_scope(profile_qs, request)
    for p in profile_qs[:100]:
        follow.append(
            {
                "id": f"next-follow-{p.id}",
                "activity_type": "follow",
                "title": f"计划跟进：{p.client.name if p.client_id else '客户'}",
                "related_type": "client",
                "related_id": str(p.client_id) if p.client_id else None,
                "due_at": p.next_follow_at.isoformat() if p.next_follow_at else None,
                "owner_id": str(p.owner_id) if p.owner_id else None,
                "owner_name": (p.owner.name or p.owner.username) if p.owner_id else None,
                "checkin_at": None,
                "channel": "next_follow",
                "status": "open",
                "client_name": p.client.name if p.client_id else None,
                "arrears_amount": p.client.arrears_amount if p.client_id else None,
            }
        )

    overdue_qs = CrmActivity.objects.filter(
        is_deleted=False,
        activity_type__in=["task", "collection"],
        status="open",
        due_at__lt=start,
    ).select_related("owner")
    overdue_qs = apply_owner_scope(overdue_qs, request)
    overdue = []
    for a in overdue_qs.order_by("due_at")[:100]:
        cname, arrears = _resolve_client_meta(a.related_type, a.related_id)
        overdue.append(_activity_row(a, client_name=cname, arrears_amount=arrears))

    ar_qs = CrmAccountProfile.objects.filter(is_deleted=False).select_related("client")
    ar_qs = apply_owner_scope(ar_qs, request)
    ar_alert = ar_qs.filter(client__arrears_amount__gt=0).count()

    collection = [
        r for r in task if r.get("activity_type") == "collection" or r.get("channel") == "promise"
    ]
    plain_task = [r for r in task if r not in collection]

    return {
        "date": target.isoformat(),
        "user_id": str(user.id) if user else None,
        "summary": {
            "follow": len(follow),
            "visit": len(visit),
            "task": len(plain_task),
            "collection": len(collection),
            "overdue": len(overdue),
            "ar_alert": ar_alert,
        },
        "follow": follow,
        "visit": visit,
        "task": plain_task,
        "collection": collection,
        "overdue": overdue,
    }


@transaction.atomic
def import_leads(request, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """批量导入线索（JSON 行）。按手机号去重提示。"""
    created = 0
    skipped = 0
    errors: list[dict[str, Any]] = []
    user = request.auth
    for idx, row in enumerate(rows or []):
        try:
            name = str(row.get("name") or "").strip()
            if not name:
                raise ValueError("缺少姓名")
            phone = str(row.get("phone") or "").strip() or None
            if phone and CrmLead.objects.filter(phone=phone, is_deleted=False, status="open").exists():
                skipped += 1
                errors.append({"row": idx + 1, "phone": phone, "reason": "手机号已存在跟进中线索"})
                continue
            CrmLead.objects.create(
                name=name,
                company=str(row.get("company") or "").strip() or None,
                phone=phone,
                email=str(row.get("email") or "").strip() or None,
                source=str(row.get("source") or "import").strip() or "import",
                intent_category=str(row.get("intent_category") or "").strip() or None,
                budget=Decimal(str(row.get("budget") or 0)) if row.get("budget") not in (None, "") else None,
                owner_id=row.get("owner_id") or user.id,
                remark=str(row.get("remark") or "").strip() or None,
                status="open",
                sys_creator_id=user.id,
            )
            created += 1
        except Exception as exc:  # noqa: BLE001
            errors.append({"row": idx + 1, "reason": str(exc)})
    return {"created": created, "skipped": skipped, "error_count": len(errors), "errors": errors[:50]}


@transaction.atomic
def checkin_visit_activity(
    request,
    activity_id: str,
    *,
    lat: float | None = None,
    lng: float | None = None,
    address: str | None = None,
) -> CrmActivity:
    qs = CrmActivity.objects.filter(id=activity_id, is_deleted=False)
    qs = apply_owner_scope(qs, request)
    act = qs.first()
    if not act:
        raise HttpError(404, "活动不存在或无权访问")
    if act.activity_type != "visit":
        raise HttpError(400, "仅拜访活动可签到")
    if act.status == "cancelled":
        raise HttpError(400, "已取消的拜访不可签到")
    now = timezone.now()
    act.checkin_at = now
    if lat is not None:
        act.checkin_lat = Decimal(str(lat))
    if lng is not None:
        act.checkin_lng = Decimal(str(lng))
    if address:
        act.checkin_address = address[:256]
    act.sys_modifier_id = request.auth.id
    act.save(
        update_fields=[
            "checkin_at",
            "checkin_lat",
            "checkin_lng",
            "checkin_address",
            "sys_modifier_id",
            "sys_update_datetime",
        ]
    )
    return act
