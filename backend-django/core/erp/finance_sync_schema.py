# -*- coding: utf-8 -*-
from typing import List, Optional

from ninja import Field, ModelSchema, Schema

from common.fu_schema import FuFilters
from core.erp.finance_sync_model import AccountSubjectMap, FinanceSyncLog


class SubjectMapFilters(FuFilters):
    target: Optional[str] = None
    local_subject_id: Optional[str] = Field(None, q="local_subject_id")


class SubjectMapSchemaIn(Schema):
    local_subject_id: str
    target: str
    remote_code: str


class SubjectMapBatchIn(Schema):
    target: str
    items: List[SubjectMapSchemaIn]


class SubjectMapSchemaOut(ModelSchema):
    local_subject_id: Optional[str] = None
    local_subject_code: Optional[str] = None
    local_subject_name: Optional[str] = None

    class Meta:
        model = AccountSubjectMap
        fields = [
            "id",
            "target",
            "remote_code",
            "sys_create_datetime",
            "sys_update_datetime",
        ]

    @staticmethod
    def resolve_local_subject_id(obj):
        return str(obj.local_subject_id) if obj.local_subject_id else None

    @staticmethod
    def resolve_local_subject_code(obj):
        return getattr(obj.local_subject, "code", None)

    @staticmethod
    def resolve_local_subject_name(obj):
        return getattr(obj.local_subject, "name", None)


class FinanceSyncLogFilters(FuFilters):
    target: Optional[str] = None
    status: Optional[str] = None
    action: Optional[str] = None
    voucher_id: Optional[str] = Field(None, q="voucher_id")


class FinanceSyncLogSchemaOut(ModelSchema):
    voucher_id: Optional[str] = None
    voucher_number: Optional[str] = None
    voucher_source_type: Optional[str] = None
    voucher_source_number: Optional[str] = None

    class Meta:
        model = FinanceSyncLog
        fields = [
            "id",
            "target",
            "action",
            "status",
            "external_code",
            "remote_id",
            "error_message",
            "retry_count",
            "request_payload",
            "response_payload",
            "sys_create_datetime",
            "sys_update_datetime",
        ]

    @staticmethod
    def resolve_voucher_id(obj):
        return str(obj.voucher_id) if obj.voucher_id else None

    @staticmethod
    def resolve_voucher_number(obj):
        return getattr(obj.voucher, "number", None)

    @staticmethod
    def resolve_voucher_source_type(obj):
        return getattr(obj.voucher, "source_type", None)

    @staticmethod
    def resolve_voucher_source_number(obj):
        return getattr(obj.voucher, "source_number", None)


class FinanceSyncTestOut(Schema):
    ok: bool
    target: Optional[str] = None
    error: str = ""
    response: dict = Field(default_factory=dict)
