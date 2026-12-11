# -*- coding: utf-8 -*-
"""S78：运维定时任务 seed 幂等。"""
from django.core.management import call_command

from core.tests.tenant_test_base import TenantTestBase
from scheduler.models import SchedulerJob


class OpsSchedulerSeedS78TestCase(TenantTestBase):
    def test_seed_creates_three_jobs(self):
        SchedulerJob.objects.filter(
            code__in=[
                'ops_todo_center_snapshot',
                'ops_inventory_reconcile_snapshot',
                'ops_finance_arap_overdue_notify',
            ]
        ).delete()
        call_command('seed_ops_scheduler_jobs')
        jobs = {
            j.code: j
            for j in SchedulerJob.objects.filter(code__startswith='ops_')
        }
        # S81 追加承运商同步后为 4 条
        self.assertEqual(len(jobs), 4)
        self.assertEqual(jobs['ops_todo_center_snapshot'].status, 1)
        self.assertEqual(
            jobs['ops_carrier_trace_sync'].task_func,
            'scheduler.tasks.carrier_trace_sync',
        )
        self.assertEqual(
            jobs['ops_todo_center_snapshot'].task_func,
            'scheduler.tasks.todo_center_snapshot',
        )
        self.assertEqual(
            jobs['ops_todo_center_snapshot'].cron_expression, '30 8 * * *'
        )

    def test_seed_idempotent(self):
        call_command('seed_ops_scheduler_jobs')
        call_command('seed_ops_scheduler_jobs')
        self.assertEqual(
            SchedulerJob.objects.filter(
                code='ops_todo_center_snapshot'
            ).count(),
            1,
        )
