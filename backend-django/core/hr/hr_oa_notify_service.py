# -*- coding: utf-8 -*-
"""
人事单据企微/钉钉卡片触达（S105）。

不做独立 App：复用 notify_wecom / notify_dingtalk 凭证与 NotifyService.send_action_card。
事件：调岗生效、试用期转正、合同生效、合同即将到期（可手工/定时触发）。
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from django.db import transaction

from core.system_config.system_config_service import SystemConfigService

logger = logging.getLogger(__name__)

GROUP = 'hr_oa_notify'


def _cfg(key: str, default: str = '') -> str:
    return str(SystemConfigService.get_value(GROUP, key, default) or '').strip()


def is_hr_oa_notify_enabled() -> bool:
    return _cfg('enabled', 'false').lower() in {'1', 'true', 'yes', 'on'}


def _parse_csv(value: str) -> List[str]:
    return [x.strip() for x in (value or '').split(',') if x.strip()]


def _channels() -> List[str]:
    raw = _parse_csv(_cfg('channels', 'wecom,dingtalk,site'))
    out = []
    for c in raw:
        c = c.lower()
        if c == 'wecom':
            c = 'wechat'
        if c in {'wechat', 'dingtalk', 'site'} and c not in out:
            out.append(c)
    return out or ['site']


def _detail_url(path: str) -> str:
    base = (_cfg('detail_base_url') or '').rstrip('/')
    path = path if path.startswith('/') else f'/{path}'
    if base:
        return f'{base}{path}'
    from django.conf import settings

    frontend = str(getattr(settings, 'FRONTEND_URL', '') or '').rstrip('/')
    return f'{frontend}{path}' if frontend else path


def _extra_recipient_ids() -> List[str]:
    return _parse_csv(_cfg('extra_user_ids', ''))


def _employee_recipient_ids(employee) -> List[str]:
    ids: List[str] = []
    if employee is not None and getattr(employee, 'user_id', None):
        ids.append(str(employee.user_id))
    ids.extend(_extra_recipient_ids())
    # unique preserve order
    seen = set()
    out = []
    for i in ids:
        if i and i not in seen:
            seen.add(i)
            out.append(i)
    return out


def send_hr_oa_card(
    *,
    event: str,
    title: str,
    summary: str,
    path: str,
    recipient_ids: List[str],
) -> Dict[str, Any]:
    """向接收人推送卡片；失败不抛，返回汇总。"""
    result = {
        'enabled': False,
        'event': event,
        'sent': 0,
        'skipped': 0,
        'failed': 0,
        'recipients': recipient_ids,
    }
    if not is_hr_oa_notify_enabled():
        return result
    result['enabled'] = True
    if not recipient_ids:
        result['skipped'] = 1
        result['error'] = 'no_recipients'
        return result

    from core.message.message_service import NotifyService

    url = _detail_url(path)
    title = (title or '')[:128]
    summary = (summary or '')[:512]

    for ch in _channels():
        try:
            if ch == 'site':
                sent = NotifyService.send(
                    recipient_ids=recipient_ids,
                    title=title,
                    content=summary,
                    channels=['site'],
                    msg_type=f'hr_{event}',
                    link_type='hr',
                    link_id=event,
                )
                if sent.get('site'):
                    result['sent'] += 1
                else:
                    result['failed'] += 1
                continue

            send_result = NotifyService.send_action_card(
                channel=ch,
                recipient_ids=recipient_ids,
                title=title,
                content=summary,
                url=url,
            )
            if send_result.get('ok'):
                result['sent'] += 1
            elif send_result.get('skipped'):
                result['skipped'] += 1
            else:
                result['failed'] += 1
                if send_result.get('error'):
                    result.setdefault('errors', []).append(f"{ch}:{send_result.get('error')}")
        except Exception as exc:  # noqa: BLE001
            logger.exception('hr oa notify failed event=%s ch=%s', event, ch)
            result['failed'] += 1
            result.setdefault('errors', []).append(f'{ch}:{exc}')
    return result


def schedule_hr_oa_card(**kwargs):
    """事务提交后再推，避免回滚仍发消息。"""

    def _run():
        try:
            send_hr_oa_card(**kwargs)
        except Exception as exc:  # noqa: BLE001
            logger.exception('hr oa notify on_commit failed: %s', exc)

    try:
        transaction.on_commit(_run)
    except Exception:
        _run()


def notify_transfer_applied(row) -> None:
    emp = getattr(row, 'employee', None)
    recipients = _employee_recipient_ids(emp)
    dept = ''
    if getattr(row, 'dept_to', None):
        dept = getattr(row.dept_to, 'name', '') or ''
    schedule_hr_oa_card(
        event='transfer_applied',
        title=f'【调岗生效】{getattr(emp, "name", "") or ""} {row.number}',
        summary='\n'.join(
            [
                f'单号：{row.number}',
                f'生效日：{row.effective_date}',
                f'新部门：{dept or "-"}',
                '请在系统查看调岗详情',
            ]
        ),
        path='/hr/transfers',
        recipient_ids=recipients,
    )


def notify_probation_confirmed(row) -> None:
    emp = getattr(row, 'employee', None)
    recipients = _employee_recipient_ids(emp)
    result_label = {'pass': '转正通过', 'extend': '延期试用', 'fail': '不通过'}.get(
        row.result, row.result
    )
    schedule_hr_oa_card(
        event='probation_confirmed',
        title=f'【试用期】{getattr(emp, "name", "") or ""} {result_label}',
        summary='\n'.join(
            [
                f'单号：{row.number}',
                f'结论：{result_label}',
                f'生效日：{row.effective_date}',
                '请在系统查看转正详情',
            ]
        ),
        path='/hr/probation',
        recipient_ids=recipients,
    )


def notify_contract_activated(row) -> None:
    emp = getattr(row, 'employee', None)
    recipients = _employee_recipient_ids(emp)
    schedule_hr_oa_card(
        event='contract_activated',
        title=f'【劳动合同】{getattr(emp, "name", "") or ""} {row.number}',
        summary='\n'.join(
            [
                f'合同号：{row.number}',
                f'起止：{row.start_date} ~ {row.end_date or "无固定"}',
                f'状态：{row.status}',
                '请在系统查看合同详情',
            ]
        ),
        path='/hr/contracts',
        recipient_ids=recipients,
    )


def notify_contracts_expiring(*, within_days: Optional[int] = None) -> Dict[str, Any]:
    """扫描即将到期合同并推送（幂等靠渠道侧；可重复触发）。"""
    from core.hr.contract_service import list_expiring_contracts, refresh_expired_contracts

    if within_days is None:
        try:
            within_days = int(_cfg('contract_expiring_days', '30') or 30)
        except ValueError:
            within_days = 30

    refresh_expired_contracts()
    rows = list(list_expiring_contracts(within_days=within_days))
    summary = {
        'enabled': is_hr_oa_notify_enabled(),
        'within_days': within_days,
        'contracts': len(rows),
        'notified': 0,
        'results': [],
    }
    if not summary['enabled']:
        return summary

    for row in rows:
        emp = row.employee
        recipients = _employee_recipient_ids(emp)
        r = send_hr_oa_card(
            event='contract_expiring',
            title=f'【合同即将到期】{getattr(emp, "name", "") or ""} {row.number}',
            summary='\n'.join(
                [
                    f'合同号：{row.number}',
                    f'到期日：{row.end_date}',
                    f'剩余约 {within_days} 天内到期，请及时办理续签或解除',
                ]
            ),
            path='/hr/contracts',
            recipient_ids=recipients,
        )
        if r.get('sent'):
            summary['notified'] += 1
        summary['results'].append({'number': row.number, **{k: r[k] for k in ('sent', 'skipped', 'failed') if k in r}})
    return summary
