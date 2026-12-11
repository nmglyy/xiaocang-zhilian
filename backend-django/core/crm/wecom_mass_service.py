#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微群发助手 add_msg_template（P2-4）。"""
from __future__ import annotations

import logging
from typing import Any

import requests
from ninja.errors import HttpError

from core.crm.crm_model import CrmWecomMassTask
from core.crm.wecom_contact_service import _wecom_customer_token

logger = logging.getLogger("django")


def _uniq(raw, limit: int) -> list[str]:
    out: list[str] = []
    for x in raw or []:
        v = str(x or "").strip()
        if v and v not in out:
            out.append(v)
    return out[:limit]


def build_mass_payload(task: CrmWecomMassTask) -> dict[str, Any]:
    text = (task.text or "").strip()
    link_url = (task.link_url or "").strip()
    if not text and not link_url:
        raise HttpError(400, "请填写文本或链接")

    chat_type = (task.chat_type or CrmWecomMassTask.CHAT_SINGLE).strip()
    body: dict[str, Any] = {"chat_type": chat_type}
    sender = (task.sender_userid or "").strip()
    if sender:
        body["sender"] = sender

    if chat_type == CrmWecomMassTask.CHAT_GROUP:
        chats = _uniq(task.chat_id_list, 2000)
        if not chats:
            raise HttpError(400, "客户群群发请选择客户群")
        body["chat_id_list"] = chats
    else:
        users = _uniq(task.external_userids, 10000)
        if not users:
            raise HttpError(400, "客户群发请填写外部联系人")
        body["external_userid"] = users

    if text:
        body["text"] = {"content": text[:4000]}
    if link_url:
        body["attachments"] = [
            {
                "msgtype": "link",
                "link": {
                    "title": (task.link_title or task.name or "查看详情")[:128],
                    "picurl": (task.link_picurl or "")[:512],
                    "desc": (task.link_desc or "")[:512],
                    "url": link_url[:2048],
                },
            }
        ]
    return body


def submit_mass_task(task: CrmWecomMassTask) -> CrmWecomMassTask:
    token = _wecom_customer_token()
    payload = build_mass_payload(task)
    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/add_msg_template?access_token={token}"
    try:
        resp = requests.post(url, json=payload, timeout=20)
        data = resp.json() if resp is not None else {}
    except Exception as exc:  # noqa: BLE001
        task.status = CrmWecomMassTask.STATUS_FAILED
        task.error_message = str(exc)[:512]
        task.save(update_fields=["status", "error_message", "sys_update_datetime"])
        raise HttpError(400, f"群发请求失败: {exc}") from exc

    task.wecom_response = data if isinstance(data, dict) else {"raw": str(data)}
    if data.get("errcode") not in (0, None):
        task.status = CrmWecomMassTask.STATUS_FAILED
        task.error_message = str(data.get("errmsg") or data)[:512]
        task.save(
            update_fields=["status", "error_message", "wecom_response", "sys_update_datetime"]
        )
        raise HttpError(400, f"企微群发失败: {task.error_message}")

    task.status = CrmWecomMassTask.STATUS_SUBMITTED
    task.msgid = str(data.get("msgid") or "")[:64]
    task.fail_list = data.get("fail_list") or []
    task.error_message = ""
    task.save(
        update_fields=[
            "status",
            "msgid",
            "fail_list",
            "wecom_response",
            "error_message",
            "sys_update_datetime",
        ]
    )
    return task
