# -*- coding: utf-8 -*-
"""项目预警扫描 + 组合驾驶舱汇总。"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from hashlib import md5
from typing import Iterable, List, Optional

from django.db.models import Count, Q, Sum

from core.erp.five_calc_service import has_settlement
from core.erp.project_model import (
    BusinessProject,
    ProjectAlert,
    ProjectMilestone,
    ProjectReceiptPlan,
    ProjectRisk,
)
from core.erp.project_policy import CONFIG_GROUP
from core.erp.project_service import _money, project_dashboard
from core.system_config.system_config_service import SystemConfigService


def _cfg_decimal(key: str, default: str) -> Decimal:
    raw = SystemConfigService.get_value(CONFIG_GROUP, key, default) or default
    try:
        return Decimal(str(raw).strip())
    except Exception:
        return Decimal(default)


def _fp(*parts) -> str:
    raw = '|'.join(str(p) for p in parts)
    return md5(raw.encode('utf-8')).hexdigest()[:32]


def _alert_recipients(proj: BusinessProject) -> List[str]:
    """项目负责人 + 有查看权限的成员。"""
    from core.erp.project_model import ProjectMember

    ids: list[str] = []
    if proj.owner_id:
        ids.append(str(proj.owner_id))
    for mid in ProjectMember.objects.filter(
        project=proj, is_deleted=False, can_view=True
    ).values_list('user_id', flat=True):
        if mid:
            ids.append(str(mid))
    # 去重保序
    seen = set()
    out = []
    for i in ids:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


def _notify_alert(proj: BusinessProject, alert: ProjectAlert, *, is_new: bool):
    """新预警或重新打开时推站内消息（可配置关闭）。"""
    if not is_new:
        return
    enabled = (
        SystemConfigService.get_value(CONFIG_GROUP, 'alert_push_message', 'true') or 'true'
    ).strip().lower()
    if enabled not in {'1', 'true', 'yes', 'on'}:
        return
    recipients = _alert_recipients(proj)
    if not recipients:
        return
    try:
        from core.message.message_service import NotifyService

        NotifyService.send(
            recipient_ids=recipients,
            title=f'【项目预警】{proj.code} {alert.title}',
            content=f'{proj.name}\n{alert.message or ""}',
            channels=['site'],
            msg_type='todo',
            link_type='pm_project',
            link_id=str(proj.id),
        )
    except Exception:
        # 通知失败不阻断扫描
        pass


def _upsert_alert(
    proj: BusinessProject,
    *,
    alert_type: str,
    severity: str,
    title: str,
    message: str,
    fingerprint: str,
    metric_value: Decimal = Decimal('0'),
) -> ProjectAlert:
    existing = ProjectAlert.objects.filter(
        project=proj, fingerprint=fingerprint, is_deleted=False
    ).first()
    if existing:
        if existing.status == 'closed':
            return existing
        was_acked = existing.status == 'acked'
        existing.title = title
        existing.message = message
        existing.severity = severity
        existing.metric_value = metric_value
        if existing.status == 'acked':
            pass
        else:
            existing.status = 'open'
        existing.save(
            update_fields=[
                'title',
                'message',
                'severity',
                'metric_value',
                'status',
                'sys_update_datetime',
            ]
        )
        # 从已确认回到 open 时也提醒一次
        if was_acked and existing.status == 'open':
            _notify_alert(proj, existing, is_new=True)
        return existing
    row = ProjectAlert(
        project=proj,
        alert_type=alert_type,
        severity=severity,
        title=title,
        message=message,
        fingerprint=fingerprint,
        metric_value=metric_value,
        status='open',
    )
    row.save()
    _notify_alert(proj, row, is_new=True)
    return row


def scan_project_alerts(proj: BusinessProject) -> List[ProjectAlert]:
    """扫描单个执行中项目，生成/刷新未关闭预警。"""
    if proj.status in {'closed', 'draft'}:
        return []
    created: List[ProjectAlert] = []
    today = date.today()
    overrun_pct = _cfg_decimal('alert_budget_overrun_pct', '100')
    overdue_days = int(_cfg_decimal('alert_receipt_overdue_days', '0'))

    # 超预算：实际支出类 / 支出预算
    dash = project_dashboard(proj)
    budget_exp = _money(dash.get('budget_expenditure'))
    spent = _money(dash.get('actual_expense')) + _money(dash.get('actual_cost')) + _money(
        dash.get('labor_cost') if not dash.get('labor_posted_to_gl') else 0
    )
    if budget_exp > 0:
        pct = (spent / budget_exp) * Decimal('100')
        if pct >= overrun_pct:
            created.append(
                _upsert_alert(
                    proj,
                    alert_type='over_budget',
                    severity='critical' if pct >= overrun_pct + Decimal('20') else 'warning',
                    title=f'超预算 {pct.quantize(Decimal("0.1"))}%',
                    message=f'已发生 {spent} / 支出预算 {budget_exp}',
                    fingerprint=_fp(proj.id, 'over_budget'),
                    metric_value=pct,
                )
            )

    # 收款逾期
    cutoff = today - timedelta(days=max(0, overdue_days))
    overdue_plans = ProjectReceiptPlan.objects.filter(
        project=proj, is_deleted=False, plan_date__lt=cutoff
    ).exclude(status__in=['received', 'cancelled'])
    cnt = overdue_plans.count()
    if cnt > 0:
        gap = Decimal('0')
        for p in overdue_plans.only('plan_amount', 'received_amount'):
            gap += max(Decimal('0'), _money(p.plan_amount) - _money(p.received_amount))
        created.append(
            _upsert_alert(
                proj,
                alert_type='receipt_overdue',
                severity='warning',
                title=f'{cnt} 条收款计划逾期',
                message=f'未收差额约 {gap}',
                fingerprint=_fp(proj.id, 'receipt_overdue'),
                metric_value=gap,
            )
        )

    # 里程碑延期：计划日已过且未完成
    overdue_ms = (
        ProjectMilestone.objects.filter(project=proj, is_deleted=False, plan_date__lt=today)
        .exclude(status__in=['done', 'cancelled'])
        .count()
    )
    if overdue_ms > 0:
        created.append(
            _upsert_alert(
                proj,
                alert_type='milestone_overdue',
                severity='warning',
                title=f'{overdue_ms} 个里程碑延期',
                message='存在计划日已过且未完成的里程碑',
                fingerprint=_fp(proj.id, 'milestone_overdue'),
                metric_value=Decimal(overdue_ms),
            )
        )

    # 完工项目缺决算
    if proj.status == 'completed' and not has_settlement(proj):
        created.append(
            _upsert_alert(
                proj,
                alert_type='no_settlement',
                severity='info',
                title='完工项目尚未决算',
                message='建议生成决算快照后再结项',
                fingerprint=_fp(proj.id, 'no_settlement'),
            )
        )

    return created


def scan_book_alerts(*, book, projects: Optional[Iterable[BusinessProject]] = None) -> dict:
    qs = BusinessProject.objects.filter(book=book, is_deleted=False).exclude(status='closed')
    if projects is not None:
        ids = [str(p.id) for p in projects]
        qs = qs.filter(id__in=ids)
    total_alerts = 0
    scanned = 0
    for proj in qs.select_related('accounting_project'):
        scanned += 1
        total_alerts += len(scan_project_alerts(proj))
    return {'scanned': scanned, 'upserted': total_alerts}


def portfolio_cockpit(*, book, projects_qs=None) -> dict:
    """组合驾驶舱：状态分布、健康度、开放预警、预算执行汇总。"""
    qs = projects_qs
    if qs is None:
        qs = BusinessProject.objects.filter(book=book, is_deleted=False)
    qs = qs.select_related('accounting_project', 'client')

    status_counts = {
        row['status']: row['c']
        for row in qs.values('status').annotate(c=Count('id'))
    }
    open_alerts = ProjectAlert.objects.filter(
        project__book=book,
        project__is_deleted=False,
        is_deleted=False,
        status='open',
    )
    alert_by_type = {
        row['alert_type']: row['c']
        for row in open_alerts.values('alert_type').annotate(c=Count('id'))
    }

    items = []
    sum_budget_exp = Decimal('0')
    sum_spent = Decimal('0')
    sum_revenue = Decimal('0')
    unhealthy = 0

    for proj in qs.exclude(status='closed')[:200]:
        dash = project_dashboard(proj)
        budget_exp = _money(dash.get('budget_expenditure'))
        spent = _money(dash.get('actual_expense')) + _money(dash.get('actual_cost'))
        revenue = _money(dash.get('actual_revenue'))
        progress = _money(dash.get('progress_pct'))
        open_cnt = ProjectAlert.objects.filter(
            project=proj, is_deleted=False, status='open'
        ).count()
        open_risks = ProjectRisk.objects.filter(
            project=proj, is_deleted=False
        ).exclude(status__in=['closed', 'accepted']).count()
        high_risks = ProjectRisk.objects.filter(
            project=proj, is_deleted=False, level__in=['high', 'critical']
        ).exclude(status__in=['closed', 'accepted']).count()
        # 简易健康度：进度与预算执行偏差 + 开放预警 + 高风险
        health = Decimal('100')
        if budget_exp > 0 and spent > budget_exp:
            health -= min(Decimal('40'), (spent / budget_exp - 1) * Decimal('100'))
        if open_cnt:
            health -= min(Decimal('30'), Decimal(open_cnt) * Decimal('10'))
        if high_risks:
            health -= min(Decimal('20'), Decimal(high_risks) * Decimal('10'))
        if proj.status == 'active' and progress < Decimal('30'):
            pass
        health = max(Decimal('0'), health.quantize(Decimal('1')))
        if health < 60:
            unhealthy += 1
        sum_budget_exp += budget_exp
        sum_spent += spent
        sum_revenue += revenue
        items.append(
            {
                'id': str(proj.id),
                'code': proj.code,
                'name': proj.name,
                'status': proj.status,
                'status_display': dict(BusinessProject.STATUS_CHOICES).get(
                    proj.status, proj.status
                ),
                'project_type': proj.project_type,
                'client_name': proj.client.name if proj.client_id else None,
                'progress_pct': float(progress),
                'budget_expenditure': float(budget_exp),
                'spent': float(spent),
                'actual_revenue': float(revenue),
                'gross_margin': float(dash.get('gross_margin') or 0),
                'open_alerts': open_cnt,
                'open_risks': open_risks,
                'health': float(health),
            }
        )

    items.sort(key=lambda x: (x['health'], -x['open_alerts'], -x['open_risks']))

    open_risk_total = ProjectRisk.objects.filter(
        project__book=book, project__is_deleted=False, is_deleted=False
    ).exclude(status__in=['closed', 'accepted']).count()

    return {
        'summary': {
            'project_total': qs.count(),
            'status_counts': status_counts,
            'open_alert_total': open_alerts.count(),
            'open_risk_total': open_risk_total,
            'alert_by_type': alert_by_type,
            'unhealthy_count': unhealthy,
            'budget_expenditure_total': float(sum_budget_exp),
            'spent_total': float(sum_spent),
            'revenue_total': float(sum_revenue),
        },
        'projects': items,
        'alerts': [
            {
                'id': str(a.id),
                'project_id': str(a.project_id),
                'project_code': a.project.code if a.project_id else None,
                'project_name': a.project.name if a.project_id else None,
                'alert_type': a.alert_type,
                'alert_type_display': dict(ProjectAlert.TYPE_CHOICES).get(
                    a.alert_type, a.alert_type
                ),
                'severity': a.severity,
                'title': a.title,
                'message': a.message,
                'status': a.status,
                'metric_value': float(a.metric_value or 0),
                'created_at': a.sys_create_datetime.isoformat()
                if a.sys_create_datetime
                else None,
            }
            for a in open_alerts.select_related('project').order_by(
                '-sys_create_datetime'
            )[:50]
        ],
    }
