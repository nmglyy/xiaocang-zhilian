# -*- coding: utf-8 -*-
"""财务凭证外推 API：科目映射 / 同步日志 / 测试连接"""
from typing import List

from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_crud import retrieve
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.finance_sync.service import (
    retry_finance_sync_log,
    test_finance_connection,
)
from core.erp.finance_sync_model import AccountSubjectMap, FinanceSyncLog
from core.erp.finance_sync_schema import (
    FinanceSyncLogFilters,
    FinanceSyncLogSchemaOut,
    SubjectMapBatchIn,
    SubjectMapFilters,
    SubjectMapSchemaIn,
    SubjectMapSchemaOut,
)
from core.erp.ledger_model import AccountSubject

router = Router()


@router.get(
    "/ledger/finance-sync/subject-maps",
    response=List[SubjectMapSchemaOut],
    summary="财务科目映射列表",
)
@paginate(MyPagination)
def list_subject_maps(request, filters: SubjectMapFilters = Query(...)):
    return (
        retrieve(request, AccountSubjectMap, filters)
        .filter(is_deleted=False)
        .select_related("local_subject")
    )


@router.post(
    "/ledger/finance-sync/subject-maps",
    response=SubjectMapSchemaOut,
    summary="创建/更新单条科目映射",
)
def upsert_subject_map(request, data: SubjectMapSchemaIn):
    if data.target not in (AccountSubjectMap.TARGET_TPLUS, AccountSubjectMap.TARGET_K3CLOUD):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "target 必须为 tplus 或 k3cloud")
    subject = get_object_or_404(AccountSubject, id=data.local_subject_id, is_deleted=False)
    remote = (data.remote_code or "").strip()
    if not remote:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "对方科目编码不能为空")
    obj, _created = AccountSubjectMap.objects.update_or_create(
        target=data.target,
        local_subject=subject,
        defaults={"remote_code": remote, "is_deleted": False},
    )
    return AccountSubjectMap.objects.select_related("local_subject").get(id=obj.id)


@router.post(
    "/ledger/finance-sync/subject-maps/batch",
    summary="批量保存科目映射",
)
def batch_upsert_subject_maps(request, data: SubjectMapBatchIn):
    if data.target not in (AccountSubjectMap.TARGET_TPLUS, AccountSubjectMap.TARGET_K3CLOUD):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "target 必须为 tplus 或 k3cloud")
    count = 0
    for item in data.items:
        remote = (item.remote_code or "").strip()
        if not remote:
            continue
        subject = AccountSubject.objects.filter(id=item.local_subject_id, is_deleted=False).first()
        if not subject:
            continue
        AccountSubjectMap.objects.update_or_create(
            target=data.target,
            local_subject=subject,
            defaults={"remote_code": remote, "is_deleted": False},
        )
        count += 1
    return response_success(f"已保存 {count} 条映射")


@router.delete(
    "/ledger/finance-sync/subject-maps/{map_id}",
    summary="删除科目映射",
)
def delete_subject_map(request, map_id: str):
    obj = get_object_or_404(AccountSubjectMap, id=map_id, is_deleted=False)
    obj.is_deleted = True
    obj.save(update_fields=["is_deleted", "sys_update_datetime"])
    return response_success("已删除")


@router.get(
    "/ledger/finance-sync/logs",
    response=List[FinanceSyncLogSchemaOut],
    summary="财务凭证同步日志",
)
@paginate(MyPagination)
def list_finance_sync_logs(request, filters: FinanceSyncLogFilters = Query(...)):
    return (
        retrieve(request, FinanceSyncLog, filters)
        .filter(is_deleted=False)
        .select_related("voucher")
    )


@router.post(
    "/ledger/finance-sync/logs/{log_id}/retry",
    summary="重推财务同步日志",
)
def retry_sync_log(request, log_id: str):
    get_object_or_404(FinanceSyncLog, id=log_id, is_deleted=False)
    result = retry_finance_sync_log(log_id)
    return response_success(result)


@router.post(
    "/ledger/finance-sync/test-connection",
    summary="测试财务软件连接",
)
def test_connection(request):
    result = test_finance_connection()
    return response_success(result)
