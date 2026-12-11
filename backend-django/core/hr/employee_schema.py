# -*- coding: utf-8 -*-
from datetime import date
from decimal import Decimal
from typing import List, Optional

from ninja import ModelSchema, Schema

from core.hr.employee_model import Employee


class EmployeeSchemaIn(Schema):
    code: Optional[str] = None
    name: str
    dept_id: Optional[str] = None
    post_id: Optional[str] = None
    user_id: Optional[str] = None
    status: str = 'active'
    hire_date: Optional[date] = None
    leave_date: Optional[date] = None
    grade_code: Optional[str] = ''
    grade_name: Optional[str] = ''
    hourly_rate: Decimal = Decimal('0')
    can_timesheet: bool = True
    mobile: Optional[str] = ''
    remark: Optional[str] = None


class EmployeeSchemaOut(ModelSchema):
    id: Optional[str] = None
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    post_id: Optional[str] = None
    post_name: Optional[str] = None
    user_id: Optional[str] = None
    user_name: Optional[str] = None

    class Meta:
        model = Employee
        fields = [
            'code',
            'name',
            'status',
            'hire_date',
            'leave_date',
            'grade_code',
            'grade_name',
            'hourly_rate',
            'can_timesheet',
            'mobile',
            'remark',
            'sys_create_datetime',
            'sys_update_datetime',
        ]

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_dept_id(obj):
        return str(obj.dept_id) if obj.dept_id else None

    @staticmethod
    def resolve_dept_name(obj):
        return getattr(obj.dept, 'name', None) if obj.dept_id else None

    @staticmethod
    def resolve_post_id(obj):
        return str(obj.post_id) if obj.post_id else None

    @staticmethod
    def resolve_post_name(obj):
        return getattr(obj.post, 'name', None) if obj.post_id else None

    @staticmethod
    def resolve_user_id(obj):
        return str(obj.user_id) if obj.user_id else None

    @staticmethod
    def resolve_user_name(obj):
        u = getattr(obj, 'user', None)
        if not u:
            return None
        return getattr(u, 'name', None) or getattr(u, 'username', None)


class EmployeeOptionOut(Schema):
    id: str
    code: str
    name: str
    dept_id: Optional[str] = None
    dept_name: Optional[str] = None
    post_id: Optional[str] = None
    post_name: Optional[str] = None
    grade_code: str = ''
    grade_name: str = ''
    hourly_rate: Decimal = Decimal('0')
    user_id: Optional[str] = None


class EmployeeFilters(Schema):
    keyword: Optional[str] = None
    status: Optional[str] = None
    dept_id: Optional[str] = None
    can_timesheet: Optional[bool] = None
