#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Workflow API
提供工作流定义、状态/流转、表单字段、工单实例及流转日志的基础接口。
功能目标：支撑前端进行流程定义可视化、节点配置、表单设计与简易流转演示。
"""
from datetime import datetime, timedelta
from typing import List

from django.shortcuts import get_object_or_404
from django.db import transaction
from ninja import Router, Query
from ninja.pagination import paginate

from common.business_exceptions import BusinessException, raise_business_error
from common.fu_crud import create, update, delete, retrieve
from common.fu_idempotency import idempotent
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from common.error_codes import ErrorCode
from core.workflow.workflow_models import (
    Workflow,
    State,
    Transition,
    CustomField,
    WorkflowUserPermission,
    WorkflowBusinessBinding,
)
from core.workflow.ticket_models import (
    TicketRecord,
    TicketFlowLog,
    TicketCustomField,
    TicketUser,
    TicketApprovalRecord,
)
from core.workflow.workflow_schema import (
    WorkflowFilters,
    WorkflowSchemaIn,
    WorkflowSchemaOut,
    StateFilters,
    StateSchemaIn,
    StateSchemaOut,
    TransitionSchemaIn,
    TransitionSchemaOut,
    CustomFieldSchemaIn,
    CustomFieldSchemaOut,
    WorkflowGraph,
    WorkflowGraphNode,
    WorkflowGraphEdge,
    TicketCreateIn,
    TicketSchemaOut,
    TicketActionIn,
    TicketFlowLogSchema,
    ApprovalBatchSchemaOut,
    ApprovalBatchSchemaIn,
    TodoTicketFilter,
    DoneTicketFilter,
    ApprovalActionIn,
    ApprovalRecordSchemaOut,
    TicketStatisticsOut,
    BusinessTicketCreateIn,
    BusinessTicketOut,
    WorkflowBusinessBindingFilter,
    WorkflowBusinessBindingSchemaIn,
    WorkflowBusinessBindingSchemaOut,
    NotifyRemindIn,
    NotifyLogOut,
)
from core.erp.purchase_model import PurchaseOrder, PurchaseIn, PurchaseReturn
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn
from core.erp.stock_operation_model import OtherIn, OtherOut, TransferOrder, StockCheckOrder
from core.erp.finance_model import Payment, Receipt, Charge
from core.erp.project_model import ProjectBudgetAdjustment, ProjectCloseRequest
from core.role.role_model import Role
from core.user.user_model import User

router = Router()

BUSINESS_DOCUMENT_MODELS = {
    "purchase_order": PurchaseOrder,
    "purchase_in": PurchaseIn,
    "purchase_return": PurchaseReturn,
    "sales_order": SalesOrder,
    "sales_out": SalesOut,
    "sales_return": SalesReturn,
    "stock_in": OtherIn,
    "stock_out": OtherOut,
    "stock_transfer": TransferOrder,
    "stock_check": StockCheckOrder,
    "payment": Payment,
    "receipt": Receipt,
    "charge": Charge,
    "project_budget_adjustment": ProjectBudgetAdjustment,
    "project_close": ProjectCloseRequest,
}

BUSINESS_DOCUMENT_LABELS = {
    "purchase_order": "采购订单",
    "purchase_in": "采购入库单",
    "purchase_return": "采购退货单",
    "sales_order": "销售订单",
    "sales_out": "销售出库单",
    "sales_return": "销售退货单",
    "stock_in": "其他入库单",
    "stock_out": "其他出库单",
    "stock_transfer": "调拨单",
    "stock_check": "盘点单",
    "payment": "付款单",
    "receipt": "收款单",
    "charge": "收支记录",
    "project_budget_adjustment": "项目预算调整",
    "project_close": "项目结项申请",
}

SUPPORTED_APPROVER_TYPE_IDS = {1, 2, 4, 5, 6, 7}
SUPPORTED_APPROVAL_MODE_IDS = {1, 2}


# -------- Workflow Definition --------
@router.get("/workflow/workflows", response=List[WorkflowSchemaOut], summary="获取工作流列表")
@paginate(MyPagination)
def list_workflows(request, filters: WorkflowFilters = Query(...)):
    qs = retrieve(request, Workflow, filters)
    return qs


@router.post("/workflow/workflows", response=WorkflowSchemaOut, summary="创建工作流")
def create_workflow(request, data: WorkflowSchemaIn):
    return create(request, data, Workflow)


@router.get("/workflow/workflows/{workflow_id}", response=WorkflowSchemaOut, summary="获取工作流详情")
def get_workflow(request, workflow_id: str):
    return get_object_or_404(Workflow, id=workflow_id)


@router.put("/workflow/workflows/{workflow_id}", response=WorkflowSchemaOut, summary="更新工作流")
def update_workflow(request, workflow_id: str, data: WorkflowSchemaIn):
    return update(request, workflow_id, data, Workflow)


@router.delete("/workflow/workflows/{workflow_id}", summary="删除工作流")
def delete_workflow(request, workflow_id: str):
    delete(workflow_id, Workflow)
    return response_success("删除成功")


# -------- States --------
@router.get("/workflow/states", response=List[StateSchemaOut], summary="获取状态列表")
@paginate(MyPagination)
def list_states(request, filters: StateFilters = Query(...)):
    qs = retrieve(request, State, filters)
    return qs


@router.post("/workflow/states", response=StateSchemaOut, summary="创建状态")
def create_state(request, data: StateSchemaIn):
    # 校验工作流存在
    get_object_or_404(Workflow, id=data.workflow_id)
    return create(request, data, State)


@router.put("/workflow/states/{state_id}", response=StateSchemaOut, summary="更新状态")
def update_state(request, state_id: str, data: StateSchemaIn):
    return update(request, state_id, data, State)


@router.delete("/workflow/states/{state_id}", summary="删除状态")
def delete_state(request, state_id: str):
    delete(state_id, State)
    return response_success("删除成功")


# -------- Transitions --------
@router.get("/workflow/transitions", response=List[TransitionSchemaOut], summary="获取流转列表")
@paginate(MyPagination)
def list_transitions(request, workflow_id: str = Query(None)):
    qs = Transition.objects.all()
    if workflow_id:
        qs = qs.filter(workflow_id=workflow_id)
    return qs


@router.post("/workflow/transitions", response=TransitionSchemaOut, summary="创建流转")
def create_transition(request, data: TransitionSchemaIn):
    # 校验工作流、状态存在
    get_object_or_404(Workflow, id=data.workflow_id)
    get_object_or_404(State, id=data.source_state_id)
    get_object_or_404(State, id=data.destination_state_id)
    return create(request, data, Transition)


@router.put("/workflow/transitions/{transition_id}", response=TransitionSchemaOut, summary="更新流转")
def update_transition(request, transition_id: str, data: TransitionSchemaIn):
    return update(request, transition_id, data, Transition)


@router.delete("/workflow/transitions/{transition_id}", summary="删除流转")
def delete_transition(request, transition_id: str):
    delete(transition_id, Transition)
    return response_success("删除成功")


# -------- Custom Fields --------
@router.get("/workflow/custom-fields", response=List[CustomFieldSchemaOut], summary="获取自定义字段列表")
@paginate(MyPagination)
def list_custom_fields(request, workflow_id: str = Query(None)):
    qs = CustomField.objects.all()
    if workflow_id:
        qs = qs.filter(workflow_id=workflow_id)
    return qs


@router.post("/workflow/custom-fields", response=CustomFieldSchemaOut, summary="创建自定义字段")
def create_custom_field(request, data: CustomFieldSchemaIn):
    get_object_or_404(Workflow, id=data.workflow_id)
    return create(request, data, CustomField)


@router.put("/workflow/custom-fields/{field_id}", response=CustomFieldSchemaOut, summary="更新自定义字段")
def update_custom_field(request, field_id: str, data: CustomFieldSchemaIn):
    return update(request, field_id, data, CustomField)


@router.delete("/workflow/custom-fields/{field_id}", summary="删除自定义字段")
def delete_custom_field(request, field_id: str):
    delete(field_id, CustomField)
    return response_success("删除成功")


# -------- Business Workflow Bindings --------
@router.get("/workflow/business-bindings", response=List[WorkflowBusinessBindingSchemaOut], summary="获取业务单据工作流绑定")
def list_business_bindings(request, filters: WorkflowBusinessBindingFilter = Query(...)):
    qs = WorkflowBusinessBinding.objects.select_related("workflow").all()
    if filters.workflow_id:
        qs = qs.filter(workflow_id=filters.workflow_id)
    if filters.business_type:
        qs = qs.filter(business_type=filters.business_type)
    if filters.enabled is not None:
        qs = qs.filter(enabled=filters.enabled)
    return [_serialize_business_binding(item) for item in qs.order_by("priority", "business_type")]


@router.post("/workflow/business-bindings", response=WorkflowBusinessBindingSchemaOut, summary="创建业务单据工作流绑定")
def create_business_binding(request, data: WorkflowBusinessBindingSchemaIn):
    if data.business_type not in BUSINESS_DOCUMENT_MODELS:
        raise_business_error(ErrorCode.WORKFLOW_UNSUPPORTED_BUSINESS_TYPE, "暂不支持该业务单据类型")

    workflow = get_object_or_404(Workflow, id=data.workflow_id)
    binding, created = WorkflowBusinessBinding.objects.get_or_create(
        business_type=data.business_type,
        defaults={
            "workflow": workflow,
            "enabled": data.enabled,
            "priority": data.priority,
            "remark": data.remark,
            "sys_creator": request.auth,
        },
    )
    if not created:
        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"{BUSINESS_DOCUMENT_LABELS.get(data.business_type, data.business_type)} 已绑定其他工作流，请先修改原绑定",
        )
    return _serialize_business_binding(binding)


@router.put("/workflow/business-bindings/{binding_id}", response=WorkflowBusinessBindingSchemaOut, summary="更新业务单据工作流绑定")
def update_business_binding(request, binding_id: str, data: WorkflowBusinessBindingSchemaIn):
    if data.business_type not in BUSINESS_DOCUMENT_MODELS:
        raise_business_error(ErrorCode.WORKFLOW_UNSUPPORTED_BUSINESS_TYPE, "暂不支持该业务单据类型")

    binding = get_object_or_404(WorkflowBusinessBinding, id=binding_id)
    workflow = get_object_or_404(Workflow, id=data.workflow_id)

    conflict = WorkflowBusinessBinding.objects.filter(
        business_type=data.business_type,
    ).exclude(id=binding.id).exists()
    if conflict:
        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"{BUSINESS_DOCUMENT_LABELS.get(data.business_type, data.business_type)} 已绑定其他工作流，请先调整原绑定",
        )

    binding.workflow = workflow
    binding.business_type = data.business_type
    binding.enabled = data.enabled
    binding.priority = data.priority
    binding.remark = data.remark
    binding.sys_modifier = request.auth
    binding.save()
    return _serialize_business_binding(binding)


@router.delete("/workflow/business-bindings/{binding_id}", summary="删除业务单据工作流绑定")
def delete_business_binding(request, binding_id: str):
    get_object_or_404(WorkflowBusinessBinding, id=binding_id).delete()
    return response_success("删除成功")


# -------- Graph / Designer --------
@router.get("/workflow/graph/{workflow_id}", response=WorkflowGraph, summary="获取流程图节点与连线")
def get_workflow_graph(request, workflow_id: str):
    workflow = get_object_or_404(Workflow, id=workflow_id)
    states = State.objects.filter(workflow_id=workflow_id).order_by('order_id')
    transitions = Transition.objects.filter(workflow_id=workflow_id)

    nodes = [
        WorkflowGraphNode(
            id=str(s.id), label=s.name, type_id=s.type_id, order_id=s.order_id
        )
        for s in states
    ]
    edges = [
        WorkflowGraphEdge(
            id=str(t.id),
            label=t.name,
            source=str(t.source_state_id),
            target=str(t.destination_state_id),
        )
        for t in transitions
    ]
    return WorkflowGraph(
        workflow=WorkflowSchemaOut.from_orm(workflow),
        states=nodes,
        transitions=edges,
    )


# -------- Tickets / Instances --------
def _generate_sn(prefix: str = "WF") -> str:
    return f"{prefix}{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')[:-3]}"


def _resolve_business_model(business_type: str):
    model = BUSINESS_DOCUMENT_MODELS.get(business_type)
    if not model:
        raise_business_error(ErrorCode.WORKFLOW_UNSUPPORTED_BUSINESS_TYPE, "暂不支持该业务单据类型")
    return model


def _get_business_document(business_type: str, business_id: str):
    model = _resolve_business_model(business_type)
    return get_object_or_404(model, id=business_id)


def _resolve_bound_workflow(business_type: str):
    binding = WorkflowBusinessBinding.objects.select_related("workflow").filter(
        business_type=business_type,
        enabled=True,
    ).order_by("priority", "sys_create_datetime").first()
    if not binding:
        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"业务单据类型 {BUSINESS_DOCUMENT_LABELS.get(business_type, business_type)} 未绑定工作流",
        )
    return binding.workflow


def _get_business_ticket(ticket: TicketRecord):
    fields = {
        item.field_key: item.text_value
        for item in TicketCustomField.objects.filter(ticket_id=ticket.id, field_key__in=['business_type', 'business_id', 'business_number', 'business_status'])
    }
    return fields


def _upsert_ticket_field(ticket: TicketRecord, field_key: str, value: str):
    field, _ = TicketCustomField.objects.get_or_create(
        ticket_id=ticket.id,
        field_key=field_key,
        defaults={
            "name": field_key,
            "field_type_id": 5,
            "text_value": "",
        },
    )
    field.name = field_key
    field.field_type_id = 5
    field.text_value = value or ""
    field.save()
    return field


def _find_business_ticket(business_type: str, business_id: str):
    type_ticket_ids = TicketCustomField.objects.filter(
        field_key="business_type",
        text_value=business_type,
    ).values_list("ticket_id", flat=True)
    business_ticket_ids = TicketCustomField.objects.filter(
        field_key="business_id",
        text_value=business_id,
    ).values_list("ticket_id", flat=True)
    shared_ticket_ids = set(type_ticket_ids).intersection(set(business_ticket_ids))
    if not shared_ticket_ids:
        return None
    return TicketRecord.objects.filter(
        id__in=shared_ticket_ids,
    ).order_by("-sys_create_datetime").first()


def _get_request_username(request) -> str:
    return request.auth.username if hasattr(request, "auth") else ""


def _get_ticket_creator(ticket: TicketRecord) -> str:
    return next((item for item in (ticket.relation or "").split(",") if item), "")


def _get_user_display_name(username: str) -> str:
    user = User.objects.filter(username=username).only("username", "name").first()
    if not user:
        return username
    return user.name or user.username


def _get_approval_status_label(status: int | None) -> str:
    status_map = {
        TicketApprovalRecord.APPROVAL_STATUS_PENDING: "待审批",
        TicketApprovalRecord.APPROVAL_STATUS_APPROVED: "已通过",
        TicketApprovalRecord.APPROVAL_STATUS_REJECTED: "已拒绝",
        TicketApprovalRecord.APPROVAL_STATUS_TRANSFERRED: "已转交",
        TicketApprovalRecord.APPROVAL_STATUS_SKIPPED: "已跳过",
    }
    return status_map.get(status, "")


def _serialize_ticket_summary(ticket: TicketRecord, username: str = ""):
    fields = _get_business_ticket(ticket)
    workflow = Workflow.objects.filter(id=ticket.workflow_id).only("id", "name").first()
    state = State.objects.filter(id=ticket.state_id).only("id", "name").first()
    creator = _get_ticket_creator(ticket)
    records = list(
        TicketApprovalRecord.objects.filter(ticket=ticket).order_by("batch_no", "sys_create_datetime")
    )
    pending_records = [record for record in records if record.status == TicketApprovalRecord.APPROVAL_STATUS_PENDING]
    latest_record = records[-1] if records else None

    current_approver_names = []
    for record in pending_records:
        display_name = record.approver_name or record.approver
        if display_name and display_name not in current_approver_names:
            current_approver_names.append(display_name)

    latest_action_time = None
    latest_action_status = None
    latest_action_label = ""
    if latest_record and latest_record.status != TicketApprovalRecord.APPROVAL_STATUS_PENDING:
        latest_action_status = latest_record.status
        latest_action_label = _get_approval_status_label(latest_record.status)
        latest_action_time = latest_record.approval_time or latest_record.sys_update_datetime or latest_record.sys_create_datetime

    return {
        "id": str(ticket.id),
        "sn": ticket.sn,
        "title": ticket.title,
        "workflow_id": ticket.workflow_id,
        "workflow_name": workflow.name if workflow else "",
        "state_id": ticket.state_id,
        "state_name": state.name if state else "",
        "participant": ticket.participant,
        "participant_type_id": ticket.participant_type_id,
        "business_type": fields.get("business_type", ""),
        "business_id": fields.get("business_id", ""),
        "business_number": fields.get("business_number", ""),
        "business_status": fields.get("business_status", ""),
        "applicant": creator,
        "applicant_name": _get_user_display_name(creator) if creator else "",
        "current_approver_names": current_approver_names,
        "latest_action_status": latest_action_status,
        "latest_action_label": latest_action_label,
        "latest_action_time": latest_action_time,
        "created_at": ticket.sys_create_datetime,
        "updated_at": ticket.sys_update_datetime,
        "can_approve": any(record.approver == username for record in pending_records) if username else False,
    }


def _get_role_usernames(role_ids: list[str]) -> list[str]:
    if not role_ids:
        return []
    valid_role_ids = list(
        Role.objects.filter(
            id__in=role_ids,
            status=True,
            is_deleted=False,
        ).values_list("id", flat=True)
    )
    if not valid_role_ids:
        return []
    return list(
        User.objects.filter(
            core_roles__id__in=valid_role_ids,
            is_deleted=False,
            is_active=True,
            user_status=1,
        ).order_by("username").values_list("username", flat=True).distinct()
    )


def _is_valid_approver_user(user, *, exclude_username: str = "") -> bool:
    if not user:
        return False
    if exclude_username and getattr(user, "username", "") == exclude_username:
        return False
    if getattr(user, "is_deleted", False):
        return False
    if not getattr(user, "is_active", True):
        return False
    if getattr(user, "user_status", 1) != 1:
        return False
    return bool(getattr(user, "username", ""))


def _collect_upper_manager_candidates_from_dept(dept):
    """按「上级部门 → 再上级 → … → 本部门」顺序收集负责人。"""
    candidates = []
    if not dept:
        return candidates

    ancestors = []
    current = getattr(dept, "parent", None)
    seen = set()
    while current is not None and str(current.id) not in seen:
        ancestors.append(current)
        seen.add(str(current.id))
        current = getattr(current, "parent", None)

    for ancestor in ancestors:
        lead = getattr(ancestor, "lead", None)
        if lead:
            candidates.append(lead)

    lead = getattr(dept, "lead", None)
    if lead:
        candidates.append(lead)
    return candidates


def _get_ticket_business_dept(ticket: TicketRecord):
    """业务单据上的部门（采购单 dept），作为发起人部门的兜底。"""
    fields = {
        item.field_key: item.text_value
        for item in TicketCustomField.objects.filter(ticket_id=ticket.id, field_key__in=["business_type", "business_id"])
    }
    business_type = (fields.get("business_type") or "").strip()
    business_id = (fields.get("business_id") or "").strip()
    if not business_type or not business_id:
        return None

    model = BUSINESS_DOCUMENT_MODELS.get(business_type)
    if not model:
        return None

    document = model.objects.filter(id=business_id).select_related(
        "dept__lead",
        "dept__parent__lead",
        "dept__parent__parent__lead",
    ).first()
    if not document:
        return None
    return getattr(document, "dept", None)


def _resolve_upper_dept_manager_username(ticket: TicketRecord) -> str:
    """
    解析「上一级部门经理」：
    1. 发起人（提交审批的登录用户）所在部门，沿上级部门链找有效负责人
    2. 若无或负责人已删除，再用业务单据部门（如采购部门）同样向上找
    3. 最后用发起人的直属上级
    """
    creator = _get_ticket_creator(ticket)
    if not creator:
        return ""

    creator_user = User.objects.select_related(
        "dept__lead",
        "dept__parent__lead",
        "dept__parent__parent__lead",
        "manager",
    ).filter(
        username=creator,
        is_deleted=False,
        is_active=True,
        user_status=1,
    ).first()
    if not creator_user:
        return ""

    candidates = []
    candidates.extend(_collect_upper_manager_candidates_from_dept(creator_user.dept))

    business_dept = _get_ticket_business_dept(ticket)
    if business_dept and (
        not creator_user.dept_id
        or str(getattr(business_dept, "id", "")) != str(creator_user.dept_id)
    ):
        candidates.extend(_collect_upper_manager_candidates_from_dept(business_dept))

    if creator_user.manager:
        candidates.append(creator_user.manager)

    for candidate in candidates:
        if _is_valid_approver_user(candidate, exclude_username=creator_user.username):
            return candidate.username
    return ""


def _resolve_current_dept_manager_username(ticket: TicketRecord) -> str:
    """
    解析「本级部门负责人」：
    1. 发起人所在部门的 lead
    2. 若无，再用业务单据部门的 lead（如采购单 dept）
    """
    creator = _get_ticket_creator(ticket)
    if not creator:
        return ""

    creator_user = User.objects.select_related("dept__lead").filter(
        username=creator,
        is_deleted=False,
        is_active=True,
        user_status=1,
    ).first()
    if not creator_user:
        return ""

    candidates = []
    if creator_user.dept_id:
        lead = getattr(creator_user.dept, "lead", None)
        if lead:
            candidates.append(lead)

    business_dept = _get_ticket_business_dept(ticket)
    if business_dept and (
        not creator_user.dept_id
        or str(getattr(business_dept, "id", "")) != str(creator_user.dept_id)
    ):
        lead = getattr(business_dept, "lead", None)
        if lead:
            candidates.append(lead)

    for candidate in candidates:
        if _is_valid_approver_user(candidate, exclude_username=creator_user.username):
            return candidate.username
    return ""


def _append_relation(relations: str, username: str) -> str:
    relation_list = [item for item in (relations or "").split(",") if item]
    if username and username not in relation_list:
        relation_list.append(username)
    return ",".join(relation_list)


def _log_ticket_action(ticket: TicketRecord, participant: str, suggestion: str, state_id: str, ticket_data=None):
    TicketFlowLog.objects.create(
        ticket_id=ticket.id,
        transition_id="0",
        suggestion=suggestion,
        participant=participant,
        participant_type_id=ticket.participant_type_id,
        state_id=state_id,
        ticket_data=ticket_data or {},
    )


def _resolve_batch_approvers(ticket: TicketRecord, batch_config):
    if batch_config.approver_type_id not in SUPPORTED_APPROVER_TYPE_IDS:
        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"审批批次 {batch_config.batch_name or batch_config.batch_no} 的审批人类型暂不支持",
        )

    if batch_config.approver_type_id in {1, 2}:
        approvers = [item.strip() for item in (batch_config.approvers or "").split(",") if item.strip()]
    elif batch_config.approver_type_id == 4:
        role_ids = [item.strip() for item in (batch_config.approvers or "").split(",") if item.strip()]
        approvers = _get_role_usernames(role_ids)
    elif batch_config.approver_type_id == 5:
        upper_dept_manager = _resolve_upper_dept_manager_username(ticket)
        approvers = [upper_dept_manager] if upper_dept_manager else []
    elif batch_config.approver_type_id == 7:
        current_dept_manager = _resolve_current_dept_manager_username(ticket)
        approvers = [current_dept_manager] if current_dept_manager else []
    elif batch_config.approver_type_id == 6:
        creator = _get_ticket_creator(ticket)
        approvers = [creator] if creator else []
    else:
        approvers = []

    deduped = []
    for approver in approvers:
        if approver not in deduped:
            deduped.append(approver)

    if not deduped:
        batch_label = batch_config.batch_name or batch_config.batch_no
        if batch_config.approver_type_id == 5:
            raise_business_error(
                ErrorCode.WORKFLOW_CONFIG_MISSING,
                f"审批节点「{batch_label}」找不到发起人的上一级部门负责人。请给发起人设置部门负责人、上级部门负责人或直属上级",
            )
        if batch_config.approver_type_id == 7:
            raise_business_error(
                ErrorCode.WORKFLOW_CONFIG_MISSING,
                f"审批节点「{batch_label}」找不到发起人的本级部门负责人。请给发起人所在部门（或单据部门）设置负责人，且负责人不能是发起人本人",
            )
        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"审批节点「{batch_label}」未配置有效审批人",
        )
    return deduped


def _serialize_business_ticket(request, ticket: TicketRecord):
    from core.workflow.ticket_models import TicketApprovalRecord, TicketApprovalBatch

    username = _get_request_username(request)
    fields = _get_business_ticket(ticket)
    records = TicketApprovalRecord.objects.filter(ticket=ticket).order_by("batch_no", "sys_create_datetime")
    current_approvers = records.filter(status=TicketApprovalRecord.APPROVAL_STATUS_PENDING)
    history = records.exclude(status=TicketApprovalRecord.APPROVAL_STATUS_PENDING)
    can_approve = current_approvers.filter(approver=username).exists()
    current_record = current_approvers.filter(approver=username).first()
    allow_transfer = False
    if current_record:
        allow_transfer = TicketApprovalBatch.objects.filter(
            workflow_id=ticket.workflow_id,
            state_id=ticket.state_id,
            batch_no=current_record.batch_no,
            allow_transfer=True,
        ).exists()
    workflow = Workflow.objects.filter(id=ticket.workflow_id).first()
    state = State.objects.filter(id=ticket.state_id).first()
    workflow_states = list(
        State.objects.filter(workflow_id=ticket.workflow_id)
        .order_by("order_id", "sys_create_datetime")
    )
    batch_configs = list(
        TicketApprovalBatch.objects.filter(workflow_id=ticket.workflow_id)
        .select_related("state")
        .order_by("state_id", "batch_no")
    )

    history_by_state = {}
    for item in history:
        history_by_state.setdefault(str(item.state_id), []).append(item)

    current_by_state = {}
    for item in current_approvers:
        current_by_state.setdefault(str(item.state_id), []).append(item)

    batches_by_state = {}
    approval_mode_label_map = {
        TicketApprovalBatch.APPROVAL_MODE_SERIAL: "串行审批",
        TicketApprovalBatch.APPROVAL_MODE_PARALLEL: "并行审批",
        TicketApprovalBatch.APPROVAL_MODE_CONDITIONAL: "条件审批",
    }
    approver_type_label_map = {
        1: "指定用户",
        2: "多用户",
        4: "指定角色",
        5: "上一级部门经理",
        6: "发起人",
        7: "本级部门负责人",
    }
    for batch in batch_configs:
        batches_by_state.setdefault(str(batch.state_id), []).append(batch)

    current_order = state.order_id if state else 0
    workflow_nodes = []
    for workflow_state in workflow_states:
        state_id = str(workflow_state.id)
        history_records = history_by_state.get(state_id, [])
        pending_records = current_by_state.get(state_id, [])
        state_batches = batches_by_state.get(state_id, [])

        node_status = "pending"
        approver_names = []
        configured_approvers = []
        batch_names = []
        approval_mode_labels = []
        comment = ""
        approval_time = None

        for batch in state_batches:
            batch_names.append(batch.batch_name or f"第{batch.batch_no}批")
            approval_mode_labels.append(approval_mode_label_map.get(batch.approval_mode, str(batch.approval_mode)))
            approver_text = (batch.approvers or "").strip()
            if approver_text:
                configured_approvers.append(
                    f"{approver_type_label_map.get(batch.approver_type_id, str(batch.approver_type_id))}: {approver_text}"
                )
            else:
                configured_approvers.append(
                    approver_type_label_map.get(batch.approver_type_id, str(batch.approver_type_id))
                )

        if pending_records:
            node_status = "current"
            approver_names = [item.approver_name or item.approver for item in pending_records]
        elif history_records:
            if any(item.status == TicketApprovalRecord.APPROVAL_STATUS_REJECTED for item in history_records):
                node_status = "rejected"
            elif any(item.status == TicketApprovalRecord.APPROVAL_STATUS_TRANSFERRED for item in history_records):
                node_status = "transferred"
            elif all(item.status in {
                TicketApprovalRecord.APPROVAL_STATUS_APPROVED,
                TicketApprovalRecord.APPROVAL_STATUS_SKIPPED,
            } for item in history_records):
                node_status = "approved"
            else:
                node_status = "done"

            approver_names = [item.approver_name or item.approver for item in history_records]
            latest_record = history_records[-1]
            comment = latest_record.comment or ""
            approval_at = latest_record.approval_time or latest_record.sys_update_datetime or latest_record.sys_create_datetime
            approval_time = approval_at.isoformat() if approval_at else None
        elif workflow_state.type_id == 1:
            node_status = "start"
        elif workflow_state.type_id == 2 and fields.get("business_status") in {"approved", "completed"}:
            node_status = "finished"
        elif workflow_state.order_id < current_order:
            node_status = "approved"

        workflow_nodes.append({
            "state_id": state_id,
            "state_name": workflow_state.name,
            "type_id": workflow_state.type_id,
            "order_id": workflow_state.order_id,
            "status": node_status,
            "batch_names": batch_names,
            "approval_mode_labels": approval_mode_labels,
            "configured_approvers": configured_approvers,
            "approvers": approver_names,
            "comment": comment,
            "approval_time": approval_time,
        })

    return {
        "ticket_id": str(ticket.id),
        "title": ticket.title,
        "workflow_id": ticket.workflow_id,
        "workflow_name": workflow.name if workflow else "",
        "state_id": ticket.state_id,
        "state_name": state.name if state else "",
        "business_type": fields.get("business_type", ""),
        "business_id": fields.get("business_id", ""),
        "business_number": fields.get("business_number", ""),
        "business_status": fields.get("business_status", ""),
        "current_approvers": [ApprovalRecordSchemaOut.from_orm(item) for item in current_approvers],
        "approval_history": [ApprovalRecordSchemaOut.from_orm(item) for item in history],
        "workflow_nodes": workflow_nodes,
        "can_approve": can_approve,
        "can_transfer": allow_transfer,
    }


def _serialize_business_binding(binding: WorkflowBusinessBinding):
    return {
        "id": str(binding.id),
        "workflow_id": str(binding.workflow_id),
        "workflow_name": binding.workflow.name if binding.workflow else "",
        "business_type": binding.business_type,
        "enabled": binding.enabled,
        "priority": binding.priority,
        "remark": binding.remark,
    }


def _sync_business_document_status_by_reference(business_type: str, business_id: str, status: str):
    if not business_type or not business_id:
        return
    # 项目管理：状态枚举与进销存不同，走专用回写（落行/关项）
    if business_type == "project_budget_adjustment":
        from core.erp.project_workflow_service import sync_budget_adjustment_from_workflow

        sync_budget_adjustment_from_workflow(business_id, status)
        return
    if business_type == "project_close":
        from core.erp.project_workflow_service import sync_close_request_from_workflow

        sync_close_request_from_workflow(business_id, status)
        return
    model = BUSINESS_DOCUMENT_MODELS.get(business_type)
    if not model:
        return
    document = model.objects.filter(id=business_id).first()
    if not document or not hasattr(document, "status"):
        return
    old_status = document.status
    if (
        business_type == "sales_order"
        and status in ("approved", "processing", "completed")
        and old_status not in ("approved", "processing", "completed")
    ):
        from core.erp.credit_service import assert_client_credit

        assert_client_credit(document.client_id, additional_amount=document.total_amount)
    if (
        business_type == "purchase_order"
        and status in ("approved", "processing", "completed")
        and old_status not in ("approved", "processing", "completed")
    ):
        from core.erp.credit_service import assert_supplier_credit

        assert_supplier_credit(document.supplier_id, additional_amount=document.total_amount)

    document.status = status
    document.save(update_fields=["status", "sys_update_datetime"])
    if (
        business_type in ("sales_order", "purchase_order")
        and status == "approved"
        and old_status != "approved"
    ):
        from core.erp.fulfillment_service import maybe_auto_stock_after_order_approved

        maybe_auto_stock_after_order_approved(document)
    if business_type == "purchase_in" and old_status != "approved" and status == "approved":
        from datetime import datetime

        from core.erp.fulfillment_service import (
            sync_purchase_order_fulfillment_status,
            validate_purchase_in_against_order,
        )
        from core.erp.outbound_service import apply_inbound_line

        if document.purchase_order_id:
            validate_purchase_in_against_order(
                str(document.purchase_order_id),
                list(document.items.all()),
                exclude_purchase_in_id=str(document.id),
            )

        for item in document.items.select_related("goods").all():
            goods = item.goods

            def _sync_batch(batch, _item=item):
                if _item.batch_id != batch.id:
                    _item.batch = batch
                    _item.save(update_fields=["batch"])

            apply_inbound_line(
                warehouse_id=document.warehouse_id,
                goods=goods,
                quantity=item.quantity,
                business_type="purchase_in",
                order_type="purchase_in",
                order_id=str(document.id),
                order_number=document.number,
                flow_date=datetime.combine(document.in_date, datetime.now().time()),
                unit_price=item.price,
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                production_date=getattr(item, "production_date", None) or document.in_date,
                batch_number=getattr(item, "batch_number", None),
                supplier_batch_no=getattr(item, "supplier_batch_no", None),
                expiration_date=getattr(item, "expiration_date", None),
                sync_item_batch=_sync_batch,
            )
        if document.purchase_order_id:
            sync_purchase_order_fulfillment_status(str(document.purchase_order_id))
    elif business_type == "purchase_return" and old_status != "approved" and status == "approved":
        from datetime import datetime

        from core.erp.outbound_service import apply_outbound_line

        for item in document.items.select_related("goods").all():
            apply_outbound_line(
                warehouse_id=document.warehouse_id,
                goods=item.goods,
                quantity=item.quantity,
                business_type="purchase_return",
                order_type="purchase_return",
                order_id=str(document.id),
                order_number=document.number,
                flow_date=datetime.combine(document.return_date, datetime.now().time()),
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                use_cost_as_price=True,
            )
    elif business_type == "sales_out" and old_status != "approved" and status == "approved":
        from datetime import datetime

        from core.erp.fulfillment_service import (
            sync_sales_order_fulfillment_status,
            validate_sales_out_against_order,
        )
        from core.erp.outbound_service import apply_outbound_line

        if document.sales_order_id:
            validate_sales_out_against_order(
                str(document.sales_order_id),
                list(document.items.all()),
                exclude_sales_out_id=str(document.id),
            )

        for item in document.items.select_related("goods").all():
            result = apply_outbound_line(
                warehouse_id=document.warehouse_id,
                goods=item.goods,
                quantity=item.quantity,
                business_type="sales_out",
                order_type="sales_out",
                order_id=str(document.id),
                order_number=document.number,
                flow_date=datetime.combine(document.out_date, datetime.now().time()),
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                use_cost_as_price=True,
            )
            if not result.skipped and result.unit_cost is not None:
                item.cost_price = result.unit_cost
                item.save(update_fields=["cost_price", "sys_update_datetime"])
        if document.sales_order_id:
            sync_sales_order_fulfillment_status(str(document.sales_order_id))
    elif business_type == "sales_return" and old_status != "approved" and status == "approved":
        from datetime import datetime

        from core.erp.cost_service import resolve_sales_return_unit_cost
        from core.erp.goods_model import Goods, Inventory
        from core.erp.outbound_service import apply_inbound_line, get_goods_type

        for item in document.items.select_related("goods").all():
            goods = item.goods
            unit_cost = item.price
            if get_goods_type(goods) != Goods.GoodsType.PACKAGE:
                inventory, _ = Inventory.objects.get_or_create(
                    warehouse_id=document.warehouse_id,
                    goods_id=item.goods_id,
                    defaults={"total_quantity": 0, "initial_quantity": 0},
                )
                unit_cost = resolve_sales_return_unit_cost(
                    inventory=inventory,
                    goods_id=item.goods_id,
                    batch=None,
                    sales_out=document.sales_out,
                )

            def _sync_batch(batch, _item=item):
                if _item.batch_id != batch.id:
                    _item.batch = batch
                    _item.save(update_fields=["batch"])

            apply_inbound_line(
                warehouse_id=document.warehouse_id,
                goods=goods,
                quantity=item.quantity,
                business_type="sales_return",
                order_type="sales_return",
                order_id=str(document.id),
                order_number=document.number,
                flow_date=datetime.combine(document.return_date, datetime.now().time()),
                unit_price=unit_cost,
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                production_date=document.return_date,
                sync_item_batch=_sync_batch,
            )
    elif business_type == "stock_in" and old_status != "approved" and status == "approved":
        from datetime import datetime

        from core.erp.outbound_service import apply_inbound_line

        for item in document.items.select_related("goods").all():
            goods = item.goods

            def _sync_batch(batch, _item=item):
                if _item.batch_id != batch.id:
                    _item.batch = batch
                    _item.save(update_fields=["batch"])

            apply_inbound_line(
                warehouse_id=document.warehouse_id,
                goods=goods,
                quantity=item.quantity,
                business_type="other_in",
                order_type="other_in",
                order_id=str(document.id),
                order_number=document.number,
                flow_date=datetime.combine(document.in_date, datetime.now().time()),
                unit_price=item.price,
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                production_date=getattr(item, "production_date", None) or document.in_date,
                batch_number=getattr(item, "batch_number", None),
                supplier_batch_no=getattr(item, "supplier_batch_no", None),
                expiration_date=getattr(item, "expiration_date", None),
                sync_item_batch=_sync_batch,
            )
    elif business_type == "stock_out" and old_status != "approved" and status == "approved":
        from datetime import datetime

        from core.erp.outbound_service import apply_outbound_line

        for item in document.items.select_related("goods").all():
            apply_outbound_line(
                warehouse_id=document.warehouse_id,
                goods=item.goods,
                quantity=item.quantity,
                business_type="other_out",
                order_type="other_out",
                order_id=str(document.id),
                order_number=document.number,
                flow_date=datetime.combine(document.out_date, datetime.now().time()),
                price=item.price,
                preferred_batch_id=str(item.batch_id) if item.batch_id else None,
                use_cost_as_price=False,
            )

    # 收付款/收支：工作流改状态时同步账户与核销副作用
    if business_type == "payment":
        from core.erp.finance_api import _sync_payment_status_side_effects

        _sync_payment_status_side_effects(document, old_status, status)
    elif business_type == "receipt":
        from core.erp.finance_api import _sync_receipt_status_side_effects

        _sync_receipt_status_side_effects(document, old_status, status)
    elif business_type == "charge":
        from core.erp.finance_api import _sync_charge_status_side_effects

        _sync_charge_status_side_effects(document, old_status, status)

    # 采购入库 / 销售出库 / 退货：工作流审批路径同步简易总账凭证
    if business_type == "purchase_in":
        from core.erp.ledger_service import sync_purchase_in_voucher

        sync_purchase_in_voucher(document, old_status, status)
    elif business_type == "sales_out":
        from core.erp.ledger_service import sync_sales_out_voucher

        sync_sales_out_voucher(document, old_status, status)
    elif business_type == "purchase_return":
        from core.erp.ledger_service import sync_purchase_return_voucher

        sync_purchase_return_voucher(document, old_status, status)
    elif business_type == "sales_return":
        from core.erp.ledger_service import sync_sales_return_voucher

        sync_sales_return_voucher(document, old_status, status)


def _sync_business_document_status(ticket: TicketRecord, status: str):
    fields = _get_business_ticket(ticket)
    business_type = fields.get("business_type")
    business_id = fields.get("business_id")
    _sync_business_document_status_by_reference(business_type, business_id, status)
    _upsert_ticket_field(ticket, "business_status", status)


def _serialize_auto_approved_business_ticket(
    business_type: str,
    business_id: str,
    title: str,
    business_number: str,
):
    return {
        "ticket_id": "",
        "title": title,
        "workflow_id": "",
        "workflow_name": "",
        "state_id": "",
        "state_name": "自动通过",
        "business_type": business_type,
        "business_id": business_id,
        "business_number": business_number,
        "business_status": "approved",
        "current_approvers": [],
        "approval_history": [],
        "workflow_nodes": [],
        "can_approve": False,
        "can_transfer": False,
    }


def _create_first_batch_records(ticket: TicketRecord):
    from core.workflow.ticket_models import TicketApprovalBatch

    batch = TicketApprovalBatch.objects.filter(
        workflow_id=ticket.workflow_id,
        state_id=ticket.state_id,
    ).order_by("batch_no").first()
    if batch:
        _create_batch_approval_records(ticket, batch)
    else:
        state = State.objects.filter(id=ticket.state_id).first()
        if not state or state.type_id == 2:
            return

        if state.type_id == 1:
            transition = Transition.objects.filter(
                workflow_id=ticket.workflow_id,
                source_state_id=ticket.state_id,
                attribute_type_id=1,
            ).order_by("sys_create_datetime").first()
            if not transition:
                transition = Transition.objects.filter(
                    workflow_id=ticket.workflow_id,
                    source_state_id=ticket.state_id,
                ).order_by("sys_create_datetime").first()

            if not transition:
                raise_business_error(
                    ErrorCode.WORKFLOW_CONFIG_MISSING,
                    f"初始状态 {state.name} 未配置审批批次，且未配置默认流转",
                )

            destination_state = State.objects.filter(id=transition.destination_state_id).first()
            ticket.state_id = transition.destination_state_id
            if destination_state:
                ticket.participant_type_id = destination_state.participant_type_id
                ticket.participant = destination_state.participant
            ticket.save(update_fields=["state_id", "participant_type_id", "participant", "sys_update_datetime"])
            _log_ticket_action(ticket, "system", f"自动跳过空开始节点 {state.name}", ticket.state_id)

            if destination_state and destination_state.type_id == 2:
                _sync_business_document_status(ticket, "approved")
                return

            _create_first_batch_records(ticket)
            return

        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"状态 {state.name} 未配置审批批次",
        )


@router.post("/workflow/business-tickets", response=BusinessTicketOut, summary="业务单据提交审批")
def create_business_ticket(request, data: BusinessTicketCreateIn):
    with transaction.atomic():
        document = _get_business_document(data.business_type, data.business_id)
        title = data.title or f"{BUSINESS_DOCUMENT_LABELS.get(data.business_type, '业务单据')} {getattr(document, 'number', data.business_id)}"
        existing_ticket = _find_business_ticket(data.business_type, data.business_id)
        if existing_ticket and TicketApprovalRecord.objects.filter(
            ticket=existing_ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        ).exists():
            raise_business_error(ErrorCode.WORKFLOW_PENDING_EXISTS, "该业务单据已存在待审批流程")

        try:
            workflow = get_object_or_404(Workflow, id=data.workflow_id) if data.workflow_id else _resolve_bound_workflow(data.business_type)
        except BusinessException as exc:
            if exc.code != int(ErrorCode.WORKFLOW_CONFIG_MISSING):
                raise
            _sync_business_document_status_by_reference(data.business_type, data.business_id, "approved")
            return _serialize_auto_approved_business_ticket(
                business_type=data.business_type,
                business_id=data.business_id,
                title=title,
                business_number=getattr(document, "number", data.business_id),
            )

        init_state = State.objects.filter(workflow_id=workflow.id, type_id=1).order_by('order_id').first()
        if not init_state:
            _sync_business_document_status_by_reference(data.business_type, data.business_id, "approved")
            return _serialize_auto_approved_business_ticket(
                business_type=data.business_type,
                business_id=data.business_id,
                title=title,
                business_number=getattr(document, "number", data.business_id),
            )

        username = _get_request_username(request)
        ticket = TicketRecord.objects.create(
            title=title,
            workflow_id=str(workflow.id),
            sn=_generate_sn(),
            state_id=str(init_state.id),
            participant_type_id=init_state.participant_type_id,
            participant=init_state.participant,
            relation=_append_relation("", username),
        )
        TicketUser.objects.create(ticket=ticket, username=username, in_process=True, worked=False)
        _upsert_ticket_field(ticket, "business_type", data.business_type)
        _upsert_ticket_field(ticket, "business_id", data.business_id)
        _upsert_ticket_field(ticket, "business_number", getattr(document, "number", data.business_id))
        _upsert_ticket_field(ticket, "business_status", getattr(document, "status", ""))

        for key, value in data.data.items():
            _upsert_ticket_field(ticket, key, str(value))

        _log_ticket_action(ticket, username, "业务单据提交审批", init_state.id, data.data)
        _sync_business_document_status(ticket, "pending")
        # 已绑定流程时，审批人解析失败必须中断提交，不能当成“未配置流程”自动通过。
        _create_first_batch_records(ticket)
        return _serialize_business_ticket(request, ticket)


@router.get("/workflow/business-tickets/{business_type}/{business_id}", response=BusinessTicketOut, summary="获取业务单据审批信息")
def get_business_ticket(request, business_type: str, business_id: str):
    ticket = _find_business_ticket(business_type, business_id)
    if not ticket:
        raise_business_error(ErrorCode.WORKFLOW_TICKET_NOT_FOUND, "未找到该业务单据的审批记录", status_code=404)
    return _serialize_business_ticket(request, ticket)


@router.post("/workflow/tickets", response=TicketSchemaOut, summary="创建工单")
def create_ticket(request, data: TicketCreateIn):
    workflow = get_object_or_404(Workflow, id=data.workflow_id)
    init_state = State.objects.filter(workflow_id=workflow.id, type_id=1).first()
    if not init_state:
        raise_business_error(ErrorCode.WORKFLOW_CONFIG_MISSING, "工作流未配置初始状态")

    ticket = TicketRecord.objects.create(
        title=data.title,
        workflow_id=str(workflow.id),
        sn=_generate_sn(),
        state_id=str(init_state.id),
        participant_type_id=init_state.participant_type_id,
        participant=init_state.participant,
        relation=request.auth.username if hasattr(request, 'auth') else '',
    )
    TicketUser.objects.create(ticket=ticket, username=request.auth.username, in_process=True)
    # 记录初始表单数据
    for key, value in data.data.items():
        TicketCustomField.objects.create(
            name=key,
            field_key=key,
            ticket_id=ticket.id,
            field_type_id=0,
            text_value=str(value),
        )
    TicketFlowLog.objects.create(
        ticket_id=ticket.id,
        transition_id=0,
        suggestion="创建工单",
        participant=request.auth.username if hasattr(request, 'auth') else '',
        participant_type_id=init_state.participant_type_id,
        state_id=init_state.id,
        ticket_data=data.data,
    )
    return TicketSchemaOut(
        id=str(ticket.id),
        sn=ticket.sn,
        title=ticket.title,
        workflow_id=ticket.workflow_id,
        workflow_name="",
        state_id=ticket.state_id,
        state_name="",
        participant=ticket.participant,
        participant_type_id=ticket.participant_type_id,
    )


@router.get("/workflow/tickets", response=List[TicketSchemaOut], summary="获取工单列表")
@paginate(MyPagination)
def list_tickets(request, workflow_id: str = Query(None), state_id: str = Query(None)):
    qs = TicketRecord.objects.all()
    if workflow_id:
        qs = qs.filter(workflow_id=workflow_id)
    if state_id:
        qs = qs.filter(state_id=state_id)
    username = _get_request_username(request)
    return [_serialize_ticket_summary(item, username) for item in qs.order_by('-sys_create_datetime')]


@router.get("/workflow/tickets/todo", response=List[TicketSchemaOut], summary="获取待审批工单列表")
@paginate(MyPagination)
def get_todo_tickets(request, filters: TodoTicketFilter = Query(...)):
    """
    获取当前用户的待审批工单列表
    """
    from core.workflow.ticket_models import TicketApprovalRecord
    
    username = request.auth.username if hasattr(request, 'auth') else ''
    
    # 获取待审批记录
    pending_records = TicketApprovalRecord.objects.filter(
        approver=username,
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
    ).values_list('ticket_id', flat=True)
    
    # 获取对应工单
    qs = TicketRecord.objects.filter(id__in=pending_records)
    
    if filters.workflow_id:
        qs = qs.filter(workflow_id=filters.workflow_id)
    if filters.keyword:
        qs = qs.filter(title__icontains=filters.keyword)
    
    return [_serialize_ticket_summary(item, username) for item in qs.order_by('-sys_create_datetime')]


@router.get("/workflow/tickets/done", response=List[TicketSchemaOut], summary="获取已审批工单列表")
@paginate(MyPagination)
def get_done_tickets(request, filters: DoneTicketFilter = Query(...)):
    """
    获取当前用户的已审批工单列表
    """
    from core.workflow.ticket_models import TicketApprovalRecord
    
    username = request.auth.username if hasattr(request, 'auth') else ''
    
    # 获取已审批记录（非待审批状态）
    done_records_qs = TicketApprovalRecord.objects.filter(
        approver=username
    ).exclude(
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
    )
    if filters.status is not None:
        done_records_qs = done_records_qs.filter(status=filters.status)
    done_records = done_records_qs.values_list('ticket_id', flat=True)
    
    # 获取对应工单
    qs = TicketRecord.objects.filter(id__in=done_records)
    
    if filters.workflow_id:
        qs = qs.filter(workflow_id=filters.workflow_id)
    if filters.keyword:
        qs = qs.filter(title__icontains=filters.keyword)
    
    return [_serialize_ticket_summary(item, username) for item in qs.order_by('-sys_create_datetime')]


@router.get("/workflow/tickets/created", response=List[TicketSchemaOut], summary="获取我创建的工单列表")
@paginate(MyPagination)
def get_created_tickets(request, workflow_id: str = Query(None), keyword: str = Query(None)):
    """
    获取当前用户创建的工单列表
    """
    username = request.auth.username if hasattr(request, 'auth') else ''
    
    qs = TicketRecord.objects.filter(relation__contains=username)
    
    if workflow_id:
        qs = qs.filter(workflow_id=workflow_id)
    if keyword:
        qs = qs.filter(title__icontains=keyword)
    
    return [_serialize_ticket_summary(item, username) for item in qs.order_by('-sys_create_datetime')]


@router.get("/workflow/tickets/statistics", response=TicketStatisticsOut, summary="获取工单统计")
def get_ticket_statistics(request):
    """
    获取当前用户的工单统计信息
    """
    from core.workflow.ticket_models import TicketApprovalRecord
    
    username = request.auth.username if hasattr(request, 'auth') else ''
    
    todo_queryset = TicketApprovalRecord.objects.filter(
        approver=username,
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
    )
    todo_count = todo_queryset.count()
    
    done_queryset = TicketApprovalRecord.objects.filter(
        approver=username
    ).exclude(
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
    )
    done_count = done_queryset.count()
    
    created_queryset = TicketRecord.objects.filter(relation__contains=username)
    created_count = created_queryset.count()

    now = datetime.now()
    overdue_cutoff = now.replace(microsecond=0) - timedelta(hours=24)
    overdue_todos = todo_queryset.filter(sys_create_datetime__lte=overdue_cutoff).count()
    today_dones = done_queryset.filter(approval_time__date=now.date()).count()

    workflow_stats = {}
    workflow_names = {
        str(item.id): item.name
        for item in Workflow.objects.filter(
            id__in=set(
                list(todo_queryset.values_list("workflow_id", flat=True))
                + list(done_queryset.values_list("workflow_id", flat=True))
                + list(created_queryset.values_list("workflow_id", flat=True))
            )
        )
    }

    for record in todo_queryset:
        item = workflow_stats.setdefault(record.workflow_id, {"todo": 0, "done": 0, "created": 0})
        item["todo"] += 1
    for record in done_queryset:
        item = workflow_stats.setdefault(record.workflow_id, {"todo": 0, "done": 0, "created": 0})
        item["done"] += 1
    for ticket in created_queryset:
        item = workflow_stats.setdefault(ticket.workflow_id, {"todo": 0, "done": 0, "created": 0})
        item["created"] += 1

    result_stats = {
        "approved": done_queryset.filter(status=TicketApprovalRecord.APPROVAL_STATUS_APPROVED).count(),
        "rejected": done_queryset.filter(status=TicketApprovalRecord.APPROVAL_STATUS_REJECTED).count(),
        "transferred": done_queryset.filter(status=TicketApprovalRecord.APPROVAL_STATUS_TRANSFERRED).count(),
    }
    
    return {
        "total_todos": todo_count,
        "total_dones": done_count,
        "total_created": created_count,
        "overdue_todos": overdue_todos,
        "today_dones": today_dones,
        "by_workflow": [
            {
                "workflow_id": workflow_id,
                "workflow_name": workflow_names.get(workflow_id, workflow_id),
                "todo": values["todo"],
                "done": values["done"],
                "created": values["created"],
            }
            for workflow_id, values in workflow_stats.items()
        ],
        "by_result": result_stats,
    }


# ========== 审批操作 ==========

@router.post("/workflow/tickets/{ticket_id}/approve", summary="审批通过")
def approve_ticket(request, ticket_id: str, data: ApprovalActionIn):
    """
    审批通过操作
    """
    from core.workflow.ticket_models import TicketApprovalRecord
    
    with transaction.atomic():
        username = request.auth.username if hasattr(request, 'auth') else ''
        ticket = get_object_or_404(TicketRecord, id=ticket_id)

        record = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            approver=username,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
        ).first()

        if not record:
            raise_business_error(ErrorCode.WORKFLOW_APPROVAL_FORBIDDEN, "您没有该工单的审批权限或已审批", status_code=403)

        record.status = TicketApprovalRecord.APPROVAL_STATUS_APPROVED
        record.comment = data.comment
        record.approval_time = datetime.now()
        record.save()
        _log_ticket_action(ticket, username, f"审批通过: {data.comment or '同意'}", ticket.state_id)

        _check_and_transition(ticket, record.batch_no)

        return response_success("审批通过")


@router.post("/workflow/tickets/{ticket_id}/reject", summary="审批拒绝")
def reject_ticket(request, ticket_id: str, data: ApprovalActionIn):
    """
    审批拒绝操作
    """
    from core.workflow.ticket_models import TicketApprovalRecord
    
    with transaction.atomic():
        username = request.auth.username if hasattr(request, 'auth') else ''
        ticket = get_object_or_404(TicketRecord, id=ticket_id)

        record = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            approver=username,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
        ).first()

        if not record:
            raise_business_error(ErrorCode.WORKFLOW_APPROVAL_FORBIDDEN, "您没有该工单的审批权限或已审批", status_code=403)

        record.status = TicketApprovalRecord.APPROVAL_STATUS_REJECTED
        record.comment = data.comment
        record.approval_time = datetime.now()
        record.save()
        _log_ticket_action(ticket, username, f"审批拒绝: {data.comment or '拒绝'}", ticket.state_id)

        _transition_to_rejected_state(ticket)
        _sync_business_document_status(ticket, 'draft')

        return response_success("审批已拒绝")


@router.post("/workflow/tickets/{ticket_id}/transfer", summary="审批转交")
def transfer_ticket(request, ticket_id: str, data: ApprovalActionIn):
    """
    审批转交操作
    """
    from core.workflow.ticket_models import TicketApprovalRecord
    
    with transaction.atomic():
        username = request.auth.username if hasattr(request, 'auth') else ''
        ticket = get_object_or_404(TicketRecord, id=ticket_id)

        if not data.transfer_to:
            raise_business_error(ErrorCode.WORKFLOW_TRANSFER_REQUIRED, "请指定转交对象")

        record = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            approver=username,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
        ).first()

        if not record:
            raise_business_error(ErrorCode.WORKFLOW_APPROVAL_FORBIDDEN, "您没有该工单的审批权限或已审批", status_code=403)

        from core.workflow.ticket_models import TicketApprovalBatch

        batch_config = TicketApprovalBatch.objects.filter(
            workflow_id=ticket.workflow_id,
            state_id=ticket.state_id,
            batch_no=record.batch_no,
        ).first()
        if batch_config and batch_config.transfer_scope:
            allowed_users = [item.strip() for item in batch_config.transfer_scope.split(',') if item.strip()]
            if allowed_users and data.transfer_to not in allowed_users:
                raise_business_error(ErrorCode.WORKFLOW_APPROVAL_FORBIDDEN, "不允许转交给该用户", status_code=403)

        record.status = TicketApprovalRecord.APPROVAL_STATUS_TRANSFERRED
        record.comment = data.comment
        record.transferred_to = data.transfer_to
        record.approval_time = datetime.now()
        record.save()
        _log_ticket_action(ticket, username, f"审批转交给 {data.transfer_to}: {data.comment or ''}", ticket.state_id)

        TicketApprovalRecord.objects.create(
            ticket=ticket,
            workflow_id=record.workflow_id,
            state_id=record.state_id,
            state_name=record.state_name,
            approver_type_id=record.approver_type_id,
            approver=data.transfer_to,
            approver_name=_get_user_display_name(data.transfer_to),
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
            batch_no=record.batch_no,
            is_required=record.is_required,
            transferred_from=username
        )
        from core.workflow.workflow_notify_service import schedule_notify_approvers
        schedule_notify_approvers(str(ticket.id), trigger="transferred")

        return response_success(f"已转交给 {data.transfer_to}")


@router.get("/workflow/tickets/{ticket_id}/notify-logs", response=List[NotifyLogOut], summary="审批推送日志")
def list_ticket_notify_logs(request, ticket_id: str):
    from core.workflow.ticket_models import WorkflowApprovalNotifyLog

    get_object_or_404(TicketRecord, id=ticket_id)
    logs = WorkflowApprovalNotifyLog.objects.filter(
        ticket_id=ticket_id,
        is_deleted=False,
    ).order_by("-sys_create_datetime")[:100]
    return [
        {
            "id": str(item.id),
            "channel": item.channel,
            "recipient_username": item.recipient_username,
            "status": item.status,
            "title": item.title,
            "summary": item.summary,
            "detail_url": item.detail_url,
            "error_message": item.error_message,
            "provider_msg_id": item.provider_msg_id,
            "trigger": item.trigger,
            "sys_create_datetime": item.sys_create_datetime,
        }
        for item in logs
    ]


@router.post("/workflow/tickets/{ticket_id}/notify-remind", summary="催办：重推待审卡片")
@idempotent(ttl=3600, scope="workflow_notify_remind")
def remind_ticket_notify(request, ticket_id: str, data: NotifyRemindIn):
    from core.workflow.ticket_models import TicketApprovalRecord
    from core.workflow.workflow_notify_service import is_workflow_notify_enabled, notify_approvers_for_ticket

    ticket = get_object_or_404(TicketRecord, id=ticket_id)
    if not is_workflow_notify_enabled():
        raise_business_error(ErrorCode.WORKFLOW_CONFIG_MISSING, "未开启审批 IM 卡片推送")
    if not TicketApprovalRecord.objects.filter(
        ticket=ticket,
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
    ).exists():
        raise_business_error(ErrorCode.WORKFLOW_APPROVAL_FORBIDDEN, "当前无待审批人可催办")

    channels = data.channels if data.channels else None
    result = notify_approvers_for_ticket(ticket, trigger="remind", channels=channels)
    return response_success("催办已发送", result)


@router.get("/workflow/tickets/{ticket_id}/approval-info", summary="获取工单审批信息")
def get_ticket_approval_info(request, ticket_id: str):
    """
    获取工单的详细审批信息，包括当前审批人和审批历史
    """
    from core.workflow.ticket_models import TicketApprovalRecord
    
    ticket = get_object_or_404(TicketRecord, id=ticket_id)
    username = request.auth.username if hasattr(request, 'auth') else ''
    
    # 获取所有审批记录
    records = TicketApprovalRecord.objects.filter(ticket=ticket).order_by('batch_no', 'sys_create_datetime')
    
    # 当前待审批人
    current_approvers = records.filter(status=TicketApprovalRecord.APPROVAL_STATUS_PENDING)
    
    # 审批历史
    history = records.exclude(status=TicketApprovalRecord.APPROVAL_STATUS_PENDING)
    
    # 检查当前用户是否可以审批
    can_approve = records.filter(
        approver=username,
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING
    ).exists()
    
    # 检查是否可以转交
    pending_record = records.filter(
        approver=username,
        status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
    ).first()
    can_transfer = False
    if pending_record:
        from core.workflow.ticket_models import TicketApprovalBatch

        can_transfer = TicketApprovalBatch.objects.filter(
            workflow_id=ticket.workflow_id,
            state_id=ticket.state_id,
            batch_no=pending_record.batch_no,
            allow_transfer=True,
        ).exists()
    
    return {
        "ticket_id": ticket_id,
        "current_approvers": [ApprovalRecordSchemaOut.from_orm(r) for r in current_approvers],
        "approval_history": [ApprovalRecordSchemaOut.from_orm(r) for r in history],
        "can_approve": can_approve,
        "can_transfer": can_transfer,
    }


@router.get("/workflow/tickets/{ticket_id}", response=TicketSchemaOut, summary="获取工单详情")
def get_ticket(request, ticket_id: str):
    ticket = get_object_or_404(TicketRecord, id=ticket_id)
    return _serialize_ticket_summary(ticket, _get_request_username(request))


@router.post("/workflow/tickets/{ticket_id}/actions", response=TicketSchemaOut, summary="执行流转操作")
def ticket_action(request, ticket_id: str, data: TicketActionIn):
    ticket = get_object_or_404(TicketRecord, id=ticket_id)
    transition = get_object_or_404(Transition, id=data.transition_id, workflow_id=ticket.workflow_id)
    # 目的状态校验
    dest_state = get_object_or_404(State, id=transition.destination_state_id)

    # 简化校验：实际应校验必填字段与权限
    ticket.state_id = str(dest_state.id)
    ticket.participant_type_id = dest_state.participant_type_id
    ticket.participant = dest_state.participant
    ticket.save()

    TicketFlowLog.objects.create(
        ticket_id=ticket.id,
        transition_id=transition.id,
        suggestion=data.suggestion,
        participant=request.auth.username if hasattr(request, 'auth') else '',
        participant_type_id=dest_state.participant_type_id,
        state_id=dest_state.id,
        ticket_data=data.data,
    )
    return TicketSchemaOut(
        id=str(ticket.id),
        sn=ticket.sn,
        title=ticket.title,
        workflow_id=ticket.workflow_id,
        workflow_name="",
        state_id=ticket.state_id,
        state_name="",
        participant=ticket.participant,
        participant_type_id=ticket.participant_type_id,
    )


@router.get("/workflow/tickets/{ticket_id}/logs", response=List[TicketFlowLogSchema], summary="工单流转日志")
def ticket_logs(request, ticket_id: str):
    qs = TicketFlowLog.objects.filter(ticket_id=ticket_id).order_by('-sys_create_datetime')
    return [TicketFlowLogSchema.from_orm(item) for item in qs]


# ========== 审批批次配置管理 ==========

@router.get("/workflow/approval-batches", response=List[ApprovalBatchSchemaOut], summary="获取审批批次配置列表")
@paginate(MyPagination)
def list_approval_batches(request, workflow_id: str = Query(None), state_id: str = Query(None)):
    """获取审批批次配置列表"""
    from core.workflow.ticket_models import TicketApprovalBatch
    
    qs = TicketApprovalBatch.objects.all()
    if workflow_id:
        qs = qs.filter(workflow_id=workflow_id)
    if state_id:
        qs = qs.filter(state_id=state_id)
    return qs.order_by('workflow_id', 'state_id', 'batch_no')


@router.post("/workflow/approval-batches", response=ApprovalBatchSchemaOut, summary="创建审批批次配置")
def create_approval_batch(request, data: ApprovalBatchSchemaIn):
    """创建审批批次配置"""
    from core.workflow.ticket_models import TicketApprovalBatch

    # 校验工作流和状态存在
    get_object_or_404(Workflow, id=data.workflow_id)
    get_object_or_404(State, id=data.state_id)

    if data.approval_mode not in SUPPORTED_APPROVAL_MODE_IDS:
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "当前仅支持串行审批和并行审批")
    if data.approver_type_id not in SUPPORTED_APPROVER_TYPE_IDS:
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "当前仅支持指定用户、指定角色、上一级部门经理、本级部门负责人或发起人审批")
    if data.approver_type_id in {1, 2, 4} and not (data.approvers or "").strip():
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "当前审批人类型必须配置审批对象")

    return create(request, data, TicketApprovalBatch)


@router.put("/workflow/approval-batches/{batch_id}", response=ApprovalBatchSchemaOut, summary="更新审批批次配置")
def update_approval_batch(request, batch_id: str, data: ApprovalBatchSchemaIn):
    """更新审批批次配置"""
    from core.workflow.ticket_models import TicketApprovalBatch

    if data.approval_mode not in SUPPORTED_APPROVAL_MODE_IDS:
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "当前仅支持串行审批和并行审批")
    if data.approver_type_id not in SUPPORTED_APPROVER_TYPE_IDS:
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "当前仅支持指定用户、指定角色、上一级部门经理、本级部门负责人或发起人审批")
    if data.approver_type_id in {1, 2, 4} and not (data.approvers or "").strip():
        raise_business_error(ErrorCode.COMMON_BAD_REQUEST, "当前审批人类型必须配置审批对象")

    return update(request, batch_id, data, TicketApprovalBatch)


@router.delete("/workflow/approval-batches/{batch_id}", summary="删除审批批次配置")
def delete_approval_batch(request, batch_id: str):
    """删除审批批次配置"""
    from core.workflow.ticket_models import TicketApprovalBatch
    
    delete(batch_id, TicketApprovalBatch)
    return response_success("删除成功")


# ========== 辅助函数 ==========

def _check_and_transition(ticket, current_batch_no):
    """
    检查当前批次是否全部审批通过，如果是则流转到下一节点
    """
    from core.workflow.ticket_models import TicketApprovalRecord, TicketApprovalBatch
    
    # 获取当前批次的所有审批记录
    batch_records = TicketApprovalRecord.objects.filter(
        ticket=ticket,
        batch_no=current_batch_no
    )
    
    # 检查是否全部通过
    total = batch_records.count()
    approved = batch_records.filter(status=TicketApprovalRecord.APPROVAL_STATUS_APPROVED).count()
    
    # 获取批次配置
    batch_config = TicketApprovalBatch.objects.filter(
        workflow_id=ticket.workflow_id,
        state_id=ticket.state_id,
        batch_no=current_batch_no
    ).first()
    
    if not batch_config:
        return

    if batch_config.approval_mode == TicketApprovalBatch.APPROVAL_MODE_SERIAL:
        approvers = _resolve_batch_approvers(ticket, batch_config)
        pending_exists = batch_records.filter(status=TicketApprovalRecord.APPROVAL_STATUS_PENDING).exists()
        if approved >= len(approvers):
            next_batch = TicketApprovalBatch.objects.filter(
                workflow_id=ticket.workflow_id,
                state_id=ticket.state_id,
                batch_no=current_batch_no + 1
            ).first()
            if next_batch:
                _create_batch_approval_records(ticket, next_batch)
            else:
                _transition_to_next_state(ticket)
            return

        if not pending_exists:
            _create_batch_approval_records(ticket, batch_config, serial_step_index=approved)
        return

    if batch_config.approval_mode not in SUPPORTED_APPROVAL_MODE_IDS:
        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"审批批次 {batch_config.batch_name or batch_config.batch_no} 的审批方式暂不支持",
        )

    approvers = _resolve_batch_approvers(ticket, batch_config)
    total = max(total, len(approvers))
    pass_rate = (approved / total * 100) if total > 0 else 0

    if pass_rate >= batch_config.pass_condition:
        next_batch = TicketApprovalBatch.objects.filter(
            workflow_id=ticket.workflow_id,
            state_id=ticket.state_id,
            batch_no=current_batch_no + 1
        ).first()

        if next_batch:
            _create_batch_approval_records(ticket, next_batch)
        else:
            _transition_to_next_state(ticket)


def _create_batch_approval_records(ticket, batch_config, serial_step_index: int | None = None):
    """
    为指定批次创建审批记录
    """
    from core.workflow.ticket_models import TicketApprovalRecord, TicketApprovalBatch

    approvers = _resolve_batch_approvers(ticket, batch_config)
    existing_records = TicketApprovalRecord.objects.filter(ticket=ticket, batch_no=batch_config.batch_no)
    state_name = batch_config.state.name if hasattr(batch_config, 'state') else ''

    if batch_config.approval_mode == TicketApprovalBatch.APPROVAL_MODE_SERIAL:
        if serial_step_index is None:
            serial_step_index = 0
        if serial_step_index >= len(approvers):
            return
        if existing_records.filter(status=TicketApprovalRecord.APPROVAL_STATUS_PENDING).exists():
            return

        approver = approvers[serial_step_index]
        TicketApprovalRecord.objects.create(
            ticket=ticket,
            workflow_id=ticket.workflow_id,
            state_id=batch_config.state_id,
            state_name=state_name,
            approver_type_id=batch_config.approver_type_id,
            approver=approver,
            approver_name=_get_user_display_name(approver),
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
            batch_no=batch_config.batch_no,
            is_required=True
        )
        from core.workflow.workflow_notify_service import schedule_notify_approvers
        schedule_notify_approvers(str(ticket.id), trigger="batch_created")
        return

    if batch_config.approval_mode not in SUPPORTED_APPROVAL_MODE_IDS:
        raise_business_error(
            ErrorCode.WORKFLOW_CONFIG_MISSING,
            f"审批批次 {batch_config.batch_name or batch_config.batch_no} 的审批方式暂不支持",
        )

    existing_approvers = set(existing_records.values_list('approver', flat=True))
    created_any = False
    for approver in approvers:
        if approver in existing_approvers:
            continue
        TicketApprovalRecord.objects.create(
            ticket=ticket,
            workflow_id=ticket.workflow_id,
            state_id=batch_config.state_id,
            state_name=state_name,
            approver_type_id=batch_config.approver_type_id,
            approver=approver,
            approver_name=_get_user_display_name(approver),
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
            batch_no=batch_config.batch_no,
            is_required=True
        )
        created_any = True
    if created_any:
        from core.workflow.workflow_notify_service import schedule_notify_approvers
        schedule_notify_approvers(str(ticket.id), trigger="batch_created")


def _transition_to_next_state(ticket):
    """
    流转到下一状态（简化实现）
    """
    # 这里应该根据Transition配置找到目标状态
    # 简化处理：找到第一个符合条件的流转
    transition = Transition.objects.filter(
        workflow_id=ticket.workflow_id,
        source_state_id=ticket.state_id
    ).first()
    
    if transition:
        destination_state = State.objects.filter(id=transition.destination_state_id).first()
        ticket.state_id = transition.destination_state_id
        if destination_state:
            ticket.participant_type_id = destination_state.participant_type_id
            ticket.participant = destination_state.participant
        ticket.save(update_fields=['state_id', 'participant_type_id', 'participant', 'sys_update_datetime'])
        if destination_state and destination_state.type_id == 2:
            _sync_business_document_status(ticket, 'approved')
        elif destination_state:
            _create_first_batch_records(ticket)
    elif not TicketApprovalRecord.objects.filter(ticket=ticket, status=TicketApprovalRecord.APPROVAL_STATUS_PENDING).exists():
        _sync_business_document_status(ticket, 'approved')


def _transition_to_rejected_state(ticket):
    """
    流转到拒绝状态
    """
    # 找到拒绝类型的流转
    transition = Transition.objects.filter(
        workflow_id=ticket.workflow_id,
        source_state_id=ticket.state_id,
        attribute_type_id=2  # 拒绝
    ).first()
    
    if transition:
        destination_state = State.objects.filter(id=transition.destination_state_id).first()
        ticket.state_id = transition.destination_state_id
        if destination_state:
            ticket.participant_type_id = destination_state.participant_type_id
            ticket.participant = destination_state.participant
        ticket.save(update_fields=['state_id', 'participant_type_id', 'participant', 'sys_update_datetime'])
        return

    init_state = State.objects.filter(workflow_id=ticket.workflow_id, type_id=1).order_by('order_id').first()
    if init_state:
        ticket.state_id = str(init_state.id)
        ticket.participant_type_id = init_state.participant_type_id
        ticket.participant = init_state.participant
        ticket.save(update_fields=['state_id', 'participant_type_id', 'participant', 'sys_update_datetime'])
