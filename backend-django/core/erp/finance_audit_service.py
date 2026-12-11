# -*- coding: utf-8 -*-
"""
财务操作审计服务（FIN-P1-07）

日志写入跟随调用方事务：业务成功才落日志，业务回滚日志一并回滚，
避免出现"业务没生效但日志显示已操作"的假象。
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
from uuid import UUID

from django.db import transaction

from core.erp.finance_audit_model import FinanceAuditLog

IP_HEADERS = ('HTTP_X_FORWARDED_FOR', 'HTTP_X_REAL_IP', 'REMOTE_ADDR')


def _jsonable(value: Any) -> Any:
    """把 Decimal / date / UUID 等转成可直接 JSON 序列化的形式。"""
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, float):
        return value
    if isinstance(value, (UUID,)):
        return str(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(v) for v in value]
    return str(value)


def _ip_from_request(request) -> str:
    if request is None:
        return ''
    meta = getattr(request, 'META', None) or {}
    for key in IP_HEADERS:
        value = meta.get(key)
        if value:
            return str(value).split(',')[0].strip()[:64]
    return ''


def _operator_from_request(request) -> tuple[str, str]:
    auth = getattr(request, 'auth', None)
    if auth is None:
        return '', ''
    name = getattr(auth, 'name', '') or getattr(auth, 'username', '') or ''
    return str(getattr(auth, 'id', '') or ''), str(name)


@transaction.atomic
def record(
    *,
    biz_type: str,
    action: str,
    biz_id: str = '',
    biz_number: str = '',
    book=None,
    period_year: Optional[int] = None,
    period_month: Optional[int] = None,
    snapshot_before: Optional[dict] = None,
    snapshot_after: Optional[dict] = None,
    request=None,
    operator: str = '',
    operator_id: str = '',
    remark: str = '',
) -> FinanceAuditLog:
    """记录一条财务操作日志。"""
    op_id, op_name = operator_id, operator
    ip = ''
    if request is not None:
        rid, rname = _operator_from_request(request)
        op_id = op_id or rid
        op_name = op_name or rname
        ip = _ip_from_request(request)

    return FinanceAuditLog.objects.create(
        biz_type=biz_type,
        biz_id=str(biz_id or ''),
        biz_number=biz_number or '',
        action=action,
        book=book,
        period_year=period_year,
        period_month=period_month,
        snapshot_before=_jsonable(snapshot_before) if snapshot_before else None,
        snapshot_after=_jsonable(snapshot_after) if snapshot_after else None,
        operator_id=op_id or '',
        operator_name=op_name or '',
        ip_address=ip,
        remark=remark or None,
    )


def voucher_snapshot(voucher) -> dict:
    """凭证关键字段快照。"""
    if voucher is None:
        return {}
    return {
        'number': voucher.number,
        'voucher_word': getattr(voucher, 'voucher_word', '') or '',
        'voucher_date': voucher.voucher_date,
        'status': voucher.status,
        'total_debit': voucher.total_debit,
        'total_credit': voucher.total_credit,
        'summary': getattr(voucher, 'summary', '') or '',
    }


def period_snapshot(period) -> dict:
    """会计期间关键字段快照。"""
    if period is None:
        return {}
    return {
        'year': period.year,
        'month': period.month,
        'status': period.status,
        'closed_by': getattr(period, 'closed_by', '') or '',
        'closed_at': getattr(period, 'closed_at', None),
    }


def list_logs(
    *,
    biz_type: Optional[str] = None,
    biz_id: Optional[str] = None,
    action: Optional[str] = None,
    book_id: Optional[str] = None,
    operator_name: Optional[str] = None,
    period_year: Optional[int] = None,
    period_month: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
):
    """查询审计日志（仅追加，不提供修改/删除）。"""
    qs = FinanceAuditLog.objects.filter(is_deleted=False)
    if biz_type:
        qs = qs.filter(biz_type=biz_type)
    if biz_id:
        qs = qs.filter(biz_id=biz_id)
    if action:
        qs = qs.filter(action=action)
    if book_id:
        qs = qs.filter(book_id=book_id)
    if operator_name:
        qs = qs.filter(operator_name__icontains=operator_name)
    if period_year:
        qs = qs.filter(period_year=period_year)
    if period_month:
        qs = qs.filter(period_month=period_month)
    if start_date:
        qs = qs.filter(sys_create_datetime__date__gte=start_date)
    if end_date:
        qs = qs.filter(sys_create_datetime__date__lte=end_date)
    return qs.select_related('book')
