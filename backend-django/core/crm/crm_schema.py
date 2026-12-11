#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM Pydantic schemas."""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from ninja import Field, ModelSchema, Schema

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters
from core.crm.crm_model import (
    CrmAccountProfile,
    CrmActivity,
    CrmAssignRule,
    CrmContact,
    CrmLead,
    CrmNotifyLog,
    CrmNotifyPolicy,
    CrmOpportunity,
    CrmOpportunityStage,
    CrmQuote,
    CrmQuoteLine,
    CrmSegment,
    CrmTagRule,
    CrmTicket,
    CrmWecomContactWay,
    CrmWecomCorpTag,
    CrmWecomGroupChat,
    CrmWecomGroupJoinWay,
    CrmWecomMassTask,
    CrmWecomMaterial,
    CrmWecomMomentTask,
)


# ---------- Account ----------
class CrmAccountFilters(FuFilters):
    stage: Optional[str] = Field(None, q="stage", alias="stage")
    pool_status: Optional[str] = Field(None, q="pool_status", alias="pool_status")
    owner_id: Optional[str] = Field(None, q="owner_id", alias="owner_id")
    source: Optional[str] = Field(None, q="source", alias="source")
    wecom_friend_status: Optional[str] = Field(None, q="wecom_friend_status", alias="wecom_friend_status")
    keyword: Optional[str] = Field(None, alias="keyword")


class CrmAccountSchemaIn(Schema):
    client_id: str
    owner_id: Optional[str] = None
    source: str = "manual"
    stage: str = "prospect"
    pool_status: str = "private"
    tags: List[str] = []
    collaborator_ids: List[str] = []
    notify_preference: str = "wecom_first"
    wecom_external_userid: Optional[str] = None
    next_follow_at: Optional[datetime] = None
    remark: Optional[str] = None


class CrmAccountSchemaOut(ModelSchema):
    id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    client_phone: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    collaborator_names: List[str] = []

    class Meta:
        model = CrmAccountProfile
        exclude = (*exclude_fields, "client", "owner", "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return obj.client.name if obj.client_id else None

    @staticmethod
    def resolve_client_phone(obj):
        return obj.client.phone if obj.client_id else None

    @staticmethod
    def resolve_owner_id(obj):
        return str(obj.owner_id) if obj.owner_id else None

    @staticmethod
    def resolve_owner_name(obj):
        if not obj.owner_id:
            return None
        return obj.owner.name or obj.owner.username

    @staticmethod
    def resolve_collaborator_names(obj):
        ids = [str(x) for x in (obj.collaborator_ids or []) if x]
        if not ids:
            return []
        from core.user.user_model import User

        users = User.objects.filter(id__in=ids, is_deleted=False).only("id", "name", "username")
        name_map = {str(u.id): (u.name or u.username) for u in users}
        return [name_map.get(i, i[:8]) for i in ids]


# ---------- Contact ----------
class CrmContactFilters(FuFilters):
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    role: Optional[str] = Field(None, q="role", alias="role")
    is_primary: Optional[bool] = Field(None, q="is_primary", alias="is_primary")
    keyword: Optional[str] = Field(None, alias="keyword")


class CrmContactSchemaIn(Schema):
    client_id: str
    name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    title: Optional[str] = None
    role: str = "other"
    is_primary: bool = False
    wecom_external_userid: Optional[str] = None
    remark: Optional[str] = None


class CrmContactSchemaOut(ModelSchema):
    id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None

    class Meta:
        model = CrmContact
        exclude = (*exclude_fields, "client", "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return obj.client.name if obj.client_id else None


# ---------- Lead ----------
class CrmLeadFilters(FuFilters):
    status: Optional[str] = Field(None, q="status", alias="status")
    source: Optional[str] = Field(None, q="source", alias="source")
    owner_id: Optional[str] = Field(None, q="owner_id", alias="owner_id")
    phone: Optional[str] = Field(None, q="phone__contains", alias="phone")
    keyword: Optional[str] = Field(None, alias="keyword")


class CrmLeadSchemaIn(Schema):
    name: str
    company: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    source: str = "manual"
    intent_category: Optional[str] = None
    budget: Optional[Decimal] = None
    owner_id: Optional[str] = None
    remark: Optional[str] = None
    next_follow_at: Optional[datetime] = None


class CrmLeadSchemaOut(ModelSchema):
    id: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    client_id: Optional[str] = None

    class Meta:
        model = CrmLead
        exclude = (*exclude_fields, "owner", "client", "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_owner_id(obj):
        return str(obj.owner_id) if obj.owner_id else None

    @staticmethod
    def resolve_owner_name(obj):
        if not obj.owner_id:
            return None
        return obj.owner.name or obj.owner.username

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None


class CrmLeadConvertIn(Schema):
    create_opportunity: bool = True
    opportunity_name: Optional[str] = None
    amount: Optional[Decimal] = None
    stage_id: Optional[str] = None
    client_id: Optional[str] = None  # 合并到已有客户
    create_contact: bool = True  # 将线索人写入联系人
    contact_role: str = "other"
    contact_as_primary: bool = True


class CrmLeadDiscardIn(Schema):
    discard_reason: str


# ---------- Stage / Opportunity ----------
class CrmStageSchemaIn(Schema):
    code: str
    name: str
    win_rate: Decimal = Decimal("0")
    is_won: bool = False
    is_lost: bool = False
    is_active: bool = True
    require_amount: bool = False
    require_next_follow: bool = False
    min_amount: Optional[Decimal] = None
    sort: int = 0


class CrmStageSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmOpportunityStage
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmOpportunityFilters(FuFilters):
    status: Optional[str] = Field(None, q="status", alias="status")
    stage_id: Optional[str] = Field(None, q="stage_id", alias="stage_id")
    owner_id: Optional[str] = Field(None, q="owner_id", alias="owner_id")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    keyword: Optional[str] = Field(None, alias="keyword")


class CrmOpportunitySchemaIn(Schema):
    name: str
    client_id: str
    stage_id: Optional[str] = None
    lead_id: Optional[str] = None
    owner_id: Optional[str] = None
    amount: Decimal = Decimal("0")
    win_rate: Optional[Decimal] = None
    expected_close_date: Optional[date] = None
    remark: Optional[str] = None
    next_follow_at: Optional[datetime] = None


class CrmOpportunitySchemaOut(ModelSchema):
    id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    stage_id: Optional[str] = None
    stage_name: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    lead_id: Optional[str] = None
    sales_order_id: Optional[str] = None

    class Meta:
        model = CrmOpportunity
        exclude = (
            *exclude_fields,
            "client",
            "stage",
            "owner",
            "lead",
            "sales_order",
            "sys_creator",
            "sys_modifier",
        )

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return obj.client.name if obj.client_id else None

    @staticmethod
    def resolve_stage_id(obj):
        return str(obj.stage_id) if obj.stage_id else None

    @staticmethod
    def resolve_stage_name(obj):
        return obj.stage.name if obj.stage_id else None

    @staticmethod
    def resolve_owner_id(obj):
        return str(obj.owner_id) if obj.owner_id else None

    @staticmethod
    def resolve_owner_name(obj):
        if not obj.owner_id:
            return None
        return obj.owner.name or obj.owner.username

    @staticmethod
    def resolve_lead_id(obj):
        return str(obj.lead_id) if obj.lead_id else None

    @staticmethod
    def resolve_sales_order_id(obj):
        return str(obj.sales_order_id) if obj.sales_order_id else None


class CrmOpportunityMoveIn(Schema):
    stage_id: str


class CrmOpportunityWinIn(Schema):
    sales_order_id: Optional[str] = None
    create_draft_order: bool = False
    warehouse_id: Optional[str] = None
    quote_id: Optional[str] = None  # 用已接受/可转报价生成销售单后赢单


class CrmOwnerTargetIn(Schema):
    owner_id: str
    year: int
    month: int
    amount_target: Decimal


class CrmOpportunityLoseIn(Schema):
    lost_reason: Optional[str] = None
    lost_reason_code: Optional[str] = None


# ---------- Quote ----------
class CrmQuoteFilters(FuFilters):
    status: Optional[str] = Field(None, q="status", alias="status")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    opportunity_id: Optional[str] = Field(None, q="opportunity_id", alias="opportunity_id")
    owner_id: Optional[str] = Field(None, q="owner_id", alias="owner_id")
    keyword: Optional[str] = Field(None, alias="keyword")


class CrmQuoteLineSchemaIn(Schema):
    goods_id: str
    unit_id: Optional[str] = None
    goods_name: Optional[str] = None
    quantity: Decimal
    price: Optional[Decimal] = None
    discount_rate: Decimal = Decimal("0")
    tax_rate: Decimal = Decimal("0")
    remark: Optional[str] = None


class CrmQuoteSchemaIn(Schema):
    name: str
    client_id: str
    opportunity_id: Optional[str] = None
    owner_id: Optional[str] = None
    valid_until: Optional[date] = None
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    remark: Optional[str] = None
    lines: List[CrmQuoteLineSchemaIn] = []


class CrmQuoteLineSchemaOut(ModelSchema):
    id: Optional[str] = None
    goods_id: Optional[str] = None
    unit_id: Optional[str] = None
    unit_name: Optional[str] = None

    class Meta:
        model = CrmQuoteLine
        exclude = (*exclude_fields, "quote", "goods", "unit", "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None

    @staticmethod
    def resolve_unit_name(obj):
        return obj.unit.name if obj.unit_id else None


class CrmQuoteSchemaOut(ModelSchema):
    id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    opportunity_id: Optional[str] = None
    opportunity_name: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    sales_order_id: Optional[str] = None
    sales_order_number: Optional[str] = None
    lines: List[CrmQuoteLineSchemaOut] = []

    class Meta:
        model = CrmQuote
        exclude = (
            *exclude_fields,
            "client",
            "opportunity",
            "owner",
            "sales_order",
            "sys_creator",
            "sys_modifier",
        )

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return obj.client.name if obj.client_id else None

    @staticmethod
    def resolve_opportunity_id(obj):
        return str(obj.opportunity_id) if obj.opportunity_id else None

    @staticmethod
    def resolve_opportunity_name(obj):
        return obj.opportunity.name if obj.opportunity_id else None

    @staticmethod
    def resolve_owner_id(obj):
        return str(obj.owner_id) if obj.owner_id else None

    @staticmethod
    def resolve_owner_name(obj):
        if not obj.owner_id:
            return None
        return obj.owner.name or obj.owner.username

    @staticmethod
    def resolve_sales_order_id(obj):
        return str(obj.sales_order_id) if obj.sales_order_id else None

    @staticmethod
    def resolve_sales_order_number(obj):
        return obj.sales_order.number if obj.sales_order_id else None

    @staticmethod
    def resolve_lines(obj):
        lines = getattr(obj, "_prefetched_objects_cache", {}).get("lines")
        if lines is None:
            lines = obj.lines.filter(is_deleted=False).select_related("goods", "unit").order_by(
                "line_no"
            )
        return list(lines)


class CrmQuoteConvertIn(Schema):
    warehouse_id: str


class CrmQuoteRejectIn(Schema):
    reason: Optional[str] = None


class CrmMergeAccountsIn(Schema):
    master_client_id: str
    slave_client_ids: List[str]
    fill_empty: bool = True


class CrmMergeLeadsIn(Schema):
    master_lead_id: str
    slave_lead_ids: List[str]


# ---------- Activity ----------
class CrmActivityFilters(FuFilters):
    activity_type: Optional[str] = Field(None, q="activity_type", alias="activity_type")
    related_type: Optional[str] = Field(None, q="related_type", alias="related_type")
    related_id: Optional[str] = Field(None, q="related_id", alias="related_id")
    status: Optional[str] = Field(None, q="status", alias="status")
    owner_id: Optional[str] = Field(None, q="owner_id", alias="owner_id")


class CrmActivitySchemaIn(Schema):
    activity_type: str = "follow"
    related_type: str
    related_id: str
    title: str
    content: Optional[str] = None
    owner_id: Optional[str] = None
    status: str = "done"
    due_at: Optional[datetime] = None
    next_follow_at: Optional[datetime] = None
    channel: Optional[str] = None
    # 跟进承诺（不落库到本条，另建 task）
    promise_type: Optional[str] = None  # payment/order/visit/other
    promise_due_at: Optional[datetime] = None
    promise_note: Optional[str] = None


class CrmActivitySchemaOut(ModelSchema):
    id: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None

    class Meta:
        model = CrmActivity
        exclude = (*exclude_fields, "owner", "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_owner_id(obj):
        return str(obj.owner_id) if obj.owner_id else None

    @staticmethod
    def resolve_owner_name(obj):
        if not obj.owner_id:
            return None
        return obj.owner.name or obj.owner.username


class CrmActivityDoneIn(Schema):
    content: Optional[str] = None


# ---------- Pool C-09 ----------
class CrmPoolFilters(FuFilters):
    keyword: Optional[str] = Field(None, alias="keyword")
    stage: Optional[str] = Field(None, q="stage", alias="stage")
    source: Optional[str] = Field(None, q="source", alias="source")


class CrmPoolAssignIn(Schema):
    profile_ids: List[str]
    owner_id: str


class CrmPoolReleaseIn(Schema):
    reason: Optional[str] = "manual_release"


class CrmPoolReclaimIn(Schema):
    dry_run: bool = False


class CrmPoolRulesIn(Schema):
    reclaim_days_default: int = 30
    protect_days: int = 7
    claim_daily_limit: int = 20
    private_limit: int = 100
    skip_open_opportunity: bool = True


# ---------- Ticket C-13 ----------
class CrmTicketFilters(FuFilters):
    status: Optional[str] = Field(None, q="status", alias="status")
    ticket_type: Optional[str] = Field(None, q="ticket_type", alias="ticket_type")
    priority: Optional[str] = Field(None, q="priority", alias="priority")
    assignee_id: Optional[str] = Field(None, q="assignee_id", alias="assignee_id")
    client_id: Optional[str] = Field(None, q="client_id", alias="client_id")
    keyword: Optional[str] = Field(None, alias="keyword")


class CrmTicketSchemaIn(Schema):
    client_id: str
    subject: str
    ticket_type: str = "consult"
    priority: str = "medium"
    channel: str = "manual"
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    description: Optional[str] = None
    order_ref_type: str = "none"
    order_ref_id: Optional[str] = None
    order_ref_no: Optional[str] = None
    goods_name: Optional[str] = None
    serial_no: Optional[str] = None
    warranty_status: str = "unknown"
    assignee_id: Optional[str] = None
    appointment_at: Optional[datetime] = None
    address: Optional[str] = None
    remark: Optional[str] = None


class CrmTicketSchemaOut(ModelSchema):
    id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    assignee_id: Optional[str] = None
    assignee_name: Optional[str] = None
    sla_breached: bool = False
    related_erp_return_no: Optional[str] = None
    related_pos_refund_no: Optional[str] = None
    related_erp_return_status: Optional[str] = None
    related_pos_refund_status: Optional[str] = None

    class Meta:
        model = CrmTicket
        fields = [
            "id",
            "ticket_no",
            "ticket_type",
            "priority",
            "status",
            "channel",
            "contact_name",
            "contact_phone",
            "subject",
            "description",
            "order_ref_type",
            "order_ref_id",
            "order_ref_no",
            "goods_name",
            "serial_no",
            "warranty_status",
            "warranty_start_date",
            "warranty_months",
            "warranty_source",
            "parts_items",
            "related_other_out_id",
            "related_other_out_no",
            "appointment_at",
            "address",
            "accepted_at",
            "checkin_at",
            "checkout_at",
            "checkin_lat",
            "checkin_lng",
            "checkin_address",
            "service_note",
            "fault_phenomenon",
            "treatment_measures",
            "parts_replaced",
            "exception_code",
            "exception_note",
            "sla_first_response_at",
            "sla_resolve_at",
            "first_responded_at",
            "resolved_at",
            "related_erp_return_id",
            "related_pos_refund_id",
            "close_reason",
            "result_note",
            "satisfaction",
            "remark",
            "sys_create_datetime",
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return obj.client.name if obj.client_id else None

    @staticmethod
    def resolve_assignee_id(obj):
        return str(obj.assignee_id) if obj.assignee_id else None

    @staticmethod
    def resolve_assignee_name(obj):
        if not obj.assignee_id:
            return None
        return obj.assignee.name or obj.assignee.username

    @staticmethod
    def resolve_sla_breached(obj):
        from django.utils import timezone as tz

        now = tz.now()
        if obj.status == "closed":
            return False
        if obj.sla_first_response_at and not obj.first_responded_at and obj.sla_first_response_at < now:
            return True
        if obj.sla_resolve_at and obj.sla_resolve_at < now:
            return True
        return False

    @staticmethod
    def resolve_related_erp_return_no(obj):
        from core.crm import crm_service as svc

        info = svc.resolve_erp_return_info(obj.related_erp_return_id)
        return info.get("number") if info else None

    @staticmethod
    def resolve_related_pos_refund_no(obj):
        from core.crm import crm_service as svc

        info = svc.resolve_pos_refund_info(obj.related_pos_refund_id)
        return info.get("number") if info else None

    @staticmethod
    def resolve_related_erp_return_status(obj):
        from core.crm import crm_service as svc

        info = svc.resolve_erp_return_info(obj.related_erp_return_id)
        return info.get("status") if info else None

    @staticmethod
    def resolve_related_pos_refund_status(obj):
        from core.crm import crm_service as svc

        info = svc.resolve_pos_refund_info(obj.related_pos_refund_id)
        return info.get("status") if info else None


class CrmTicketAssignIn(Schema):
    assignee_id: str


class CrmTicketDispatchIn(Schema):
    assignee_id: str
    appointment_at: Optional[datetime] = None
    address: Optional[str] = None


class CrmTicketCheckinIn(Schema):
    lat: Optional[Decimal] = None
    lng: Optional[Decimal] = None
    address: Optional[str] = None


class CrmTicketServiceNoteIn(Schema):
    service_note: Optional[str] = None
    fault_phenomenon: Optional[str] = None
    treatment_measures: Optional[str] = None
    parts_replaced: Optional[str] = None


class CrmTicketCompleteVisitIn(Schema):
    service_note: Optional[str] = None
    fault_phenomenon: Optional[str] = None
    treatment_measures: Optional[str] = None
    parts_replaced: Optional[str] = None
    close_directly: bool = False


class CrmTicketVisitExceptionIn(Schema):
    exception_code: str
    exception_note: Optional[str] = None
    reschedule_at: Optional[datetime] = None


class CrmTicketWarrantyIn(Schema):
    warranty_months: Optional[int] = None
    start_date: Optional[date] = None
    force_status: Optional[str] = None  # in | out | unknown


class CrmTicketPartItemIn(Schema):
    name: str
    qty: Optional[Decimal] = 1
    goods_id: Optional[str] = None
    unit: Optional[str] = None
    remark: Optional[str] = None


class CrmTicketPartsIn(Schema):
    items: List[CrmTicketPartItemIn] = []
    related_other_out_id: Optional[str] = None
    related_other_out_no: Optional[str] = None
    hang_pending_parts: bool = False


class CrmTicketResumePartsIn(Schema):
    to_status: str = "processing"


class CrmTicketTransitionIn(Schema):
    status: str
    note: Optional[str] = None


class CrmTicketLinkReturnIn(Schema):
    """关联 ERP 退货 / POS 退款。可传 ID 或单号；CRM 不创建单据，仅校验并跟踪。"""

    related_erp_return_id: Optional[str] = None
    related_erp_return_no: Optional[str] = None
    related_pos_refund_id: Optional[str] = None
    related_pos_refund_no: Optional[str] = None


class CrmTicketReturnCandidateOut(Schema):
    source: str  # erp_return | pos_refund
    id: str
    number: str
    status: str
    status_label: str
    amount: Optional[Decimal] = None
    client_id: Optional[str] = None
    created_at: Optional[datetime] = None
    jump_hint: Optional[str] = None


class CrmTicketReturnSyncOut(Schema):
    ticket_id: str
    ticket_status: str
    changed: bool
    erp_return: Optional[dict] = None
    pos_refund: Optional[dict] = None
    message: str = ""


# ---------- WeCom C-15 / C-16 ----------
class CrmWecomBindIn(Schema):
    client_id: str
    external_userid: str
    force: bool = False


class CrmWecomUnbindIn(Schema):
    client_id: Optional[str] = None
    external_userid: Optional[str] = None


class CrmWecomExternalEventIn(Schema):
    """企微客户联系事件（可由回调网关转发）。"""

    ChangeType: Optional[str] = None
    change_type: Optional[str] = None
    ExternalUserID: Optional[str] = None
    external_userid: Optional[str] = None
    UserID: Optional[str] = None
    userid: Optional[str] = None
    Name: Optional[str] = None
    name: Optional[str] = None
    Phone: Optional[str] = None
    phone: Optional[str] = None
    State: Optional[str] = None
    state: Optional[str] = None


class CrmWecomSidebarQuickFollowIn(Schema):
    content: str
    next_follow_at: Optional[datetime] = None


class CrmWecomSidebarQuickTicketIn(Schema):
    subject: str
    ticket_type: str = "consult"
    description: Optional[str] = None
    priority: str = "medium"
    contact_phone: Optional[str] = None


class CrmWecomSidebarQuickOpportunityIn(Schema):
    name: str
    amount: float = 0
    stage_id: Optional[str] = None
    remark: Optional[str] = None


# ---------- Report C-17 ----------
class CrmReportFilters(Schema):
    days: int = 30


# ---------- Segment / Tag C-20 ----------
class CrmTagRuleSchemaIn(Schema):
    code: str
    name: str
    rule_type: str
    tag: str
    params: dict = {}
    also_set_stage: Optional[str] = None
    remove_if_unmatched: bool = False
    is_active: bool = True
    sort: int = 0
    remark: Optional[str] = None


class CrmTagRuleSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmTagRule
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmTagRuleRunIn(Schema):
    dry_run: bool = False
    limit: int = 5000
    # 正式打标时是否尽力回写企微（需本地映射 + 已绑 external_userid）
    sync_wecom: bool = False
    wecom_push_limit: int = 200


class CrmManualTagsIn(Schema):
    add: List[str] = []
    remove: List[str] = []


class CrmTagsSyncFromWecomIn(Schema):
    """从企微拉取客户标签并合并到 CRM。"""

    # merge_add=只加不删；align_mapped=可映射集合与企微对齐（rule/channel 受保护）
    mode: str = "merge_add"


class CrmWecomTagsCompensateIn(Schema):
    """定时/手工补偿：批量从企微拉标签。"""

    mode: str = "merge_add"
    limit: int = 200
    stale_hours: int = 24
    only_stale: bool = True


class CrmSegmentFiltersIn(Schema):
    stages: List[str] = []
    pool_status: Optional[str] = None
    tags_any: List[str] = []
    tags_all: List[str] = []
    min_consumption: Optional[Decimal] = None
    min_orders: Optional[int] = None
    dormant_days_gte: Optional[int] = None
    levels: List[str] = []


class CrmSegmentSchemaIn(Schema):
    name: str
    code: str
    filters: dict = {}
    is_active: bool = True
    remark: Optional[str] = None


class CrmSegmentSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmSegment
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmSegmentPreviewIn(Schema):
    filters: Optional[dict] = None
    limit: int = 100


class CrmSegmentCouponIn(Schema):
    name: str
    coupon_type: str = "cash"
    discount_value: Decimal
    min_amount: Decimal = Decimal("0")
    start_date: datetime
    end_date: datetime
    max_usage: int = 1
    limit: int = 500


# ---------- WeCom Material / Contact Way ----------
class CrmWecomMaterialSchemaIn(Schema):
    name: str
    msg_type: str = "text"
    text: Optional[str] = None
    link_title: Optional[str] = None
    link_url: Optional[str] = None
    link_picurl: Optional[str] = None
    link_desc: Optional[str] = None
    image_url: Optional[str] = None
    image_pic_url: Optional[str] = None
    is_active: bool = True
    remark: Optional[str] = None


class CrmAssignRuleSchemaIn(Schema):
    name: str
    priority: int = 100
    is_active: bool = True
    match_source: Optional[str] = None
    match_contact_way_code: Optional[str] = None
    match_lead_tag: Optional[str] = None
    strategy: str = "fixed"
    assignee_user_ids: Optional[List[str]] = None
    remark: Optional[str] = None


class CrmAssignRuleSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmAssignRule
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmWecomGroupChatSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmWecomGroupChat
        exclude = (*exclude_fields, "sys_creator", "sys_modifier", "member_snapshot")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmWecomGroupChatSyncIn(Schema):
    owner_userids: Optional[List[str]] = None
    max_pages: int = 20


class CrmWecomGroupChatTagsIn(Schema):
    tags: Optional[List[str]] = None
    remark: Optional[str] = None
    is_active: Optional[bool] = None
    sop_enabled: Optional[bool] = None
    sop_follow_hours: Optional[int] = None
    sop_task_title: Optional[str] = None


class CrmWecomGroupJoinWaySchemaIn(Schema):
    name: str
    state: Optional[str] = None
    scene: int = 2
    chat_id_list: Optional[List[str]] = None
    auto_create_room: bool = False
    room_base_name: Optional[str] = None
    room_base_id: int = 1
    wecom_remark: Optional[str] = None
    is_active: bool = True
    remark: Optional[str] = None
    sync_wecom: bool = True


class CrmWecomGroupJoinWaySchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmWecomGroupJoinWay
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmWecomMassTaskSchemaIn(Schema):
    name: str
    chat_type: str = "single"
    sender_userid: Optional[str] = None
    text: Optional[str] = None
    link_title: Optional[str] = None
    link_url: Optional[str] = None
    link_picurl: Optional[str] = None
    link_desc: Optional[str] = None
    external_userids: Optional[List[str]] = None
    chat_id_list: Optional[List[str]] = None
    remark: Optional[str] = None
    submit: bool = True


class CrmWecomMassTaskSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmWecomMassTask
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmWecomMomentTaskSchemaIn(Schema):
    name: str
    text: Optional[str] = None
    link_title: Optional[str] = None
    link_url: Optional[str] = None
    link_picurl: Optional[str] = None
    link_desc: Optional[str] = None
    sender_userids: Optional[List[str]] = None
    remark: Optional[str] = None
    submit: bool = True


class CrmWecomMomentTaskSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmWecomMomentTask
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmWecomMaterialSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmWecomMaterial
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmWecomCorpTagSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmWecomCorpTag
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmWecomCorpTagUpdateIn(Schema):
    local_name: Optional[str] = None
    is_active: Optional[bool] = None
    remark: Optional[str] = None


class CrmWecomCorpTagPushIn(Schema):
    profile_id: str
    add: List[str] = []
    remove: List[str] = []
    follow_userid: Optional[str] = None


class CrmWecomTransferIn(Schema):
    handover_userid: str
    takeover_userid: str
    profile_ids: List[str]
    transfer_success_msg: Optional[str] = None
    update_local_owner: bool = True
    # on_job | resigned；默认在职，兼容旧前端
    transfer_kind: str = "on_job"


class CrmWecomContactWaySchemaIn(Schema):
    name: str
    code: str
    state: Optional[str] = None
    qr_code: Optional[str] = None
    wecom_userids: List[str] = []
    reception_strategy: str = "assigned"
    reception_daily_limit: Optional[int] = None
    owner_id: Optional[str] = None
    lead_source: str = "wecom"
    lead_tag: Optional[str] = None
    skip_verify: bool = True
    welcome_enabled: bool = False
    welcome_material_id: Optional[str] = None
    welcome_text: Optional[str] = None
    welcome_link_title: Optional[str] = None
    welcome_link_url: Optional[str] = None
    welcome_link_picurl: Optional[str] = None
    welcome_link_desc: Optional[str] = None
    sop_enabled: bool = True
    sop_create_task: bool = True
    sop_follow_hours: int = 24
    sop_task_title: Optional[str] = None
    is_active: bool = True
    remark: Optional[str] = None
    sync_wecom: bool = False


class CrmWecomContactWayBatchActiveIn(Schema):
    ids: List[str]
    is_active: bool = True


class CrmWecomContactWaySchemaOut(ModelSchema):
    id: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    welcome_material_id: Optional[str] = None
    welcome_material_name: Optional[str] = None
    active_reception_userid: Optional[str] = None

    class Meta:
        model = CrmWecomContactWay
        exclude = (*exclude_fields, "owner", "welcome_material", "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_owner_id(obj):
        return str(obj.owner_id) if obj.owner_id else None

    @staticmethod
    def resolve_owner_name(obj):
        if not obj.owner_id:
            return None
        return obj.owner.name or obj.owner.username

    @staticmethod
    def resolve_welcome_material_id(obj):
        return str(obj.welcome_material_id) if obj.welcome_material_id else None

    @staticmethod
    def resolve_welcome_material_name(obj):
        if not obj.welcome_material_id:
            return None
        mat = getattr(obj, "welcome_material", None)
        return mat.name if mat else None

    @staticmethod
    def resolve_active_reception_userid(obj):
        from core.crm.wecom_contact_service import resolve_sync_userids

        users = resolve_sync_userids(obj)
        return users[0] if users else None


# ---------- Notify orchestration C-23 ----------
class CrmNotifyPolicySchemaIn(Schema):
    name: Optional[str] = None
    channel_priority: List[str] = ["site", "wechat"]
    fallback_until_success: bool = True
    rate_limit_hours: int = 1
    quiet_start: Optional[int] = None
    quiet_end: Optional[int] = None
    allow_in_quiet: List[str] = ["site"]
    is_active: bool = True
    remark: Optional[str] = None


class CrmNotifyPolicySchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmNotifyPolicy
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmNotifyLogSchemaOut(ModelSchema):
    id: Optional[str] = None

    class Meta:
        model = CrmNotifyLog
        exclude = (*exclude_fields, "sys_creator", "sys_modifier")

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None


class CrmNotifyTestIn(Schema):
    intent: str = "crm_generic"
    title: str = "CRM通知测试"
    content: str = "这是一条通知编排测试消息"
    recipient_ids: List[str] = []
    force_channels: Optional[List[str]] = None


class CrmCollaboratorsIn(Schema):
    collaborator_ids: List[str] = []


class CrmLeadImportIn(Schema):
    rows: List[dict] = []


class CrmVisitCheckinIn(Schema):
    lat: Optional[float] = None
    lng: Optional[float] = None
    address: Optional[str] = None


class CrmCollectionScanIn(Schema):
    dry_run: bool = True
    min_aging_days: int = 30
    min_arrears: Decimal = Decimal("0.01")
    limit: int = 500


class CrmCollectionResolveIn(Schema):
    note: Optional[str] = None
    receipt_no: Optional[str] = None


class CrmCollectionCreateIn(Schema):
    client_id: str
    due_days: int = 3
    title: Optional[str] = None
