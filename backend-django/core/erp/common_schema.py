#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
ERP 通用 Schema
"""
from typing import Optional

from ninja import Schema


class StatusUpdateSchema(Schema):
    """统一的状态更新入参"""

    status: str
    remark: Optional[str] = None
    operator: Optional[str] = None
    reason: Optional[str] = None
