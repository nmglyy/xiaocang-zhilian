# -*- coding: utf-8 -*-
from datetime import date
from decimal import Decimal
from typing import List, Optional

from ninja import Field, ModelSchema, Schema

from common.fu_schema import FuFilters
from core.erp.project_model import (
    BusinessProject,
    ProjectAlert,
    ProjectBudgetAdjustment,
    ProjectBudgetChangeLog,
    ProjectBudgetLine,
    ProjectCloseRequest,
    ProjectMember,
    ProjectMilestone,
    ProjectReceiptPlan,
    ProjectRevenueConfirm,
    ProjectRisk,
    ProjectSalesContract,
    ProjectTimesheet,
    ProjectWbs,
)


class BusinessProjectFilters(FuFilters):
    code: Optional[str] = Field(None, q='code__contains', alias='code')
    name: Optional[str] = Field(None, q='name__contains', alias='name')
    status: Optional[str] = Field(None, q='status', alias='status')
    project_type: Optional[str] = Field(None, q='project_type', alias='project_type')
    client_id: Optional[str] = Field(None, q='client_id', alias='client_id')
    dept_id: Optional[str] = Field(None, q='dept_id', alias='dept_id')


class BusinessProjectSchemaIn(Schema):
    code: str
    name: str
    project_type: Optional[str] = 'other'
    client_id: Optional[str] = None
    dept_id: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = 'draft'
    accounting_project_id: Optional[str] = None
    auto_create_accounting: bool = True
    remark: Optional[str] = None


class BusinessProjectUpdateSchema(Schema):
    name: Optional[str] = None
    project_type: Optional[str] = None
    client_id: Optional[str] = None
    dept_id: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    status: Optional[str] = None
    remark: Optional[str] = None
    force_close: bool = False


class BusinessProjectSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    accounting_project_id: Optional[str] = None
    accounting_project_code: Optional[str] = None
    accounting_project_name: Optional[str] = None
    status_display: Optional[str] = None
    project_type_display: Optional[str] = None
    budget_stage_display: Optional[str] = None
    is_archived: bool = False
    archived_at: Optional[str] = None

    class Meta:
        model = BusinessProject
        fields = [
            'id',
            'code',
            'name',
            'project_type',
            'owner_id',
            'owner_name',
            'start_date',
            'end_date',
            'status',
            'budget_version',
            'budget_stage',
            'is_archived',
            'archived_at',
            'remark',
            'sys_create_datetime',
            'sys_update_datetime',
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return obj.client.name if obj.client_id and obj.client else None

    @staticmethod
    def resolve_dept_id(obj):
        return str(obj.dept_id) if obj.dept_id else None

    @staticmethod
    def resolve_dept_name(obj):
        return obj.dept.name if obj.dept_id and getattr(obj, 'dept', None) else None

    @staticmethod
    def resolve_accounting_project_id(obj):
        return str(obj.accounting_project_id) if obj.accounting_project_id else None

    @staticmethod
    def resolve_accounting_project_code(obj):
        return obj.accounting_project.code if obj.accounting_project_id else None

    @staticmethod
    def resolve_accounting_project_name(obj):
        return obj.accounting_project.name if obj.accounting_project_id else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(BusinessProject.STATUS_CHOICES).get(obj.status, obj.status)

    @staticmethod
    def resolve_project_type_display(obj):
        return dict(BusinessProject.TYPE_CHOICES).get(obj.project_type, obj.project_type)

    @staticmethod
    def resolve_budget_stage_display(obj):
        return dict(BusinessProject.BUDGET_STAGE_CHOICES).get(
            obj.budget_stage, obj.budget_stage
        )

    @staticmethod
    def resolve_archived_at(obj):
        return obj.archived_at.isoformat() if getattr(obj, 'archived_at', None) else None


class ProjectBudgetStageIn(Schema):
    stage: str


class ProjectSnapshotCreateIn(Schema):
    stage: str
    remark: Optional[str] = None


class ProjectBudgetSnapshotOut(Schema):
    id: Optional[str] = None
    stage: str = ''
    stage_display: Optional[str] = None
    version: int = 1
    budget_income: Decimal = Decimal('0')
    budget_expenditure: Decimal = Decimal('0')
    actual_revenue: Decimal = Decimal('0')
    actual_cost: Decimal = Decimal('0')
    actual_expense: Decimal = Decimal('0')
    labor_cost: Decimal = Decimal('0')
    gross_margin: Decimal = Decimal('0')
    remark: Optional[str] = None
    created_at: Optional[str] = None
    lines_json: Optional[list] = None


class ProjectFiveCalcOut(Schema):
    budget_stage: str = 'budget'
    budget_stage_display: Optional[str] = None
    budget_version: int = 1
    accounting: dict = {}
    latest: dict = {}
    has_settlement: bool = False
    snapshots: List[dict] = []


class ProjectAlertSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    alert_type_display: Optional[str] = None
    severity_display: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = ProjectAlert
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_project_code(obj):
        return obj.project.code if obj.project_id else None

    @staticmethod
    def resolve_project_name(obj):
        return obj.project.name if obj.project_id else None

    @staticmethod
    def resolve_alert_type_display(obj):
        return dict(ProjectAlert.TYPE_CHOICES).get(obj.alert_type, obj.alert_type)

    @staticmethod
    def resolve_severity_display(obj):
        return dict(ProjectAlert.SEVERITY_CHOICES).get(obj.severity, obj.severity)

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectAlert.STATUS_CHOICES).get(obj.status, obj.status)


class ProjectAlertStatusIn(Schema):
    status: str


class ProjectPortfolioOut(Schema):
    summary: dict = {}
    projects: List[dict] = []
    alerts: List[dict] = []


class ProjectPortfolioTrendOut(Schema):
    """组合驾驶舱月度趋势：收入/成本/费用按月 + 年度支出预算参考线。"""

    year: int = 0
    range_start: str = ''
    range_end: str = ''
    months: List[dict] = []
    totals: dict = {}
    budget_expenditure_total: float = 0
    spend_rate: float = 0


class ProjectRiskSchemaIn(Schema):
    title: str
    description: Optional[str] = None
    level: Optional[str] = 'medium'
    probability: Decimal = Decimal('50')
    impact: Decimal = Decimal('50')
    owner_name: Optional[str] = None
    mitigation: Optional[str] = None
    status: Optional[str] = 'open'
    wbs_id: Optional[str] = None
    due_date: Optional[date] = None
    closed_at: Optional[date] = None
    remark: Optional[str] = None


class ProjectRiskSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    wbs_id: Optional[str] = None
    wbs_code: Optional[str] = None
    wbs_name: Optional[str] = None
    level_display: Optional[str] = None
    status_display: Optional[str] = None
    score: Optional[Decimal] = None

    class Meta:
        model = ProjectRisk
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_project_code(obj):
        return obj.project.code if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_project_name(obj):
        return obj.project.name if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_wbs_id(obj):
        return str(obj.wbs_id) if obj.wbs_id else None

    @staticmethod
    def resolve_wbs_code(obj):
        return obj.wbs.code if obj.wbs_id and obj.wbs else None

    @staticmethod
    def resolve_wbs_name(obj):
        return obj.wbs.name if obj.wbs_id and obj.wbs else None

    @staticmethod
    def resolve_level_display(obj):
        return dict(ProjectRisk.LEVEL_CHOICES).get(obj.level, obj.level)

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectRisk.STATUS_CHOICES).get(obj.status, obj.status)

    @staticmethod
    def resolve_score(obj):
        try:
            return (Decimal(str(obj.probability or 0)) * Decimal(str(obj.impact or 0)) / Decimal('100')).quantize(
                Decimal('0.01')
            )
        except Exception:
            return Decimal('0')


class ProjectBudgetLineSchemaIn(Schema):
    direction: Optional[str] = 'expenditure'
    expense_type: str
    subject_code: Optional[str] = None
    budget_amount: Decimal = Decimal('0')
    budget_year: Optional[int] = None
    phase: Optional[str] = None
    wbs_id: Optional[str] = None
    remark: Optional[str] = None
    sort: Optional[int] = 1


class ProjectBudgetLineSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    wbs_id: Optional[str] = None
    wbs_code: Optional[str] = None
    wbs_name: Optional[str] = None
    direction_display: Optional[str] = None
    budget_year: Optional[int] = None
    phase: Optional[str] = None

    class Meta:
        model = ProjectBudgetLine
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_wbs_id(obj):
        return str(obj.wbs_id) if obj.wbs_id else None

    @staticmethod
    def resolve_wbs_code(obj):
        return obj.wbs.code if obj.wbs_id and getattr(obj, 'wbs', None) else None

    @staticmethod
    def resolve_wbs_name(obj):
        return obj.wbs.name if obj.wbs_id and getattr(obj, 'wbs', None) else None

    @staticmethod
    def resolve_direction_display(obj):
        return dict(ProjectBudgetLine.DIRECTION_CHOICES).get(obj.direction, obj.direction)


class ProjectBudgetByWbsOut(Schema):
    project_id: str
    total_income: float = 0
    total_expenditure: float = 0
    groups: List[dict] = []


class ProjectBudgetByElementOut(Schema):
    project_id: str
    year: Optional[int] = None
    phase: Optional[str] = None
    total: float = 0
    groups: List[dict] = []


class ProjectScheduleBarOut(Schema):
    id: str
    kind: str
    label: str
    code: Optional[str] = None
    name: Optional[str] = None
    wbs_id: Optional[str] = None
    wbs_code: Optional[str] = None
    plan_start: Optional[str] = None
    plan_end: Optional[str] = None
    progress_pct: float = 0
    status: Optional[str] = None
    status_display: Optional[str] = None
    overdue: bool = False
    days_overdue: int = 0
    left_pct: float = 0
    width_pct: float = 0


class ProjectScheduleOut(Schema):
    project_id: str
    as_of: str
    range_start: str
    range_end: str
    span_days: int = 1
    bar_count: int = 0
    overdue_count: int = 0
    bars: List[ProjectScheduleBarOut] = []


class ProjectTimesheetSchemaIn(Schema):
    user_id: Optional[str] = None
    user_name: Optional[str] = ''
    employee_id: Optional[str] = None
    work_date: date
    hours: Decimal
    hourly_rate: Optional[Decimal] = Decimal('0')
    rate_source: Optional[str] = None
    remark: Optional[str] = None


class ProjectTimesheetSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    employee_id: Optional[str] = None
    employee_code: Optional[str] = None
    labor_cost: Decimal = Decimal('0')

    class Meta:
        model = ProjectTimesheet
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_project_code(obj):
        return obj.project.code if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_project_name(obj):
        return obj.project.name if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_employee_id(obj):
        return str(obj.employee_id) if getattr(obj, 'employee_id', None) else None

    @staticmethod
    def resolve_employee_code(obj):
        emp = getattr(obj, 'employee', None)
        return getattr(emp, 'code', None) if emp is not None else None

    @staticmethod
    def resolve_labor_cost(obj):
        return obj.labor_cost


class ProjectMemberSchemaIn(Schema):
    user_id: str
    user_name: str
    can_view: bool = True
    can_budget: bool = False
    can_cost: bool = False
    can_close: bool = False
    remark: Optional[str] = None


class ProjectMemberSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None

    class Meta:
        model = ProjectMember
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None


class ProjectWbsSchemaIn(Schema):
    code: str
    name: str
    parent_id: Optional[str] = None
    owner_name: Optional[str] = None
    plan_start: Optional[date] = None
    plan_end: Optional[date] = None
    progress_pct: Decimal = Decimal('0')
    status: Optional[str] = 'pending'
    sort: Optional[int] = 1
    remark: Optional[str] = None


class ProjectWbsDependencyIn(Schema):
    predecessor_id: str
    successor_id: str
    lag_days: Optional[int] = 0
    remark: Optional[str] = None


class ProjectWbsDependencyOut(Schema):
    id: str
    project_id: Optional[str] = None
    predecessor_id: Optional[str] = None
    predecessor_code: Optional[str] = None
    predecessor_name: Optional[str] = None
    successor_id: Optional[str] = None
    successor_code: Optional[str] = None
    successor_name: Optional[str] = None
    dep_type: str = 'FS'
    lag_days: int = 0
    remark: Optional[str] = None


class ProjectWbsSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    parent_id: Optional[str] = None
    status_display: Optional[str] = None
    children: Optional[List['ProjectWbsSchemaOut']] = None

    class Meta:
        model = ProjectWbs
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_parent_id(obj):
        return str(obj.parent_id) if obj.parent_id else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectWbs.STATUS_CHOICES).get(obj.status, obj.status)


class ProjectMilestoneSchemaIn(Schema):
    name: str
    wbs_id: Optional[str] = None
    plan_date: Optional[date] = None
    progress_pct: Decimal = Decimal('0')
    status: Optional[str] = 'pending'
    sort: Optional[int] = 1
    remark: Optional[str] = None


class ProjectMilestoneSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    wbs_id: Optional[str] = None
    wbs_code: Optional[str] = None
    wbs_name: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = ProjectMilestone
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_wbs_id(obj):
        return str(obj.wbs_id) if obj.wbs_id else None

    @staticmethod
    def resolve_wbs_code(obj):
        return obj.wbs.code if obj.wbs_id and obj.wbs else None

    @staticmethod
    def resolve_wbs_name(obj):
        return obj.wbs.name if obj.wbs_id and obj.wbs else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectMilestone.STATUS_CHOICES).get(obj.status, obj.status)


class ProjectDashboardOut(Schema):
    project_id: str
    year: Optional[int] = None
    phase: Optional[str] = None
    budget_total: Decimal = Decimal('0')
    budget_income: Decimal = Decimal('0')
    budget_expenditure: Decimal = Decimal('0')
    budget_version: int = 1
    actual_expense: Decimal = Decimal('0')
    actual_cost: Decimal = Decimal('0')
    actual_revenue: Decimal = Decimal('0')
    allocated_expense: Decimal = Decimal('0')
    budget_variance: Decimal = Decimal('0')
    timesheet_hours: Decimal = Decimal('0')
    labor_cost: Decimal = Decimal('0')
    labor_posted_to_gl: bool = False
    gross_margin: Decimal = Decimal('0')
    eac: Decimal = Decimal('0')
    etc: Decimal = Decimal('0')
    eac_formula: Optional[str] = 'progress'
    milestone_count: int = 0
    milestone_done: int = 0
    progress_pct: Decimal = Decimal('0')


class ProjectReconcileOut(Schema):
    project_id: str
    project_code: str = ''
    project_name: str = ''
    year: int
    accounting_project_id: Optional[str] = None
    mismatch_count: int = 0
    rows: List[dict] = []


class ProjectCostBreakdownOut(Schema):
    project_id: str
    project_code: str = ''
    project_name: str = ''
    year: int
    summary: dict = {}
    material: dict = {}
    labor: dict = {}
    expense: dict = {}
    outsourcing: dict = {}
    cost_voucher_other: dict = {}


class ProjectResourceLoadOut(Schema):
    year: int
    month: Optional[int] = None
    range_start: str = ''
    range_end: str = ''
    capacity_hours: float = 0
    people: List[dict] = []
    summary: dict = {}


class ProjectCloseCheckOut(Schema):
    blockers: List[str] = []
    warnings: List[str] = []
    can_close: bool = True
    open_milestone_count: int = 0
    budget_line_count: int = 0
    open_receipt_plan_count: int = 0
    unpaid_sales_order_count: int = 0


class ProjectCashChainOut(Schema):
    """合同现金链联查：订单 / 收款计划 / 收款 / 开票 / 收入确认。"""

    sales_orders: List[dict] = []
    receipt_plans: List[dict] = []
    receipts: List[dict] = []
    invoices: List[dict] = []
    revenue_confirms: List[dict] = []


class ProjectLinkedSalesOrderOut(Schema):
    id: str
    number: str
    order_date: Optional[date] = None
    client_name: Optional[str] = None
    total_amount: Decimal = Decimal('0')
    received_amount: Decimal = Decimal('0')
    status: str = ''
    status_display: Optional[str] = None


class ProjectReceiptPlanSchemaIn(Schema):
    name: str
    contract_id: Optional[str] = None
    sales_order_id: Optional[str] = None
    sales_order_number: Optional[str] = None
    plan_date: Optional[date] = None
    plan_amount: Decimal = Decimal('0')
    received_amount: Decimal = Decimal('0')
    status: Optional[str] = 'pending'
    sort: Optional[int] = 1
    remark: Optional[str] = None


class ProjectReceiptPlanSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    contract_id: Optional[str] = None
    contract_number: Optional[str] = None
    contract_name: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = ProjectReceiptPlan
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_contract_id(obj):
        return str(obj.contract_id) if getattr(obj, 'contract_id', None) else None

    @staticmethod
    def resolve_contract_number(obj):
        return obj.contract.number if getattr(obj, 'contract_id', None) and obj.contract else None

    @staticmethod
    def resolve_contract_name(obj):
        return obj.contract.name if getattr(obj, 'contract_id', None) and obj.contract else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectReceiptPlan.STATUS_CHOICES).get(obj.status, obj.status)


class ProjectRevenueConfirmSchemaIn(Schema):
    method: Optional[str] = 'manual'
    contract_id: Optional[str] = None
    milestone_id: Optional[str] = None
    confirm_date: date
    progress_pct: Decimal = Decimal('0')
    amount: Decimal = Decimal('0')
    contract_amount: Decimal = Decimal('0')
    remark: Optional[str] = None
    auto_post: bool = True


class ProjectRevenueConfirmSchemaOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    contract_id: Optional[str] = None
    contract_number: Optional[str] = None
    milestone_id: Optional[str] = None
    milestone_name: Optional[str] = None
    method_display: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = ProjectRevenueConfirm
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_contract_id(obj):
        return str(obj.contract_id) if obj.contract_id else None

    @staticmethod
    def resolve_contract_number(obj):
        return obj.contract.number if obj.contract_id and obj.contract else None

    @staticmethod
    def resolve_milestone_id(obj):
        return str(obj.milestone_id) if obj.milestone_id else None

    @staticmethod
    def resolve_milestone_name(obj):
        return obj.milestone.name if obj.milestone_id and obj.milestone else None

    @staticmethod
    def resolve_method_display(obj):
        return dict(ProjectRevenueConfirm.METHOD_CHOICES).get(obj.method, obj.method)

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectRevenueConfirm.STATUS_CHOICES).get(obj.status, obj.status)


class ProjectBudgetChangeLogOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    action_display: Optional[str] = None

    class Meta:
        model = ProjectBudgetChangeLog
        fields = [
            'id',
            'version',
            'action',
            'line_id',
            'summary',
            'before_amount',
            'after_amount',
            'sys_create_datetime',
        ]


class ProjectBudgetAdjustmentIn(Schema):
    title: str
    reason: Optional[str] = None
    lines_json: List[dict] = []
    remark: Optional[str] = None


class ProjectBudgetAdjustmentOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = ProjectBudgetAdjustment
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_project_code(obj):
        return obj.project.code if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_project_name(obj):
        return obj.project.name if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectBudgetAdjustment.STATUS_CHOICES).get(obj.status, obj.status)


class ProjectBudgetRejectIn(Schema):
    reason: Optional[str] = None


class ProjectBudgetCompareOut(Schema):
    project_id: str
    v1: dict = {}
    v2: dict = {}
    diffs: List[dict] = []
    diff_count: int = 0


class ProjectCloseRequestIn(Schema):
    reason: Optional[str] = None
    force_close: bool = False
    remark: Optional[str] = None


class ProjectCloseRequestOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    number: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = ProjectCloseRequest
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_project_code(obj):
        return obj.project.code if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_project_name(obj):
        return obj.project.name if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_number(obj):
        return getattr(obj, 'number', None)

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectCloseRequest.STATUS_CHOICES).get(obj.status, obj.status)


class ProjectSalesContractIn(Schema):
    number: str
    name: str
    client_id: Optional[str] = None
    sign_date: Optional[date] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    amount: Decimal = Decimal('0')
    tax_amount: Decimal = Decimal('0')
    payment_terms: Optional[str] = None
    delivery_terms: Optional[str] = None
    status: Optional[str] = 'draft'
    sales_order_id: Optional[str] = None
    sales_order_number: Optional[str] = None
    remark: Optional[str] = None


class ProjectSalesContractOut(ModelSchema):
    id: Optional[str] = None
    project_id: Optional[str] = None
    project_code: Optional[str] = None
    project_name: Optional[str] = None
    client_id: Optional[str] = None
    client_name: Optional[str] = None
    status_display: Optional[str] = None

    class Meta:
        model = ProjectSalesContract
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_project_id(obj):
        return str(obj.project_id) if obj.project_id else None

    @staticmethod
    def resolve_project_code(obj):
        return obj.project.code if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_project_name(obj):
        return obj.project.name if getattr(obj, 'project_id', None) and obj.project else None

    @staticmethod
    def resolve_client_id(obj):
        return str(obj.client_id) if obj.client_id else None

    @staticmethod
    def resolve_client_name(obj):
        return obj.client.name if obj.client_id and obj.client else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(ProjectSalesContract.STATUS_CHOICES).get(obj.status, obj.status)
