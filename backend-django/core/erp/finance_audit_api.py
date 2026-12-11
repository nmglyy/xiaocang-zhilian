# -*- coding: utf-8 -*-
"""
财务操作审计日志 API（FIN-P1-07）

覆盖反结账、反记账、作废、红字冲销、强制保存期初、核销/反核销、折旧计提等敏感动作。
只读接口 —— 日志不支持新增/修改/删除，只能由内部服务写入。
"""
from datetime import date
from typing import List, Optional

from common.fu_pagination import MyPagination
from ninja import Router
from ninja.pagination import paginate

from core.erp.finance_audit_schema import FinanceAuditLogSchemaOut
from core.erp.finance_audit_service import list_logs

router = Router()


@router.get(
    '/finance/audit-logs',
    response=List[FinanceAuditLogSchemaOut],
    summary='财务操作日志',
)
@paginate(MyPagination)
def list_finance_audit_logs(
    request,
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
    return list_logs(
        biz_type=biz_type,
        biz_id=biz_id,
        action=action,
        book_id=book_id,
        operator_name=operator_name,
        period_year=period_year,
        period_month=period_month,
        start_date=start_date,
        end_date=end_date,
    )
