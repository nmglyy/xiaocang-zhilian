# -*- coding: utf-8 -*-
"""S43：应收应付逾期预警 —— 把账龄从「能查」变成「有人知道」。

设计取舍：
- **按客商聚合**，一个客商一条摘要，而不是一单一推：财务一天收 50 条消息只会全部忽略；
- **按人限流**（复用 `notify_by_intent` 的 rate_limit_hours），同一收件人每天最多一条；
- 期初往来没有发生日期（`age_days=None`），无法判断逾期，**不纳入逾期口径**，
  否则所有历史期初会永久挂在“最老逾期”上，告警立刻失效；
- 只读：不修改任何单据，也不触发核销。
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

FINANCE_OVERDUE_INTENT = 'finance_arap_overdue'
FINANCE_MENU_CODES = ('ErpAging', 'ErpClientReceivable', 'ErpSupplierPayable')
DIRECTION_LABEL = {'receivable': '应收', 'payable': '应付'}


def _money(value) -> Decimal:
    try:
        return Decimal(str(value or 0)).quantize(Decimal('0.01'))
    except Exception:
        return Decimal('0')


def overdue_partners(
    direction: str,
    *,
    days: int = 30,
    as_of: Optional[date] = None,
    limit: int = 200,
) -> dict:
    """按客商聚合逾期未结项（age_days >= days）。"""
    from core.erp.arap_service import list_open_items

    days = max(1, int(days or 30))
    as_of = as_of or date.today()
    rows = list_open_items(direction=direction, as_of=as_of)

    agg: dict[str, dict] = {}
    for row in rows:
        age = row.get('age_days')
        if age is None:
            continue
        if int(age) < days:
            continue
        amount = _money(row.get('open_amount'))
        if amount <= 0:
            continue
        key = str(row.get('partner_id') or '')
        if not key:
            continue
        item = agg.setdefault(
            key,
            {
                'partner_id': key,
                'partner_number': row.get('partner_number'),
                'partner_name': row.get('partner_name'),
                'documents': 0,
                'amount': Decimal('0'),
                'max_age': 0,
            },
        )
        item['documents'] += 1
        item['amount'] += amount
        item['max_age'] = max(item['max_age'], int(age))

    items = sorted(agg.values(), key=lambda x: (-x['max_age'], -x['amount']))
    total_amount = sum((i['amount'] for i in items), Decimal('0'))
    total_docs = sum(i['documents'] for i in items)
    return {
        'direction': direction,
        'threshold_days': days,
        'as_of': as_of.isoformat(),
        'partner_count': len(items),
        'document_count': total_docs,
        'amount': str(total_amount),
        'max_age': max((i['max_age'] for i in items), default=0),
        'items': [
            {**i, 'amount': str(i['amount'])} for i in items[: max(1, int(limit))]
        ],
    }


def overdue_summary(*, days: int = 30, as_of: Optional[date] = None, limit: int = 200) -> dict:
    """应收 + 应付双侧摘要，供推送与前端预览共用。"""
    return {
        'threshold_days': max(1, int(days or 30)),
        'receivable': overdue_partners('receivable', days=days, as_of=as_of, limit=limit),
        'payable': overdue_partners('payable', days=days, as_of=as_of, limit=limit),
    }


def build_message(summary: dict) -> tuple[str, str]:
    """把摘要压成一条可读消息（标题 + 正文）。"""
    ar = summary['receivable']
    ap = summary['payable']
    days = summary['threshold_days']

    title_parts = []
    if ar['partner_count']:
        title_parts.append(f"应收 {ar['partner_count']} 家")
    if ap['partner_count']:
        title_parts.append(f"应付 {ap['partner_count']} 家")
    title = f"逾期{days}天以上未结：{'、'.join(title_parts) or '暂无'}"

    lines = []
    if ar['partner_count']:
        lines.append(
            f"应收：{ar['partner_count']} 家客户、{ar['document_count']} 张单据，"
            f"合计 {ar['amount']}，最长逾期 {ar['max_age']} 天"
        )
    if ap['partner_count']:
        lines.append(
            f"应付：{ap['partner_count']} 家供应商、{ap['document_count']} 张单据，"
            f"合计 {ap['amount']}，最长逾期 {ap['max_age']} 天"
        )

    for label, data in (('应收', ar), ('应付', ap)):
        top = data['items'][:5]
        if not top:
            continue
        lines.append(f"\n{label} TOP{len(top)}：")
        for item in top:
            name = item.get('partner_name') or item.get('partner_number') or '-'
            lines.append(
                f"· {name}：{item['documents']} 单 {item['amount']}，最长 {item['max_age']} 天"
            )

    if len(ar['items']) > 5 or len(ap['items']) > 5:
        lines.append('\n完整清单见「账龄分析」页面。')

    return title, '\n'.join(lines)


def resolve_finance_recipients(menu_codes=FINANCE_MENU_CODES) -> list[str]:
    """有账龄/应收/应付菜单授权的启用用户；取不到时回退超管。"""
    from core.role.role_model import Role
    from core.user.user_model import User

    # Menu 的业务键是 authCode（seed 时写入 'ErpAging' 这类标识，没有 code 字段）
    role_ids = list(
        Role.objects.filter(
            is_deleted=False, status=True, menu__authCode__in=list(menu_codes)
        )
        .values_list('id', flat=True)
        .distinct()
    )
    ids: list[str] = []
    if role_ids:
        ids = [
            str(uid)
            for uid in User.objects.filter(
                is_deleted=False, user_status=1, core_roles__in=role_ids
            )
            .values_list('id', flat=True)
            .distinct()
        ]
    if not ids:
        ids = [
            str(uid)
            for uid in User.objects.filter(
                is_deleted=False, user_status=1, is_superuser=True
            ).values_list('id', flat=True)
        ]
    return ids


def notify_finance_overdue(
    *,
    days: int = 30,
    recipient_ids: Optional[list] = None,
    dry_run: bool = False,
    channels: Optional[list] = None,
) -> dict:
    """扫描逾期并推送。dry_run=True 只返回将要发送的内容，不发消息。"""
    summary = overdue_summary(days=days)
    ar, ap = summary['receivable'], summary['payable']
    if not ar['partner_count'] and not ap['partner_count']:
        return {
            'success': True,
            'skipped': 'no_overdue',
            'message': f'无逾期 {days} 天以上的未结单据',
            'summary': summary,
        }

    title, content = build_message(summary)
    recipients = [str(r) for r in (recipient_ids or []) if r] or resolve_finance_recipients()

    if dry_run:
        return {
            'success': True,
            'dry_run': True,
            'title': title,
            'content': content,
            'recipient_count': len(recipients),
            'summary': summary,
        }

    if not recipients:
        return {
            'success': False,
            'skipped': 'no_recipients',
            'message': '未找到财务相关人员，也未配置超管',
            'summary': summary,
        }

    from core.crm.crm_notify_service import notify_by_intent

    result = notify_by_intent(
        FINANCE_OVERDUE_INTENT,
        recipient_ids=recipients,
        title=title,
        content=content,
        link_type='erp_aging',
        context={'threshold_days': days},
        force_channels=channels,
    )
    return {
        'success': bool(result.get('success')),
        'title': title,
        'recipient_count': len(recipients),
        'channel_results': result.get('channel_results'),
        'skipped': result.get('skipped'),
        'summary': summary,
    }
