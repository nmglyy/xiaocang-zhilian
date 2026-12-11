#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM API：客户档案、360、线索、商机、活动。"""
from typing import List

from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Query, Router
from ninja.errors import HttpError
from ninja.pagination import paginate

from common.fu_crud import create, delete, retrieve, update
from common.fu_idempotency import idempotent
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.crm.crm_model import (
    CrmAccountProfile,
    CrmActivity,
    CrmAssignRule,
    CrmContact,
    CrmLead,
    CrmNotifyPolicy,
    CrmOpportunity,
    CrmOpportunityStage,
    CrmOwnerTarget,
    CrmQuote,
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
from core.crm import wecom_tag_service as wecom_tag_svc
from core.crm import wecom_transfer_service as wecom_transfer_svc
from core.crm import wecom_jsapi_service as wecom_jsapi_svc
from core.crm.crm_schema import (
    CrmAccountFilters,
    CrmAccountSchemaIn,
    CrmAccountSchemaOut,
    CrmActivityDoneIn,
    CrmActivityFilters,
    CrmActivitySchemaIn,
    CrmActivitySchemaOut,
    CrmCollaboratorsIn,
    CrmContactFilters,
    CrmContactSchemaIn,
    CrmContactSchemaOut,
    CrmLeadConvertIn,
    CrmLeadDiscardIn,
    CrmLeadFilters,
    CrmLeadImportIn,
    CrmLeadSchemaIn,
    CrmLeadSchemaOut,
    CrmNotifyPolicySchemaIn,
    CrmNotifyPolicySchemaOut,
    CrmNotifyTestIn,
    CrmOpportunityFilters,
    CrmOpportunityLoseIn,
    CrmOwnerTargetIn,
    CrmOpportunityMoveIn,
    CrmOpportunitySchemaIn,
    CrmOpportunitySchemaOut,
    CrmOpportunityWinIn,
    CrmPoolAssignIn,
    CrmPoolFilters,
    CrmPoolReclaimIn,
    CrmPoolRulesIn,
    CrmPoolReleaseIn,
    CrmQuoteConvertIn,
    CrmQuoteFilters,
    CrmQuoteRejectIn,
    CrmQuoteSchemaIn,
    CrmQuoteSchemaOut,
    CrmStageSchemaIn,
    CrmStageSchemaOut,
    CrmTicketAssignIn,
    CrmTicketCheckinIn,
    CrmTicketCompleteVisitIn,
    CrmTicketDispatchIn,
    CrmTicketFilters,
    CrmTicketLinkReturnIn,
    CrmTicketReturnCandidateOut,
    CrmTicketReturnSyncOut,
    CrmTicketSchemaIn,
    CrmTicketSchemaOut,
    CrmTicketServiceNoteIn,
    CrmTicketTransitionIn,
    CrmTicketVisitExceptionIn,
    CrmTicketWarrantyIn,
    CrmTicketPartsIn,
    CrmTicketResumePartsIn,
    CrmVisitCheckinIn,
    CrmCollectionScanIn,
    CrmCollectionResolveIn,
    CrmCollectionCreateIn,
    CrmWecomBindIn,
    CrmWecomContactWayBatchActiveIn,
    CrmWecomContactWaySchemaIn,
    CrmWecomContactWaySchemaOut,
    CrmWecomCorpTagPushIn,
    CrmWecomCorpTagSchemaOut,
    CrmWecomCorpTagUpdateIn,
    CrmAssignRuleSchemaIn,
    CrmAssignRuleSchemaOut,
    CrmWecomGroupChatSchemaOut,
    CrmWecomGroupChatSyncIn,
    CrmWecomGroupChatTagsIn,
    CrmWecomGroupJoinWaySchemaIn,
    CrmWecomGroupJoinWaySchemaOut,
    CrmWecomMassTaskSchemaIn,
    CrmWecomMassTaskSchemaOut,
    CrmWecomMomentTaskSchemaIn,
    CrmWecomMomentTaskSchemaOut,
    CrmWecomMaterialSchemaIn,
    CrmWecomMaterialSchemaOut,
    CrmWecomTransferIn,
    CrmWecomExternalEventIn,
    CrmWecomSidebarQuickFollowIn,
    CrmWecomSidebarQuickOpportunityIn,
    CrmWecomSidebarQuickTicketIn,
    CrmWecomUnbindIn,
    CrmTagRuleSchemaIn,
    CrmTagRuleSchemaOut,
    CrmTagRuleRunIn,
    CrmManualTagsIn,
    CrmTagsSyncFromWecomIn,
    CrmWecomTagsCompensateIn,
    CrmMergeAccountsIn,
    CrmMergeLeadsIn,
    CrmSegmentSchemaIn,
    CrmSegmentSchemaOut,
    CrmSegmentPreviewIn,
    CrmSegmentCouponIn,
)
from core.crm import crm_service as svc
from core.crm import crm_segment_service as seg_svc
from core.crm import crm_notify_service as notify_svc
from core.crm import crm_quote_service as quote_svc
from core.crm import crm_dedupe_service as dedupe_svc
from core.crm import crm_collection_service as coll_svc
from core.crm import wecom_contact_service as wecom_svc
from core.crm import wecom_group_service as wecom_group_svc
from core.crm import wecom_group_join_service as wecom_join_svc
from core.crm import wecom_mass_service as wecom_mass_svc
from core.crm import wecom_moment_service as wecom_moment_svc
from core.erp.base_model import Client

router = Router()


# ---------- Stages ----------
@router.get("/crm/stage", response=List[CrmStageSchemaOut], summary="商机阶段列表")
def list_stages(request):
    svc.ensure_default_stages(request)
    return CrmOpportunityStage.objects.filter(is_deleted=False).order_by("-sort", "sys_create_datetime")


@router.post("/crm/stage", response=CrmStageSchemaOut, summary="创建商机阶段")
def create_stage(request, data: CrmStageSchemaIn):
    if CrmOpportunityStage.objects.filter(code=data.code, is_deleted=False).exists():
        raise HttpError(400, f"阶段编码已存在: {data.code}")
    return create(request, data, CrmOpportunityStage)


@router.put("/crm/stage/{stage_id}", response=CrmStageSchemaOut, summary="更新商机阶段")
def update_stage(request, stage_id: str, data: CrmStageSchemaIn):
    if CrmOpportunityStage.objects.filter(code=data.code, is_deleted=False).exclude(id=stage_id).exists():
        raise HttpError(400, f"阶段编码已存在: {data.code}")
    return update(request, stage_id, data, CrmOpportunityStage)


@router.delete("/crm/stage/{stage_id}", response=CrmStageSchemaOut, summary="删除商机阶段")
def delete_stage(request, stage_id: str):
    stage = get_object_or_404(CrmOpportunityStage, id=stage_id)
    if stage.opportunities.filter(is_deleted=False).exists():
        raise HttpError(400, "该阶段下仍有商机，无法删除")
    return delete(stage_id, CrmOpportunityStage)


# ---------- Accounts ----------
@router.get("/crm/account", response=List[CrmAccountSchemaOut], summary="CRM客户档案列表")
@paginate(MyPagination)
def list_accounts(request, filters: CrmAccountFilters = Query(...)):
    qs = retrieve(request, CrmAccountProfile, filters).filter(is_deleted=False).select_related("client", "owner")
    qs = svc.apply_owner_scope(qs, request)
    qs = svc.filter_accounts(qs, filters)
    return qs


@router.post("/crm/account", response=CrmAccountSchemaOut, summary="创建/绑定CRM客户档案")
def create_account(request, data: CrmAccountSchemaIn):
    client = Client.objects.filter(id=data.client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")
    if CrmAccountProfile.objects.filter(client_id=data.client_id, is_deleted=False).exists():
        raise HttpError(400, "该客户已有CRM档案")
    payload = data.dict()
    owner_id = payload.pop("owner_id", None) or request.auth.id
    client_id = payload.pop("client_id")
    payload["client_id"] = client_id
    payload["owner_id"] = owner_id
    payload["sys_creator_id"] = request.auth.id
    return CrmAccountProfile.objects.create(**payload)


@router.get("/crm/account/{profile_id}", response=CrmAccountSchemaOut, summary="CRM客户档案详情")
def get_account(request, profile_id: str):
    qs = CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False).select_related("client", "owner")
    qs = svc.apply_owner_scope(qs, request)
    profile = qs.first()
    if not profile:
        raise HttpError(404, "档案不存在或无权访问")
    return profile


@router.put("/crm/account/{profile_id}", response=CrmAccountSchemaOut, summary="更新CRM客户档案")
def update_account(request, profile_id: str, data: CrmAccountSchemaIn):
    qs = CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    profile = qs.first()
    if not profile:
        raise HttpError(404, "档案不存在或无权访问")
    payload = data.dict(exclude_none=True)
    payload.pop("client_id", None)  # 不允许换绑客户
    for k, v in payload.items():
        setattr(profile, k, v)
    profile.sys_modifier_id = request.auth.id
    profile.save()
    return profile


@router.put("/crm/account/{profile_id}/collaborators", response=CrmAccountSchemaOut, summary="设置协作人")
def set_account_collaborators(request, profile_id: str, data: CrmCollaboratorsIn):
    qs = CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    profile = qs.first()
    if not profile:
        raise HttpError(404, "档案不存在或无权访问")
    # 仅负责人或超管可改协作人
    if not getattr(request.auth, "is_superuser", False) and str(profile.owner_id) != str(request.auth.id):
        raise HttpError(403, "仅负责人可设置协作人")
    return svc.set_profile_collaborators(profile, data.collaborator_ids)


# ---------- Contacts ----------
@router.get("/crm/contact", response=List[CrmContactSchemaOut], summary="联系人列表")
@paginate(MyPagination)
def list_contacts(request, filters: CrmContactFilters = Query(...)):
    qs = retrieve(request, CrmContact, filters).filter(is_deleted=False).select_related("client")
    qs = svc.filter_contacts(qs, filters)
    return qs


@router.get("/crm/contact/by-client/{client_id}", response=List[CrmContactSchemaOut], summary="按客户列联系人")
def list_contacts_by_client(request, client_id: str):
    return svc.list_contacts_for_client(client_id)


@router.post("/crm/contact", response=CrmContactSchemaOut, summary="创建联系人")
def create_contact_api(request, data: CrmContactSchemaIn):
    return svc.create_contact(request, data)


@router.get("/crm/contact/{contact_id}", response=CrmContactSchemaOut, summary="联系人详情")
def get_contact(request, contact_id: str):
    return get_object_or_404(CrmContact, id=contact_id, is_deleted=False)


@router.put("/crm/contact/{contact_id}", response=CrmContactSchemaOut, summary="更新联系人")
def update_contact_api(request, contact_id: str, data: CrmContactSchemaIn):
    contact = get_object_or_404(CrmContact, id=contact_id, is_deleted=False)
    return svc.update_contact(request, contact, data)


@router.post("/crm/contact/{contact_id}/primary", response=CrmContactSchemaOut, summary="设为主联系人")
def set_primary_contact_api(request, contact_id: str):
    contact = get_object_or_404(CrmContact, id=contact_id, is_deleted=False)
    return svc.set_primary_contact(request, contact)


@router.delete("/crm/contact/{contact_id}", response=CrmContactSchemaOut, summary="删除联系人")
def delete_contact_api(request, contact_id: str):
    contact = get_object_or_404(CrmContact, id=contact_id, is_deleted=False)
    return svc.delete_contact(contact)


@router.get("/crm/dedupe/candidates", summary="疑似重复客户/线索")
def dedupe_candidates(request, kind: str = Query("account")):
    if kind == "lead":
        data = {"leads": dedupe_svc.find_lead_candidates()}
    else:
        data = {"accounts": dedupe_svc.find_account_candidates()}
    return response_success(data=data)


@router.post("/crm/account/merge", summary="合并客户")
def merge_accounts_api(request, data: CrmMergeAccountsIn):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可合并客户")
    result = dedupe_svc.merge_accounts(
        request, data.master_client_id, data.slave_client_ids, data.fill_empty
    )
    return response_success(data=result)


@router.post("/crm/lead/merge", summary="合并线索")
def merge_leads_api(request, data: CrmMergeLeadsIn):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可合并线索")
    result = dedupe_svc.merge_leads(request, data.master_lead_id, data.slave_lead_ids)
    return response_success(data=result)


@router.get("/crm/customer/{client_id}/360", summary="客户360视图")
def customer_360(request, client_id: str):
    profile = CrmAccountProfile.objects.filter(client_id=client_id, is_deleted=False).first()
    if profile and not svc.user_can_access_profile(request.auth, profile):
        raise HttpError(403, "无权查看该客户")
    if not profile and not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "客户尚未绑定 CRM 档案或无权访问")
    return response_success(data=svc.build_customer_360(client_id))


@router.get("/crm/calendar", summary="业务员日历（按日或区间）")
def crm_calendar(
    request,
    day: str = Query(None, description="YYYY-MM-DD，默认今天"),
    date_from: str = Query(None, description="区间起 YYYY-MM-DD"),
    date_to: str = Query(None, description="区间止 YYYY-MM-DD"),
):
    from datetime import date as date_cls

    def _parse(val: str | None):
        if not val:
            return None
        try:
            return date_cls.fromisoformat(val[:10])
        except ValueError as exc:
            raise HttpError(400, "日期格式应为 YYYY-MM-DD") from exc

    df = _parse(date_from)
    dt = _parse(date_to)
    if df or dt:
        if not (df and dt):
            raise HttpError(400, "区间查询需同时传 date_from 与 date_to")
        return response_success(data=svc.build_calendar_day(request, date_from=df, date_to=dt))
    target = _parse(day)
    return response_success(data=svc.build_calendar_day(request, target))


@router.get("/crm/workbench/today", summary="今日待办工作台")
def crm_workbench_today(request, day: str = Query(None, description="YYYY-MM-DD，默认今天")):
    from datetime import date as date_cls

    target = None
    if day:
        try:
            target = date_cls.fromisoformat(day[:10])
        except ValueError as exc:
            raise HttpError(400, "日期格式应为 YYYY-MM-DD") from exc
    return response_success(data=svc.build_workbench_today(request, target))


# ---------- Collection B ----------
@router.get("/crm/collection/board", summary="催收工作台")
def collection_board(
    request,
    page: int = Query(1),
    pageSize: int = Query(20),
    aging_bucket: str = Query(None),
    owner_id: str = Query(None),
    min_arrears: float = Query(0.01),
    only_open_task: bool = Query(False),
    keyword: str = Query(None),
):
    return response_success(
        data=coll_svc.build_collection_board(
            request,
            page=page,
            page_size=pageSize,
            aging_bucket=aging_bucket,
            owner_id=owner_id,
            min_arrears=min_arrears,
            only_open_task=only_open_task,
            keyword=keyword,
        )
    )


@router.post("/crm/collection/scan", summary="账龄扫描生成催收任务")
def collection_scan(request, data: CrmCollectionScanIn):
    return response_success(
        data=coll_svc.scan_collection_tasks(
            request,
            dry_run=data.dry_run,
            min_aging_days=data.min_aging_days,
            min_arrears=data.min_arrears,
            limit=min(int(data.limit or 500), 5000),
        )
    )


@router.post("/crm/collection/create", response=CrmActivitySchemaOut, summary="手工创建催收任务")
def collection_create(request, data: CrmCollectionCreateIn):
    return coll_svc.create_collection_task(
        request,
        client_id=data.client_id,
        due_days=data.due_days,
        title=data.title,
        source="manual",
    )


@router.get("/crm/collection/credit-alert", summary="客户信用预警")
def collection_credit_alert(request, client_id: str = Query(...)):
    client = Client.objects.filter(id=client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")
    return response_success(data=coll_svc.client_credit_warning(client))


@router.post("/crm/collection/{activity_id}/resolve", response=CrmActivitySchemaOut, summary="完成催收任务")
def collection_resolve(request, activity_id: str, data: CrmCollectionResolveIn):
    return coll_svc.resolve_collection_activity(
        request,
        activity_id,
        note=data.note,
        receipt_no=data.receipt_no,
    )


# ---------- Leads ----------
@router.get("/crm/lead", response=List[CrmLeadSchemaOut], summary="线索列表")
@paginate(MyPagination)
def list_leads(request, filters: CrmLeadFilters = Query(...)):
    qs = retrieve(request, CrmLead, filters).filter(is_deleted=False).select_related("owner", "client")
    qs = svc.apply_owner_scope(qs, request)
    qs = svc.filter_leads(qs, filters)
    return qs


@router.post("/crm/lead", response=CrmLeadSchemaOut, summary="创建线索")
def create_lead(request, data: CrmLeadSchemaIn):
    payload = data.dict()
    if not payload.get("owner_id"):
        payload["owner_id"] = request.auth.id
    payload["sys_creator_id"] = request.auth.id
    return CrmLead.objects.create(**payload)


@router.post("/crm/lead/import", summary="批量导入线索")
def import_leads(request, data: CrmLeadImportIn):
    if not data.rows:
        raise HttpError(400, "rows 不能为空")
    if len(data.rows) > 500:
        raise HttpError(400, "单次最多导入 500 条")
    return response_success(data=svc.import_leads(request, data.rows))


@router.get("/crm/lead/{lead_id}", response=CrmLeadSchemaOut, summary="线索详情")
def get_lead(request, lead_id: str):
    qs = CrmLead.objects.filter(id=lead_id, is_deleted=False).select_related("owner", "client")
    qs = svc.apply_owner_scope(qs, request)
    lead = qs.first()
    if not lead:
        raise HttpError(404, "线索不存在或无权访问")
    return lead


@router.put("/crm/lead/{lead_id}", response=CrmLeadSchemaOut, summary="更新线索")
def update_lead(request, lead_id: str, data: CrmLeadSchemaIn):
    qs = CrmLead.objects.filter(id=lead_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    lead = qs.first()
    if not lead:
        raise HttpError(404, "线索不存在或无权访问")
    if lead.status != "open":
        raise HttpError(400, "仅跟进中线索可编辑")
    payload = data.dict(exclude_none=True)
    for k, v in payload.items():
        setattr(lead, k, v)
    lead.sys_modifier_id = request.auth.id
    lead.save()
    return lead


@router.delete("/crm/lead/{lead_id}", response=CrmLeadSchemaOut, summary="删除线索")
def delete_lead(request, lead_id: str):
    qs = CrmLead.objects.filter(id=lead_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    lead = qs.first()
    if not lead:
        raise HttpError(404, "线索不存在或无权访问")
    return delete(lead_id, CrmLead)


@router.post("/crm/lead/{lead_id}/assign", response=CrmLeadSchemaOut, summary="分配线索")
def assign_lead(request, lead_id: str, owner_id: str = Query(...)):
    lead = get_object_or_404(CrmLead, id=lead_id, is_deleted=False)
    if lead.status != "open":
        raise HttpError(400, "仅跟进中线索可分配")
    lead.owner_id = owner_id
    lead.sys_modifier_id = request.auth.id
    lead.save(update_fields=["owner_id", "sys_modifier_id", "sys_update_datetime"])
    return lead


@router.post("/crm/lead/{lead_id}/convert", summary="线索转化")
def convert_lead(request, lead_id: str, data: CrmLeadConvertIn):
    qs = CrmLead.objects.filter(id=lead_id, is_deleted=False)
    # 转化允许负责人或超管
    lead = qs.first()
    if not lead:
        raise HttpError(404, "线索不存在")
    if not getattr(request.auth, "is_superuser", False) and str(lead.owner_id or "") != str(request.auth.id):
        raise HttpError(403, "无权转化该线索")
    result = svc.convert_lead(request, lead, data)
    return response_success(
        data={
            "lead_id": str(result["lead"].id),
            "client_id": str(result["client"].id),
            "profile_id": str(result["profile"].id),
            "opportunity_id": str(result["opportunity"].id) if result["opportunity"] else None,
            "contact_id": str(result["contact"].id) if result.get("contact") else None,
        }
    )


@router.post("/crm/lead/{lead_id}/discard", response=CrmLeadSchemaOut, summary="废弃线索")
def discard_lead(request, lead_id: str, data: CrmLeadDiscardIn):
    qs = CrmLead.objects.filter(id=lead_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    lead = qs.first()
    if not lead:
        raise HttpError(404, "线索不存在或无权访问")
    if lead.status != "open":
        raise HttpError(400, "仅跟进中线索可废弃")
    lead.status = "discarded"
    lead.discard_reason = data.discard_reason
    lead.save(update_fields=["status", "discard_reason", "sys_update_datetime"])
    return lead


# ---------- Opportunities ----------
@router.get("/crm/opportunity", response=List[CrmOpportunitySchemaOut], summary="商机列表")
@paginate(MyPagination)
def list_opportunities(request, filters: CrmOpportunityFilters = Query(...)):
    qs = (
        retrieve(request, CrmOpportunity, filters)
        .filter(is_deleted=False)
        .select_related("client", "stage", "owner", "lead", "sales_order")
    )
    qs = svc.apply_owner_scope(qs, request)
    qs = svc.filter_opportunities(qs, filters)
    return qs


@router.get("/crm/opportunity/board", summary="商机阶段看板")
def opportunity_board(request):
    svc.ensure_default_stages(request)
    stages = list(
        CrmOpportunityStage.objects.filter(is_deleted=False, is_active=True).order_by("-sort", "sys_create_datetime")
    )
    qs = CrmOpportunity.objects.filter(is_deleted=False, status="open").select_related(
        "client", "stage", "owner"
    )
    qs = svc.apply_owner_scope(qs, request)
    by_stage = {str(s.id): [] for s in stages}
    for opp in qs:
        key = str(opp.stage_id)
        if key not in by_stage:
            by_stage[key] = []
        by_stage[key].append(
            {
                "id": str(opp.id),
                "name": opp.name,
                "amount": opp.amount,
                "win_rate": opp.win_rate,
                "client_name": opp.client.name if opp.client_id else None,
                "owner_name": (opp.owner.name or opp.owner.username) if opp.owner_id else None,
                "expected_close_date": opp.expected_close_date.isoformat() if opp.expected_close_date else None,
            }
        )
    return response_success(
        data={
            "stages": [
                {
                    "id": str(s.id),
                    "code": s.code,
                    "name": s.name,
                    "win_rate": s.win_rate,
                    "is_won": s.is_won,
                    "is_lost": s.is_lost,
                    "items": by_stage.get(str(s.id), []),
                }
                for s in stages
                if not s.is_won and not s.is_lost
            ]
        }
    )


@router.post("/crm/opportunity", response=CrmOpportunitySchemaOut, summary="创建商机")
def create_opportunity(request, data: CrmOpportunitySchemaIn):
    client = Client.objects.filter(id=data.client_id, is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")
    stage_id = data.stage_id
    if not stage_id:
        stage = svc.get_default_open_stage()
        stage_id = str(stage.id)
        win_rate = stage.win_rate
    else:
        stage = get_object_or_404(CrmOpportunityStage, id=stage_id, is_deleted=False)
        win_rate = data.win_rate if data.win_rate is not None else stage.win_rate

    svc.get_or_create_profile(client, owner_id=data.owner_id or request.auth.id)
    payload = data.dict()
    payload["stage_id"] = stage_id
    payload["win_rate"] = win_rate
    if not payload.get("owner_id"):
        payload["owner_id"] = request.auth.id
    payload["sys_creator_id"] = request.auth.id
    return CrmOpportunity.objects.create(**payload)


@router.get("/crm/opportunity/{opp_id}", response=CrmOpportunitySchemaOut, summary="商机详情")
def get_opportunity(request, opp_id: str):
    qs = CrmOpportunity.objects.filter(id=opp_id, is_deleted=False).select_related(
        "client", "stage", "owner", "lead", "sales_order"
    )
    qs = svc.apply_owner_scope(qs, request)
    opp = qs.first()
    if not opp:
        raise HttpError(404, "商机不存在或无权访问")
    return opp


@router.put("/crm/opportunity/{opp_id}", response=CrmOpportunitySchemaOut, summary="更新商机")
def update_opportunity(request, opp_id: str, data: CrmOpportunitySchemaIn):
    qs = CrmOpportunity.objects.filter(id=opp_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    opp = qs.first()
    if not opp:
        raise HttpError(404, "商机不存在或无权访问")
    if opp.status != "open":
        raise HttpError(400, "已关闭商机不可编辑")
    payload = data.dict(exclude_none=True)
    for k, v in payload.items():
        setattr(opp, k, v)
    opp.sys_modifier_id = request.auth.id
    opp.save()
    return opp


@router.delete("/crm/opportunity/{opp_id}", response=CrmOpportunitySchemaOut, summary="删除商机")
def delete_opportunity(request, opp_id: str):
    qs = CrmOpportunity.objects.filter(id=opp_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    opp = qs.first()
    if not opp:
        raise HttpError(404, "商机不存在或无权访问")
    return delete(opp_id, CrmOpportunity)


@router.post("/crm/opportunity/{opp_id}/move", response=CrmOpportunitySchemaOut, summary="推进商机阶段")
def move_opportunity(request, opp_id: str, data: CrmOpportunityMoveIn):
    qs = CrmOpportunity.objects.filter(id=opp_id, is_deleted=False).select_related("client")
    qs = svc.apply_owner_scope(qs, request)
    opp = qs.first()
    if not opp:
        raise HttpError(404, "商机不存在或无权访问")
    if opp.status != "open":
        raise HttpError(400, "已关闭商机不可推进")
    # 超信用仅警告，不阻断（前端展示）
    warning = coll_svc.client_credit_warning(opp.client) if opp.client_id else None
    moved = svc.move_opportunity(opp, data.stage_id)
    if warning and warning.get("over_credit"):
        # 通过 request 暂存无标准出口；返回对象并让前端另查 credit-alert
        setattr(moved, "_credit_warning", warning.get("message"))
    return moved


@router.post("/crm/opportunity/{opp_id}/win", response=CrmOpportunitySchemaOut, summary="商机赢单")
def win_opportunity(request, opp_id: str, data: CrmOpportunityWinIn):
    qs = CrmOpportunity.objects.filter(id=opp_id, is_deleted=False).select_related("client")
    qs = svc.apply_owner_scope(qs, request)
    opp = qs.first()
    if not opp:
        raise HttpError(404, "商机不存在或无权访问")
    if opp.status != "open":
        raise HttpError(400, "仅进行中商机可赢单")
    return svc.win_opportunity(request, opp, data)


@router.post("/crm/opportunity/{opp_id}/lose", response=CrmOpportunitySchemaOut, summary="商机输单")
def lose_opportunity(request, opp_id: str, data: CrmOpportunityLoseIn):
    qs = CrmOpportunity.objects.filter(id=opp_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    opp = qs.first()
    if not opp:
        raise HttpError(404, "商机不存在或无权访问")
    if opp.status != "open":
        raise HttpError(400, "仅进行中商机可输单")
    return svc.lose_opportunity(opp, data.lost_reason or "", data.lost_reason_code)


@router.get("/crm/lost-reason", summary="输单原因字典")
def list_lost_reasons(request):
    rows = svc.ensure_default_lost_reasons(request)
    return response_success(
        data=[
            {"id": str(r.id), "code": r.code, "name": r.name, "is_active": r.is_active}
            for r in rows
            if r.is_active and not r.is_deleted
        ]
    )


@router.post("/crm/owner-target", summary="设置销售月目标")
def upsert_owner_target(request, data: CrmOwnerTargetIn):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可设置目标")
    if data.month < 1 or data.month > 12:
        raise HttpError(400, "月份无效")
    target, _ = CrmOwnerTarget.objects.update_or_create(
        owner_id=data.owner_id,
        year=data.year,
        month=data.month,
        defaults={
            "amount_target": data.amount_target,
            "is_deleted": False,
            "sys_creator_id": request.auth.id,
        },
    )
    return response_success(
        data={
            "id": str(target.id),
            "owner_id": str(target.owner_id),
            "year": target.year,
            "month": target.month,
            "amount_target": str(target.amount_target),
        }
    )


# ---------- Quotes ----------
@router.get("/crm/quote", response=List[CrmQuoteSchemaOut], summary="报价单列表")
@paginate(MyPagination)
def list_quotes(request, filters: CrmQuoteFilters = Query(...)):
    qs = retrieve(request, CrmQuote, filters).filter(is_deleted=False).select_related(
        "client", "opportunity", "owner", "sales_order"
    )
    qs = svc.apply_owner_scope(qs, request)
    qs = quote_svc.filter_quotes(qs, filters)
    return qs


@router.post("/crm/quote", response=CrmQuoteSchemaOut, summary="创建报价单")
def create_quote_api(request, data: CrmQuoteSchemaIn):
    return quote_svc.create_quote(request, data)


@router.get("/crm/quote/{quote_id}", response=CrmQuoteSchemaOut, summary="报价单详情")
def get_quote_api(request, quote_id: str):
    return quote_svc.get_quote_detail(quote_id)


@router.put("/crm/quote/{quote_id}", response=CrmQuoteSchemaOut, summary="更新报价单")
def update_quote_api(request, quote_id: str, data: CrmQuoteSchemaIn):
    quote = get_object_or_404(CrmQuote, id=quote_id, is_deleted=False)
    return quote_svc.update_quote(request, quote, data)


@router.post("/crm/quote/{quote_id}/send", response=CrmQuoteSchemaOut, summary="发出报价")
def send_quote_api(request, quote_id: str):
    quote = get_object_or_404(CrmQuote, id=quote_id, is_deleted=False)
    return quote_svc.send_quote(quote)


@router.post("/crm/quote/{quote_id}/accept", response=CrmQuoteSchemaOut, summary="接受报价")
def accept_quote_api(request, quote_id: str):
    quote = get_object_or_404(CrmQuote, id=quote_id, is_deleted=False)
    return quote_svc.accept_quote(quote)


@router.post("/crm/quote/{quote_id}/reject", response=CrmQuoteSchemaOut, summary="拒绝报价")
def reject_quote_api(request, quote_id: str, data: CrmQuoteRejectIn):
    quote = get_object_or_404(CrmQuote, id=quote_id, is_deleted=False)
    return quote_svc.reject_quote(quote, data.reason)


@router.post("/crm/quote/{quote_id}/cancel", response=CrmQuoteSchemaOut, summary="作废报价")
def cancel_quote_api(request, quote_id: str):
    quote = get_object_or_404(CrmQuote, id=quote_id, is_deleted=False)
    return quote_svc.cancel_quote(quote)


@router.post("/crm/quote/{quote_id}/convert", summary="报价转销售单")
def convert_quote_api(request, quote_id: str, data: CrmQuoteConvertIn):
    quote = get_object_or_404(CrmQuote, id=quote_id, is_deleted=False)
    result = quote_svc.convert_quote_to_sales_order(request, quote, data.warehouse_id)
    return response_success(
        data={
            "quote_id": str(result["quote"].id),
            "sales_order_id": result["sales_order_id"],
            "sales_order_number": result["sales_order_number"],
            "amount": str(result["quote"].amount),
        }
    )


# ---------- Activities ----------
@router.get("/crm/activity", response=List[CrmActivitySchemaOut], summary="活动/任务列表")
@paginate(MyPagination)
def list_activities(request, filters: CrmActivityFilters = Query(...)):
    qs = retrieve(request, CrmActivity, filters).filter(is_deleted=False).select_related("owner")
    qs = svc.apply_owner_scope(qs, request)
    return qs


@router.get("/crm/activity/overdue", response=List[CrmActivitySchemaOut], summary="逾期任务")
@paginate(MyPagination)
def list_overdue_activities(request):
    now = timezone.now()
    qs = CrmActivity.objects.filter(
        is_deleted=False,
        activity_type__in=["task", "collection"],
        status="open",
        due_at__lt=now,
    ).select_related("owner")
    qs = svc.apply_owner_scope(qs, request)
    return qs.order_by("due_at")


@router.post("/crm/activity", response=CrmActivitySchemaOut, summary="创建跟进/任务")
def create_activity(request, data: CrmActivitySchemaIn):
    if data.related_type not in ("client", "lead", "opportunity"):
        raise HttpError(400, "related_type 无效")
    payload = data.dict()
    promise_type = payload.pop("promise_type", None)
    promise_due_at = payload.pop("promise_due_at", None)
    promise_note = payload.pop("promise_note", None)
    if not payload.get("owner_id"):
        payload["owner_id"] = request.auth.id
    # 跟进默认完成；任务/催收默认未完成
    if payload.get("activity_type") in ("task", "collection") and payload.get("status") == "done":
        payload["status"] = "open"
    if payload.get("activity_type") == "follow" and not payload.get("status"):
        payload["status"] = "done"
    if payload.get("status") == "done":
        payload["done_at"] = timezone.now()
    payload["sys_creator_id"] = request.auth.id
    activity = CrmActivity.objects.create(**payload)
    if activity.activity_type in ("follow", "visit") or activity.status == "done":
        svc.sync_related_follow_times(
            activity.related_type,
            activity.related_id,
            last_follow_at=activity.done_at or timezone.now(),
            next_follow_at=activity.next_follow_at,
        )
    if activity.activity_type == "task" and activity.status == "open":
        svc.notify_activity_assigned(activity)
    if activity.activity_type == "collection" and activity.status == "open":
        coll_svc._notify_collection_assigned(activity)
    if promise_due_at and activity.activity_type == "follow":
        svc.create_promise_task_from_follow(
            request,
            related_type=activity.related_type,
            related_id=activity.related_id,
            owner_id=activity.owner_id,
            promise_type=promise_type,
            promise_due_at=promise_due_at,
            promise_note=promise_note,
            follow_title=activity.title,
        )
    return activity


@router.put("/crm/activity/{activity_id}", response=CrmActivitySchemaOut, summary="更新活动")
def update_activity(request, activity_id: str, data: CrmActivitySchemaIn):
    qs = CrmActivity.objects.filter(id=activity_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    activity = qs.first()
    if not activity:
        raise HttpError(404, "活动不存在或无权访问")
    payload = data.dict(exclude_none=True)
    for k, v in payload.items():
        setattr(activity, k, v)
    activity.sys_modifier_id = request.auth.id
    activity.save()
    return activity


@router.post("/crm/activity/{activity_id}/done", response=CrmActivitySchemaOut, summary="完成任务")
def done_activity(request, activity_id: str, data: CrmActivityDoneIn):
    qs = CrmActivity.objects.filter(id=activity_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    activity = qs.first()
    if not activity:
        raise HttpError(404, "活动不存在或无权访问")
    if activity.status == "done":
        return activity
    activity.status = "done"
    activity.done_at = timezone.now()
    if data.content:
        activity.content = (activity.content or "") + ("\n" if activity.content else "") + data.content
    activity.save()
    svc.sync_related_follow_times(
        activity.related_type,
        activity.related_id,
        last_follow_at=activity.done_at,
        next_follow_at=activity.next_follow_at,
    )
    return activity


@router.post("/crm/activity/{activity_id}/checkin", response=CrmActivitySchemaOut, summary="拜访签到")
def checkin_activity(request, activity_id: str, data: CrmVisitCheckinIn):
    return svc.checkin_visit_activity(
        request,
        activity_id,
        lat=data.lat,
        lng=data.lng,
        address=data.address,
    )


@router.delete("/crm/activity/{activity_id}", response=CrmActivitySchemaOut, summary="删除活动")
def delete_activity(request, activity_id: str):
    qs = CrmActivity.objects.filter(id=activity_id, is_deleted=False)
    qs = svc.apply_owner_scope(qs, request)
    activity = qs.first()
    if not activity:
        raise HttpError(404, "活动不存在或无权访问")
    return delete(activity_id, CrmActivity)


# ---------- Pool C-09 ----------
@router.get("/crm/pool", response=List[CrmAccountSchemaOut], summary="公海客户列表")
@paginate(MyPagination)
def list_pool(request, filters: CrmPoolFilters = Query(...)):
    qs = (
        CrmAccountProfile.objects.filter(is_deleted=False, pool_status="public")
        .select_related("client", "owner")
        .order_by("-pool_entered_at", "-sys_create_datetime")
    )
    if filters.stage:
        qs = qs.filter(stage=filters.stage)
    if filters.source:
        qs = qs.filter(source=filters.source)
    qs = svc.filter_accounts(qs, filters)
    return qs


@router.get("/crm/pool/rules", summary="公海规则")
def pool_rules(request):
    return response_success(data=svc.get_pool_rules())


@router.put("/crm/pool/rules", summary="更新公海规则")
def update_pool_rules_api(request, data: CrmPoolRulesIn):
    return response_success(data=svc.update_pool_rules(request, data))


@router.post("/crm/pool/{profile_id}/claim", response=CrmAccountSchemaOut, summary="领取公海客户")
def claim_pool(request, profile_id: str):
    return svc.claim_account(request, profile_id)


@router.post("/crm/pool/assign", summary="主管批量分配公海客户")
def assign_pool(request, data: CrmPoolAssignIn):
    return response_success(data=svc.assign_accounts(request, data.profile_ids, data.owner_id))


@router.post("/crm/pool/{profile_id}/release", response=CrmAccountSchemaOut, summary="释放到公海")
def release_pool(request, profile_id: str, data: CrmPoolReleaseIn):
    return svc.release_account(request, profile_id, reason=data.reason or "manual_release")


@router.post("/crm/pool/reclaim", summary="执行公海回收（管理员）")
def reclaim_pool(request, data: CrmPoolReclaimIn):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可执行回收")
    return response_success(data=svc.reclaim_stale_accounts(dry_run=data.dry_run))


# ---------- Notify C-12 ----------
@router.post("/crm/activity/notify-overdue", summary="推送逾期任务（管理员/调度）")
def notify_overdue(request):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可手动触发")
    return response_success(data=svc.notify_overdue_activities())


# ---------- Ticket C-13 ----------
@router.get("/crm/ticket", response=List[CrmTicketSchemaOut], summary="售后工单列表")
@paginate(MyPagination)
def list_tickets(request, filters: CrmTicketFilters = Query(...)):
    qs = (
        retrieve(request, CrmTicket, filters)
        .filter(is_deleted=False)
        .select_related("client", "assignee")
    )
    qs = svc.apply_ticket_scope(qs, request)
    qs = svc.filter_tickets(qs, filters)
    return qs.order_by("-sys_create_datetime")


@router.get("/crm/ticket/engineer/pool", response=List[CrmTicketSchemaOut], summary="工程师接单池")
def engineer_pool(request, today_only: bool = Query(False)):
    return svc.list_engineer_pool(request, today_only=today_only)


@router.get("/crm/ticket/{ticket_id}", response=CrmTicketSchemaOut, summary="工单详情")
def get_ticket(request, ticket_id: str):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False).select_related("client", "assignee")
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return ticket


@router.post("/crm/ticket", response=CrmTicketSchemaOut, summary="创建售后工单")
def create_ticket_api(request, data: CrmTicketSchemaIn):
    return svc.create_ticket(request, data)


@router.post("/crm/ticket/{ticket_id}/assign", response=CrmTicketSchemaOut, summary="分派工单")
def assign_ticket_api(request, ticket_id: str, data: CrmTicketAssignIn):
    ticket = CrmTicket.objects.filter(id=ticket_id, is_deleted=False).first()
    if not ticket:
        raise HttpError(404, "工单不存在")
    is_admin = getattr(request.auth, "is_superuser", False)
    if (
        not is_admin
        and str(ticket.sys_creator_id or "") != str(request.auth.id)
        and str(ticket.assignee_id or "") != str(request.auth.id)
    ):
        raise HttpError(403, "无权分派")
    return svc.assign_ticket(request, ticket, data.assignee_id)


@router.post("/crm/ticket/{ticket_id}/dispatch", response=CrmTicketSchemaOut, summary="派工上门（C-18）")
def dispatch_ticket_api(request, ticket_id: str, data: CrmTicketDispatchIn):
    ticket = CrmTicket.objects.filter(id=ticket_id, is_deleted=False).first()
    if not ticket:
        raise HttpError(404, "工单不存在")
    is_admin = getattr(request.auth, "is_superuser", False)
    if (
        not is_admin
        and str(ticket.sys_creator_id or "") != str(request.auth.id)
        and str(ticket.assignee_id or "") != str(request.auth.id)
    ):
        raise HttpError(403, "无权派工")
    return svc.dispatch_visit(
        request,
        ticket,
        assignee_id=data.assignee_id,
        appointment_at=data.appointment_at,
        address=data.address,
    )


@router.post("/crm/ticket/{ticket_id}/accept", response=CrmTicketSchemaOut, summary="工程师接单")
def accept_ticket_api(request, ticket_id: str):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.accept_visit(request, ticket)


@router.post("/crm/ticket/{ticket_id}/checkin", response=CrmTicketSchemaOut, summary="上门签到")
def checkin_ticket_api(request, ticket_id: str, data: CrmTicketCheckinIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.checkin_visit(request, ticket, lat=data.lat, lng=data.lng, address=data.address)


@router.post("/crm/ticket/{ticket_id}/service-note", response=CrmTicketSchemaOut, summary="写服务纪要")
def service_note_api(request, ticket_id: str, data: CrmTicketServiceNoteIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.save_service_note(
        request,
        ticket,
        service_note=data.service_note,
        fault_phenomenon=data.fault_phenomenon,
        treatment_measures=data.treatment_measures,
        parts_replaced=data.parts_replaced,
    )


@router.post("/crm/ticket/{ticket_id}/complete-visit", response=CrmTicketSchemaOut, summary="完成上门/签退")
def complete_visit_api(request, ticket_id: str, data: CrmTicketCompleteVisitIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.complete_visit(
        request,
        ticket,
        service_note=data.service_note,
        fault_phenomenon=data.fault_phenomenon,
        treatment_measures=data.treatment_measures,
        parts_replaced=data.parts_replaced,
        close_directly=data.close_directly,
    )


@router.post("/crm/ticket/{ticket_id}/visit-exception", response=CrmTicketSchemaOut, summary="上门异常回写")
def visit_exception_api(request, ticket_id: str, data: CrmTicketVisitExceptionIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.report_visit_exception(
        request,
        ticket,
        exception_code=data.exception_code,
        exception_note=data.exception_note,
        reschedule_at=data.reschedule_at,
    )


@router.post("/crm/ticket/{ticket_id}/evaluate-warranty", summary="质保判断（C-19）")
def evaluate_warranty_api(request, ticket_id: str, data: CrmTicketWarrantyIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False).select_related("client")
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return response_success(
        data=svc.evaluate_warranty(
            request,
            ticket,
            warranty_months=data.warranty_months,
            start_date=data.start_date,
            force_status=data.force_status,
        )
    )


@router.post("/crm/ticket/{ticket_id}/parts", response=CrmTicketSchemaOut, summary="登记备件耗用（C-19）")
def register_parts_api(request, ticket_id: str, data: CrmTicketPartsIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    items = [i.dict() for i in (data.items or [])]
    return svc.register_ticket_parts(
        request,
        ticket,
        items=items,
        related_other_out_id=data.related_other_out_id,
        related_other_out_no=data.related_other_out_no,
        hang_pending_parts=data.hang_pending_parts,
    )


@router.post("/crm/ticket/{ticket_id}/resume-parts", response=CrmTicketSchemaOut, summary="备件到货恢复")
def resume_parts_api(request, ticket_id: str, data: CrmTicketResumePartsIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.resume_from_parts(request, ticket, to_status=data.to_status or "processing")


@router.post("/crm/ticket/{ticket_id}/transition", response=CrmTicketSchemaOut, summary="工单状态流转")
def transition_ticket_api(request, ticket_id: str, data: CrmTicketTransitionIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.transition_ticket(request, ticket, data.status, note=data.note)


@router.post("/crm/ticket/{ticket_id}/link-return", response=CrmTicketSchemaOut, summary="关联退货/退款单号")
def link_return_api(request, ticket_id: str, data: CrmTicketLinkReturnIn):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.link_ticket_return(request, ticket, data)


@router.get(
    "/crm/ticket/{ticket_id}/return-candidates",
    response=List[CrmTicketReturnCandidateOut],
    summary="客户近期退货/退款候选（C-14）",
)
def list_return_candidates_api(request, ticket_id: str):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.list_ticket_return_candidates(ticket)


@router.post(
    "/crm/ticket/{ticket_id}/sync-return",
    response=CrmTicketReturnSyncOut,
    summary="同步关联退货/退款状态回写工单（C-14）",
)
def sync_return_api(request, ticket_id: str):
    qs = CrmTicket.objects.filter(id=ticket_id, is_deleted=False)
    qs = svc.apply_ticket_scope(qs, request)
    ticket = qs.first()
    if not ticket:
        raise HttpError(404, "工单不存在或无权访问")
    return svc.sync_ticket_return_status(request, ticket)


@router.post("/crm/ticket/notify-sla", summary="推送SLA超时工单（管理员/调度）")
def notify_ticket_sla(request):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可手动触发")
    return response_success(data=svc.notify_ticket_sla_breach())


@router.post("/crm/ticket/sync-returns", summary="批量同步退换货状态（管理员/调度）")
def sync_returns_batch(request):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可手动触发")
    return response_success(data=svc.sync_pending_return_tickets())


# ---------- WeCom external contact C-15 / sidebar C-16 ----------
@router.get("/crm/wecom/external/lookup", summary="按 external_userid 查找绑定")
def wecom_external_lookup(request, external_userid: str = Query(...)):
    return response_success(data=wecom_svc.lookup_by_external_userid(external_userid))


@router.post("/crm/wecom/external/bind", summary="绑定企微外部联系人到客户")
def wecom_external_bind(request, data: CrmWecomBindIn):
    profile = wecom_svc.bind_external_userid(
        request,
        client_id=data.client_id,
        external_userid=data.external_userid,
        force=data.force,
    )
    return response_success(
        data={
            "profile_id": str(profile.id),
            "client_id": str(profile.client_id),
            "external_userid": profile.wecom_external_userid,
        }
    )


@router.post("/crm/wecom/external/unbind", summary="解绑企微外部联系人")
def wecom_external_unbind(request, data: CrmWecomUnbindIn):
    if not data.client_id and not data.external_userid:
        raise HttpError(400, "请提供 client_id 或 external_userid")
    return response_success(
        data=wecom_svc.unbind_external_userid(
            request, client_id=data.client_id, external_userid=data.external_userid
        )
    )


@router.post("/crm/wecom/external/event", summary="企微客户联系事件（添加好友建线索/绑定）")
def wecom_external_event(request, data: CrmWecomExternalEventIn):
    payload = data.dict(exclude_none=True)
    return response_success(data=wecom_svc.handle_external_contact_event(request, payload))


@router.get("/crm/wecom/event-logs", summary="企微事件日志")
def wecom_event_logs(request, limit: int = Query(50), status: str = Query(None)):
    from core.crm.crm_model import CrmWecomEventLog

    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可查看事件日志")
    qs = CrmWecomEventLog.objects.filter(is_deleted=False).order_by("-sys_create_datetime")
    if status:
        qs = qs.filter(status=status)
    rows = list(qs[: max(1, min(limit, 200))])
    return response_success(
        data=[
            {
                "id": str(r.id),
                "change_type": r.change_type,
                "external_userid": r.external_userid,
                "wecom_userid": r.wecom_userid,
                "state": r.state,
                "status": r.status,
                "error_message": r.error_message,
                "result": r.result,
                "created_at": r.sys_create_datetime.isoformat() if r.sys_create_datetime else None,
            }
            for r in rows
        ]
    )


@router.get("/crm/wecom/jsapi/signature", summary="企微 JS-SDK 签名（侧边栏）")
def wecom_jsapi_signature(request, url: str = Query(..., description="当前页完整 URL，不含 #hash")):
    return response_success(data=wecom_jsapi_svc.build_jsapi_signature(url))


@router.get("/crm/wecom/sidebar", summary="企微侧边栏客户摘要")
def wecom_sidebar(request, external_userid: str = Query(...)):
    return response_success(data=wecom_svc.get_sidebar_payload(request, external_userid))


@router.post("/crm/wecom/sidebar/follow", summary="侧边栏快捷跟进")
def wecom_sidebar_follow(request, external_userid: str = Query(...), data: CrmWecomSidebarQuickFollowIn = ...):
    payload = wecom_svc.get_sidebar_payload(request, external_userid)
    if payload.get("mode") != "bound" or not payload.get("client_id"):
        raise HttpError(400, "客户未绑定，无法写跟进")
    content = (data.content or "").strip()
    if not content:
        raise HttpError(400, "跟进内容不能为空")
    activity = CrmActivity.objects.create(
        activity_type="follow",
        related_type="client",
        related_id=payload["client_id"],
        title="企微侧边栏跟进",
        content=content,
        owner_id=request.auth.id,
        status="done",
        done_at=timezone.now(),
        next_follow_at=data.next_follow_at,
        channel="wecom",
        sys_creator_id=request.auth.id,
    )
    svc.sync_related_follow_times(
        "client",
        payload["client_id"],
        last_follow_at=activity.done_at,
        next_follow_at=activity.next_follow_at,
    )
    return response_success(data={"activity_id": str(activity.id)})


@router.post("/crm/wecom/sidebar/ticket", summary="侧边栏快捷建工单")
def wecom_sidebar_ticket(request, external_userid: str = Query(...), data: CrmWecomSidebarQuickTicketIn = ...):
    payload = wecom_svc.get_sidebar_payload(request, external_userid)
    if payload.get("mode") != "bound" or not payload.get("client_id"):
        raise HttpError(400, "客户未绑定，无法建工单")
    if not (data.subject or "").strip():
        raise HttpError(400, "工单主题不能为空")

    class _TicketData:
        client_id = payload["client_id"]
        ticket_type = data.ticket_type
        priority = data.priority
        channel = "wecom"
        contact_name = (payload.get("client") or {}).get("name")
        contact_phone = data.contact_phone or (payload.get("client") or {}).get("phone")
        subject = data.subject.strip()
        description = data.description
        order_ref_type = "none"
        order_ref_id = None
        order_ref_no = None
        goods_name = None
        serial_no = None
        warranty_status = "unknown"
        assignee_id = str(request.auth.id)
        appointment_at = None
        address = None
        remark = f"wecom:{external_userid}"

    ticket = svc.create_ticket(request, _TicketData())
    return response_success(data={"ticket_id": str(ticket.id), "ticket_no": ticket.ticket_no})


@router.post("/crm/wecom/sidebar/opportunity", summary="侧边栏快捷建商机")
def wecom_sidebar_opportunity(request, external_userid: str = Query(...), data: CrmWecomSidebarQuickOpportunityIn = ...):
    payload = wecom_svc.get_sidebar_payload(request, external_userid)
    if payload.get("mode") != "bound" or not payload.get("client_id"):
        raise HttpError(400, "客户未绑定，无法建商机")
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "商机名称不能为空")
    client = Client.objects.filter(id=payload["client_id"], is_deleted=False).first()
    if not client:
        raise HttpError(404, "客户不存在")
    stage_id = data.stage_id
    if not stage_id:
        stage = svc.get_default_open_stage()
        stage_id = str(stage.id)
        win_rate = stage.win_rate
    else:
        stage = get_object_or_404(CrmOpportunityStage, id=stage_id, is_deleted=False)
        win_rate = stage.win_rate
    svc.get_or_create_profile(client, owner_id=request.auth.id)
    opp = CrmOpportunity.objects.create(
        name=name,
        client_id=client.id,
        stage_id=stage_id,
        amount=data.amount or 0,
        win_rate=win_rate,
        owner_id=request.auth.id,
        remark=data.remark or f"wecom:{external_userid}",
        status="open",
        sys_creator_id=request.auth.id,
    )
    return response_success(data={"opportunity_id": str(opp.id), "name": opp.name})


@router.get("/crm/wecom/ops/summary", summary="企微运营看板")
def wecom_ops_summary(request, days: int = Query(30)):
    return response_success(data=wecom_svc.build_wecom_ops_summary(request, days=days))


# ---------- Report C-17 / Dashboard C-22 ----------
@router.get("/crm/report/summary", summary="CRM 基础报表（漏斗/人效/工单）")
def crm_report_summary(request, days: int = Query(30)):
    return response_success(data=svc.build_crm_report_summary(request, days=days))


@router.get("/crm/report/funnel", summary="销售漏斗报告（规模/转化/停留/质量）")
def crm_report_funnel(request, days: int = Query(30)):
    return response_success(data=svc.build_sales_funnel_report(request, days=days))


@router.get("/crm/report/dashboard", summary="主管驾驶舱（多维看板/对账）")
def crm_report_dashboard(request, days: int = Query(30)):
    return response_success(data=svc.build_crm_dashboard(request, days=days))


# ---------- Tag / Segment C-20 ----------
@router.get("/crm/tag-rule", response=List[CrmTagRuleSchemaOut], summary="标签规则列表")
def list_tag_rules(request):
    seg_svc.ensure_default_tag_rules(request)
    return CrmTagRule.objects.filter(is_deleted=False).order_by("-sort", "sys_create_datetime")


@router.post("/crm/tag-rule", response=CrmTagRuleSchemaOut, summary="创建标签规则")
def create_tag_rule(request, data: CrmTagRuleSchemaIn):
    if CrmTagRule.objects.filter(code=data.code, is_deleted=False).exists():
        raise HttpError(400, f"规则编码已存在: {data.code}")
    return create(request, data, CrmTagRule)


# 静态路径须在 {rule_id} 之前，否则 /run 会被当成 rule_id 导致 405
@router.post("/crm/tag-rule/run", summary="执行自动标签规则")
@idempotent(ttl=86400, scope="crm_tag_rule_run")
def run_tag_rules(request, data: CrmTagRuleRunIn):
    if not getattr(request.auth, "is_superuser", False) and not data.dry_run:
        # 普通用户仅允许 dry_run；实际写入需管理员
        raise HttpError(403, "仅管理员可正式执行打标")
    return response_success(
        data=seg_svc.apply_tag_rules(
            dry_run=data.dry_run,
            limit=min(int(data.limit or 5000), 20000),
            sync_wecom=bool(data.sync_wecom) and not data.dry_run,
            wecom_push_limit=min(int(data.wecom_push_limit or 200), 1000),
        )
    )


@router.put("/crm/tag-rule/{rule_id}", response=CrmTagRuleSchemaOut, summary="更新标签规则")
def update_tag_rule(request, rule_id: str, data: CrmTagRuleSchemaIn):
    if CrmTagRule.objects.filter(code=data.code, is_deleted=False).exclude(id=rule_id).exists():
        raise HttpError(400, f"规则编码已存在: {data.code}")
    return update(request, rule_id, data, CrmTagRule)


@router.delete("/crm/tag-rule/{rule_id}", response=CrmTagRuleSchemaOut, summary="删除标签规则")
def delete_tag_rule(request, rule_id: str):
    return delete(rule_id, CrmTagRule)


@router.post("/crm/account/{profile_id}/tags", response=CrmAccountSchemaOut, summary="手工加减标签")
def manual_tags(request, profile_id: str, data: CrmManualTagsIn):
    profile = CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False).select_related(
        "client", "owner"
    ).first()
    if not profile:
        raise HttpError(404, "客户档案不存在")
    qs = CrmAccountProfile.objects.filter(id=profile_id)
    qs = svc.apply_owner_scope(qs, request)
    if not qs.exists() and not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "无权修改")
    return seg_svc.apply_manual_tags(request, profile, add=data.add, remove=data.remove)


@router.post("/crm/account/{profile_id}/tags/sync-from-wecom", summary="从企微同步客户标签到CRM")
def sync_account_tags_from_wecom(request, profile_id: str, data: CrmTagsSyncFromWecomIn):
    profile = CrmAccountProfile.objects.filter(id=profile_id, is_deleted=False).select_related(
        "client", "owner"
    ).first()
    if not profile:
        raise HttpError(404, "客户档案不存在")
    qs = CrmAccountProfile.objects.filter(id=profile_id)
    qs = svc.apply_owner_scope(qs, request)
    if not qs.exists() and not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "无权操作")
    mode = (data.mode or "merge_add").strip().lower()
    if mode not in {"merge_add", "align_mapped"}:
        raise HttpError(400, "mode 仅支持 merge_add / align_mapped")
    from core.crm import wecom_tag_service as wecom_tag_svc

    result = wecom_tag_svc.sync_tags_from_wecom(profile, mode=mode)
    return response_success(data=result)


@router.post("/crm/wecom/corp-tag/compensate", summary="批量补偿：从企微同步客户标签")
@idempotent(ttl=3600, scope="crm_wecom_tag_compensate")
def compensate_wecom_corp_tags(request, data: CrmWecomTagsCompensateIn):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可执行批量补偿")
    mode = (data.mode or "merge_add").strip().lower()
    if mode not in {"merge_add", "align_mapped"}:
        raise HttpError(400, "mode 仅支持 merge_add / align_mapped")
    from core.crm import wecom_tag_service as wecom_tag_svc

    result = wecom_tag_svc.compensate_tags_from_wecom(
        mode=mode,
        limit=min(int(data.limit or 200), 1000),
        stale_hours=max(1, int(data.stale_hours or 24)),
        only_stale=bool(data.only_stale),
    )
    return response_success(data=result)


@router.get("/crm/segment", response=List[CrmSegmentSchemaOut], summary="分群列表")
def list_segments(request):
    return CrmSegment.objects.filter(is_deleted=False).order_by("-sys_create_datetime")


@router.post("/crm/segment", response=CrmSegmentSchemaOut, summary="创建分群")
def create_segment(request, data: CrmSegmentSchemaIn):
    if CrmSegment.objects.filter(code=data.code, is_deleted=False).exists():
        raise HttpError(400, f"分群编码已存在: {data.code}")
    return create(request, data, CrmSegment)


# 静态路径须在 {segment_id} 之前
@router.post("/crm/segment/preview", summary="按条件预览分群成员")
def preview_segment_api(request, data: CrmSegmentPreviewIn):
    return response_success(data=seg_svc.preview_segment(data.filters or {}, limit=min(int(data.limit or 100), 500)))


@router.put("/crm/segment/{segment_id}", response=CrmSegmentSchemaOut, summary="更新分群")
def update_segment(request, segment_id: str, data: CrmSegmentSchemaIn):
    if CrmSegment.objects.filter(code=data.code, is_deleted=False).exclude(id=segment_id).exists():
        raise HttpError(400, f"分群编码已存在: {data.code}")
    return update(request, segment_id, data, CrmSegment)


@router.delete("/crm/segment/{segment_id}", response=CrmSegmentSchemaOut, summary="删除分群")
def delete_segment(request, segment_id: str):
    return delete(segment_id, CrmSegment)


@router.get("/crm/segment/{segment_id}/preview", summary="预览指定分群成员")
def preview_segment_by_id_api(request, segment_id: str, limit: int = Query(100)):
    return response_success(data=seg_svc.preview_segment_by_id(segment_id, limit=min(int(limit or 100), 500)))


@router.post("/crm/segment/{segment_id}/issue-coupon", summary="分群发放 POS 优惠券")
@idempotent(ttl=86400, scope="crm_segment_issue_coupon")
def issue_segment_coupon_api(request, segment_id: str, data: CrmSegmentCouponIn):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可分群发券")
    payload = data.dict()
    limit = min(int(payload.pop("limit", 500) or 500), 2000)
    return response_success(data=seg_svc.issue_segment_coupons(request, segment_id, payload, limit=limit))


# ---------- WeCom Material ----------
@router.get("/crm/wecom/material", response=List[CrmWecomMaterialSchemaOut], summary="企微素材列表")
def list_wecom_materials(request, active_only: bool = False):
    qs = CrmWecomMaterial.objects.filter(is_deleted=False)
    if active_only:
        qs = qs.filter(is_active=True)
    return qs.order_by("-sys_create_datetime")


def _normalize_material_payload(data: CrmWecomMaterialSchemaIn, *, fallback_type: str = "text"):
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "请填写素材名称")
    msg_type = (data.msg_type or fallback_type or "text").strip()
    allowed = (
        CrmWecomMaterial.TYPE_TEXT,
        CrmWecomMaterial.TYPE_LINK,
        CrmWecomMaterial.TYPE_IMAGE,
    )
    if msg_type not in allowed:
        msg_type = CrmWecomMaterial.TYPE_TEXT
    text = (data.text or "").strip()
    link_url = (data.link_url or "").strip()
    image_url = (data.image_url or "").strip()
    if msg_type == CrmWecomMaterial.TYPE_TEXT and not text:
        raise HttpError(400, "文本素材请填写内容")
    if msg_type == CrmWecomMaterial.TYPE_LINK and not link_url:
        raise HttpError(400, "链接素材请填写链接地址")
    if msg_type == CrmWecomMaterial.TYPE_IMAGE and not image_url:
        raise HttpError(400, "图片素材请填写图片地址")
    return {
        "name": name,
        "msg_type": msg_type,
        "text": text,
        "link_title": (data.link_title or None) if msg_type == CrmWecomMaterial.TYPE_LINK else None,
        "link_url": link_url or None if msg_type == CrmWecomMaterial.TYPE_LINK else None,
        "link_picurl": (data.link_picurl or None) if msg_type == CrmWecomMaterial.TYPE_LINK else None,
        "link_desc": (data.link_desc or None) if msg_type == CrmWecomMaterial.TYPE_LINK else None,
        "image_url": image_url or None if msg_type == CrmWecomMaterial.TYPE_IMAGE else None,
        "is_active": bool(data.is_active),
        "remark": data.remark,
    }


@router.post("/crm/wecom/material", response=CrmWecomMaterialSchemaOut, summary="创建企微素材")
def create_wecom_material(request, data: CrmWecomMaterialSchemaIn):
    payload = _normalize_material_payload(data)
    return CrmWecomMaterial.objects.create(
        **payload,
        image_pic_url=None,
        sys_creator_id=request.auth.id,
    )


@router.put("/crm/wecom/material/{material_id}", response=CrmWecomMaterialSchemaOut, summary="更新企微素材")
def update_wecom_material(request, material_id: str, data: CrmWecomMaterialSchemaIn):
    mat = get_object_or_404(CrmWecomMaterial, id=material_id, is_deleted=False)
    payload = _normalize_material_payload(data, fallback_type=mat.msg_type or "text")
    prev_image = (mat.image_url or "").strip()
    for key, val in payload.items():
        setattr(mat, key, val)
    # 源图变更后清空企微缓存，下次发送再 uploadimg
    if payload["msg_type"] != CrmWecomMaterial.TYPE_IMAGE or (payload.get("image_url") or "") != prev_image:
        mat.image_pic_url = None
    mat.sys_modifier_id = request.auth.id
    mat.save()
    return mat


@router.delete("/crm/wecom/material/{material_id}", response=CrmWecomMaterialSchemaOut, summary="删除企微素材")
def delete_wecom_material(request, material_id: str):
    return delete(material_id, CrmWecomMaterial)


# ---------- Assign Rules P1-5 ----------
def _normalize_assign_rule(data: CrmAssignRuleSchemaIn) -> dict:
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "请填写规则名称")
    strategy = (data.strategy or CrmAssignRule.STRATEGY_FIXED).strip()
    allowed = (
        CrmAssignRule.STRATEGY_FIXED,
        CrmAssignRule.STRATEGY_ROUND_ROBIN,
        CrmAssignRule.STRATEGY_TO_PUBLIC,
    )
    if strategy not in allowed:
        raise HttpError(400, "不支持的分配策略")
    user_ids = []
    for x in data.assignee_user_ids or []:
        uid = str(x or "").strip()
        if uid and uid not in user_ids:
            user_ids.append(uid)
    if strategy != CrmAssignRule.STRATEGY_TO_PUBLIC and not user_ids:
        raise HttpError(400, "请选择至少一个负责人")
    try:
        priority = max(0, int(data.priority if data.priority is not None else 100))
    except (TypeError, ValueError):
        priority = 100
    return {
        "name": name,
        "priority": priority,
        "is_active": bool(data.is_active),
        "match_source": (data.match_source or "").strip(),
        "match_contact_way_code": (data.match_contact_way_code or "").strip(),
        "match_lead_tag": (data.match_lead_tag or "").strip(),
        "strategy": strategy,
        "assignee_user_ids": user_ids if strategy != CrmAssignRule.STRATEGY_TO_PUBLIC else [],
        "remark": data.remark,
    }


@router.get("/crm/assign-rule", response=List[CrmAssignRuleSchemaOut], summary="分配规则列表")
def list_assign_rules(request, active_only: bool = False):
    qs = CrmAssignRule.objects.filter(is_deleted=False)
    if active_only:
        qs = qs.filter(is_active=True)
    return qs.order_by("priority", "sys_create_datetime")


@router.post("/crm/assign-rule", response=CrmAssignRuleSchemaOut, summary="创建分配规则")
def create_assign_rule(request, data: CrmAssignRuleSchemaIn):
    payload = _normalize_assign_rule(data)
    return CrmAssignRule.objects.create(
        **payload,
        rr_cursor=0,
        sys_creator_id=request.auth.id,
    )


@router.put("/crm/assign-rule/{rule_id}", response=CrmAssignRuleSchemaOut, summary="更新分配规则")
def update_assign_rule(request, rule_id: str, data: CrmAssignRuleSchemaIn):
    rule = get_object_or_404(CrmAssignRule, id=rule_id, is_deleted=False)
    payload = _normalize_assign_rule(data)
    for key, val in payload.items():
        setattr(rule, key, val)
    rule.sys_modifier_id = request.auth.id
    rule.save()
    return rule


@router.delete("/crm/assign-rule/{rule_id}", response=CrmAssignRuleSchemaOut, summary="删除分配规则")
def delete_assign_rule(request, rule_id: str):
    return delete(rule_id, CrmAssignRule)


# ---------- WeCom Group Chat P2-1 ----------
@router.get("/crm/wecom/group-chat", response=List[CrmWecomGroupChatSchemaOut], summary="企微客户群列表")
def list_wecom_group_chats(request, active_only: bool = True, keyword: str = ""):
    qs = CrmWecomGroupChat.objects.filter(is_deleted=False)
    if active_only:
        qs = qs.filter(is_active=True)
    kw = (keyword or "").strip()
    if kw:
        from django.db.models import Q

        qs = qs.filter(Q(name__icontains=kw) | Q(chat_id__icontains=kw) | Q(owner_userid__icontains=kw))
    return qs.order_by("-last_synced_at", "-sys_create_datetime")[:500]


@router.post("/crm/wecom/group-chat/sync", summary="从企微同步客户群")
def sync_wecom_group_chats(request, data: CrmWecomGroupChatSyncIn):
    result = wecom_group_svc.sync_group_chats(
        request,
        owner_userids=data.owner_userids,
        max_pages=data.max_pages or 20,
    )
    return response_success(data=result)


@router.post("/crm/wecom/group-chat/{group_id}/sync", response=CrmWecomGroupChatSchemaOut, summary="同步单个客户群")
def sync_one_wecom_group_chat(request, group_id: str):
    group = get_object_or_404(CrmWecomGroupChat, id=group_id, is_deleted=False)
    return wecom_group_svc.sync_one_group(group.chat_id)


@router.put(
    "/crm/wecom/group-chat/{group_id}",
    response=CrmWecomGroupChatSchemaOut,
    summary="更新客户群本地标签/备注",
)
def update_wecom_group_chat(request, group_id: str, data: CrmWecomGroupChatTagsIn):
    group = get_object_or_404(CrmWecomGroupChat, id=group_id, is_deleted=False)
    if data.tags is not None:
        tags = []
        for t in data.tags or []:
            name = str(t or "").strip()
            if name and name not in tags:
                tags.append(name[:64])
        group.tags = tags[:30]
    if data.remark is not None:
        group.remark = data.remark
    if data.is_active is not None:
        group.is_active = bool(data.is_active)
    if data.sop_enabled is not None:
        group.sop_enabled = bool(data.sop_enabled)
    if data.sop_follow_hours is not None:
        group.sop_follow_hours = max(1, min(int(data.sop_follow_hours or 24), 720))
    if data.sop_task_title is not None:
        group.sop_task_title = (data.sop_task_title or "").strip()[:128]
    group.sys_modifier_id = request.auth.id
    group.save()
    return group


# ---------- WeCom Group Join Way P2-2 ----------
def _normalize_join_way(data: CrmWecomGroupJoinWaySchemaIn, *, existing_state: str = "") -> dict:
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "请填写名称")
    state = (data.state or existing_state or "").strip() or name
    state = state[:64]
    chats = []
    for x in data.chat_id_list or []:
        cid = str(x or "").strip()
        if cid and cid not in chats:
            chats.append(cid)
    chats = chats[:5]
    if not chats:
        raise HttpError(400, "请至少选择 1 个客户群")
    scene = int(data.scene or 2)
    if scene not in (1, 2):
        scene = 2
    return {
        "name": name,
        "state": state,
        "scene": scene,
        "chat_id_list": chats,
        "auto_create_room": bool(data.auto_create_room),
        "room_base_name": (data.room_base_name or "").strip()[:40],
        "room_base_id": max(1, int(data.room_base_id or 1)),
        "wecom_remark": (data.wecom_remark or "").strip()[:30],
        "is_active": bool(data.is_active),
        "remark": data.remark,
    }


@router.get("/crm/wecom/group-join-way", response=List[CrmWecomGroupJoinWaySchemaOut], summary="群活码列表")
def list_group_join_ways(request, active_only: bool = False):
    qs = CrmWecomGroupJoinWay.objects.filter(is_deleted=False)
    if active_only:
        qs = qs.filter(is_active=True)
    return qs.order_by("-sys_create_datetime")


@router.post("/crm/wecom/group-join-way", response=CrmWecomGroupJoinWaySchemaOut, summary="创建群活码")
def create_group_join_way(request, data: CrmWecomGroupJoinWaySchemaIn):
    payload = _normalize_join_way(data)
    if CrmWecomGroupJoinWay.objects.filter(state=payload["state"], is_deleted=False).exists():
        raise HttpError(400, "state 已存在，请更换渠道标识")
    way = CrmWecomGroupJoinWay.objects.create(**payload, sys_creator_id=request.auth.id)
    if data.sync_wecom:
        way = wecom_join_svc.sync_join_way_to_wecom(way)
    return way


@router.put(
    "/crm/wecom/group-join-way/{way_id}",
    response=CrmWecomGroupJoinWaySchemaOut,
    summary="更新群活码",
)
def update_group_join_way(request, way_id: str, data: CrmWecomGroupJoinWaySchemaIn):
    way = get_object_or_404(CrmWecomGroupJoinWay, id=way_id, is_deleted=False)
    payload = _normalize_join_way(data, existing_state=way.state)
    if (
        payload["state"] != way.state
        and CrmWecomGroupJoinWay.objects.filter(state=payload["state"], is_deleted=False)
        .exclude(id=way.id)
        .exists()
    ):
        raise HttpError(400, "state 已存在，请更换渠道标识")
    for key, val in payload.items():
        setattr(way, key, val)
    way.sys_modifier_id = request.auth.id
    way.save()
    if data.sync_wecom:
        way = wecom_join_svc.sync_join_way_to_wecom(way)
    return way


@router.post(
    "/crm/wecom/group-join-way/{way_id}/sync",
    response=CrmWecomGroupJoinWaySchemaOut,
    summary="同步群活码到企微",
)
def sync_group_join_way(request, way_id: str):
    way = get_object_or_404(CrmWecomGroupJoinWay, id=way_id, is_deleted=False)
    return wecom_join_svc.sync_join_way_to_wecom(way)


@router.delete(
    "/crm/wecom/group-join-way/{way_id}",
    response=CrmWecomGroupJoinWaySchemaOut,
    summary="删除群活码",
)
def delete_group_join_way(request, way_id: str):
    way = get_object_or_404(CrmWecomGroupJoinWay, id=way_id, is_deleted=False)
    wecom_join_svc.delete_join_way_on_wecom(way)
    return delete(way_id, CrmWecomGroupJoinWay)


# ---------- WeCom Mass Task P2-4 ----------
def _normalize_mass_task(data: CrmWecomMassTaskSchemaIn) -> dict:
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "请填写任务名称")
    chat_type = (data.chat_type or CrmWecomMassTask.CHAT_SINGLE).strip()
    if chat_type not in (CrmWecomMassTask.CHAT_SINGLE, CrmWecomMassTask.CHAT_GROUP):
        raise HttpError(400, "群发类型无效")
    text = (data.text or "").strip()
    link_url = (data.link_url or "").strip()
    if not text and not link_url:
        raise HttpError(400, "请填写文本或链接")
    external = []
    for x in data.external_userids or []:
        uid = str(x or "").strip()
        if uid and uid not in external:
            external.append(uid)
    chats = []
    for x in data.chat_id_list or []:
        cid = str(x or "").strip()
        if cid and cid not in chats:
            chats.append(cid)
    if chat_type == CrmWecomMassTask.CHAT_GROUP and not chats:
        raise HttpError(400, "客户群群发请选择客户群")
    if chat_type == CrmWecomMassTask.CHAT_SINGLE and not external:
        raise HttpError(400, "客户群发请填写外部联系人（每行一个或逗号分隔）")
    return {
        "name": name,
        "chat_type": chat_type,
        "sender_userid": (data.sender_userid or "").strip()[:64],
        "text": text,
        "link_title": (data.link_title or "").strip()[:128],
        "link_url": link_url[:512],
        "link_picurl": (data.link_picurl or "").strip()[:512],
        "link_desc": (data.link_desc or "").strip()[:256],
        "external_userids": external[:10000],
        "chat_id_list": chats[:2000],
        "remark": data.remark,
    }


@router.get("/crm/wecom/mass-task", response=List[CrmWecomMassTaskSchemaOut], summary="群发任务列表")
def list_mass_tasks(request):
    return CrmWecomMassTask.objects.filter(is_deleted=False).order_by("-sys_create_datetime")[:200]


@router.post("/crm/wecom/mass-task", response=CrmWecomMassTaskSchemaOut, summary="创建群发任务")
def create_mass_task(request, data: CrmWecomMassTaskSchemaIn):
    payload = _normalize_mass_task(data)
    task = CrmWecomMassTask.objects.create(
        **payload,
        status=CrmWecomMassTask.STATUS_DRAFT,
        sys_creator_id=request.auth.id,
    )
    if data.submit:
        task = wecom_mass_svc.submit_mass_task(task)
    return task


@router.post(
    "/crm/wecom/mass-task/{task_id}/submit",
    response=CrmWecomMassTaskSchemaOut,
    summary="提交群发到企微",
)
@idempotent(ttl=86400, scope="crm_wecom_mass_submit")
def submit_mass_task(request, task_id: str):
    task = get_object_or_404(CrmWecomMassTask, id=task_id, is_deleted=False)
    return wecom_mass_svc.submit_mass_task(task)


@router.delete("/crm/wecom/mass-task/{task_id}", response=CrmWecomMassTaskSchemaOut, summary="删除群发任务")
def delete_mass_task(request, task_id: str):
    return delete(task_id, CrmWecomMassTask)


# ---------- WeCom Moment Task P2-5 ----------
def _normalize_moment_task(data: CrmWecomMomentTaskSchemaIn) -> dict:
    name = (data.name or "").strip()
    if not name:
        raise HttpError(400, "请填写任务名称")
    text = (data.text or "").strip()
    link_url = (data.link_url or "").strip()
    if not text and not link_url:
        raise HttpError(400, "请填写文案或链接")
    senders = []
    for x in data.sender_userids or []:
        uid = str(x or "").strip()
        if uid and uid not in senders:
            senders.append(uid)
    if not senders:
        raise HttpError(400, "请选择至少一名发表员工")
    return {
        "name": name,
        "text": text,
        "link_title": (data.link_title or "").strip()[:128],
        "link_url": link_url[:512],
        "link_picurl": (data.link_picurl or "").strip()[:512],
        "link_desc": (data.link_desc or "").strip()[:256],
        "sender_userids": senders[:100],
        "remark": data.remark,
    }


@router.get("/crm/wecom/moment-task", response=List[CrmWecomMomentTaskSchemaOut], summary="朋友圈任务列表")
def list_moment_tasks(request):
    return CrmWecomMomentTask.objects.filter(is_deleted=False).order_by("-sys_create_datetime")[:200]


@router.post("/crm/wecom/moment-task", response=CrmWecomMomentTaskSchemaOut, summary="创建朋友圈任务")
def create_moment_task(request, data: CrmWecomMomentTaskSchemaIn):
    payload = _normalize_moment_task(data)
    task = CrmWecomMomentTask.objects.create(
        **payload,
        status=CrmWecomMomentTask.STATUS_DRAFT,
        sys_creator_id=request.auth.id,
    )
    if data.submit:
        task = wecom_moment_svc.submit_moment_task(task)
    return task


@router.post(
    "/crm/wecom/moment-task/{task_id}/submit",
    response=CrmWecomMomentTaskSchemaOut,
    summary="提交朋友圈任务到企微",
)
@idempotent(ttl=86400, scope="crm_wecom_moment_submit")
def submit_moment_task_api(request, task_id: str):
    task = get_object_or_404(CrmWecomMomentTask, id=task_id, is_deleted=False)
    return wecom_moment_svc.submit_moment_task(task)


@router.delete(
    "/crm/wecom/moment-task/{task_id}",
    response=CrmWecomMomentTaskSchemaOut,
    summary="删除朋友圈任务",
)
def delete_moment_task(request, task_id: str):
    return delete(task_id, CrmWecomMomentTask)


# ---------- WeCom Corp Tags P1-1 ----------
@router.get("/crm/wecom/corp-tag", response=List[CrmWecomCorpTagSchemaOut], summary="企微企业标签列表")
def list_wecom_corp_tags(request, active_only: bool = False):
    qs = CrmWecomCorpTag.objects.filter(is_deleted=False)
    if active_only:
        qs = qs.filter(is_active=True)
    return qs.order_by("wecom_group_name", "order", "local_name")


@router.post("/crm/wecom/corp-tag/pull", summary="从企微拉取企业标签")
@idempotent(ttl=3600, scope="crm_wecom_tag_pull")
def pull_wecom_corp_tags(request):
    return response_success(data=wecom_tag_svc.pull_corp_tags(request))


@router.post("/crm/wecom/corp-tag/push", summary="将本地标签回写到企微客户")
@idempotent(ttl=86400, scope="crm_wecom_tag_push")
def push_wecom_corp_tags(request, data: CrmWecomCorpTagPushIn):
    profile = get_object_or_404(CrmAccountProfile, id=data.profile_id, is_deleted=False)
    result = wecom_tag_svc.mark_tags_on_wecom(
        profile,
        add_local=data.add,
        remove_local=data.remove,
        follow_userid=data.follow_userid,
    )
    return response_success(data=result)


@router.put(
    "/crm/wecom/corp-tag/{tag_id}",
    response=CrmWecomCorpTagSchemaOut,
    summary="更新企微标签本地映射",
)
def update_wecom_corp_tag(request, tag_id: str, data: CrmWecomCorpTagUpdateIn):
    return wecom_tag_svc.update_tag_mapping(
        tag_id,
        local_name=data.local_name,
        is_active=data.is_active,
        remark=data.remark,
    )


# ---------- WeCom On-job Transfer P1-2 ----------
@router.post("/crm/wecom/transfer", summary="企微客户继承（在职/离职）")
@idempotent(ttl=86400, scope="crm_wecom_transfer")
def wecom_transfer_customers(request, data: CrmWecomTransferIn):
    kind = (data.transfer_kind or "on_job").strip()
    if kind == "resigned":
        result = wecom_transfer_svc.transfer_customers_resigned(
            request,
            handover_userid=data.handover_userid,
            takeover_userid=data.takeover_userid,
            profile_ids=data.profile_ids,
            update_local_owner=bool(data.update_local_owner),
        )
    else:
        result = wecom_transfer_svc.transfer_customers_on_job(
            request,
            handover_userid=data.handover_userid,
            takeover_userid=data.takeover_userid,
            profile_ids=data.profile_ids,
            transfer_success_msg=data.transfer_success_msg,
            update_local_owner=bool(data.update_local_owner),
        )
    return response_success(data=result)


@router.get("/crm/wecom/transfer/resigned-queue", summary="离职继承待分配队列")
def wecom_resigned_queue(
    request,
    handover_userid: str = Query(None),
    limit: int = Query(200),
):
    return response_success(
        data=wecom_transfer_svc.list_resigned_queue(
            handover_userid=handover_userid, limit=limit
        )
    )


@router.get("/crm/wecom/transfer/unassigned", summary="拉取企微待分配客户（对照）")
def wecom_unassigned_list(request, page_id: int = Query(0), page_size: int = Query(100)):
    return response_success(
        data=wecom_transfer_svc.pull_wecom_unassigned(page_id=page_id, page_size=page_size)
    )


@router.get("/crm/wecom/transfer/logs", summary="企微继承日志")
def wecom_transfer_logs(request, limit: int = Query(50), kind: str = Query(None)):
    return response_success(data=wecom_transfer_svc.list_transfer_logs(limit=limit, kind=kind))


# ---------- WeCom Contact Way C-21 ----------
@router.get("/crm/wecom/contact-way", response=List[CrmWecomContactWaySchemaOut], summary="企微活码列表")
def list_contact_ways(request):
    return (
        CrmWecomContactWay.objects.filter(is_deleted=False)
        .select_related("owner", "welcome_material")
        .order_by("-sys_create_datetime")
    )


@router.post("/crm/wecom/contact-way", response=CrmWecomContactWaySchemaOut, summary="创建企微活码")
def create_contact_way_api(request, data: CrmWecomContactWaySchemaIn):
    return wecom_svc.create_contact_way(request, data)


@router.post("/crm/wecom/contact-way/batch-active", summary="批量启用/停用活码")
def batch_contact_way_active_api(request, data: CrmWecomContactWayBatchActiveIn):
    result = wecom_svc.batch_set_contact_way_active(request, data.ids, data.is_active)
    return response_success(data=result)


@router.put("/crm/wecom/contact-way/{way_id}", response=CrmWecomContactWaySchemaOut, summary="更新企微活码")
def update_contact_way_api(request, way_id: str, data: CrmWecomContactWaySchemaIn):
    way = get_object_or_404(CrmWecomContactWay, id=way_id, is_deleted=False)
    payload = data.dict()
    payload.pop("sync_wecom", None)
    if "wecom_userids" in payload and isinstance(payload["wecom_userids"], str):
        payload["wecom_userids"] = [
            x.strip() for x in payload["wecom_userids"].replace("，", ",").split(",") if x.strip()
        ]
    if payload.get("code") and CrmWecomContactWay.objects.filter(
        code=payload["code"], is_deleted=False
    ).exclude(id=way_id).exists():
        raise HttpError(400, f"渠道编码已存在: {payload['code']}")
    state = payload.get("state") or payload.get("code") or way.state
    if state and CrmWecomContactWay.objects.filter(state=state, is_deleted=False).exclude(id=way_id).exists():
        raise HttpError(400, f"State 已存在: {state}")
    payload["state"] = state
    material_id = payload.get("welcome_material_id") or None
    if material_id and not CrmWecomMaterial.objects.filter(id=material_id, is_deleted=False).exists():
        raise HttpError(400, "欢迎语素材不存在")
    payload["welcome_material_id"] = material_id
    if "sop_follow_hours" in payload:
        payload["sop_follow_hours"] = max(1, min(int(payload.get("sop_follow_hours") or 24), 720))
    if payload.get("sop_task_title") is None:
        payload["sop_task_title"] = ""
    for k, v in payload.items():
        setattr(way, k, v)
    way.sys_modifier_id = request.auth.id
    way.save()
    if data.sync_wecom:
        wecom_svc.sync_contact_way_to_wecom(way)
    return way


@router.delete("/crm/wecom/contact-way/{way_id}", response=CrmWecomContactWaySchemaOut, summary="删除企微活码")
def delete_contact_way_api(request, way_id: str):
    return delete(way_id, CrmWecomContactWay)


@router.post("/crm/wecom/contact-way/{way_id}/sync", response=CrmWecomContactWaySchemaOut, summary="同步活码到企微")
@idempotent(ttl=3600, scope="crm_contact_way_sync")
def sync_contact_way_api(request, way_id: str):
    way = get_object_or_404(CrmWecomContactWay, id=way_id, is_deleted=False)
    return wecom_svc.sync_contact_way_to_wecom(way)


@router.post(
    "/crm/wecom/contact-way/{way_id}/copy",
    response=CrmWecomContactWaySchemaOut,
    summary="复制企微活码",
)
def copy_contact_way_api(request, way_id: str):
    return wecom_svc.copy_contact_way(request, way_id)


# ---------- Notify orchestration C-23 ----------
@router.get("/crm/notify/policy", response=List[CrmNotifyPolicySchemaOut], summary="通知策略列表")
def list_notify_policies(request):
    notify_svc.ensure_default_notify_policies(request)
    return list(CrmNotifyPolicy.objects.filter(is_deleted=False).order_by("intent"))


@router.put("/crm/notify/policy/{intent}", response=CrmNotifyPolicySchemaOut, summary="更新通知策略")
def update_notify_policy(request, intent: str, data: CrmNotifyPolicySchemaIn):
    notify_svc.ensure_default_notify_policies(request)
    policy = get_object_or_404(CrmNotifyPolicy, intent=intent, is_deleted=False)
    channels = notify_svc._normalize_channels(data.channel_priority)
    allow_quiet = notify_svc._normalize_channels(data.allow_in_quiet or ["site"])
    policy.name = (data.name or policy.name or intent)[:128]
    policy.channel_priority = channels
    policy.fallback_until_success = bool(data.fallback_until_success)
    policy.rate_limit_hours = max(0, int(data.rate_limit_hours or 0))
    policy.quiet_start = data.quiet_start
    policy.quiet_end = data.quiet_end
    policy.allow_in_quiet = allow_quiet
    policy.is_active = bool(data.is_active)
    policy.remark = data.remark
    policy.sys_modifier_id = getattr(request.auth, "id", None)
    policy.save()
    return policy


@router.get("/crm/notify/logs", summary="通知发送日志")
def list_notify_logs(request, intent: str = None, limit: int = Query(50)):
    return response_success(data=notify_svc.list_recent_logs(intent=intent, limit=limit))


@router.post("/crm/notify/ensure-defaults", summary="初始化默认通知策略")
def ensure_notify_defaults(request):
    rows = notify_svc.ensure_default_notify_policies(request)
    return response_success(data={"count": len(rows), "intents": [r.intent for r in rows]})


@router.post("/crm/notify/test", summary="测试通知编排发送")
@idempotent(ttl=3600, scope="crm_notify_test")
def test_notify_send(request, data: CrmNotifyTestIn):
    if not getattr(request.auth, "is_superuser", False):
        raise HttpError(403, "仅管理员可测试发送")
    recipients = data.recipient_ids or [str(request.auth.id)]
    result = notify_svc.notify_by_intent(
        data.intent or "crm_generic",
        recipient_ids=recipients,
        title=data.title,
        content=data.content,
        force_channels=data.force_channels,
        sender_id=str(request.auth.id),
        link_type="crm_notify_test",
        link_id="",
    )
    return response_success(data=result)
