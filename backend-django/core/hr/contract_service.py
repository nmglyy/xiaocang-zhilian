# -*- coding: utf-8 -*-
"""劳动合同登记 / 生效 / 解除 / 作废。"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from django.db import transaction
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.hr.contract_model import LaborContract
from core.hr.employee_model import Employee


def _today() -> date:
    # USE_TZ=False 时 localdate() 会调 localtime(naive) 直接 500
    return timezone.now().date()


@transaction.atomic
def create_labor_contract(
    *,
    employee_id: str,
    start_date: date,
    contract_type: str = 'fixed',
    end_date: Optional[date] = None,
    sign_date: Optional[date] = None,
    party_a: str = '',
    position_name: str = '',
    probation_months: int = 0,
    remark: Optional[str] = None,
    number: Optional[str] = None,
    activate: bool = True,
    creator=None,
) -> LaborContract:
    emp = Employee.objects.filter(id=str(employee_id), is_deleted=False).first()
    if not emp:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '员工不存在')
    if contract_type not in dict(LaborContract.TYPE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效合同类型: {contract_type}')
    if contract_type == 'fixed' and not end_date:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '固定期限合同须填写结束日期')
    if end_date and end_date < start_date:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '结束日期不能早于开始日期')
    if probation_months < 0 or probation_months > 36:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '试用期月数须在 0–36')

    num = (number or '').strip() or LaborContract.get_number()
    if LaborContract.objects.filter(number=num, is_deleted=False).exists():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'合同编号已存在: {num}')

    status = 'active' if activate else 'draft'
    if activate and end_date and end_date < _today():
        status = 'expired'

    # 同一员工仅允许一份履行中合同
    if status == 'active':
        conflict = LaborContract.objects.filter(
            employee_id=emp.id, status='active', is_deleted=False
        ).exists()
        if conflict:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '该员工已有履行中合同，请先解除或作废后再新建',
            )

    row = LaborContract(
        number=num,
        employee=emp,
        contract_type=contract_type,
        start_date=start_date,
        end_date=end_date,
        sign_date=sign_date or start_date,
        party_a=(party_a or '').strip(),
        position_name=(position_name or '').strip()
        or (getattr(emp.post, 'name', '') if emp.post_id else ''),
        probation_months=int(probation_months or 0),
        status=status,
        remark=remark,
    )
    if creator is not None:
        row.sys_creator = creator
    row.save()
    if status in ('active', 'expired'):
        try:
            from core.hr.hr_oa_notify_service import notify_contract_activated

            row = LaborContract.objects.select_related('employee').get(id=row.id)
            notify_contract_activated(row)
        except Exception:
            import logging

            logging.getLogger(__name__).exception('hr oa notify contract create failed')
    return row


@transaction.atomic
def activate_labor_contract(*, contract_id: str, operator=None) -> LaborContract:
    row = LaborContract.objects.filter(id=str(contract_id), is_deleted=False).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '合同不存在')
    if row.status not in ('draft', 'expired'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'当前状态不可生效: {row.status}')
    conflict = (
        LaborContract.objects.filter(
            employee_id=row.employee_id, status='active', is_deleted=False
        )
        .exclude(id=row.id)
        .exists()
    )
    if conflict:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '该员工已有履行中合同，请先解除或作废',
        )
    if row.end_date and row.end_date < _today():
        row.status = 'expired'
    else:
        row.status = 'active'
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    if row.status == 'active':
        try:
            from core.hr.hr_oa_notify_service import notify_contract_activated

            row = LaborContract.objects.select_related('employee').get(id=row.id)
            notify_contract_activated(row)
        except Exception:
            import logging

            logging.getLogger(__name__).exception('hr oa notify contract activate failed')
    return row


@transaction.atomic
def terminate_labor_contract(
    *,
    contract_id: str,
    terminated_at: Optional[date] = None,
    reason: str = '',
    operator=None,
) -> LaborContract:
    row = LaborContract.objects.filter(id=str(contract_id), is_deleted=False).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '合同不存在')
    if row.status not in ('active', 'expired'):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'当前状态不可解除: {row.status}')
    row.status = 'terminated'
    row.terminated_at = terminated_at or _today()
    row.terminate_reason = (reason or '').strip()[:256]
    if operator is not None:
        row.sys_modifier = operator
    row.save(
        update_fields=[
            'status',
            'terminated_at',
            'terminate_reason',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    return row


@transaction.atomic
def void_labor_contract(*, contract_id: str, operator=None) -> LaborContract:
    row = LaborContract.objects.filter(id=str(contract_id), is_deleted=False).first()
    if not row:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '合同不存在')
    if row.status == 'void':
        return row
    if row.status == 'terminated':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已解除合同不可作废，请保留留痕')
    row.status = 'void'
    if operator is not None:
        row.sys_modifier = operator
    row.save(update_fields=['status', 'sys_modifier', 'sys_update_datetime'])
    return row


def refresh_expired_contracts(*, as_of: Optional[date] = None) -> int:
    """将已过结束日的履行中合同标为已到期。"""
    day = as_of or _today()
    return LaborContract.objects.filter(
        status='active', is_deleted=False, end_date__isnull=False, end_date__lt=day
    ).update(status='expired')


def list_expiring_contracts(*, within_days: int = 30, as_of: Optional[date] = None):
    day = as_of or _today()
    until = day + timedelta(days=max(0, int(within_days)))
    return LaborContract.objects.filter(
        status='active',
        is_deleted=False,
        end_date__isnull=False,
        end_date__gte=day,
        end_date__lte=until,
    ).select_related('employee')
