# -*- coding: utf-8 -*-
"""工艺 / 工作中心 / 日历 Schema"""
from datetime import date
from decimal import Decimal
from typing import List, Optional

from ninja import Field, ModelSchema, Schema

from common.fu_schema import FuFilters
from core.erp.routing_model import (
    Routing,
    RoutingOp,
    WorkCalendar,
    WorkCalendarDay,
    WorkCenter,
    WorkOrderOp,
    Workshop,
)


class WorkshopFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__icontains')
    name: Optional[str] = Field(None, q='name__icontains')
    is_active: Optional[bool] = None


class WorkshopSchemaIn(Schema):
    number: Optional[str] = None
    name: str
    factory_id: Optional[str] = None
    is_active: bool = True
    remark: Optional[str] = None


class WorkshopSchemaOut(ModelSchema):
    id: Optional[str] = None
    factory_id: Optional[str] = None
    factory_name: Optional[str] = Field(None, alias='factory.name')

    class Meta:
        model = Workshop
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_factory_id(obj):
        return str(obj.factory_id) if obj.factory_id else None


class WorkCenterFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__icontains')
    name: Optional[str] = Field(None, q='name__icontains')
    workshop_id: Optional[str] = None
    is_active: Optional[bool] = None
    is_outsource: Optional[bool] = None


class WorkCenterSchemaIn(Schema):
    number: Optional[str] = None
    name: str
    workshop_id: Optional[str] = None
    daily_capacity: Decimal = Decimal('8')
    shift_count: int = 1
    efficiency: Decimal = Decimal('100')
    is_outsource: bool = False
    is_active: bool = True
    remark: Optional[str] = None


class WorkCenterSchemaOut(ModelSchema):
    id: Optional[str] = None
    workshop_id: Optional[str] = None
    workshop_name: Optional[str] = Field(None, alias='workshop.name')

    class Meta:
        model = WorkCenter
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_workshop_id(obj):
        return str(obj.workshop_id) if obj.workshop_id else None


class RoutingFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__icontains')
    product_id: Optional[str] = None
    is_active: Optional[bool] = None


class RoutingOpSchemaIn(Schema):
    seq: int = 10
    name: str
    work_center_id: Optional[str] = None
    std_hours: Decimal = Decimal('0')
    is_outsource: bool = False
    remark: Optional[str] = None


class RoutingSchemaIn(Schema):
    number: Optional[str] = None
    product_id: str
    version: str = '1.0'
    is_active: bool = True
    remark: Optional[str] = None
    ops: List[RoutingOpSchemaIn] = Field(default_factory=list)


class RoutingOpSchemaOut(ModelSchema):
    id: Optional[str] = None
    work_center_id: Optional[str] = None
    work_center_number: Optional[str] = Field(None, alias='work_center.number')
    work_center_name: Optional[str] = Field(None, alias='work_center.name')

    class Meta:
        model = RoutingOp
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_work_center_id(obj):
        return str(obj.work_center_id) if obj.work_center_id else None


class RoutingSchemaOut(ModelSchema):
    id: Optional[str] = None
    product_id: Optional[str] = None
    product_number: Optional[str] = Field(None, alias='product.number')
    product_name: Optional[str] = Field(None, alias='product.name')
    ops_count: Optional[int] = None

    class Meta:
        model = Routing
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_product_id(obj):
        return str(obj.product_id) if obj.product_id else None

    @staticmethod
    def resolve_ops_count(obj):
        return obj.ops.count()


class RoutingDetailSchema(RoutingSchemaOut):
    ops: List[RoutingOpSchemaOut] = []


class WorkCalendarFilters(FuFilters):
    number: Optional[str] = Field(None, q='number__icontains')
    name: Optional[str] = Field(None, q='name__icontains')
    is_active: Optional[bool] = None


class WorkCalendarDaySchemaIn(Schema):
    day_date: date
    day_type: str = 'work'
    shift_count: int = 1
    remark: Optional[str] = None


class WorkCalendarSchemaIn(Schema):
    number: Optional[str] = None
    name: str
    is_default: bool = False
    is_active: bool = True
    remark: Optional[str] = None
    days: List[WorkCalendarDaySchemaIn] = Field(default_factory=list)


class WorkCalendarDaySchemaOut(ModelSchema):
    id: Optional[str] = None
    day_type_display: Optional[str] = None

    class Meta:
        model = WorkCalendarDay
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_day_type_display(obj):
        return dict(WorkCalendarDay.DAY_TYPE_CHOICES).get(obj.day_type, obj.day_type)


class WorkCalendarSchemaOut(ModelSchema):
    id: Optional[str] = None
    days_count: Optional[int] = None

    class Meta:
        model = WorkCalendar
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_days_count(obj):
        return obj.days.count()


class WorkCalendarDetailSchema(WorkCalendarSchemaOut):
    days: List[WorkCalendarDaySchemaOut] = []


class WorkOrderOpSchemaOut(ModelSchema):
    id: Optional[str] = None
    work_center_id: Optional[str] = None
    work_center_name: Optional[str] = Field(None, alias='work_center.name')
    status_display: Optional[str] = None

    class Meta:
        model = WorkOrderOp
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_work_center_id(obj):
        return str(obj.work_center_id) if obj.work_center_id else None

    @staticmethod
    def resolve_status_display(obj):
        return dict(WorkOrderOp.STATUS_CHOICES).get(obj.status, obj.status)


class WorkingDayCheckSchema(Schema):
    day: date
    calendar_id: Optional[str] = None


class WorkingDayResultSchema(Schema):
    day: date
    is_working_day: bool
    calendar_id: Optional[str] = None
    calendar_name: Optional[str] = None
