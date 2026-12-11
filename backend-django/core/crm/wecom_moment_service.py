#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""企微朋友圈发表任务 add_moment_task（P2-5）。"""
from __future__ import annotations

from typing import Any

import requests
from ninja.errors import HttpError

from core.crm.crm_model import CrmWecomMomentTask
from core.crm.wecom_contact_service import _wecom_customer_token


def _uniq(raw, limit: int = 100) -> list[str]:
    out: list[str] = []
    for x in raw or []:
        v = str(x or "").strip()
        if v and v not in out:
            out.append(v)
    return out[:limit]


def build_moment_payload(task: CrmWecomMomentTask) -> dict[str, Any]:
    text = (task.text or "").strip()
    link_url = (task.link_url or "").strip()
    link_title = (task.link_title or "").strip()
    if link_url:
        # 轻量：不强制 media_id，把链接拼进文案（图片/链接附件需素材上传，后续可增强）
        extra = f"{link_title} {link_url}".strip() if link_title else link_url
        text = f"{text}\n{extra}".strip() if text else extra
    if not text:
        raise HttpError(400, "请填写朋友圈文案或链接")
    senders = _uniq(task.sender_userids, 100)
    if not senders:
        raise HttpError(400, "请选择至少一名发表员工")

    return {
        "text": {"content": text[:2000]},
        "visible_range": {"sender_list": {"user_list": senders}},
    }


def submit_moment_task(task: CrmWecomMomentTask) -> CrmWecomMomentTask:
    token = _wecom_customer_token()
    payload = build_moment_payload(task)
    url = f"https://qyapi.weixin.qq.com/cgi-bin/externalcontact/add_moment_task?access_token={token}"
    try:
        resp = requests.post(url, json=payload, timeout=20)
        data = resp.json() if resp is not None else {}
    except Exception as exc:  # noqa: BLE001
        task.status = CrmWecomMomentTask.STATUS_FAILED
        task.error_message = str(exc)[:512]
        task.save(update_fields=["status", "error_message", "sys_update_datetime"])
        raise HttpError(400, f"朋友圈任务请求失败: {exc}") from exc

    task.wecom_response = data if isinstance(data, dict) else {"raw": str(data)}
    if data.get("errcode") not in (0, None):
        task.status = CrmWecomMomentTask.STATUS_FAILED
        task.error_message = str(data.get("errmsg") or data)[:512]
        task.save(
            update_fields=["status", "error_message", "wecom_response", "sys_update_datetime"]
        )
        raise HttpError(400, f"企微朋友圈失败: {task.error_message}")

    task.status = CrmWecomMomentTask.STATUS_SUBMITTED
    task.jobid = str(data.get("jobid") or "")[:64]
    task.error_message = ""
    task.save(
        update_fields=["status", "jobid", "wecom_response", "error_message", "sys_update_datetime"]
    )
    return task
