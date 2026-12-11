# -*- coding: utf-8 -*-
"""
S78：幂等写入运维必需定时任务（待办快照 / 对账快照 / 应收应付逾期通知）。

任务函数已在 scheduler.tasks 中定义，但产线若未在「任务调度」里建 Job，
趋势与逾期推送会长期空窗。本命令按 code upsert 并默认启用。

用法：
  python manage.py seed_ops_scheduler_jobs
  python manage.py seed_ops_scheduler_jobs --dry-run
"""
from __future__ import annotations

from django.core.management.base import BaseCommand

# code 稳定：重复执行只更新描述/cron/启停，不另造重复行
OPS_JOBS = [
    {
        'code': 'ops_todo_center_snapshot',
        'name': '待办中心趋势快照',
        'description': 'S47/S78：每日采集全公司待办汇总，供趋势图。同一天覆盖写。',
        'group': 'ops',
        'trigger_type': 'cron',
        'cron_expression': '30 8 * * *',  # 08:30
        'task_func': 'scheduler.tasks.todo_center_snapshot',
        'status': 1,
        'priority': 10,
        'coalesce': True,
        'allow_concurrent': False,
    },
    {
        'code': 'ops_inventory_reconcile_snapshot',
        'name': '库存对账差异快照',
        'description': 'S40/S78：每日采集库位/批次对账汇总（同日去重）。',
        'group': 'ops',
        'trigger_type': 'cron',
        'cron_expression': '0 3 * * *',  # 03:00
        'task_func': 'scheduler.tasks.inventory_reconcile_snapshot',
        'status': 1,
        'priority': 10,
        'coalesce': True,
        'allow_concurrent': False,
    },
    {
        'code': 'ops_finance_arap_overdue_notify',
        'name': '应收应付逾期预警推送',
        'description': 'S43/S78：每日推送逾期账款摘要（intent 限流 24h/人）。',
        'group': 'ops',
        'trigger_type': 'cron',
        'cron_expression': '0 9 * * *',  # 09:00
        'task_func': 'scheduler.tasks.finance_arap_overdue_notify',
        'status': 1,
        'priority': 8,
        'coalesce': True,
        'allow_concurrent': False,
    },
    {
        'code': 'ops_carrier_trace_sync',
        'name': '承运商轨迹批量同步',
        'description': 'S81：同步未签收运单轨迹。生产需 CARRIER_TRACK_PROVIDER=kuaidi100|http。',
        'group': 'ops',
        'trigger_type': 'cron',
        'cron_expression': '0 */2 * * *',  # 每 2 小时
        'task_func': 'scheduler.tasks.carrier_trace_sync',
        'status': 1,
        'priority': 6,
        'coalesce': True,
        'allow_concurrent': False,
    },
]


class Command(BaseCommand):
    help = '幂等写入运维定时任务（待办/对账快照、逾期推送）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='只打印将写入的任务，不落库',
        )
        parser.add_argument(
            '--disable',
            action='store_true',
            help='写入后将这三条任务置为禁用（status=0）',
        )

    def handle(self, *args, **options):
        from scheduler.models import SchedulerJob

        dry = bool(options.get('dry_run'))
        force_disable = bool(options.get('disable'))
        created = updated = 0

        for spec in OPS_JOBS:
            code = spec['code']
            payload = {k: v for k, v in spec.items() if k != 'code'}
            if force_disable:
                payload['status'] = 0
            if dry:
                self.stdout.write(f'[dry-run] {code} → {payload["cron_expression"]} {payload["task_func"]}')
                continue

            obj, was_created = SchedulerJob.objects.update_or_create(
                code=code,
                defaults=payload,
            )
            if was_created:
                created += 1
                self.stdout.write(self.style.SUCCESS(f'created {code} id={obj.id}'))
            else:
                updated += 1
                self.stdout.write(f'updated {code} id={obj.id} status={obj.status}')

        if dry:
            self.stdout.write(self.style.WARNING(f'dry-run {len(OPS_JOBS)} jobs'))
            return

        self.stdout.write(
            self.style.SUCCESS(
                f'seed_ops_scheduler_jobs done: created={created} updated={updated}'
            )
        )
