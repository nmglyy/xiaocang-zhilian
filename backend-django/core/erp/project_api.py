# -*- coding: utf-8 -*-
"""业务项目管理 API"""
from typing import List, Optional

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.project_model import (
    BusinessProject,
    ProjectAlert,
    ProjectBudgetAdjustment,
    ProjectBudgetChangeLog,
    ProjectBudgetLine,
    ProjectBudgetSnapshot,
    ProjectCloseRequest,
    ProjectMember,
    ProjectMilestone,
    ProjectReceiptPlan,
    ProjectRevenueConfirm,
    ProjectRisk,
    ProjectSalesContract,
    ProjectTimesheet,
    ProjectWbs,
    ProjectWbsDependency,
)
from core.erp.project_schema import (
    BusinessProjectFilters,
    BusinessProjectSchemaIn,
    BusinessProjectSchemaOut,
    BusinessProjectUpdateSchema,
    ProjectBudgetAdjustmentIn,
    ProjectBudgetAdjustmentOut,
    ProjectBudgetByElementOut,
    ProjectBudgetByWbsOut,
    ProjectBudgetChangeLogOut,
    ProjectBudgetCompareOut,
    ProjectBudgetLineSchemaIn,
    ProjectBudgetLineSchemaOut,
    ProjectBudgetRejectIn,
    ProjectCloseRequestIn,
    ProjectCloseRequestOut,
    ProjectSalesContractIn,
    ProjectSalesContractOut,
    ProjectCashChainOut,
    ProjectCloseCheckOut,
    ProjectDashboardOut,
    ProjectLinkedSalesOrderOut,
    ProjectAlertSchemaOut,
    ProjectAlertStatusIn,
    ProjectBudgetStageIn,
    ProjectBudgetSnapshotOut,
    ProjectFiveCalcOut,
    ProjectMemberSchemaIn,
    ProjectMemberSchemaOut,
    ProjectPortfolioOut,
    ProjectPortfolioTrendOut,
    ProjectRiskSchemaIn,
    ProjectRiskSchemaOut,
    ProjectMilestoneSchemaIn,
    ProjectMilestoneSchemaOut,
    ProjectCostBreakdownOut,
    ProjectReconcileOut,
    ProjectResourceLoadOut,
    ProjectScheduleOut,
    ProjectSnapshotCreateIn,
    ProjectReceiptPlanSchemaIn,
    ProjectReceiptPlanSchemaOut,
    ProjectRevenueConfirmSchemaIn,
    ProjectRevenueConfirmSchemaOut,
    ProjectTimesheetSchemaIn,
    ProjectTimesheetSchemaOut,
    ProjectWbsDependencyIn,
    ProjectWbsDependencyOut,
    ProjectWbsSchemaIn,
    ProjectWbsSchemaOut,
)
from core.erp.project_archive import (
    archive_project,
    assert_project_writable,
    unarchive_project,
)
from core.erp.budget_adjustment_service import (
    approve_adjustment,
    compare_budget_versions,
    create_adjustment,
    reject_adjustment,
    submit_adjustment,
)
from core.erp.budget_wbs_service import budget_by_element, budget_by_wbs
from core.erp.project_cost_breakdown_service import build_cost_breakdown
from core.erp.project_reconcile_service import build_project_reconcile, reconcile_export_rows
from core.erp.project_resource_service import build_resource_load
from core.erp.project_schedule_service import build_project_schedule
from core.erp.five_calc_service import (
    create_snapshot,
    five_calc_overview,
    set_budget_stage,
)
from core.erp.project_alert_service import portfolio_cockpit, scan_book_alerts, scan_project_alerts
from core.erp.project_member_service import (
    PERM_BUDGET,
    PERM_CLOSE,
    PERM_COST,
    PERM_MANAGE,
    PERM_VIEW,
    assert_project_perm,
    filter_projects_for_user,
)
from core.erp.project_service import (
    book_from_request,
    bump_budget_version,
    create_business_project,
    evaluate_close,
    filter_budget_qs_by_period,
    portfolio_monthly_trend,
    project_dashboard,
    soft_delete_project,
    sync_shadow_projects_from_accounting,
    update_business_project,
)
from core.erp.revenue_confirm_service import (
    compute_confirm_amount,
    post_revenue_confirm,
    void_revenue_confirm,
)
from core.erp.timesheet_voucher_service import sync_timesheet_voucher
from core.erp.project_policy import assert_project_accepts_cost
from core.erp.wbs_service import (
    assert_code_unique,
    assert_parent_valid,
    assert_wbs_deletable,
    build_wbs_tree,
    create_wbs_dependency,
    resolve_wbs_for_project,
    serialize_dependencies,
    serialize_flat,
)
from datetime import date as date_cls

router = Router()


def _project_qs(request):
    book = book_from_request(request)
    return BusinessProject.objects.filter(book=book, is_deleted=False).select_related(
        'client', 'dept', 'accounting_project'
    )


def _get_project(
    request,
    project_id: str,
    *,
    perm: str = PERM_VIEW,
    writable: bool = False,
    action: str = '修改',
) -> BusinessProject:
    proj = get_object_or_404(_project_qs(request), id=project_id)
    assert_project_perm(proj, request.auth, perm)
    if writable:
        assert_project_writable(proj, action=action)
    return proj


def _assert_row_writable(proj: BusinessProject, *, action: str = '修改'):
    assert_project_writable(proj, action=action)


@router.get('/pm/projects', response=List[BusinessProjectSchemaOut], summary='业务项目列表')
@paginate(MyPagination)
def list_projects(
    request,
    filters: BusinessProjectFilters = Query(...),
    archived: Optional[str] = None,
):
    """archived: 空/0=排除归档；1=仅归档；all=全部。"""
    qs = filter_projects_for_user(_project_qs(request), request.auth)
    flag = (archived or '0').strip().lower()
    if flag in {'1', 'true', 'yes'}:
        qs = qs.filter(is_archived=True)
    elif flag not in {'all', '*'}:
        qs = qs.filter(is_archived=False)
    if filters is not None:
        qs = filters.filter(qs)
    return qs


@router.get(
    '/pm/portfolio',
    response=ProjectPortfolioOut,
    summary='项目组合驾驶舱',
)
def get_portfolio(request):
    book = book_from_request(request)
    qs = filter_projects_for_user(
        BusinessProject.objects.filter(
            book=book, is_deleted=False, is_archived=False
        ).select_related('accounting_project', 'client'),
        request.auth,
    )
    return portfolio_cockpit(book=book, projects_qs=qs)


@router.get(
    '/pm/portfolio/trend',
    response=ProjectPortfolioTrendOut,
    summary='项目组合月度收入成本趋势',
)
def get_portfolio_trend(request, year: Optional[int] = None, months: int = 12):
    """按 `aux_project` 归集已过账凭证；作用域与 `/pm/portfolio` 一致，避免越权看金额。"""
    book = book_from_request(request)
    qs = filter_projects_for_user(
        BusinessProject.objects.filter(book=book, is_deleted=False, is_archived=False),
        request.auth,
    )
    accounting_ids = list(
        qs.exclude(accounting_project__isnull=True).values_list(
            'accounting_project_id', flat=True
        )
    )
    return portfolio_monthly_trend(
        book=book,
        accounting_project_ids=accounting_ids,
        year=year,
        months=max(1, min(24, months)),
    )


@router.get(
    '/pm/resources/load',
    response=ProjectResourceLoadOut,
    summary='多项目资源负载',
)
def get_resource_load(
    request, year: Optional[int] = None, month: Optional[int] = None
):
    book = book_from_request(request)
    qs = filter_projects_for_user(
        BusinessProject.objects.filter(book=book, is_deleted=False, is_archived=False),
        request.auth,
    )
    return build_resource_load(book=book, projects_qs=qs, year=year, month=month)


@router.post('/pm/alerts/scan', summary='扫描账套项目预警')
def scan_alerts(request):
    book = book_from_request(request)
    qs = filter_projects_for_user(
        BusinessProject.objects.filter(book=book, is_deleted=False),
        request.auth,
    )
    return scan_book_alerts(book=book, projects=list(qs[:200]))


def _allowed_project_ids(request):
    book = book_from_request(request)
    return filter_projects_for_user(
        BusinessProject.objects.filter(book=book, is_deleted=False),
        request.auth,
    ).values_list('id', flat=True)


@router.get(
    '/pm/alerts',
    response=List[ProjectAlertSchemaOut],
    summary='项目预警列表',
)
def list_alerts(request, status: Optional[str] = 'open', project_id: Optional[str] = None):
    book = book_from_request(request)
    qs = ProjectAlert.objects.filter(
        project__book=book, project__is_deleted=False, is_deleted=False
    ).select_related('project')
    qs = qs.filter(project_id__in=_allowed_project_ids(request))
    if status:
        qs = qs.filter(status=status)
    if project_id:
        qs = qs.filter(project_id=project_id)
    return qs.order_by('-sys_create_datetime')[:200]


@router.get(
    '/pm/risks',
    response=List[ProjectRiskSchemaOut],
    summary='账套风险台账',
)
def list_book_risks(request, status: Optional[str] = None, level: Optional[str] = None):
    book = book_from_request(request)
    qs = ProjectRisk.objects.filter(
        project__book=book, project__is_deleted=False, is_deleted=False
    ).select_related('project', 'wbs')
    qs = qs.filter(project_id__in=_allowed_project_ids(request))
    if status:
        qs = qs.filter(status=status)
    if level:
        qs = qs.filter(level=level)
    return qs.order_by('-sys_create_datetime')[:300]


@router.get(
    '/pm/budget-adjustments',
    response=List[ProjectBudgetAdjustmentOut],
    summary='账套预算调整单列表',
)
def list_book_budget_adjustments(request, status: Optional[str] = None):
    book = book_from_request(request)
    qs = ProjectBudgetAdjustment.objects.filter(
        project__book=book, project__is_deleted=False, is_deleted=False
    ).select_related('project')
    qs = qs.filter(project_id__in=_allowed_project_ids(request))
    if status:
        qs = qs.filter(status=status)
    return qs.order_by('-sys_create_datetime')[:300]


@router.get(
    '/pm/contracts',
    response=List[ProjectSalesContractOut],
    summary='账套项目合同台账',
)
def list_book_contracts(request, status: Optional[str] = None):
    book = book_from_request(request)
    qs = ProjectSalesContract.objects.filter(
        project__book=book, project__is_deleted=False, is_deleted=False
    ).select_related('project', 'client')
    qs = qs.filter(project_id__in=_allowed_project_ids(request))
    if status:
        qs = qs.filter(status=status)
    return qs.order_by('-sys_create_datetime')[:300]


@router.get(
    '/pm/timesheets',
    response=List[ProjectTimesheetSchemaOut],
    summary='账套报工汇总',
)
def list_book_timesheets(
    request,
    user_name: Optional[str] = None,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
):
    book = book_from_request(request)
    qs = ProjectTimesheet.objects.filter(
        project__book=book, project__is_deleted=False, is_deleted=False
    ).select_related('project')
    qs = qs.filter(project_id__in=_allowed_project_ids(request))
    if user_name:
        qs = qs.filter(user_name__icontains=user_name)
    if date_from:
        qs = qs.filter(work_date__gte=date_from)
    if date_to:
        qs = qs.filter(work_date__lte=date_to)
    return qs.order_by('-work_date', '-sys_create_datetime')[:500]


@router.get(
    '/pm/close-requests',
    response=List[ProjectCloseRequestOut],
    summary='账套结项申请列表',
)
def list_book_close_requests(request, status: Optional[str] = None):
    book = book_from_request(request)
    qs = ProjectCloseRequest.objects.filter(
        project__book=book, project__is_deleted=False, is_deleted=False
    ).select_related('project')
    qs = qs.filter(project_id__in=_allowed_project_ids(request))
    if status:
        qs = qs.filter(status=status)
    return qs.order_by('-sys_create_datetime')[:200]


@router.post(
    '/pm/projects/{project_id}/alerts/scan',
    summary='扫描单项目预警',
)
def scan_project_alerts_api(request, project_id: str):
    proj = _get_project(request, project_id)
    rows = scan_project_alerts(proj)
    return {'upserted': len(rows)}


@router.put(
    '/pm/alerts/{row_id}/status',
    response=ProjectAlertSchemaOut,
    summary='更新预警状态',
)
def update_alert_status(request, row_id: str, data: ProjectAlertStatusIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectAlert.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_VIEW)
    if data.status not in dict(ProjectAlert.STATUS_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效预警状态')
    row.status = data.status
    row.save(update_fields=['status', 'sys_update_datetime'])
    return row


@router.get('/pm/projects/all', response=List[BusinessProjectSchemaOut], summary='业务项目全量（下拉）')
def list_projects_all(request, status: Optional[str] = None):
    qs = (
        filter_projects_for_user(_project_qs(request), request.auth)
        .exclude(status='closed')
        .filter(is_archived=False)
    )
    if status:
        qs = qs.filter(status=status)
    return qs.order_by('code')


@router.post('/pm/projects/sync-from-accounting', summary='从核算项目同步影子业务项目')
def sync_from_accounting(request):
    return sync_shadow_projects_from_accounting(request=request)


@router.post('/pm/projects', response=BusinessProjectSchemaOut, summary='创建业务项目')
def create_project(request, data: BusinessProjectSchemaIn):
    return create_business_project(request, data)


@router.get('/pm/projects/{project_id}', response=BusinessProjectSchemaOut, summary='业务项目详情')
def get_project(request, project_id: str):
    return _get_project(request, project_id)


@router.put('/pm/projects/{project_id}', response=BusinessProjectSchemaOut, summary='更新业务项目')
def update_project(request, project_id: str, data: BusinessProjectUpdateSchema):
    payload = data.dict() if hasattr(data, 'dict') else {}
    # 结项关闭需要 close 权限；其它字段更新至少要可查看（负责人/超管另有放行）
    need_close = (payload.get('status') == 'closed') or bool(payload.get('force_close'))
    proj = _get_project(
        request,
        project_id,
        perm=PERM_CLOSE if need_close else PERM_VIEW,
        writable=True,
        action='更新项目',
    )
    return update_business_project(proj, data)


@router.delete('/pm/projects/{project_id}', summary='删除业务项目')
def delete_project(request, project_id: str):
    proj = _get_project(request, project_id, perm=PERM_CLOSE, writable=True, action='删除')
    soft_delete_project(proj)
    return response_success()


@router.post(
    '/pm/projects/{project_id}/archive',
    response=BusinessProjectSchemaOut,
    summary='归档项目（结项后只读）',
)
def archive_project_api(request, project_id: str):
    proj = _get_project(request, project_id, perm=PERM_CLOSE)
    return archive_project(proj, operator=request.auth)


@router.post(
    '/pm/projects/{project_id}/unarchive',
    response=BusinessProjectSchemaOut,
    summary='解档项目',
)
def unarchive_project_api(request, project_id: str):
    proj = _get_project(request, project_id, perm=PERM_CLOSE)
    return unarchive_project(proj, operator=request.auth)


@router.get(
    '/pm/projects/{project_id}/schedule',
    response=ProjectScheduleOut,
    summary='项目进度甘特（WBS+里程碑）',
)
def get_project_schedule(request, project_id: str):
    proj = _get_project(request, project_id)
    return build_project_schedule(proj)


@router.get(
    '/pm/projects/{project_id}/dashboard',
    response=ProjectDashboardOut,
    summary='项目看板汇总',
)
def get_dashboard(
    request, project_id: str, year: Optional[int] = None, phase: Optional[str] = None
):
    proj = _get_project(request, project_id)
    return project_dashboard(proj, year=year, phase=phase)


@router.get(
    '/pm/projects/{project_id}/close-requests',
    response=List[ProjectCloseRequestOut],
    summary='结项申请列表',
)
def list_close_requests(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectCloseRequest.objects.filter(project=proj, is_deleted=False)


@router.post(
    '/pm/projects/{project_id}/close-requests',
    response=ProjectCloseRequestOut,
    summary='提交结项申请（优先走工作流）',
)
def submit_close_request_api(request, project_id: str, data: ProjectCloseRequestIn):
    from core.erp.project_workflow_service import create_close_request

    proj = _get_project(
        request, project_id, perm=PERM_CLOSE, writable=True, action='提交结项'
    )
    row = create_close_request(
        proj,
        reason=data.reason,
        force_close=bool(data.force_close),
        remark=data.remark,
        operator=request.auth,
    )
    _submit_pm_business_ticket(
        request,
        business_type='project_close',
        business_id=str(row.id),
        title=f'结项申请 {row.number} {proj.code}',
        data={
            'project_id': str(proj.id),
            'project_code': proj.code,
            'force_close': str(bool(data.force_close)),
        },
    )
    row.refresh_from_db()
    return row


@router.post(
    '/pm/close-requests/{row_id}/approve',
    response=ProjectCloseRequestOut,
    summary='审批通过结项申请（无工作流台账直批）',
)
def approve_close_request_api(request, row_id: str):
    from core.erp.project_workflow_service import approve_close_request

    book = book_from_request(request)
    row = get_object_or_404(
        ProjectCloseRequest.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_CLOSE)
    _assert_row_writable(row.project, action='审批结项')
    return approve_close_request(row, operator=request.auth)


@router.post(
    '/pm/close-requests/{row_id}/reject',
    response=ProjectCloseRequestOut,
    summary='驳回结项申请',
)
def reject_close_request_api(request, row_id: str, data: ProjectBudgetRejectIn):
    from core.erp.project_workflow_service import reject_close_request

    book = book_from_request(request)
    row = get_object_or_404(
        ProjectCloseRequest.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_CLOSE)
    _assert_row_writable(row.project, action='驳回结项')
    return reject_close_request(row, reason=data.reason, operator=request.auth)


@router.get(
    '/pm/projects/{project_id}/close-check',
    response=ProjectCloseCheckOut,
    summary='结项校验预览',
)
def close_check(request, project_id: str):
    proj = _get_project(request, project_id)
    return evaluate_close(proj)


@router.get(
    '/pm/projects/{project_id}/five-calc',
    response=ProjectFiveCalcOut,
    summary='五算总览',
)
def get_five_calc(request, project_id: str):
    proj = _get_project(request, project_id)
    return five_calc_overview(proj)


@router.put(
    '/pm/projects/{project_id}/budget-stage',
    response=BusinessProjectSchemaOut,
    summary='切换预算编制阶段',
)
def update_budget_stage(request, project_id: str, data: ProjectBudgetStageIn):
    proj = _get_project(
        request, project_id, perm=PERM_BUDGET, writable=True, action='切换预算阶段'
    )
    return set_budget_stage(proj, data.stage, operator=request.auth)


@router.get(
    '/pm/projects/{project_id}/snapshots',
    response=List[ProjectBudgetSnapshotOut],
    summary='五算快照列表',
)
def list_snapshots(request, project_id: str):
    proj = _get_project(request, project_id)
    rows = ProjectBudgetSnapshot.objects.filter(project=proj, is_deleted=False)
    stage_map = dict(ProjectBudgetSnapshot.STAGE_CHOICES)
    return [
        ProjectBudgetSnapshotOut(
            id=str(s.id),
            stage=s.stage,
            stage_display=stage_map.get(s.stage, s.stage),
            version=s.version,
            budget_income=s.budget_income or 0,
            budget_expenditure=s.budget_expenditure or 0,
            actual_revenue=s.actual_revenue or 0,
            actual_cost=s.actual_cost or 0,
            actual_expense=s.actual_expense or 0,
            labor_cost=s.labor_cost or 0,
            gross_margin=s.gross_margin or 0,
            remark=s.remark,
            created_at=s.sys_create_datetime.isoformat() if s.sys_create_datetime else None,
            lines_json=s.lines_json or [],
        )
        for s in rows
    ]


@router.post(
    '/pm/projects/{project_id}/snapshots',
    response=ProjectBudgetSnapshotOut,
    summary='固化五算快照（估算/概算/预算/决算）',
)
def create_snapshot_api(request, project_id: str, data: ProjectSnapshotCreateIn):
    # 决算需结项权限；其它阶段需编预算
    perm = PERM_CLOSE if data.stage == 'settlement' else PERM_BUDGET
    proj = _get_project(request, project_id, perm=perm, writable=True, action='固化快照')
    s = create_snapshot(proj, stage=data.stage, remark=data.remark, operator=request.auth)
    stage_map = dict(ProjectBudgetSnapshot.STAGE_CHOICES)
    return ProjectBudgetSnapshotOut(
        id=str(s.id),
        stage=s.stage,
        stage_display=stage_map.get(s.stage, s.stage),
        version=s.version,
        budget_income=s.budget_income or 0,
        budget_expenditure=s.budget_expenditure or 0,
        actual_revenue=s.actual_revenue or 0,
        actual_cost=s.actual_cost or 0,
        actual_expense=s.actual_expense or 0,
        labor_cost=s.labor_cost or 0,
        gross_margin=s.gross_margin or 0,
        remark=s.remark,
        created_at=s.sys_create_datetime.isoformat() if s.sys_create_datetime else None,
        lines_json=s.lines_json or [],
    )


@router.get(
    '/pm/projects/{project_id}/sales-orders',
    response=List[ProjectLinkedSalesOrderOut],
    summary='项目关联销售订单',
)
def list_linked_sales_orders(request, project_id: str):
    """按核算项目ID联查销售订单，强化合同现金链起点。"""
    from core.erp.sales_model import SalesOrder

    proj = _get_project(request, project_id)
    ap_id = str(proj.accounting_project_id) if proj.accounting_project_id else None
    if not ap_id:
        return []
    rows = (
        SalesOrder.objects.filter(project_id=ap_id, is_deleted=False)
        .select_related('client')
        .order_by('-order_date', '-sys_create_datetime')[:100]
    )
    status_map = dict(SalesOrder.STATUS_CHOICES)
    return [
        ProjectLinkedSalesOrderOut(
            id=str(o.id),
            number=o.number,
            order_date=o.order_date,
            client_name=o.client.name if o.client_id else None,
            total_amount=o.total_amount or 0,
            received_amount=o.received_amount or 0,
            status=o.status,
            status_display=status_map.get(o.status, o.status),
        )
        for o in rows
    ]


@router.get(
    '/pm/projects/{project_id}/cash-chain',
    response=ProjectCashChainOut,
    summary='合同现金链联查',
)
def get_cash_chain(request, project_id: str):
    """订单→计划→收款→开票→收入确认，按同一核算项目号穿透。"""
    from core.erp.finance_model import Receipt
    from core.erp.invoice_model import TaxInvoice
    from core.erp.sales_model import SalesOrder

    proj = _get_project(request, project_id)
    ap_id = str(proj.accounting_project_id) if proj.accounting_project_id else None

    sales_orders = []
    receipts = []
    invoices = []
    if ap_id:
        so_status = dict(SalesOrder.STATUS_CHOICES)
        for o in (
            SalesOrder.objects.filter(project_id=ap_id, is_deleted=False)
            .select_related('client')
            .order_by('-order_date')[:50]
        ):
            sales_orders.append(
                {
                    'id': str(o.id),
                    'number': o.number,
                    'order_date': str(o.order_date) if o.order_date else None,
                    'client_name': o.client.name if o.client_id else None,
                    'total_amount': float(o.total_amount or 0),
                    'received_amount': float(o.received_amount or 0),
                    'status': o.status,
                    'status_display': so_status.get(o.status, o.status),
                }
            )
        rc_status = dict(Receipt.STATUS_CHOICES)
        for r in (
            Receipt.objects.filter(project_id=ap_id, is_deleted=False)
            .select_related('client')
            .order_by('-receipt_date')[:50]
        ):
            receipts.append(
                {
                    'id': str(r.id),
                    'number': r.number,
                    'receipt_date': str(r.receipt_date) if r.receipt_date else None,
                    'client_name': r.client.name if r.client_id else None,
                    'total_amount': float(r.total_amount or 0),
                    'status': r.status,
                    'status_display': rc_status.get(r.status, r.status),
                }
            )
        inv_status = dict(TaxInvoice.STATUS_CHOICES)
        # 直接 project_id；未回填时再并入关联出库/入库单据上的项目号
        inv_ids = set()
        if any(f.name == 'project_id' for f in TaxInvoice._meta.fields):
            inv_ids.update(
                TaxInvoice.objects.filter(project_id=ap_id, is_deleted=False).values_list(
                    'id', flat=True
                )
            )
        try:
            from core.erp.sales_model import SalesOut

            so_ids = list(
                SalesOut.objects.filter(project_id=ap_id, is_deleted=False).values_list(
                    'id', flat=True
                )[:200]
            )
            if so_ids:
                inv_ids.update(
                    TaxInvoice.objects.filter(
                        sales_out_id__in=so_ids, is_deleted=False
                    ).values_list('id', flat=True)
                )
        except Exception:
            pass
        try:
            from core.erp.purchase_model import PurchaseIn

            pi_ids = list(
                PurchaseIn.objects.filter(project_id=ap_id, is_deleted=False).values_list(
                    'id', flat=True
                )[:200]
            )
            if pi_ids:
                inv_ids.update(
                    TaxInvoice.objects.filter(
                        purchase_in_id__in=pi_ids, is_deleted=False
                    ).values_list('id', flat=True)
                )
        except Exception:
            pass
        inv_qs = (
            TaxInvoice.objects.filter(id__in=inv_ids, is_deleted=False).order_by(
                '-invoice_date'
            )
            if inv_ids
            else TaxInvoice.objects.none()
        )
        for inv in inv_qs[:50]:
            invoices.append(
                {
                    'id': str(inv.id),
                    'number': inv.number,
                    'invoice_no': inv.invoice_no,
                    'direction': inv.direction,
                    'invoice_date': str(inv.invoice_date) if inv.invoice_date else None,
                    'total_amount': float(inv.total_amount or 0),
                    'status': inv.status,
                    'status_display': inv_status.get(inv.status, inv.status),
                }
            )

    plan_status = dict(ProjectReceiptPlan.STATUS_CHOICES)
    receipt_plans = [
        {
            'id': str(p.id),
            'name': p.name,
            'sales_order_number': p.sales_order_number,
            'plan_date': str(p.plan_date) if p.plan_date else None,
            'plan_amount': float(p.plan_amount or 0),
            'received_amount': float(p.received_amount or 0),
            'status': p.status,
            'status_display': plan_status.get(p.status, p.status),
        }
        for p in ProjectReceiptPlan.objects.filter(project=proj, is_deleted=False).order_by(
            'sort', 'plan_date'
        )
    ]
    rev_status = dict(ProjectRevenueConfirm.STATUS_CHOICES)
    revenue_confirms = [
        {
            'id': str(c.id),
            'contract_number': c.contract.number if c.contract_id and c.contract else None,
            'confirm_date': str(c.confirm_date) if c.confirm_date else None,
            'method': c.method,
            'amount': float(c.amount or 0),
            'status': c.status,
            'status_display': rev_status.get(c.status, c.status),
        }
        for c in ProjectRevenueConfirm.objects.filter(project=proj, is_deleted=False)
        .select_related('contract')
        .order_by('-confirm_date')[:50]
    ]
    return ProjectCashChainOut(
        sales_orders=sales_orders,
        receipt_plans=receipt_plans,
        receipts=receipts,
        invoices=invoices,
        revenue_confirms=revenue_confirms,
    )


# ---------- 预算 ----------

@router.get(
    '/pm/projects/{project_id}/budgets',
    response=List[ProjectBudgetLineSchemaOut],
    summary='项目预算列表',
)
def list_budgets(
    request,
    project_id: str,
    year: Optional[int] = None,
    phase: Optional[str] = None,
):
    proj = _get_project(request, project_id)
    qs = ProjectBudgetLine.objects.filter(project=proj, is_deleted=False).select_related(
        'wbs'
    )
    return filter_budget_qs_by_period(qs, year=year, phase=phase)


@router.get(
    '/pm/projects/{project_id}/budgets/by-wbs',
    response=ProjectBudgetByWbsOut,
    summary='预算按WBS透视',
)
def list_budgets_by_wbs(
    request,
    project_id: str,
    year: Optional[int] = None,
    phase: Optional[str] = None,
):
    proj = _get_project(request, project_id)
    return budget_by_wbs(proj, year=year, phase=phase)


@router.get(
    '/pm/projects/{project_id}/budgets/by-element',
    response=ProjectBudgetByElementOut,
    summary='预算按成本要素透视',
)
def list_budgets_by_element(
    request,
    project_id: str,
    year: Optional[int] = None,
    phase: Optional[str] = None,
):
    proj = _get_project(request, project_id)
    return budget_by_element(proj, year=year, phase=phase)


@router.get(
    '/pm/projects/{project_id}/reconcile',
    response=ProjectReconcileOut,
    summary='业财对账差异清单',
)
def get_project_reconcile(request, project_id: str, year: Optional[int] = None):
    proj = _get_project(request, project_id)
    return build_project_reconcile(proj, year=year)


@router.get(
    '/pm/projects/{project_id}/cost-breakdown',
    response=ProjectCostBreakdownOut,
    summary='料工费外包全要素穿透',
)
def get_cost_breakdown(request, project_id: str, year: Optional[int] = None):
    proj = _get_project(request, project_id)
    return build_cost_breakdown(proj, year=year)


@router.get(
    '/pm/projects/{project_id}/reconcile/export',
    summary='业财对账差异导出Excel',
)
def export_project_reconcile(request, project_id: str, year: Optional[int] = None):
    from django.http import FileResponse

    from core.erp.ledger_gap import export_rows_excel

    proj = _get_project(request, project_id)
    data = build_project_reconcile(proj, year=year)
    path = export_rows_excel(reconcile_export_rows(data))
    filename = f"pm-reconcile-{proj.code}-{data.get('year')}.xlsx"
    return FileResponse(open(path, 'rb'), as_attachment=True, filename=filename)


@router.post(
    '/pm/projects/{project_id}/budgets',
    response=ProjectBudgetLineSchemaOut,
    summary='新增预算行',
)
def create_budget(request, project_id: str, data: ProjectBudgetLineSchemaIn):
    proj = _get_project(
        request, project_id, perm=PERM_BUDGET, writable=True, action='新增预算'
    )
    payload = data.dict()
    direction = payload.get('direction') or 'expenditure'
    if direction not in dict(ProjectBudgetLine.DIRECTION_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效预算方向')
    payload['direction'] = direction
    wbs_id = payload.pop('wbs_id', None) or None
    wbs = resolve_wbs_for_project(str(proj.id), wbs_id) if wbs_id else None
    if not payload.get('phase'):
        payload['phase'] = None
    if not payload.get('budget_year'):
        payload['budget_year'] = None
    row = ProjectBudgetLine(project=proj, wbs=wbs, **payload)
    row.sys_creator = request.auth
    row.save()
    bump_budget_version(
        proj,
        action='create',
        summary=f'新增预算行 {row.expense_type} {row.budget_amount}',
        line_id=str(row.id),
        after_amount=row.budget_amount,
        operator=request.auth,
    )
    return ProjectBudgetLine.objects.select_related('wbs').get(id=row.id)


@router.put(
    '/pm/budgets/{line_id}',
    response=ProjectBudgetLineSchemaOut,
    summary='更新预算行',
)
def update_budget(request, line_id: str, data: ProjectBudgetLineSchemaIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectBudgetLine.objects.select_related('project', 'wbs'),
        id=line_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_BUDGET)
    _assert_row_writable(row.project, action='修改预算')
    before = row.budget_amount
    payload = data.dict()
    wbs_id = payload.pop('wbs_id', None) or None
    wbs = resolve_wbs_for_project(str(row.project_id), wbs_id) if wbs_id else None
    if not payload.get('phase'):
        payload['phase'] = None
    if not payload.get('budget_year'):
        payload['budget_year'] = None
    for k, v in payload.items():
        setattr(row, k, v)
    row.wbs = wbs
    row.save()
    bump_budget_version(
        row.project,
        action='update',
        summary=f'修改预算行 {row.expense_type}',
        line_id=str(row.id),
        before_amount=before,
        after_amount=row.budget_amount,
        operator=request.auth,
    )
    return ProjectBudgetLine.objects.select_related('wbs').get(id=row.id)


@router.delete('/pm/budgets/{line_id}', summary='删除预算行')
def delete_budget(request, line_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectBudgetLine.objects.select_related('project'),
        id=line_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_BUDGET)
    _assert_row_writable(row.project, action='删除预算')
    before = row.budget_amount
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    bump_budget_version(
        row.project,
        action='delete',
        summary=f'删除预算行 {row.expense_type}',
        line_id=str(row.id),
        before_amount=before,
        after_amount=0,
        operator=request.auth,
    )
    return response_success()


@router.get(
    '/pm/projects/{project_id}/budget-logs',
    response=List[ProjectBudgetChangeLogOut],
    summary='预算变更日志',
)
def list_budget_logs(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectBudgetChangeLog.objects.filter(project=proj, is_deleted=False)[:100]


@router.get(
    '/pm/projects/{project_id}/budget-adjustments',
    response=List[ProjectBudgetAdjustmentOut],
    summary='预算调整单列表',
)
def list_budget_adjustments(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectBudgetAdjustment.objects.filter(project=proj, is_deleted=False)


@router.post(
    '/pm/projects/{project_id}/budget-adjustments',
    response=ProjectBudgetAdjustmentOut,
    summary='创建预算调整单',
)
def create_budget_adjustment_api(
    request, project_id: str, data: ProjectBudgetAdjustmentIn
):
    proj = _get_project(
        request, project_id, perm=PERM_BUDGET, writable=True, action='创建预算调整'
    )
    return create_adjustment(
        proj,
        title=data.title,
        reason=data.reason,
        lines=data.lines_json or [],
        remark=data.remark,
        operator=request.auth,
    )


@router.put(
    '/pm/budget-adjustments/{row_id}',
    response=ProjectBudgetAdjustmentOut,
    summary='更新预算调整单（草稿）',
)
def update_budget_adjustment_api(request, row_id: str, data: ProjectBudgetAdjustmentIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectBudgetAdjustment.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_BUDGET)
    _assert_row_writable(row.project, action='更新预算调整')
    if row.status not in {'draft', 'rejected'}:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅草稿/驳回单可编辑')
    row.title = data.title
    row.reason = data.reason
    row.lines_json = data.lines_json or []
    row.remark = data.remark
    row.save()
    return row


def _submit_pm_business_ticket(request, *, business_type: str, business_id: str, title: str, data: dict = None):
    """提交业务工单：有绑定走审批，无绑定则自动通过（专用 sync 落业务副作用）。"""
    from core.workflow.workflow_api import create_business_ticket
    from core.workflow.workflow_schema import BusinessTicketCreateIn

    return create_business_ticket(
        request,
        BusinessTicketCreateIn(
            business_type=business_type,
            business_id=str(business_id),
            title=title,
            data=data or {},
        ),
    )


@router.post(
    '/pm/budget-adjustments/{row_id}/submit',
    response=ProjectBudgetAdjustmentOut,
    summary='提交预算调整单（优先走工作流）',
)
def submit_budget_adjustment_api(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectBudgetAdjustment.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_BUDGET)
    _assert_row_writable(row.project, action='提交预算调整')
    if row.status not in {'draft', 'rejected'}:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅草稿/驳回单可提交')
    if not (row.lines_json or []):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请至少填写一条调整明细')
    _submit_pm_business_ticket(
        request,
        business_type='project_budget_adjustment',
        business_id=str(row.id),
        title=f'预算调整 {row.number} {row.title}',
        data={'project_id': str(row.project_id), 'title': row.title},
    )
    row.refresh_from_db()
    return row


@router.post(
    '/pm/budget-adjustments/{row_id}/approve',
    response=ProjectBudgetAdjustmentOut,
    summary='审批通过预算调整单',
)
def approve_budget_adjustment_api(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectBudgetAdjustment.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    # 审批用结项级权限，避免编预算人自审自批
    assert_project_perm(row.project, request.auth, PERM_CLOSE)
    _assert_row_writable(row.project, action='审批预算调整')
    return approve_adjustment(row, operator=request.auth)


@router.post(
    '/pm/budget-adjustments/{row_id}/reject',
    response=ProjectBudgetAdjustmentOut,
    summary='驳回预算调整单',
)
def reject_budget_adjustment_api(
    request, row_id: str, data: ProjectBudgetRejectIn
):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectBudgetAdjustment.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_CLOSE)
    _assert_row_writable(row.project, action='驳回预算调整')
    return reject_adjustment(row, reason=data.reason, operator=request.auth)


@router.get(
    '/pm/projects/{project_id}/budget-versions/compare',
    response=ProjectBudgetCompareOut,
    summary='预算版本对比',
)
def compare_budget_versions_api(
    request, project_id: str, v1: int, v2: int
):
    proj = _get_project(request, project_id)
    return compare_budget_versions(proj, v1=v1, v2=v2)


# ---------- 销售合同 ----------

@router.get(
    '/pm/projects/{project_id}/contracts',
    response=List[ProjectSalesContractOut],
    summary='项目销售合同列表',
)
def list_contracts(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectSalesContract.objects.filter(
        project=proj, is_deleted=False
    ).select_related('client')


@router.post(
    '/pm/projects/{project_id}/contracts',
    response=ProjectSalesContractOut,
    summary='新增销售合同',
)
def create_contract(request, project_id: str, data: ProjectSalesContractIn):
    proj = _get_project(
        request, project_id, perm=PERM_COST, writable=True, action='新增合同'
    )
    payload = data.dict()
    status = payload.get('status') or 'draft'
    if status not in dict(ProjectSalesContract.STATUS_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效合同状态')
    if ProjectSalesContract.objects.filter(
        project=proj, number=payload['number'], is_deleted=False
    ).exists():
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '合同编号已存在')
    # 订单号回填
    so_number = (payload.get('sales_order_number') or '').strip()
    if so_number and not payload.get('sales_order_id'):
        from core.erp.sales_model import SalesOrder

        so = SalesOrder.objects.filter(number=so_number, is_deleted=False).first()
        if so:
            payload['sales_order_id'] = str(so.id)
            payload['sales_order_number'] = so.number
    row = ProjectSalesContract(project=proj, **payload)
    row.sys_creator = request.auth
    row.save()
    return ProjectSalesContract.objects.select_related('client').get(id=row.id)


@router.put(
    '/pm/contracts/{row_id}',
    response=ProjectSalesContractOut,
    summary='更新销售合同',
)
def update_contract(request, row_id: str, data: ProjectSalesContractIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectSalesContract.objects.select_related('project', 'client'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='更新合同')
    payload = data.dict()
    status = payload.get('status') or 'draft'
    if status not in dict(ProjectSalesContract.STATUS_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效合同状态')
    if (
        ProjectSalesContract.objects.filter(
            project=row.project, number=payload['number'], is_deleted=False
        )
        .exclude(id=row.id)
        .exists()
    ):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '合同编号已存在')
    for k, v in payload.items():
        setattr(row, k, v)
    row.save()
    return ProjectSalesContract.objects.select_related('client').get(id=row.id)


@router.delete('/pm/contracts/{row_id}', summary='删除销售合同')
def delete_contract(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectSalesContract.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='删除合同')
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- 风险 ----------

@router.get(
    '/pm/projects/{project_id}/risks',
    response=List[ProjectRiskSchemaOut],
    summary='项目风险列表',
)
def list_risks(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectRisk.objects.filter(project=proj, is_deleted=False).select_related('wbs')


@router.post(
    '/pm/projects/{project_id}/risks',
    response=ProjectRiskSchemaOut,
    summary='登记风险',
)
def create_risk(request, project_id: str, data: ProjectRiskSchemaIn):
    proj = _get_project(request, project_id, perm=PERM_COST, writable=True, action='登记风险')
    payload = data.dict()
    wbs_id = payload.pop('wbs_id', None) or None
    level = payload.get('level') or 'medium'
    status = payload.get('status') or 'open'
    if level not in dict(ProjectRisk.LEVEL_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效风险等级')
    if status not in dict(ProjectRisk.STATUS_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效风险状态')
    wbs = resolve_wbs_for_project(str(proj.id), wbs_id) if wbs_id else None
    if status in {'closed', 'accepted'} and not payload.get('closed_at'):
        payload['closed_at'] = date_cls.today()
    row = ProjectRisk(project=proj, wbs=wbs, **payload)
    row.sys_creator = request.auth
    row.save()
    return ProjectRisk.objects.select_related('wbs').get(id=row.id)


@router.put(
    '/pm/risks/{row_id}',
    response=ProjectRiskSchemaOut,
    summary='更新风险',
)
def update_risk(request, row_id: str, data: ProjectRiskSchemaIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectRisk.objects.select_related('project', 'wbs'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='更新风险')
    payload = data.dict()
    wbs_id = payload.pop('wbs_id', None) or None
    level = payload.get('level') or 'medium'
    status = payload.get('status') or 'open'
    if level not in dict(ProjectRisk.LEVEL_CHOICES) or status not in dict(
        ProjectRisk.STATUS_CHOICES
    ):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效风险等级或状态')
    wbs = resolve_wbs_for_project(str(row.project_id), wbs_id) if wbs_id else None
    if status in {'closed', 'accepted'} and not payload.get('closed_at'):
        payload['closed_at'] = row.closed_at or date_cls.today()
    for k, v in payload.items():
        setattr(row, k, v)
    row.wbs = wbs
    row.save()
    return ProjectRisk.objects.select_related('wbs').get(id=row.id)


@router.delete('/pm/risks/{row_id}', summary='删除风险')
def delete_risk(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectRisk.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='删除风险')
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- 成员 ----------

@router.get(
    '/pm/projects/{project_id}/members',
    response=List[ProjectMemberSchemaOut],
    summary='项目成员列表',
)
def list_members(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectMember.objects.filter(project=proj, is_deleted=False)


@router.post(
    '/pm/projects/{project_id}/members',
    response=ProjectMemberSchemaOut,
    summary='添加项目成员',
)
def create_member(request, project_id: str, data: ProjectMemberSchemaIn):
    proj = _get_project(request, project_id, perm=PERM_MANAGE, writable=True, action='添加成员')
    payload = data.dict()
    user_id = (payload.get('user_id') or '').strip()
    if not user_id:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '用户ID必填')
    exists = ProjectMember.objects.filter(
        project=proj, user_id=user_id, is_deleted=False
    ).exists()
    if exists:
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该用户已是项目成员')
    row = ProjectMember(project=proj, **payload)
    row.sys_creator = request.auth
    row.save()
    return row


@router.put(
    '/pm/members/{row_id}',
    response=ProjectMemberSchemaOut,
    summary='更新项目成员权限',
)
def update_member(request, row_id: str, data: ProjectMemberSchemaIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectMember.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_MANAGE)
    _assert_row_writable(row.project, action='更新成员')
    payload = data.dict()
    # 不允许改绑 user_id，只更新权限与姓名展示
    for k in ('user_name', 'can_view', 'can_budget', 'can_cost', 'can_close', 'remark'):
        if k in payload:
            setattr(row, k, payload[k])
    row.save()
    return row


@router.delete('/pm/members/{row_id}', summary='移除项目成员')
def delete_member(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectMember.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_MANAGE)
    _assert_row_writable(row.project, action='移除成员')
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- 报工 ----------

@router.get(
    '/pm/projects/{project_id}/timesheets',
    response=List[ProjectTimesheetSchemaOut],
    summary='项目报工列表',
)
def list_timesheets(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectTimesheet.objects.filter(project=proj, is_deleted=False)


@router.post(
    '/pm/projects/{project_id}/timesheets',
    response=ProjectTimesheetSchemaOut,
    summary='新增报工',
)
def create_timesheet(request, project_id: str, data: ProjectTimesheetSchemaIn):
    from core.hr.attendance_service import check_timesheet_against_attendance
    from core.hr.employee_service import resolve_timesheet_person_and_rate

    proj = _get_project(request, project_id, perm=PERM_COST, writable=True, action='登记报工')
    assert_project_accepts_cost(proj, doc_label='报工')
    payload = data.dict()
    resolved = resolve_timesheet_person_and_rate(
        employee_id=payload.pop('employee_id', None),
        user_id=payload.get('user_id'),
        user_name=payload.get('user_name'),
        hourly_rate=payload.get('hourly_rate'),
        rate_source=payload.pop('rate_source', None),
    )
    if not (resolved.get('user_name') or '').strip():
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '报工人员姓名不能为空')
    warn = check_timesheet_against_attendance(
        employee_id=resolved.get('employee_id'),
        work_date=payload['work_date'],
        hours=payload['hours'],
    )
    if warn:
        import logging

        logging.getLogger(__name__).warning('timesheet attendance: %s', warn)
    row = ProjectTimesheet(
        project=proj,
        user_id=resolved.get('user_id'),
        user_name=resolved['user_name'],
        employee_id=resolved.get('employee_id'),
        work_date=payload['work_date'],
        hours=payload['hours'],
        hourly_rate=resolved['hourly_rate'],
        rate_source=resolved['rate_source'],
        remark=payload.get('remark'),
    )
    row.sys_creator = request.auth
    row.save()
    # 重新加载关联，供入账取核算项目/部门
    row = ProjectTimesheet.objects.select_related(
        'project', 'project__accounting_project', 'project__dept', 'employee'
    ).get(id=row.id)
    sync_timesheet_voucher(row, create=True)
    return row


@router.put(
    '/pm/timesheets/{row_id}',
    response=ProjectTimesheetSchemaOut,
    summary='更新报工',
)
def update_timesheet(request, row_id: str, data: ProjectTimesheetSchemaIn):
    from core.hr.employee_service import resolve_timesheet_person_and_rate

    book = book_from_request(request)
    row = get_object_or_404(
        ProjectTimesheet.objects.select_related(
            'project', 'project__accounting_project', 'project__dept', 'employee'
        ),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='更新报工')
    assert_project_accepts_cost(row.project, doc_label='报工')
    payload = data.dict()
    resolved = resolve_timesheet_person_and_rate(
        employee_id=payload.pop('employee_id', None),
        user_id=payload.get('user_id'),
        user_name=payload.get('user_name'),
        hourly_rate=payload.get('hourly_rate'),
        rate_source=payload.pop('rate_source', None),
    )
    if not (resolved.get('user_name') or '').strip():
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '报工人员姓名不能为空')
    from core.hr.attendance_service import check_timesheet_against_attendance

    warn = check_timesheet_against_attendance(
        employee_id=resolved.get('employee_id'),
        work_date=payload['work_date'],
        hours=payload['hours'],
        exclude_timesheet_id=str(row.id),
    )
    if warn:
        import logging

        logging.getLogger(__name__).warning('timesheet attendance: %s', warn)
    row.user_id = resolved.get('user_id')
    row.user_name = resolved['user_name']
    row.employee_id = resolved.get('employee_id')
    row.work_date = payload['work_date']
    row.hours = payload['hours']
    row.hourly_rate = resolved['hourly_rate']
    row.rate_source = resolved['rate_source']
    row.remark = payload.get('remark')
    row.save()
    sync_timesheet_voucher(row, create=True)
    return row


@router.delete('/pm/timesheets/{row_id}', summary='删除报工')
def delete_timesheet(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectTimesheet.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='删除报工')
    assert_project_accepts_cost(row.project, doc_label='报工')
    sync_timesheet_voucher(row, create=False)
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- WBS ----------

@router.get(
    '/pm/projects/{project_id}/wbs',
    summary='项目WBS列表/树',
)
def list_wbs(request, project_id: str, tree: Optional[int] = None):
    proj = _get_project(request, project_id)
    rows = list(
        ProjectWbs.objects.filter(project=proj, is_deleted=False).order_by(
            'sort', 'code', 'sys_create_datetime'
        )
    )
    if tree:
        return build_wbs_tree(rows)
    return serialize_flat(rows)


@router.get(
    '/pm/projects/{project_id}/wbs/dependencies',
    response=List[ProjectWbsDependencyOut],
    summary='WBS前置依赖列表',
)
def list_wbs_dependencies(request, project_id: str):
    proj = _get_project(request, project_id)
    return serialize_dependencies(str(proj.id))


@router.post(
    '/pm/projects/{project_id}/wbs/dependencies',
    response=ProjectWbsDependencyOut,
    summary='新增WBS前置依赖',
)
def create_wbs_dep_api(request, project_id: str, data: ProjectWbsDependencyIn):
    proj = _get_project(
        request, project_id, perm=PERM_COST, writable=True, action='新增WBS依赖'
    )
    row = create_wbs_dependency(
        project_id=str(proj.id),
        predecessor_id=str(data.predecessor_id),
        successor_id=str(data.successor_id),
        lag_days=int(data.lag_days or 0),
        remark=data.remark,
        operator=request.auth,
    )
    for d in serialize_dependencies(str(proj.id)):
        if d['id'] == str(row.id):
            return d
    return {'id': str(row.id)}


@router.delete('/pm/wbs-dependencies/{row_id}', summary='删除WBS前置依赖')
def delete_wbs_dep(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectWbsDependency.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='删除WBS依赖')
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


@router.post(
    '/pm/projects/{project_id}/wbs',
    response=ProjectWbsSchemaOut,
    summary='新增WBS节点',
)
def create_wbs(request, project_id: str, data: ProjectWbsSchemaIn):
    proj = _get_project(request, project_id, perm=PERM_COST, writable=True, action='新增WBS')
    payload = data.dict()
    parent_id = payload.pop('parent_id', None) or None
    status = payload.get('status') or 'pending'
    if status not in dict(ProjectWbs.STATUS_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效WBS状态')
    assert_code_unique(str(proj.id), payload.get('code') or '')
    assert_parent_valid(str(proj.id), None, parent_id)
    row = ProjectWbs(project=proj, parent_id=parent_id, **payload)
    row.sys_creator = request.auth
    row.save()
    return row


@router.put(
    '/pm/wbs/{row_id}',
    response=ProjectWbsSchemaOut,
    summary='更新WBS节点',
)
def update_wbs(request, row_id: str, data: ProjectWbsSchemaIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectWbs, id=row_id, project__book=book, is_deleted=False
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='更新WBS')
    payload = data.dict()
    parent_id = payload.pop('parent_id', None) or None
    status = payload.get('status') or 'pending'
    if status not in dict(ProjectWbs.STATUS_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效WBS状态')
    assert_code_unique(str(row.project_id), payload.get('code') or '', exclude_id=str(row.id))
    assert_parent_valid(str(row.project_id), str(row.id), parent_id)
    for k, v in payload.items():
        setattr(row, k, v)
    row.parent_id = parent_id
    row.save()
    return row


@router.delete('/pm/wbs/{row_id}', summary='删除WBS节点')
def delete_wbs(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectWbs, id=row_id, project__book=book, is_deleted=False
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='删除WBS')
    assert_wbs_deletable(row)
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- 里程碑 ----------

@router.get(
    '/pm/projects/{project_id}/milestones',
    response=List[ProjectMilestoneSchemaOut],
    summary='项目里程碑列表',
)
def list_milestones(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectMilestone.objects.filter(project=proj, is_deleted=False).select_related(
        'wbs'
    )


@router.post(
    '/pm/projects/{project_id}/milestones',
    response=ProjectMilestoneSchemaOut,
    summary='新增里程碑',
)
def create_milestone(request, project_id: str, data: ProjectMilestoneSchemaIn):
    proj = _get_project(
        request, project_id, perm=PERM_COST, writable=True, action='新增里程碑'
    )
    payload = data.dict()
    wbs_id = payload.pop('wbs_id', None) or None
    wbs = resolve_wbs_for_project(str(proj.id), wbs_id)
    row = ProjectMilestone(project=proj, wbs=wbs, **payload)
    row.sys_creator = request.auth
    row.save()
    return ProjectMilestone.objects.select_related('wbs').get(id=row.id)


@router.put(
    '/pm/milestones/{row_id}',
    response=ProjectMilestoneSchemaOut,
    summary='更新里程碑',
)
def update_milestone(request, row_id: str, data: ProjectMilestoneSchemaIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectMilestone.objects.select_related('project', 'wbs'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='更新里程碑')
    payload = data.dict()
    wbs_id = payload.pop('wbs_id', None) or None
    wbs = resolve_wbs_for_project(str(row.project_id), wbs_id)
    for k, v in payload.items():
        setattr(row, k, v)
    row.wbs = wbs
    row.save()
    return ProjectMilestone.objects.select_related('wbs').get(id=row.id)


@router.delete('/pm/milestones/{row_id}', summary='删除里程碑')
def delete_milestone(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectMilestone.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='删除里程碑')
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- 收款计划 ----------

@router.get(
    '/pm/projects/{project_id}/receipt-plans',
    response=List[ProjectReceiptPlanSchemaOut],
    summary='收款计划列表',
)
def list_receipt_plans(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectReceiptPlan.objects.filter(project=proj, is_deleted=False).select_related(
        'contract'
    )


@router.post(
    '/pm/projects/{project_id}/receipt-plans',
    response=ProjectReceiptPlanSchemaOut,
    summary='新增收款计划',
)
def create_receipt_plan(request, project_id: str, data: ProjectReceiptPlanSchemaIn):
    from core.erp.sales_model import SalesOrder

    proj = _get_project(
        request, project_id, perm=PERM_COST, writable=True, action='新增收款计划'
    )
    payload = data.dict()
    status = payload.get('status') or 'pending'
    if status not in dict(ProjectReceiptPlan.STATUS_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效收款计划状态')
    contract_id = payload.pop('contract_id', None) or None
    contract = None
    if contract_id:
        contract = ProjectSalesContract.objects.filter(
            id=contract_id, project=proj, is_deleted=False
        ).first()
        if not contract:
            from common.business_exceptions import raise_business_error
            from common.error_codes import ErrorCode

            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '合同不存在或不属于本项目')
    # 按订单号回填 sales_order_id，并校验订单项目一致
    so_number = (payload.get('sales_order_number') or '').strip()
    if so_number and not payload.get('sales_order_id'):
        ap_id = str(proj.accounting_project_id) if proj.accounting_project_id else None
        so = SalesOrder.objects.filter(number=so_number, is_deleted=False).first()
        if so:
            if ap_id and so.project_id and str(so.project_id) != ap_id:
                from common.business_exceptions import raise_business_error
                from common.error_codes import ErrorCode

                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    f'销售订单 {so_number} 未绑定本项目',
                )
            payload['sales_order_id'] = str(so.id)
            payload['sales_order_number'] = so.number
    row = ProjectReceiptPlan(project=proj, contract=contract, **payload)
    row.sys_creator = request.auth
    row.save()
    return row


@router.put(
    '/pm/receipt-plans/{row_id}',
    response=ProjectReceiptPlanSchemaOut,
    summary='更新收款计划',
)
def update_receipt_plan(request, row_id: str, data: ProjectReceiptPlanSchemaIn):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectReceiptPlan.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='更新收款计划')
    payload = data.dict()
    contract_id = payload.pop('contract_id', None) or None
    if contract_id:
        contract = ProjectSalesContract.objects.filter(
            id=contract_id, project=row.project, is_deleted=False
        ).first()
        if not contract:
            from common.business_exceptions import raise_business_error
            from common.error_codes import ErrorCode

            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '合同不存在或不属于本项目')
        row.contract = contract
    else:
        row.contract = None
    for k, v in payload.items():
        setattr(row, k, v)
    row.save()
    return row


@router.delete('/pm/receipt-plans/{row_id}', summary='删除收款计划')
def delete_receipt_plan(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectReceiptPlan.objects.select_related('project'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='删除收款计划')
    row.is_deleted = True
    row.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return response_success()


# ---------- 收入确认 ----------

@router.get(
    '/pm/projects/{project_id}/revenue-confirms',
    response=List[ProjectRevenueConfirmSchemaOut],
    summary='收入确认列表',
)
def list_revenue_confirms(request, project_id: str):
    proj = _get_project(request, project_id)
    return ProjectRevenueConfirm.objects.filter(project=proj, is_deleted=False).select_related(
        'milestone', 'contract'
    )


@router.post(
    '/pm/projects/{project_id}/revenue-confirms',
    response=ProjectRevenueConfirmSchemaOut,
    summary='新建并可选入账收入确认',
)
@transaction.atomic
def create_revenue_confirm(request, project_id: str, data: ProjectRevenueConfirmSchemaIn):
    proj = _get_project(
        request, project_id, perm=PERM_COST, writable=True, action='收入确认'
    )
    # Serialize cumulative percentage calculations for this project.
    proj = BusinessProject.objects.select_for_update().get(id=proj.id)
    payload = data.dict()
    auto_post = payload.pop('auto_post', True)
    contract_id = payload.get('contract_id') or None
    from common.business_exceptions import raise_business_error
    from common.error_codes import ErrorCode

    if not contract_id:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '收入确认必须关联履约中或已关闭的销售合同',
        )
    contract = ProjectSalesContract.objects.select_for_update().filter(
        id=contract_id, project=proj, is_deleted=False
    ).first()
    if not contract:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '合同不存在或不属于本项目')
    if contract.status not in {'active', 'closed'}:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '只有履约中或已关闭合同可以确认收入',
        )
    contract_amount = contract.amount
    method = payload.get('method') or 'manual'
    if method not in dict(ProjectRevenueConfirm.METHOD_CHOICES):
        from common.business_exceptions import raise_business_error
        from common.error_codes import ErrorCode

        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '无效收入确认方式')
    amount = compute_confirm_amount(
        proj,
        method=method,
        progress_pct=payload.get('progress_pct'),
        contract_amount=contract_amount,
        amount=payload.get('amount'),
        milestone_id=payload.get('milestone_id'),
        contract_id=str(contract.id) if contract else None,
    )
    row = ProjectRevenueConfirm(
        project=proj,
        contract=contract,
        method=method,
        milestone_id=payload.get('milestone_id') or None,
        confirm_date=payload['confirm_date'],
        progress_pct=payload.get('progress_pct') or 0,
        amount=amount,
        contract_amount=contract_amount,
        remark=payload.get('remark'),
        status='draft',
    )
    row.sys_creator = request.auth
    row.save()
    if auto_post:
        row = ProjectRevenueConfirm.objects.select_related(
            'project', 'project__accounting_project', 'project__dept', 'project__client', 'milestone'
        ).get(id=row.id)
        post_revenue_confirm(row, operator=request.auth)
    return (
        ProjectRevenueConfirm.objects.select_related('milestone').get(id=row.id)
    )


@router.post(
    '/pm/revenue-confirms/{row_id}/post',
    response=ProjectRevenueConfirmSchemaOut,
    summary='收入确认入账',
)
def post_revenue_confirm_api(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectRevenueConfirm.objects.select_related(
            'project', 'project__accounting_project', 'project__dept', 'project__client', 'milestone'
        ),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='收入确认入账')
    post_revenue_confirm(row, operator=request.auth)
    return ProjectRevenueConfirm.objects.select_related('milestone').get(id=row.id)


@router.post(
    '/pm/revenue-confirms/{row_id}/void',
    response=ProjectRevenueConfirmSchemaOut,
    summary='作废收入确认',
)
def void_revenue_confirm_api(request, row_id: str):
    book = book_from_request(request)
    row = get_object_or_404(
        ProjectRevenueConfirm.objects.select_related('project', 'milestone'),
        id=row_id,
        project__book=book,
        is_deleted=False,
    )
    assert_project_perm(row.project, request.auth, PERM_COST)
    _assert_row_writable(row.project, action='作废收入确认')
    row = void_revenue_confirm(row, operator=request.auth)
    return row
