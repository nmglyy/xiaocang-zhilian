# -*- coding: utf-8 -*-
"""轻量生产 API"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from django.db import transaction
from django.shortcuts import get_object_or_404
from ninja import Field, Query, Router, Schema
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_crud import delete, retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.bom_lifecycle_service import (
    bom_lifecycle_snapshot,
    in_effect_q,
    obsolete_bom,
    parse_date,
    release_bom,
    strict_enabled,
)
from core.erp.bom_service import explode_bom, sync_bom_item_substitutes
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_schema import (
    BomDetailSchema,
    BomExplodeSchema,
    BomFilters,
    BomSchemaIn,
    BomSchemaOut,
    ManufactureOverviewSchema,
    OpTransferSchemaIn,
    OpTransferSchemaOut,
    OpTransferVoidSchema,
    ShopReportSchemaIn,
    ShopReportSchemaOut,
    ShopReportVoidSchema,
    WorkOrderCloseSchema,
    WorkOrderCompleteSchema,
    WorkOrderDetailSchema,
    WorkOrderFilters,
    WorkOrderIssueSchemaIn,
    WorkOrderIssueSchemaOut,
    WorkOrderOpSkipSchema,
    WorkOrderReturnSchemaIn,
    WorkOrderSchemaIn,
    WorkOrderSchemaOut,
    WorkOrderShortageSchema,
)
from core.erp.manufacture_service import (
    cancel_work_order,
    close_work_order,
    complete_work_order,
    create_rework_work_order,
    issue_work_order_materials,
    list_shortage_work_orders,
    list_work_order_issues,
    manufacture_overview,
    release_work_order,
    return_work_order_materials,
    shortage_analysis,
)
from core.erp.routing_model import OpTransfer, ShopReport
from core.erp.shop_report_service import (
    list_op_transfers,
    list_shop_reports,
    report_work_order_op,
    skip_work_order_op,
    transfer_work_order_op,
    void_op_transfer,
    void_shop_report,
)


def _bom_detail_qs():
    return Bom.objects.select_related('product').prefetch_related(
        'items__material',
        'items__unit',
        'items__substitutes__material',
        'items__substitutes__unit',
    )


def _save_bom_items(bom: Bom, items, product_id: str):
    for idx, item in enumerate(items, start=1):
        if str(item.material_id) == str(product_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '物料不能与产成品相同')
        bom_item = BomItem.objects.create(
            bom=bom,
            material_id=item.material_id,
            unit_id=item.unit_id,
            qty_per=item.qty_per,
            loss_rate=item.loss_rate or 0,
            sort=item.sort or idx,
            remark=item.remark,
        )
        if item.substitute:
            sync_bom_item_substitutes(
                bom_item,
                {
                    'material_id': item.substitute.material_id,
                    'unit_id': item.substitute.unit_id,
                    'priority': item.substitute.priority,
                    'ratio': item.substitute.ratio,
                    'remark': item.substitute.remark,
                },
            )

router = Router()


@router.get('/manufacture/overview', response=ManufactureOverviewSchema, summary='生产总览')
def api_manufacture_overview(request):
    return manufacture_overview()


@router.get(
    '/manufacture/shortage',
    response=List[WorkOrderShortageSchema],
    summary='欠料分析列表',
)
def api_manufacture_shortage_list(request):
    return list_shortage_work_orders()


# ==================== BOM ====================

@router.get('/bom', response=List[BomSchemaOut], summary='BOM列表')
@paginate(MyPagination)
def list_boms(request, filters: BomFilters = Query(...)):
    return retrieve(request, Bom, filters)


@router.get('/bom/number/next', summary='下一BOM编号')
def next_bom_number(request):
    return {'number': Bom.get_number()}


@router.get('/bom/{bom_id}', response=BomDetailSchema, summary='BOM详情')
def get_bom(request, bom_id: str):
    return get_object_or_404(_bom_detail_qs(), id=bom_id)


@router.get('/bom/{bom_id}/explode', response=BomExplodeSchema, summary='BOM多阶展算')
def api_explode_bom(request, bom_id: str, qty: float = 1):
    bom = get_object_or_404(Bom, id=bom_id)
    return explode_bom(bom, qty=qty)


@router.post('/bom', response=BomDetailSchema, summary='创建BOM')
def create_bom(request, data: BomSchemaIn):
    with transaction.atomic():
        if not data.items:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM至少需要一行物料')
        if data.approval_status and data.approval_status not in ('draft', 'released', 'obsolete'):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '发布状态取值非法')
        bom = Bom(
            number=data.number or Bom.get_number(),
            product_id=data.product_id,
            version=data.version or '1.0',
            is_active=data.is_active,
            remark=data.remark,
            approval_status=data.approval_status or 'released',
            effective_date=data.effective_date,
            expiry_date=data.expiry_date,
        )
        bom.sys_creator = request.auth
        bom.save()
        _save_bom_items(bom, data.items, data.product_id)
    return _bom_detail_qs().get(id=bom.id)


@router.put('/bom/{bom_id}', response=BomDetailSchema, summary='更新BOM')
def update_bom(request, bom_id: str, data: BomSchemaIn):
    bom = get_object_or_404(Bom, id=bom_id)
    if WorkOrder.objects.filter(
        bom=bom, status__in=['released', 'processing', 'completed', 'closed']
    ).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM已被工单使用，禁止整单覆盖；可新建版本')
    with transaction.atomic():
        if not data.items:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM至少需要一行物料')
        bom.product_id = data.product_id
        bom.version = data.version or bom.version
        bom.is_active = data.is_active
        bom.remark = data.remark
        # S30：允许在编辑时调整生效期；发布状态只走 release/obsolete 动作，避免绕过互斥
        bom.effective_date = data.effective_date if data.effective_date is not None else bom.effective_date
        bom.expiry_date = data.expiry_date if data.expiry_date is not None else bom.expiry_date
        if data.effective_date and data.expiry_date and data.expiry_date < data.effective_date:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '失效日期不能早于生效日期')
        if data.number:
            bom.number = data.number
        bom.save()
        bom.items.all().delete()
        _save_bom_items(bom, data.items, data.product_id)
    return _bom_detail_qs().get(id=bom.id)


@router.delete('/bom/{bom_id}', summary='删除BOM')
def delete_bom(request, bom_id: str):
    bom = get_object_or_404(Bom, id=bom_id)
    if WorkOrder.objects.filter(bom=bom).exclude(status='cancelled').exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'BOM已关联工单，不可删除')
    return delete(bom_id, Bom)


@router.get('/bom/product/{product_id}/active', response=List[BomSchemaOut], summary='产成品可用BOM')
def list_active_boms_for_product(request, product_id: str):
    return Bom.objects.filter(product_id=product_id, is_active=True).order_by('-sys_create_datetime')


class BomReleaseIn(Schema):
    effective_date: Optional[str] = Field(None, description='YYYY-MM-DD，空=立即生效')
    expiry_date: Optional[str] = Field(None, description='YYYY-MM-DD，空=不限')
    supersede_others: bool = Field(True, description='是否停用同产品其他已发布版本')


@router.post('/bom/{bom_id}/release', summary='发布BOM')
def api_release_bom(request, bom_id: str, data: BomReleaseIn):
    bom = release_bom(
        bom_id,
        effective_date=parse_date(data.effective_date),
        expiry_date=parse_date(data.expiry_date),
        operator=request.auth,
        supersede_others=data.supersede_others,
    )
    return response_success(
        f'BOM {bom.number} v{bom.version} 已发布',
        data=bom_lifecycle_snapshot(bom),
    )


@router.post('/bom/{bom_id}/obsolete', summary='停用BOM')
def api_obsolete_bom(request, bom_id: str, reason: Optional[str] = None):
    bom = obsolete_bom(bom_id, operator=request.auth, reason=reason)
    return response_success(f'BOM {bom.number} v{bom.version} 已停用')


@router.get('/bom/{bom_id}/lifecycle', summary='BOM生命周期摘要')
def api_bom_lifecycle(request, bom_id: str):
    bom = get_object_or_404(Bom, id=bom_id)
    return bom_lifecycle_snapshot(bom)


@router.get('/bom/{bom_id}/effective', summary='BOM在指定日是否可用')
def api_bom_effective(request, bom_id: str, on_date: Optional[str] = None):
    bom = get_object_or_404(Bom, id=bom_id)
    day = parse_date(on_date) or date.today()
    ok = Bom.objects.filter(
        id=bom.id,
        is_deleted=False,
        is_active=True,
    ).filter(in_effect_q(day)).exists()
    return {'bom_id': str(bom.id), 'on_date': day.isoformat(), 'usable': ok, 'strict_mode': strict_enabled()}


# ==================== 生产工单 ====================

@router.get('/work-order', response=List[WorkOrderSchemaOut], summary='工单列表')
@paginate(MyPagination)
def list_work_orders(request, filters: WorkOrderFilters = Query(...)):
    return retrieve(request, WorkOrder, filters)


@router.get('/work-order/number/next', summary='下一工单号')
def next_work_order_number(request):
    return {'number': WorkOrder.get_number()}


# 必须注册在 /work-order/{wo_id} 之前：ninja 按声明顺序匹配，
# 否则 "export" 会被当成工单 ID 交给详情接口
@router.get('/work-order/export', summary='工单列表导出 CSV')
def export_work_orders(request, filters: WorkOrderFilters = Query(...)):
    """S53：与列表同口径（同一 filters + retrieve），上限 5000 行。"""
    from core.erp.csv_export import csv_response
    from core.erp.export_rows import work_order_export

    qs = (
        retrieve(request, WorkOrder, filters)
        .select_related('product', 'warehouse')
        .order_by('-create_time')[:5000]
    )
    header, rows = work_order_export(qs)
    return csv_response('work-orders.csv', header, rows)


@router.get('/work-order/{wo_id}', response=WorkOrderDetailSchema, summary='工单详情')
def get_work_order(request, wo_id: str):
    return _work_order_detail(wo_id)


@router.post('/work-order', response=WorkOrderDetailSchema, summary='创建工单')
def create_work_order(request, data: WorkOrderSchemaIn):
    from core.erp.routing_model import Routing

    bom = get_object_or_404(Bom, id=data.bom_id, is_active=True)
    product_id = data.product_id or str(bom.product_id)
    if str(product_id) != str(bom.product_id):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '产成品必须与 BOM 一致')
    routing_id = data.routing_id
    if routing_id:
        routing = get_object_or_404(Routing, id=routing_id, is_active=True)
        if str(routing.product_id) != str(product_id):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '工艺路线必须与产成品一致')
    source_type = data.source_type or 'manual'
    valid_sources = {c[0] for c in WorkOrder.SOURCE_TYPE_CHOICES}
    if source_type not in valid_sources:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效来源类型: {source_type}')
    with transaction.atomic():
        wo = WorkOrder(
            number=data.number or WorkOrder.get_number(),
            bom=bom,
            routing_id=routing_id,
            product_id=product_id,
            warehouse_id=data.warehouse_id,
            plan_qty=data.plan_qty,
            plan_date=data.plan_date,
            project_id=data.project_id,
            project_name=data.project_name,
            source_type=source_type,
            source_id=data.source_id,
            source_number=data.source_number,
            remark=data.remark,
            status='draft',
        )
        wo.sys_creator = request.auth
        wo.save()
    return _work_order_detail(wo.id)


def _work_order_detail(wo_id: str):
    return (
        WorkOrder.objects.select_related('bom', 'routing', 'product', 'warehouse', 'other_out')
        .prefetch_related(
            'materials__material',
            'materials__unit',
            'ops__work_center',
        )
        .get(id=wo_id)
    )


@router.post('/work-order/{wo_id}/release', response=WorkOrderDetailSchema, summary='下达工单')
def api_release_work_order(request, wo_id: str):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    release_work_order(wo)
    return _work_order_detail(wo.id)


@router.post('/work-order/{wo_id}/issue', response=WorkOrderDetailSchema, summary='工单领料（全量未领兼容）')
def api_issue_materials(request, wo_id: str, data: WorkOrderIssueSchemaIn = WorkOrderIssueSchemaIn()):
    """兼容旧入口：无明细时按未领全量领料；有明细时按分批领料。"""
    wo = get_object_or_404(WorkOrder, id=wo_id)
    payload = None
    if data.lines:
        payload = [
            {
                'material_id': x.material_id,
                'quantity': x.quantity,
                'actual_material_id': x.actual_material_id or x.substitute_material_id,
            }
            for x in data.lines
        ]
    issue_work_order_materials(
        wo,
        payload,
        issue_date=data.issue_date,
        remark=data.remark,
        over_issue_request_id=data.over_issue_request_id,
    )
    return _work_order_detail(wo.id)


@router.get('/work-order/{wo_id}/issue-limits', summary='工单领料上限（含已批超领额度）')
def api_issue_limits(
    request, wo_id: str, over_issue_request_id: Optional[str] = None
):
    """S54：前端输入框上限的唯一来源，口径与后端校验一致。"""
    from core.erp.over_issue_service import issue_limits

    wo = get_object_or_404(WorkOrder, id=wo_id)
    return issue_limits(wo, over_issue_request_id=over_issue_request_id)


@router.get(
    '/work-order/{wo_id}/issues',
    response=List[WorkOrderIssueSchemaOut],
    summary='工单领退料历史',
)
def api_list_work_order_issues(request, wo_id: str):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    return list(list_work_order_issues(wo))


@router.post(
    '/work-order/{wo_id}/issues',
    response=WorkOrderDetailSchema,
    summary='工单分批领料',
)
def api_create_work_order_issue(request, wo_id: str, data: WorkOrderIssueSchemaIn):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    payload = None
    if data.lines:
        payload = [
            {
                'material_id': x.material_id,
                'quantity': x.quantity,
                'actual_material_id': x.actual_material_id or x.substitute_material_id,
            }
            for x in data.lines
        ]
    issue_work_order_materials(
        wo,
        payload,
        issue_date=data.issue_date,
        remark=data.remark,
        over_issue_request_id=data.over_issue_request_id,
    )
    return _work_order_detail(wo.id)


@router.post(
    '/work-order/{wo_id}/returns',
    response=WorkOrderDetailSchema,
    summary='工单退料',
)
def api_return_work_order_materials(request, wo_id: str, data: WorkOrderReturnSchemaIn):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    if not data.lines:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '退料明细不能为空')
    payload = [{'material_id': x.material_id, 'quantity': x.quantity} for x in data.lines]
    return_work_order_materials(wo, payload, issue_date=data.issue_date, remark=data.remark)
    return _work_order_detail(wo.id)


@router.get(
    '/work-order/{wo_id}/shortage',
    response=WorkOrderShortageSchema,
    summary='工单欠料分析',
)
def api_work_order_shortage(request, wo_id: str):
    wo = get_object_or_404(
        WorkOrder.objects.select_related('warehouse').prefetch_related(
            'materials__material', 'materials__unit'
        ),
        id=wo_id,
    )
    return shortage_analysis(wo)


@router.post('/work-order/{wo_id}/complete', response=WorkOrderDetailSchema, summary='工单完工入库')
def api_complete_work_order(request, wo_id: str, data: WorkOrderCompleteSchema = WorkOrderCompleteSchema()):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    complete_work_order(
        wo, data.quantity, incomplete_remark=data.incomplete_remark
    )
    return _work_order_detail(wo.id)


@router.post('/work-order/{wo_id}/close', response=WorkOrderDetailSchema, summary='关单')
def api_close_work_order(request, wo_id: str, data: WorkOrderCloseSchema = WorkOrderCloseSchema()):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    user = getattr(request, 'auth', None) or getattr(request, 'user', None)
    closed_by = None
    if user is not None:
        closed_by = (
            getattr(user, 'username', None)
            or getattr(user, 'name', None)
            or str(getattr(user, 'id', '') or '')
        )
    close_work_order(
        wo,
        data.remark,
        remaining_action=data.remaining_action or 'return',
        closed_by=closed_by or None,
    )
    return _work_order_detail(wo.id)


@router.post('/work-order/{wo_id}/cancel', summary='取消工单')
def api_cancel_work_order(request, wo_id: str):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    cancel_work_order(wo)
    return response_success(f'工单 {wo.number} 已取消')


class ReworkIn(Schema):
    plan_qty: Decimal
    bom_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    plan_date: Optional[date] = None
    remark: Optional[str] = None
    number: Optional[str] = None


@router.post(
    '/work-order/{wo_id}/rework',
    response=WorkOrderDetailSchema,
    summary='开返工/重工工单',
)
def api_create_rework(request, wo_id: str, data: ReworkIn):
    parent = get_object_or_404(WorkOrder, id=wo_id, is_deleted=False)
    wo = create_rework_work_order(
        parent,
        plan_qty=data.plan_qty,
        bom_id=data.bom_id,
        warehouse_id=data.warehouse_id,
        plan_date=data.plan_date,
        remark=data.remark,
        number=data.number,
        user=request.auth,
    )
    return _work_order_detail(wo.id)


def _shop_report_out(report: ShopReport) -> dict:
    op = report.work_order_op
    return {
        'id': str(report.id),
        'number': report.number,
        'work_order_id': str(report.work_order_id),
        'work_order_number': getattr(report.work_order, 'number', None),
        'work_order_op_id': str(report.work_order_op_id),
        'op_seq': getattr(op, 'seq', None),
        'op_name': getattr(op, 'name', None),
        'work_center_id': str(report.work_center_id) if report.work_center_id else None,
        'work_center_name': getattr(report.work_center, 'name', None) if report.work_center_id else None,
        'report_date': report.report_date,
        'good_qty': report.good_qty,
        'scrap_qty': report.scrap_qty,
        'labor_hours': report.labor_hours,
        'operator_name': report.operator_name,
        'status': report.status,
        'status_display': dict(ShopReport.STATUS_CHOICES).get(report.status, report.status),
        'void_remark': report.void_remark,
        'remark': report.remark,
    }


def _op_transfer_out(transfer: OpTransfer) -> dict:
    return {
        'id': str(transfer.id),
        'number': transfer.number,
        'work_order_id': str(transfer.work_order_id),
        'work_order_number': getattr(transfer.work_order, 'number', None),
        'from_op_id': str(transfer.from_op_id),
        'from_op_seq': getattr(transfer.from_op, 'seq', None),
        'from_op_name': getattr(transfer.from_op, 'name', None),
        'to_op_id': str(transfer.to_op_id),
        'to_op_seq': getattr(transfer.to_op, 'seq', None),
        'to_op_name': getattr(transfer.to_op, 'name', None),
        'quantity': transfer.quantity,
        'transfer_date': transfer.transfer_date,
        'status': transfer.status,
        'status_display': {'posted': '已过账', 'voided': '已作废'}.get(
            transfer.status, transfer.status
        ),
        'remark': transfer.remark,
    }


@router.post(
    '/work-order/{wo_id}/report',
    response=ShopReportSchemaOut,
    summary='工序报工',
)
def api_work_order_report(request, wo_id: str, data: ShopReportSchemaIn):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    report = report_work_order_op(
        wo,
        data.op_id,
        good_qty=data.good_qty,
        scrap_qty=data.scrap_qty,
        labor_hours=data.labor_hours,
        work_center_id=data.work_center_id,
        operator_name=data.operator_name,
        report_date=data.report_date,
        remark=data.remark,
    )
    report = (
        ShopReport.objects.select_related('work_order', 'work_order_op', 'work_center')
        .get(id=report.id)
    )
    return _shop_report_out(report)


@router.get(
    '/work-order/{wo_id}/reports',
    response=List[ShopReportSchemaOut],
    summary='工单报工历史',
)
def api_list_work_order_reports(request, wo_id: str):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    return [_shop_report_out(r) for r in list_shop_reports(wo)]


@router.post(
    '/work-order/{wo_id}/reports/{report_id}/void',
    response=ShopReportSchemaOut,
    summary='作废报工',
)
def api_void_work_order_report(request, wo_id: str, report_id: str, data: ShopReportVoidSchema = ShopReportVoidSchema()):
    report = get_object_or_404(ShopReport, id=report_id, work_order_id=wo_id)
    void_shop_report(str(report.id), remark=data.remark)
    report = (
        ShopReport.objects.select_related('work_order', 'work_order_op', 'work_center')
        .get(id=report_id)
    )
    return _shop_report_out(report)


@router.post(
    '/work-order/{wo_id}/transfer',
    response=OpTransferSchemaOut,
    summary='工序移转',
)
def api_work_order_transfer(request, wo_id: str, data: OpTransferSchemaIn):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    transfer = transfer_work_order_op(
        wo,
        data.from_op_id,
        data.quantity,
        to_op_id=data.to_op_id,
        transfer_date=data.transfer_date,
        remark=data.remark,
    )
    transfer = (
        OpTransfer.objects.select_related('work_order', 'from_op', 'to_op').get(id=transfer.id)
    )
    return _op_transfer_out(transfer)


@router.get(
    '/work-order/{wo_id}/transfers',
    response=List[OpTransferSchemaOut],
    summary='工单移转历史',
)
def api_list_work_order_transfers(request, wo_id: str):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    return [_op_transfer_out(t) for t in list_op_transfers(wo)]


@router.post(
    '/work-order/{wo_id}/transfers/{transfer_id}/void',
    response=OpTransferSchemaOut,
    summary='作废移转',
)
def api_void_work_order_transfer(
    request, wo_id: str, transfer_id: str, data: OpTransferVoidSchema = OpTransferVoidSchema()
):
    transfer = get_object_or_404(OpTransfer, id=transfer_id, work_order_id=wo_id)
    void_op_transfer(str(transfer.id), remark=data.remark)
    transfer = (
        OpTransfer.objects.select_related('work_order', 'from_op', 'to_op').get(id=transfer_id)
    )
    return _op_transfer_out(transfer)


@router.post(
    '/work-order/{wo_id}/ops/{op_id}/skip',
    response=WorkOrderDetailSchema,
    summary='跳过工序',
)
def api_skip_work_order_op(request, wo_id: str, op_id: str, data: WorkOrderOpSkipSchema = WorkOrderOpSkipSchema()):
    wo = get_object_or_404(WorkOrder, id=wo_id)
    skip_work_order_op(wo, op_id, remark=data.remark)
    return _work_order_detail(wo.id)
