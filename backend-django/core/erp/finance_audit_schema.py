# -*- coding: utf-8 -*-
"""财务操作审计日志 Schema（FIN-P1-07）。只读，不提供新增/修改/删除。"""
from typing import Optional

from ninja import ModelSchema

from core.erp.finance_audit_model import FinanceAuditLog


class FinanceAuditLogSchemaOut(ModelSchema):
    id: Optional[str] = None
    book_id: Optional[str] = None
    book_name: Optional[str] = None
    action_display: Optional[str] = None
    biz_type_display: Optional[str] = None

    class Meta:
        model = FinanceAuditLog
        fields = '__all__'

    @staticmethod
    def resolve_id(obj):
        return str(obj.id) if obj.id else None

    @staticmethod
    def resolve_book_id(obj):
        return str(obj.book_id) if obj.book_id else None

    @staticmethod
    def resolve_book_name(obj):
        return getattr(obj.book, 'name', None) if obj.book_id else None

    @staticmethod
    def resolve_action_display(obj):
        return obj.get_action_display()

    @staticmethod
    def resolve_biz_type_display(obj):
        return obj.get_biz_type_display()
