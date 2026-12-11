#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Workflow schemas & filters
"""
from datetime import datetime
from typing import List, Optional, Dict, Any
from ninja import Schema, FilterSchema, Field
from pydantic import ConfigDict, validator


class WorkflowFilters(FilterSchema):
    name: Optional[str] = Field(None, q='name__icontains')


class WorkflowBusinessBindingFilter(FilterSchema):
    workflow_id: Optional[str] = Field(None, q='workflow_id')
    business_type: Optional[str] = Field(None, q='business_type')
    enabled: Optional[bool] = Field(None, q='enabled')


class WorkflowSchemaIn(Schema):
    name: str
    description: str = ''
    notices: str = ''
    view_permission_check: bool = True
    limit_expression: str = '{}'  # json string
    display_form_str: str = '[]'
    title_template: str = '你有一个待办工单:{title}'
    content_template: str = '标题:{title}, 创建时间:{gmt_created}'


class WorkflowSchemaOut(WorkflowSchemaIn):
    id: str

    model_config = ConfigDict(from_attributes=True)


class StateFilters(FilterSchema):
    workflow_id: Optional[str] = Field(None, q='workflow_id')
    type_id: Optional[int] = Field(None, q='type_id')


class StateSchemaIn(Schema):
    name: str
    workflow_id: str
    order_id: int = 0
    type_id: int = 0
    is_hidden: bool = False
    enable_retreat: bool = False
    remember_last_man_enable: bool = False
    participant_type_id: int = 1
    participant: str = ''
    distribute_type_id: int = 1
    state_field_str: str = '{}'
    label: str = '{}'


class StateSchemaOut(StateSchemaIn):
    id: str

    model_config = ConfigDict(from_attributes=True)


class TransitionSchemaIn(Schema):
    name: str
    workflow_id: str
    source_state_id: str
    destination_state_id: str
    condition_expression: str = '[]'
    attribute_type_id: int = 1
    field_require_check: bool = True
    alert_enable: bool = False
    alert_text: str = ''


class TransitionSchemaOut(TransitionSchemaIn):
    id: str

    model_config = ConfigDict(from_attributes=True)


class CustomFieldSchemaIn(Schema):
    workflow_id: str
    field_type_id: int
    field_key: str
    field_name: str
    order_id: int = 0
    default_value: Optional[str] = None
    description: str = ''
    placeholder: str = ''
    field_template: str = ''
    boolean_field_display: str = '{}'
    field_choice: str = '{}'
    label: str = '{}'

    @validator('field_key')
    def key_lower(cls, v):
        return v.strip()


class CustomFieldSchemaOut(CustomFieldSchemaIn):
    id: str

    model_config = ConfigDict(from_attributes=True)


class WorkflowGraphEdge(Schema):
    id: str
    label: str
    source: str
    target: str


class WorkflowGraphNode(Schema):
    id: str
    label: str
    type_id: int
    order_id: int


class WorkflowGraph(Schema):
    workflow: WorkflowSchemaOut
    states: List[WorkflowGraphNode]
    transitions: List[WorkflowGraphEdge]


class TicketFieldValue(Schema):
    field_key: str
    value: Any


class TicketCreateIn(Schema):
    workflow_id: str
    title: str
    data: Dict[str, Any] = {}


class TicketSchemaOut(Schema):
    id: str
    sn: str
    title: str
    workflow_id: str
    workflow_name: str = ''
    state_id: str
    state_name: str = ''
    participant: str
    participant_type_id: int
    business_type: str = ''
    business_id: str = ''
    business_number: str = ''
    business_status: str = ''
    applicant: str = ''
    applicant_name: str = ''
    current_approver_names: List[str] = []
    latest_action_status: Optional[int] = None
    latest_action_label: str = ''
    latest_action_time: Optional[datetime] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    can_approve: bool = False

    model_config = ConfigDict(from_attributes=True)


class TicketActionIn(Schema):
    transition_id: str
    suggestion: str = ''
    data: Dict[str, Any] = {}


class TicketFlowLogSchema(Schema):
    id: str
    ticket_id: str
    transition_id: str
    suggestion: str
    participant: str
    state_id: str
    participant_type_id: int
    ticket_data: Any

    model_config = ConfigDict(from_attributes=True)


# ========== 审批批次配置 Schema ==========

class ApprovalBatchSchemaIn(Schema):
    """审批批次配置输入"""
    workflow_id: str
    state_id: str
    batch_no: int = 1
    batch_name: str = ''
    approval_mode: int = 1  # 1.串行 2.并行 3.条件
    approver_type_id: int = 1  # 1.个人 2.多人 3.部门 4.角色 5.上级部门经理 6.发起人 7.本级部门负责人
    approvers: str = ''  # 逗号分隔
    pass_condition: int = 100  # 通过百分比
    allow_transfer: bool = True
    transfer_scope: str = ''
    time_limit: int = 0  # 小时，0表示不限
    timeout_action: int = 0  # 0.不处理 1.自动通过 2.自动拒绝 3.提醒上级


class ApprovalBatchSchemaOut(ApprovalBatchSchemaIn):
    """审批批次配置输出"""
    id: str
    sys_create_datetime: Optional[datetime] = None
    sys_update_datetime: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if getattr(obj, "id", None) else None

    @staticmethod
    def resolve_workflow_id(obj):
        return str(obj.workflow_id) if getattr(obj, "workflow_id", None) else None

    @staticmethod
    def resolve_state_id(obj):
        return str(obj.state_id) if getattr(obj, "state_id", None) else None


# ========== 审批记录 Schema ==========

class ApprovalRecordSchemaOut(Schema):
    """审批记录输出"""
    id: str
    ticket_id: str
    workflow_id: str
    state_id: str
    state_name: str
    approver_type_id: int
    approver: str
    approver_name: str
    status: int  # 0.待审批 1.已通过 2.已拒绝 3.已转交 4.已跳过
    comment: str
    approval_time: Optional[datetime] = None
    batch_no: int
    is_required: bool
    transferred_from: str
    transferred_to: str
    sys_create_datetime: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ApprovalActionIn(Schema):
    """审批操作输入"""
    ticket_id: str
    action: str  # approve:同意 reject:拒绝 transfer:转交
    comment: str = ''
    transfer_to: Optional[str] = None  # 转交对象username


class ApprovalTransferIn(Schema):
    """审批转交输入"""
    record_id: str
    transfer_to: str  # 转交给谁
    comment: str = ''


class NotifyRemindIn(Schema):
    """催办：重推当前待审人 IM 卡片"""
    channels: Optional[List[str]] = None


class NotifyLogOut(Schema):
    """审批推送日志"""
    id: str
    channel: str
    recipient_username: str = ''
    status: str
    title: str = ''
    summary: str = ''
    detail_url: str = ''
    error_message: str = ''
    provider_msg_id: str = ''
    trigger: str = ''
    sys_create_datetime: Optional[datetime] = None


# ========== 待审批/已审批查询 Schema ==========

class TodoTicketFilter(FilterSchema):
    """待审批工单筛选"""
    workflow_id: Optional[str] = Field(None, q='workflow_id')
    keyword: Optional[str] = Field(None, q='title__icontains')


class DoneTicketFilter(FilterSchema):
    """已审批工单筛选"""
    workflow_id: Optional[str] = Field(None, q='workflow_id')
    keyword: Optional[str] = Field(None, q='title__icontains')
    status: Optional[int] = Field(None, q='approval_records__status')


class TicketWithApprovalOut(TicketSchemaOut):
    """带审批信息的工单输出"""
    current_approvers: List[ApprovalRecordSchemaOut] = []
    approval_history: List[ApprovalRecordSchemaOut] = []
    can_approve: bool = False
    can_transfer: bool = False


class WorkflowTicketStatItem(Schema):
    workflow_id: str
    workflow_name: str
    todo: int = 0
    done: int = 0
    created: int = 0


class TicketStatisticsOut(Schema):
    """工单统计输出"""
    total_todos: int
    total_dones: int
    total_created: int
    overdue_todos: int = 0
    today_dones: int = 0
    by_workflow: List[WorkflowTicketStatItem] = []
    by_result: Dict[str, int] = {}


class BusinessTicketCreateIn(Schema):
    workflow_id: Optional[str] = None
    business_type: str
    business_id: str
    title: Optional[str] = None
    data: Dict[str, Any] = {}


class WorkflowBusinessBindingSchemaIn(Schema):
    workflow_id: str
    business_type: str
    enabled: bool = True
    priority: int = 100
    remark: str = ''


class WorkflowBusinessBindingSchemaOut(WorkflowBusinessBindingSchemaIn):
    id: str
    workflow_name: str = ''

    model_config = ConfigDict(from_attributes=True)


class WorkflowStepNode(Schema):
    state_id: str
    state_name: str
    type_id: int = 0
    order_id: int = 0
    status: str = "pending"
    batch_names: List[str] = []
    approval_mode_labels: List[str] = []
    configured_approvers: List[str] = []
    approvers: List[str] = []
    comment: str = ""
    approval_time: Optional[str] = None


class BusinessTicketOut(Schema):
    ticket_id: str
    title: str
    workflow_id: str
    workflow_name: str = ""
    state_id: str
    state_name: str = ""
    business_type: str
    business_id: str
    business_number: str = ""
    business_status: str = ""
    current_approvers: List[ApprovalRecordSchemaOut] = []
    approval_history: List[ApprovalRecordSchemaOut] = []
    workflow_nodes: List[WorkflowStepNode] = []
    can_approve: bool = False
    can_transfer: bool = False
