# -*- coding: utf-8 -*-
"""S69：待办趋势快照定时采集命令。

现状确认（S47 遗留检查项）：`capture_todo_snapshot` 此前只有待办中心
页面的手动按钮（API）一个调用方——没人点页面，趋势就有缺口。

本命令提供 cron 兜底入口，服务上配置系统 crontab 即可：

    # 每天 00:10 采一次当天快照（capture 幂等：同一天重复调用只覆盖）
    10 0 * * * cd /path/to/backend-django && python manage.py capture_todo_snapshot

安全性继承 S47 两条口径：
- 永远全公司口径（不传 user），不会把触发人的可见范围写进历史；
- 一天一个点（update_or_create），重复执行不会产生锯齿。
"""
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = '采集当天待办中心快照（cron 用，幂等可重复执行）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--note',
            default='cron',
            help='快照备注，默认 cron（区别于页面手动采集）',
        )

    def handle(self, *args, **options):
        from core.erp.todo_trend_service import capture_todo_snapshot

        result = capture_todo_snapshot(note=options['note'])
        action = 'created' if result['created'] else 'updated'
        self.stdout.write(
            self.style.SUCCESS(
                f"snapshot {action}: {result['snapshot_date']}"
                f" total={result['total_count']}"
            )
        )
