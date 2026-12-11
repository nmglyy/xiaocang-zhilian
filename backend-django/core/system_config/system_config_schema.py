#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""系统配置 Schema"""
from typing import Dict, Optional

from ninja import Schema


class GroupConfigUpdateIn(Schema):
    configs: Dict[str, Optional[str]]


class SyncConfigUpdateIn(Schema):
    corp_id: Optional[str] = None
    app_key: Optional[str] = None
    app_secret: Optional[str] = None
    corp_secret: Optional[str] = None
    app_id: Optional[str] = None
    sync_dept_id: Optional[str] = None
    sync_root_dept_id: Optional[str] = None
    enable_dept_event: Optional[str] = None
    enable_user_event: Optional[str] = None
    callback_url: Optional[str] = None
    callback_token: Optional[str] = None
    callback_aes_key: Optional[str] = None
    encrypt_key: Optional[str] = None
    verification_token: Optional[str] = None


class TestConnectionIn(Schema):
    app_key: Optional[str] = None
    app_secret: Optional[str] = None
    corp_id: Optional[str] = None
    corp_secret: Optional[str] = None
    app_id: Optional[str] = None


class DeptTreeQuery(Schema):
    app_key: Optional[str] = None
    app_secret: Optional[str] = None
    corp_id: Optional[str] = None
    corp_secret: Optional[str] = None
    app_id: Optional[str] = None
