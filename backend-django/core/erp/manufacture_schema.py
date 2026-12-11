# -*- coding: utf-8 -*-
"""轻量生产 Schema"""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from ninja import Field, ModelSchema, Schema

from common.fu_schema import FuFilters
from core.erp.manufacture_model import (
    Bom,
    BomItem,
    BomSubstitute,
    WorkOrder,
    WorkOrderIssue,
    WorkOrderIssueLine,
    WorkOrderMaterial,
)


class BomFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__icontains')
    product_id: Optional[str] = None
    is_active: Optional[bool] = None
    approval_status: Optional[str] = Field(None, q='approval_status')


class BomSubstituteSchemaIn(Schema):
    material_id: str
    unit_id: str
    priority: int = 1
    ratio: Decimal = Decimal('1')
    remark: Optional[str] = None


class BomItemSchemaIn(Schema):
    material_id: str
    unit_id: str
    qty_per: Decimal
    loss_rate: Decimal = Decimal('0')
    sort: int = 1
    remark: Optional[str] = None
    substitute: Optional[BomSubstituteSchemaIn] = None


class BomSchemaIn(Schema):
    number: Optional[str] = None
    product_id: str
    version: str = '1.0'
    is_active: bool = True
    remark: Optional[str] = None
    # S30 生命周期：不传则保持默认 released（行为等价），可显式传 draft 走先草稿后发布
    approval_status: Optional[str] = None
    effective_date: Optional[date] = None
    expiry_date: Optional[date] = None
    items: List[BomItemSchemaIn] = Field(default_factory=list)


class BomSubstituteSchemaOut(ModelSchema):
    id: Optional[str] = None
    material_id: Optional[str] = None
    material_number: Optional[str] = Field(None, alias='material.number')
    material_name: Optional[str] = Field(None, alias='material.name')
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias='unit.name')

    class Meta:
        model = BomSubstitute
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_material_id(obj):
        return str(obj.material_id) if obj.material_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


class BomItemSchemaOut(ModelSchema):
    id: Optional[str] = None
    material_id: Optional[str] = None
    material_number: Optional[str] = Field(None, alias='material.number')
    material_name: Optional[str] = Field(None, alias='material.name')
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias='unit.name')
    substitute: Optional[BomSubstituteSchemaOut] = None
    substitutes: List[BomSubstituteSchemaOut] = []

    class Meta:
        model = BomItem
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_material_id(obj):
        return str(obj.material_id) if obj.material_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None

    @staticmethod
    def resolve_substitutes(obj):
        return list(obj.substitutes.all())

    @staticmethod
    def resolve_substitute(obj):
        return obj.substitutes.order_by('priority').first()


class BomSchemaOut(ModelSchema):
    id: Optional[str] = None
    product_id: Optional[str] = None
    product_number: Optional[str] = Field(None, alias='product.number')
    product_name: Optional[str] = Field(None, alias='product.name')
    items_count: Optional[int] = None

    class Meta:
        model = Bom
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_product_id(obj):
        return str(obj.product_id) if obj.product_id else None

    @staticmethod
    def resolve_items_count(obj):
        return obj.items.count()


class BomDetailSchema(BomSchemaOut):
    items: List[BomItemSchemaOut] = []


class WorkOrderFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__icontains')
    status: Optional[str] = None
    product_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    project_id: Optional[str] = None
    source_type: Optional[str] = None
    source_number: Optional[str] = Field(None, q='source_number__icontains')


class WorkOrderSchemaIn(Schema):
    number: Optional[str] = None
    bom_id: str
    routing_id: Optional[str] = None
    product_id: Optional[str] = None
    warehouse_id: str
    plan_qty: Decimal
    plan_date: Optional[date] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    source_type: Optional[str] = 'manual'
    source_id: Optional[str] = None
    source_number: Optional[str] = None
    remark: Optional[str] = None


class WorkOrderMaterialSchemaOut(ModelSchema):
    id: Optional[str] = None
    material_id: Optional[str] = None
    material_number: Optional[str] = Field(None, alias='material.number')
    material_name: Optional[str] = Field(None, alias='material.name')
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias='unit.name')

    class Meta:
        model = WorkOrderMaterial
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_material_id(obj):
        return str(obj.material_id) if obj.material_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


class WorkOrderSchemaOut(ModelSchema):
    id: Optional[str] = None
    bom_id: Optional[str] = None
    bom_number: Optional[str] = Field(None, alias='bom.number')
    routing_id: Optional[str] = None
    routing_number: Optional[str] = Field(None, alias='routing.number')
    routing_version: Optional[str] = Field(None, alias='routing.version')
    product_id: Optional[str] = None
    product_number: Optional[str] = Field(None, alias='product.number')
    product_name: Optional[str] = Field(None, alias='product.name')
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias='warehouse.name')
    other_out_id: Optional[str] = None
    other_out_number: Optional[str] = Field(None, alias='other_out.number')
    status_display: Optional[str] = None
    source_type_display: Optional[str] = None

    class Meta:
        model = WorkOrder
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_bom_id(obj):
        return str(obj.bom_id) if obj.bom_id else None

    @staticmethod
    def resolve_routing_id(obj):
        return str(obj.routing_id) if obj.routing_id else None

    @staticmethod
    def resolve_product_id(obj):
        return str(obj.product_id) if obj.product_id else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_other_out_id(obj):
        return str(obj.other_out_id) if obj.other_out_id else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(WorkOrder.STATUS_CHOICES).get(obj.status, obj.status)

    @staticmethod
    def resolve_source_type_display(obj):
        return dict(WorkOrder.SOURCE_TYPE_CHOICES).get(obj.source_type, obj.source_type)


class WorkOrderOpOutSchema(Schema):
    id: Optional[str] = None
    seq: int = 10
    name: str
    work_center_id: Optional[str] = None
    work_center_name: Optional[str] = None
    std_hours: Decimal = Decimal('0')
    is_outsource: bool = False
    status: str = 'pending'
    status_display: Optional[str] = None
    input_qty: Decimal = Decimal('0')
    good_qty: Decimal = Decimal('0')
    scrap_qty: Decimal = Decimal('0')
    transferred_qty: Decimal = Decimal('0')
    actual_hours: Decimal = Decimal('0')
    wip_qty: Decimal = Decimal('0')
    transferable_qty: Decimal = Decimal('0')
    plan_start: Optional[datetime] = None
    plan_end: Optional[datetime] = None
    started_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None


class WorkOrderDetailSchema(WorkOrderSchemaOut):
    materials: List[WorkOrderMaterialSchemaOut] = []
    ops: List[WorkOrderOpOutSchema] = []

    @staticmethod
    def resolve_ops(obj):
        from core.erp.routing_model import WorkOrderOp

        rows = []
        for op in obj.ops.all() if hasattr(obj, 'ops') else []:
            rows.append(
                {
                    'id': str(op.id),
                    'seq': op.seq,
                    'name': op.name,
                    'work_center_id': str(op.work_center_id) if op.work_center_id else None,
                    'work_center_name': getattr(op.work_center, 'name', None) if op.work_center_id else None,
                    'std_hours': op.std_hours,
                    'is_outsource': op.is_outsource,
                    'status': op.status,
                    'status_display': dict(WorkOrderOp.STATUS_CHOICES).get(op.status, op.status),
                    'input_qty': op.input_qty,
                    'good_qty': op.good_qty,
                    'scrap_qty': op.scrap_qty,
                    'transferred_qty': op.transferred_qty,
                    'actual_hours': op.actual_hours,
                    'wip_qty': op.wip_qty,
                    'transferable_qty': op.transferable_qty,
                    'plan_start': op.plan_start,
                    'plan_end': op.plan_end,
                    'started_at': op.started_at,
                    'finished_at': op.finished_at,
                }
            )
        return rows


class ShopReportSchemaIn(Schema):
    op_id: str
    good_qty: Decimal = Decimal('0')
    scrap_qty: Decimal = Decimal('0')
    labor_hours: Decimal = Decimal('0')
    work_center_id: Optional[str] = None
    operator_name: Optional[str] = None
    report_date: Optional[date] = None
    remark: Optional[str] = None


class ShopReportVoidSchema(Schema):
    remark: Optional[str] = None


class ShopReportSchemaOut(Schema):
    id: Optional[str] = None
    number: str
    work_order_id: Optional[str] = None
    work_order_number: Optional[str] = None
    work_order_op_id: Optional[str] = None
    op_seq: Optional[int] = None
    op_name: Optional[str] = None
    work_center_id: Optional[str] = None
    work_center_name: Optional[str] = None
    report_date: Optional[date] = None
    good_qty: Decimal = Decimal('0')
    scrap_qty: Decimal = Decimal('0')
    labor_hours: Decimal = Decimal('0')
    operator_name: Optional[str] = None
    status: str = 'posted'
    status_display: Optional[str] = None
    void_remark: Optional[str] = None
    remark: Optional[str] = None


class OpTransferSchemaIn(Schema):
    from_op_id: str
    to_op_id: Optional[str] = None
    quantity: Decimal
    transfer_date: Optional[date] = None
    remark: Optional[str] = None


class OpTransferVoidSchema(Schema):
    remark: Optional[str] = None


class OpTransferSchemaOut(Schema):
    id: Optional[str] = None
    number: str
    work_order_id: Optional[str] = None
    work_order_number: Optional[str] = None
    from_op_id: Optional[str] = None
    from_op_seq: Optional[int] = None
    from_op_name: Optional[str] = None
    to_op_id: Optional[str] = None
    to_op_seq: Optional[int] = None
    to_op_name: Optional[str] = None
    quantity: Decimal = Decimal('0')
    transfer_date: Optional[date] = None
    status: str = 'posted'
    status_display: Optional[str] = None
    remark: Optional[str] = None


class WorkOrderOpSkipSchema(Schema):
    remark: Optional[str] = None


class WorkOrderCompleteSchema(Schema):
    quantity: Optional[Decimal] = None
    incomplete_remark: Optional[str] = None


class WorkOrderIssueLineSchemaIn(Schema):
    material_id: str
    quantity: Decimal
    actual_material_id: Optional[str] = None
    substitute_material_id: Optional[str] = None


class WorkOrderIssueSchemaIn(Schema):
    lines: Optional[List[WorkOrderIssueLineSchemaIn]] = None
    issue_date: Optional[date] = None
    remark: Optional[str] = None
    over_issue_request_id: Optional[str] = None


class WorkOrderReturnSchemaIn(Schema):
    lines: List[WorkOrderIssueLineSchemaIn]
    issue_date: Optional[date] = None
    remark: Optional[str] = None


class WorkOrderIssueLineSchemaOut(ModelSchema):
    id: Optional[str] = None
    material_id: Optional[str] = None
    material_number: Optional[str] = Field(None, alias='material.number')
    material_name: Optional[str] = Field(None, alias='material.name')
    planned_material_id: Optional[str] = None
    planned_material_number: Optional[str] = Field(None, alias='planned_material.number')
    planned_material_name: Optional[str] = Field(None, alias='planned_material.name')
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias='unit.name')

    class Meta:
        model = WorkOrderIssueLine
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_material_id(obj):
        return str(obj.material_id) if obj.material_id else None

    @staticmethod
    def resolve_planned_material_id(obj):
        return str(obj.planned_material_id) if obj.planned_material_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None


class BomExplodeNodeSchema(Schema):
    level: int
    bom_id: Optional[str] = None
    bom_number: Optional[str] = None
    bom_version: Optional[str] = None
    material_id: str
    material_number: Optional[str] = None
    material_name: Optional[str] = None
    unit_id: Optional[str] = None
    unit_name: Optional[str] = None
    qty_per: Decimal
    loss_rate: Decimal
    quantity: Decimal
    has_child_bom: bool = False
    substitutes: List[dict] = Field(default_factory=list)
    children: List['BomExplodeNodeSchema'] = Field(default_factory=list)


class BomExplodeSchema(Schema):
    bom_id: str
    bom_number: str
    version: str
    product_id: str
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    quantity: Decimal
    children: List[BomExplodeNodeSchema] = Field(default_factory=list)


class WorkOrderIssueSchemaOut(ModelSchema):
    id: Optional[str] = None
    work_order_id: Optional[str] = None
    other_out_id: Optional[str] = None
    other_out_number: Optional[str] = Field(None, alias='other_out.number')
    other_in_id: Optional[str] = None
    other_in_number: Optional[str] = Field(None, alias='other_in.number')
    issue_type_display: Optional[str] = None
    lines: List[WorkOrderIssueLineSchemaOut] = []

    class Meta:
        model = WorkOrderIssue
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_work_order_id(obj):
        return str(obj.work_order_id) if obj.work_order_id else None

    @staticmethod
    def resolve_other_out_id(obj):
        return str(obj.other_out_id) if obj.other_out_id else None

    @staticmethod
    def resolve_other_in_id(obj):
        return str(obj.other_in_id) if obj.other_in_id else None

    @staticmethod
    def resolve_issue_type_display(obj):
        return dict(WorkOrderIssue.TYPE_CHOICES).get(obj.issue_type, obj.issue_type)


class ManufactureOverviewAttentionSchema(Schema):
    id: str
    number: str
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    status: Optional[str] = None
    status_display: Optional[str] = None
    plan_date: Optional[date] = None
    days_late: Optional[int] = None
    warehouse_name: Optional[str] = None
    shortage_line_count: Optional[int] = None
    shortage_qty_total: Optional[Decimal] = None


class ManufactureOverviewSchema(Schema):
    in_progress: int = 0
    completed_today: int = 0
    shortage_orders: int = 0
    delayed_orders: int = 0
    as_of: Optional[date] = None
    delayed_items: list[ManufactureOverviewAttentionSchema] = []
    shortage_items: list[ManufactureOverviewAttentionSchema] = []


class WorkOrderCloseSchema(Schema):
    remark: Optional[str] = None
    remaining_action: Optional[str] = 'return'


class ShortageLineSchema(Schema):
    material_id: str
    material_number: Optional[str] = None
    material_name: Optional[str] = None
    unit_id: Optional[str] = None
    unit_name: Optional[str] = None
    planned_qty: Decimal
    issued_qty: Decimal
    remain_need: Decimal
    available_qty: Decimal
    shortage_qty: Decimal
    suggest_purchase_qty: Decimal


class WorkOrderShortageSchema(Schema):
    work_order_id: str
    work_order_number: str
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = None
    has_shortage: bool
    lines: List[ShortageLineSchema] = Field(default_factory=list)


class LaborRateSchemaIn(Schema):
    number: Optional[str] = None
    name: str
    rate_type: str = 'labor'
    work_center_id: Optional[str] = None
    hourly_rate: Decimal
    is_active: bool = True
    remark: Optional[str] = None


class LaborRateSchemaOut(Schema):
    id: Optional[str] = None
    number: str
    name: str
    rate_type: str
    rate_type_display: Optional[str] = None
    work_center_id: Optional[str] = None
    work_center_name: Optional[str] = None
    hourly_rate: Decimal
    is_active: bool = True
    remark: Optional[str] = None


class EquivalentFactorSchemaIn(Schema):
    number: Optional[str] = None
    name: str
    material_pct: Decimal = Decimal('100')
    conversion_pct: Decimal = Decimal('50')
    is_default: bool = False
    is_active: bool = True
    remark: Optional[str] = None


class EquivalentFactorSchemaOut(Schema):
    id: Optional[str] = None
    number: str
    name: str
    material_pct: Decimal
    conversion_pct: Decimal
    is_default: bool = False
    is_active: bool = True
    remark: Optional[str] = None


class CostAllocPreviewSchemaIn(Schema):
    cost_type: str = 'labor'
    basis: str = 'hours'
    pool_amount: Decimal = Decimal('0')
    work_order_ids: List[str]
    period_start: Optional[date] = None
    period_end: Optional[date] = None


class CostAllocLinePreviewSchema(Schema):
    work_order_id: str
    work_order_number: Optional[str] = None
    work_center_id: Optional[str] = None
    work_center_name: Optional[str] = None
    basis_value: Optional[Decimal] = None
    hours: Decimal = Decimal('0')
    rate: Decimal = Decimal('0')
    amount: Decimal = Decimal('0')


class CostAllocCreateSchemaIn(Schema):
    cost_type: str = 'labor'
    basis: str = 'hours'
    alloc_date: Optional[date] = None
    pool_amount: Decimal = Decimal('0')
    work_order_ids: List[str]
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    remark: Optional[str] = None
    auto_post: bool = True


class CostAllocLineSchemaOut(Schema):
    id: Optional[str] = None
    work_order_id: Optional[str] = None
    work_order_number: Optional[str] = None
    work_center_id: Optional[str] = None
    work_center_name: Optional[str] = None
    basis_value: Decimal = Decimal('0')
    hours: Decimal = Decimal('0')
    rate: Decimal = Decimal('0')
    amount: Decimal = Decimal('0')


class CostAllocSchemaOut(Schema):
    id: Optional[str] = None
    number: str
    alloc_date: Optional[date] = None
    cost_type: str
    cost_type_display: Optional[str] = None
    basis: str
    basis_display: Optional[str] = None
    status: str
    status_display: Optional[str] = None
    pool_amount: Decimal = Decimal('0')
    total_amount: Decimal = Decimal('0')
    period_start: Optional[date] = None
    period_end: Optional[date] = None
    voucher_id: Optional[str] = None
    voucher_number: Optional[str] = None
    remark: Optional[str] = None
    lines: List[CostAllocLineSchemaOut] = Field(default_factory=list)


class CostCardSchema(Schema):
    work_order_id: str
    work_order_number: str
    product_id: Optional[str] = None
    product_number: Optional[str] = None
    product_name: Optional[str] = None
    status: Optional[str] = None
    status_display: Optional[str] = None
    material_cost: Decimal = Decimal('0')
    labor_cost: Decimal = Decimal('0')
    overhead_cost: Decimal = Decimal('0')
    total_cost: Decimal = Decimal('0')
    cost_share: dict = Field(default_factory=dict)
    equivalent: dict = Field(default_factory=dict)
    equivalent_factor: Optional[dict] = None
    issues: list = Field(default_factory=list)
    reports: list = Field(default_factory=list)
    alloc_lines: list = Field(default_factory=list)
    vouchers: list = Field(default_factory=list)
