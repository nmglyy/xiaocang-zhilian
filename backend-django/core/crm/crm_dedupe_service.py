#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 判重与合并（方案 A / P3）。"""
from __future__ import annotations

from collections import defaultdict
from typing import Any

from django.db import transaction
from ninja.errors import HttpError

from core.crm.crm_model import (
    CrmAccountProfile,
    CrmActivity,
    CrmContact,
    CrmLead,
    CrmOpportunity,
    CrmQuote,
    CrmTicket,
)
from core.erp.base_model import Client
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn
from core.pos.pos_model import PosCustomer, PosOrder


def _client_brief(client: Client, profile: CrmAccountProfile | None = None) -> dict[str, Any]:
    return {
        "client_id": str(client.id),
        "number": client.number,
        "name": client.name,
        "phone": client.phone,
        "email": client.email,
        "contact": client.contact,
        "profile_id": str(profile.id) if profile else None,
        "owner_name": (profile.owner.name or profile.owner.username) if profile and profile.owner_id else None,
        "wecom_external_userid": profile.wecom_external_userid if profile else None,
    }


def find_account_candidates(limit_groups: int = 50) -> list[dict[str, Any]]:
    """疑似重复客户：同手机、同企微、同名称。"""
    profiles = {
        str(p.client_id): p
        for p in CrmAccountProfile.objects.filter(is_deleted=False).select_related("owner", "client")
    }
    clients = list(Client.objects.filter(is_deleted=False).only("id", "number", "name", "phone", "email", "contact"))
    groups: list[dict[str, Any]] = []
    seen_sets: set[frozenset] = set()

    def push(reason: str, key: str, members: list[Client]):
        ids = frozenset(str(c.id) for c in members)
        if len(ids) < 2 or ids in seen_sets:
            return
        seen_sets.add(ids)
        groups.append(
            {
                "reason": reason,
                "key": key,
                "members": [_client_brief(c, profiles.get(str(c.id))) for c in members],
            }
        )

    by_phone: dict[str, list[Client]] = defaultdict(list)
    by_name: dict[str, list[Client]] = defaultdict(list)
    for c in clients:
        phone = (c.phone or "").strip()
        if phone:
            by_phone[phone].append(c)
        name = (c.name or "").strip().lower()
        if len(name) >= 2:
            by_name[name].append(c)
    for phone, members in by_phone.items():
        if len(members) >= 2:
            push("phone", phone, members)
    for name, members in by_name.items():
        if len(members) >= 2:
            push("name", name, members)

    by_wecom: dict[str, list[Client]] = defaultdict(list)
    for pid, profile in profiles.items():
        ext = (profile.wecom_external_userid or "").strip()
        if ext and profile.client_id:
            client = next((c for c in clients if str(c.id) == str(profile.client_id)), None)
            if client:
                by_wecom[ext].append(client)
    for ext, members in by_wecom.items():
        if len(members) >= 2:
            push("wecom", ext, members)

    return groups[:limit_groups]


def find_lead_candidates(limit_groups: int = 50) -> list[dict[str, Any]]:
    leads = list(
        CrmLead.objects.filter(is_deleted=False)
        .exclude(status="discarded")
        .only("id", "name", "company", "phone", "status", "owner_id")
    )
    by_phone: dict[str, list[CrmLead]] = defaultdict(list)
    for lead in leads:
        phone = (lead.phone or "").strip()
        if phone:
            by_phone[phone].append(lead)
    groups = []
    for phone, members in by_phone.items():
        if len(members) < 2:
            continue
        groups.append(
            {
                "reason": "phone",
                "key": phone,
                "members": [
                    {
                        "lead_id": str(l.id),
                        "name": l.name,
                        "company": l.company,
                        "phone": l.phone,
                        "status": l.status,
                    }
                    for l in members
                ],
            }
        )
        if len(groups) >= limit_groups:
            break
    return groups


def _fill_empty(master, slave, fields: list[str]) -> list[str]:
    changed = []
    for field in fields:
        cur = getattr(master, field, None)
        incoming = getattr(slave, field, None)
        if (cur is None or cur == "" or cur == 0) and incoming not in (None, "", 0):
            setattr(master, field, incoming)
            changed.append(field)
    return changed


def _merge_profiles(master: Client, slaves: list[Client]) -> None:
    master_profile = CrmAccountProfile.objects.filter(client_id=master.id, is_deleted=False).first()
    for slave in slaves:
        slave_profile = CrmAccountProfile.objects.filter(client_id=slave.id, is_deleted=False).first()
        if not slave_profile:
            continue
        if not master_profile:
            slave_profile.client = master
            slave_profile.save(update_fields=["client", "sys_update_datetime"])
            master_profile = slave_profile
            continue
        tags = list(dict.fromkeys([*(master_profile.tags or []), *(slave_profile.tags or [])]))
        master_profile.tags = tags
        if not master_profile.wecom_external_userid and slave_profile.wecom_external_userid:
            master_profile.wecom_external_userid = slave_profile.wecom_external_userid
            master_profile.wecom_follow_userids = slave_profile.wecom_follow_userids
            master_profile.wecom_friend_status = slave_profile.wecom_friend_status
        if not master_profile.remark and slave_profile.remark:
            master_profile.remark = slave_profile.remark
        master_profile.save()
        slave_profile.is_deleted = True
        slave_profile.save(update_fields=["is_deleted", "sys_update_datetime"])


def _repoint_pos(master: Client, slave: Client) -> None:
    PosOrder.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
    slave_pos = PosCustomer.objects.filter(client_id=slave.id, is_deleted=False).first()
    if not slave_pos:
        return
    master_pos = PosCustomer.objects.filter(client_id=master.id, is_deleted=False).first()
    if not master_pos:
        slave_pos.client = master
        slave_pos.save(update_fields=["client", "sys_update_datetime"])
        return
    master_pos.total_consumption = (master_pos.total_consumption or 0) + (slave_pos.total_consumption or 0)
    master_pos.total_orders = (master_pos.total_orders or 0) + (slave_pos.total_orders or 0)
    master_pos.total_points = (master_pos.total_points or 0) + (slave_pos.total_points or 0)
    if hasattr(master_pos, "balance"):
        master_pos.balance = (getattr(master_pos, "balance", 0) or 0) + (getattr(slave_pos, "balance", 0) or 0)
        master_pos.save(
            update_fields=["total_consumption", "total_orders", "total_points", "balance", "sys_update_datetime"]
        )
    else:
        master_pos.save(update_fields=["total_consumption", "total_orders", "total_points", "sys_update_datetime"])
    slave_pos.delete()


@transaction.atomic
def merge_accounts(request, master_client_id: str, slave_client_ids: list[str], fill_empty: bool = True) -> dict:
    master = Client.objects.filter(id=master_client_id, is_deleted=False).first()
    if not master:
        raise HttpError(404, "主客户不存在")
    slaves = list(Client.objects.filter(id__in=slave_client_ids, is_deleted=False).exclude(id=master.id))
    if not slaves:
        raise HttpError(400, "没有可合并的从客户")

    moved = {"opportunities": 0, "activities": 0, "tickets": 0, "quotes": 0, "leads": 0, "orders": 0}
    for slave in slaves:
        if fill_empty:
            changed = _fill_empty(master, slave, ["phone", "email", "contact", "address", "remark"])
            if changed:
                changed.append("sys_update_datetime")
                master.save(update_fields=changed)

        moved["opportunities"] += CrmOpportunity.objects.filter(client_id=slave.id, is_deleted=False).update(
            client_id=master.id
        )
        moved["tickets"] += CrmTicket.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
        moved["quotes"] += CrmQuote.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
        moved["leads"] += CrmLead.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
        moved["activities"] += CrmActivity.objects.filter(
            related_type="client", related_id=str(slave.id), is_deleted=False
        ).update(related_id=str(master.id))
        CrmContact.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
        moved["orders"] += SalesOrder.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
        SalesOut.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
        SalesReturn.objects.filter(client_id=slave.id, is_deleted=False).update(client_id=master.id)
        _repoint_pos(master, slave)

        note = f"已合并到 {master.number} {master.name}"
        slave.remark = ((slave.remark or "") + " " + note).strip()[:256]
        slave.is_deleted = True
        slave.is_active = False
        slave.save(update_fields=["remark", "is_deleted", "is_active", "sys_update_datetime"])

    _merge_profiles(master, slaves)
    # 只保留一个主联系人
    primaries = list(
        CrmContact.objects.filter(client_id=master.id, is_deleted=False, is_primary=True).order_by("sys_create_datetime")
    )
    if len(primaries) > 1:
        CrmContact.objects.filter(id__in=[c.id for c in primaries[1:]]).update(is_primary=False)

    return {
        "master_client_id": str(master.id),
        "merged": [str(s.id) for s in slaves],
        "moved": moved,
    }


@transaction.atomic
def merge_leads(request, master_lead_id: str, slave_lead_ids: list[str]) -> dict:
    master = CrmLead.objects.filter(id=master_lead_id, is_deleted=False).first()
    if not master:
        raise HttpError(404, "主线索不存在")
    slaves = list(CrmLead.objects.filter(id__in=slave_lead_ids, is_deleted=False).exclude(id=master.id))
    if not slaves:
        raise HttpError(400, "没有可合并的从线索")

    moved_activities = 0
    for slave in slaves:
        if not master.company and slave.company:
            master.company = slave.company
        if not master.email and slave.email:
            master.email = slave.email
        if not master.phone and slave.phone:
            master.phone = slave.phone
        moved_activities += CrmActivity.objects.filter(
            related_type="lead", related_id=str(slave.id), is_deleted=False
        ).update(related_id=str(master.id))
        CrmOpportunity.objects.filter(lead_id=slave.id, is_deleted=False).update(lead_id=master.id)
        slave.status = "discarded"
        slave.discard_reason = f"合并到线索 {master.name}"
        slave.save(update_fields=["status", "discard_reason", "sys_update_datetime"])

    master.save(update_fields=["company", "email", "phone", "sys_update_datetime"])
    return {
        "master_lead_id": str(master.id),
        "merged": [str(s.id) for s in slaves],
        "moved_activities": moved_activities,
    }
