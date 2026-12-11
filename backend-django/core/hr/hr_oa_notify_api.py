# -*- coding: utf-8 -*-
"""HR OA 卡片触达 API。"""
from typing import Optional

from ninja import Router, Schema

from core.hr.hr_oa_notify_service import (
    is_hr_oa_notify_enabled,
    notify_contracts_expiring,
    send_hr_oa_card,
)

router = Router()


class ContractExpiringIn(Schema):
    within_days: Optional[int] = None


class TestNotifyIn(Schema):
    title: str = '【HR测试】人事 OA 通知'
    summary: str = '这是一条人事 OA 卡片测试消息'
    path: str = '/hr/contracts'
    recipient_user_ids: list[str] = []


@router.get('/hr/oa-notify/status', summary='人事 OA 通知开关状态')
def oa_notify_status(request):
    return {'enabled': is_hr_oa_notify_enabled()}


@router.post('/hr/oa-notify/contract-expiring', summary='推送即将到期劳动合同提醒')
def push_contract_expiring(request, data: ContractExpiringIn):
    return notify_contracts_expiring(within_days=data.within_days)


@router.post('/hr/oa-notify/test', summary='测试推送人事 OA 卡片')
def test_oa_notify(request, data: TestNotifyIn):
    recipients = list(data.recipient_user_ids or [])
    if not recipients and request.auth is not None:
        recipients = [str(request.auth.id)]
    return send_hr_oa_card(
        event='test',
        title=data.title,
        summary=data.summary,
        path=data.path or '/hr/contracts',
        recipient_ids=recipients,
    )
