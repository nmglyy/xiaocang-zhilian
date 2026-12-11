# -*- coding: utf-8 -*-
"""劳动合同 API。"""
from datetime import date
from typing import List, Optional

from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.pagination import paginate

from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.hr.contract_model import LaborContract
from core.hr.contract_service import (
    activate_labor_contract,
    create_labor_contract,
    list_expiring_contracts,
    refresh_expired_contracts,
    terminate_labor_contract,
    void_labor_contract,
)

router = Router()


class ContractIn(Schema):
    employee_id: str
    contract_type: str = 'fixed'
    start_date: date
    end_date: Optional[date] = None
    sign_date: Optional[date] = None
    party_a: Optional[str] = ''
    position_name: Optional[str] = ''
    probation_months: int = 0
    remark: Optional[str] = None
    number: Optional[str] = None
    activate: bool = True


class ContractOut(Schema):
    id: str
    number: str
    employee_id: str
    employee_code: Optional[str] = None
    employee_name: Optional[str] = None
    contract_type: str
    start_date: date
    end_date: Optional[date] = None
    sign_date: Optional[date] = None
    party_a: str
    position_name: str
    probation_months: int
    status: str
    terminated_at: Optional[date] = None
    terminate_reason: str
    remark: Optional[str] = None


class TerminateIn(Schema):
    terminated_at: Optional[date] = None
    reason: Optional[str] = ''


def _out(row: LaborContract) -> dict:
    emp = row.employee
    return {
        'id': str(row.id),
        'number': row.number,
        'employee_id': str(row.employee_id),
        'employee_code': getattr(emp, 'code', None),
        'employee_name': getattr(emp, 'name', None),
        'contract_type': row.contract_type,
        'start_date': row.start_date,
        'end_date': row.end_date,
        'sign_date': row.sign_date,
        'party_a': row.party_a or '',
        'position_name': row.position_name or '',
        'probation_months': row.probation_months or 0,
        'status': row.status,
        'terminated_at': row.terminated_at,
        'terminate_reason': row.terminate_reason or '',
        'remark': row.remark,
    }


def _qs():
    return LaborContract.objects.filter(is_deleted=False).select_related('employee', 'employee__post')


@router.get('/hr/labor-contracts', response=List[ContractOut], summary='劳动合同列表')
@paginate(MyPagination)
def list_contracts(
    request,
    employee_id: Optional[str] = None,
    status: Optional[str] = None,
    contract_type: Optional[str] = None,
):
    refresh_expired_contracts()
    qs = _qs()
    if employee_id:
        qs = qs.filter(employee_id=employee_id)
    if status:
        qs = qs.filter(status=status)
    if contract_type:
        qs = qs.filter(contract_type=contract_type)
    return [_out(x) for x in qs]


@router.get('/hr/labor-contracts/expiring', response=List[ContractOut], summary='即将到期合同')
def expiring_contracts(request, within_days: int = 30):
    refresh_expired_contracts()
    return [_out(x) for x in list_expiring_contracts(within_days=within_days)]


@router.get(
    '/hr/employees/{employee_id}/labor-contracts',
    response=List[ContractOut],
    summary='员工合同联查',
)
def list_employee_contracts(request, employee_id: str):
    qs = _qs().filter(employee_id=employee_id).order_by('-start_date', '-sys_create_datetime')
    return [_out(x) for x in qs]


@router.post('/hr/labor-contracts', response=ContractOut, summary='登记劳动合同')
def create_contract(request, data: ContractIn):
    row = create_labor_contract(
        employee_id=data.employee_id,
        start_date=data.start_date,
        contract_type=data.contract_type or 'fixed',
        end_date=data.end_date,
        sign_date=data.sign_date,
        party_a=data.party_a or '',
        position_name=data.position_name or '',
        probation_months=data.probation_months or 0,
        remark=data.remark,
        number=data.number,
        activate=bool(data.activate),
        creator=request.auth,
    )
    return _out(_qs().get(id=row.id))


@router.post('/hr/labor-contracts/{contract_id}/activate', response=ContractOut, summary='合同生效')
def activate_contract(request, contract_id: str):
    row = activate_labor_contract(contract_id=contract_id, operator=request.auth)
    return _out(_qs().get(id=row.id))


@router.post('/hr/labor-contracts/{contract_id}/terminate', response=ContractOut, summary='解除合同')
def terminate_contract(request, contract_id: str, data: TerminateIn):
    row = terminate_labor_contract(
        contract_id=contract_id,
        terminated_at=data.terminated_at,
        reason=data.reason or '',
        operator=request.auth,
    )
    return _out(_qs().get(id=row.id))


@router.post('/hr/labor-contracts/{contract_id}/void', summary='作废合同')
def void_contract(request, contract_id: str):
    get_object_or_404(LaborContract, id=contract_id, is_deleted=False)
    void_labor_contract(contract_id=contract_id, operator=request.auth)
    return response_success('已作废')
