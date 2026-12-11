# -*- coding: utf-8 -*-
from datetime import datetime
from typing import Optional

from ninja import Schema


class DrawingDocIn(Schema):
    doc_no: Optional[str] = None
    doc_type: Optional[str] = None
    title: str
    version: str = '1.0'
    product_id: str
    bom_id: Optional[str] = None
    routing_id: Optional[str] = None
    project_id: Optional[str] = None
    file_id: Optional[str] = None
    file_name: Optional[str] = None
    remark: Optional[str] = None


class DrawingDocOut(Schema):
    id: str
    doc_no: str
    doc_type: Optional[str] = None
    doc_type_display: Optional[str] = None
    title: str
    version: str
    product_id: str
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    bom_id: Optional[str] = None
    bom_number: Optional[str] = None
    bom_version: Optional[str] = None
    routing_id: Optional[str] = None
    routing_number: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    file_id: Optional[str] = None
    file_name: Optional[str] = None
    status: str
    status_display: Optional[str] = None
    submitted_at: Optional[datetime] = None
    submitted_by: Optional[str] = None
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    released_at: Optional[datetime] = None
    reject_reason: Optional[str] = None
    remark: Optional[str] = None
    sys_create_datetime: Optional[datetime] = None


class DrawingRejectIn(Schema):
    reason: Optional[str] = None


class PlmOverviewOut(Schema):
    active_bom_count: int
    open_ecn_count: int
    open_ecr_count: int
    draft_drawing_count: int
    pending_drawing_count: int
    released_drawing_count: int
    active_bom_without_drawing_count: int
    bom_without_routing_count: int = 0
    routing_without_bom_count: int = 0
    structure_issue_product_count: int = 0


class PlmStructureCheckOut(Schema):
    only_issues: bool
    row_count: int
    issue_counts: dict
    rows: list[dict]


class PlmStructureGateOut(Schema):
    product_id: str
    bom_id: Optional[str] = None
    bom_number: Optional[str] = None
    bom_version: Optional[str] = None
    routing_id: Optional[str] = None
    routing_number: Optional[str] = None
    routing_version: Optional[str] = None
    released_drawing_count: int = 0
    ok: bool
    codes: list[str]
    warnings: list[str]
