#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微群活码 add/update/get/del_join_way（P2-2）。"""
from __future__ import annotations

import logging
from typing import Any, Optional

import requests
from ninja.errors import HttpError

from core.crm.crm_model import CrmWecomGroupJoinWay
from core.crm.wecom_contact_service import _wecom_customer_token

logger = logging.getLogger("django")


def _chat_ids(raw) -> list[str]:
    out: list[str] = []
    for x in raw or []:
        cid = str(x or "").strip()
        if cid and cid not in out:
            out.append(cid)
    return out[:5]


def _join_payload(way: CrmWecomGroupJoinWay) -> dict[str, Any]:
    chats = _chat_ids(way.chat_id_list)
    if not chats:
        raise HttpError(400, "群活码需至少选择 1 个客户群（最多 5 个）")
    body: dict[str, Any] = {
        "scene": int(way.scene or 2),
        "remark": (way.wecom_remark or way.name or "")[:30],
        "auto_create_room": 1 if way.auto_create_room else 0,
        "chat_id_list": chats,
        "state": (way.state or "")[:30],
    }
    if way.auto_create_room:
        body["room_base_name"] = (way.room_base_name or way.name or "客户群")[:40]
        body["room_base_id"] = int(way.room_base_id or 1)
    return body


def sync_join_way_to_wecom(way: CrmWecomGroupJoinWay) -> CrmWecomGroupJoinWay:
    token = _wecom_customer_token()
    body = _join_payload(way)

    if way.config_id:
        url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/groupchat/update_join_way?access_token={token}"
        payload = {"config_id": way.config_id, **body}
        resp = requests.post(url, json=payload, timeout=12)
        data = resp.json() if resp is not None else {}
        if data.get("errcode") not in (0, None):
            raise HttpError(400, f"更新群活码失败: {data.get('errmsg') or data}")
    else:
        url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/groupchat/add_join_way?access_token={token}"
        resp = requests.post(url, json=body, timeout=12)
        data = resp.json() if resp is not None else {}
        if data.get("errcode") not in (0, None):
            raise HttpError(400, f"创建群活码失败: {data.get('errmsg') or data}")
        way.config_id = (data.get("config_id") or "").strip() or None

    if way.config_id:
        get_url = (
            f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/groupchat/get_join_way"
            f"?access_token={token}"
        )
        gresp = requests.post(get_url, json={"config_id": way.config_id}, timeout=12)
        gdata = gresp.json() if gresp is not None else {}
        if gdata.get("errcode") in (0, None):
            join_way = gdata.get("join_way") or {}
            qr = (join_way.get("qr_code") or "").strip()
            if qr:
                way.qr_code = qr[:512]

    way.save()
    return way


def delete_join_way_on_wecom(way: CrmWecomGroupJoinWay) -> None:
    if not way.config_id:
        return
    try:
        token = _wecom_customer_token()
    except HttpError:
        return
    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/groupchat/del_join_way?access_token={token}"
    try:
        resp = requests.post(url, json={"config_id": way.config_id}, timeout=10)
        data = resp.json() if resp is not None else {}
        if data.get("errcode") not in (0, None, 41044):
            logger.warning("del_join_way failed: %s", data)
    except Exception as exc:  # noqa: BLE001
        logger.warning("del_join_way request failed: %s", exc)
