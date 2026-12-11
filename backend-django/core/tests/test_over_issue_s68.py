# -*- coding: utf-8 -*-
"""S68：超领统计看板 + S69：待办快照定时采集命令。

S68 口径：
- 月份按**申请创建时间**归属，不是审批时间；
- 「已生效」= approved + used（真正多领了料），pending/rejected/
  draft/void 分开列，不混进数量；
- 排名两维（工单/物料）按 extra_qty 降序。

S69：capture_todo_snapshot 此前只有页面手动按钮一个调用方——
没人点页面趋势就缺日。管理命令补 cron 兜底，幂等（一天一个点）。
"""
from datetime import date, timedelta
from decimal import Decimal

from django.core.management import call_command
from django.utils import timezone

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import WorkOrder
from core.erp.mfg_ext_model import OverIssueRequest, OverIssueRequestLine
from core.erp.over_issue_service import over_issue_stats
from core.erp.todo_model import TodoCenterSnapshot
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class OverIssueStatsS68TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s68_user', password='secret')
        cls.wh = Warehouse.objects.create(number='S68-W', name='S68仓')
        cls.unit = GoodsUnit.objects.create(name='S68件')
        cls.goods = Goods.objects.create(
            number='S68-G1', name='商品', unit=cls.unit
        )
        cls.wo1 = WorkOrder.objects.create(
            number='S68-WO1',
            product=cls.goods,
            warehouse=cls.wh,
            plan_qty=Decimal('100'),
            sys_creator=cls.user,
        )
        cls.wo2 = WorkOrder.objects.create(
            number='S68-WO2',
            product=cls.goods,
            warehouse=cls.wh,
            plan_qty=Decimal('50'),
            sys_creator=cls.user,
        )

    def setUp(self):
        OverIssueRequestLine.objects.all().delete()
        OverIssueRequest.objects.all().delete()

    # ---------- 夹具 ----------

    def _request(self, number, wo, status='approved', lines=None, month_offset=0):
        req = OverIssueRequest.objects.create(
            number=number,
            work_order=wo,
            status=status,
            reason='S68',
            sys_creator=self.user,
        )
        if month_offset:
            # 直接改创建时间做跨月归属测试
            created = timezone.now().replace(day=1) - timedelta(
                days=28 * month_offset
            )
            OverIssueRequest.objects.filter(id=req.id).update(
                sys_create_datetime=created
            )
        for goods, qty in lines or [(self.goods, '5')]:
            OverIssueRequestLine.objects.create(
                request=req,
                material=goods,
                extra_qty=Decimal(str(qty)),
                used_qty=Decimal(str(qty)) / 2,
            )
        return req

    # ---------- 月度口径 ----------

    def test_month_scope_by_create_time(self):
        """跨月归属按创建时间：上月的不进本月。"""
        self._request('S68-A', self.wo1, month_offset=1)
        self._request('S68-B', self.wo1)
        stats = over_issue_stats()
        self.assertEqual(stats['effective_requests'], 1)
        self.assertEqual(stats['total_extra_qty'], Decimal('5'))

    def test_invalid_month_falls_back_to_current(self):
        """月份选择器传脏值回落当月，不能 500。"""
        self._request('S68-B', self.wo1)
        stats = over_issue_stats('not-a-month')
        self.assertRegex(stats['month'], r'^\d{4}-\d{2}$')
        self.assertEqual(stats['effective_requests'], 1)

    # ---------- 状态口径 ----------

    def test_effective_only_approved_and_used(self):
        """pending/rejected/draft 都不进数量口径，但张数分开列。"""
        self._request('S68-OK', self.wo1, status='approved')
        self._request('S68-USE', self.wo1, status='used', lines=[(self.goods, '8')])
        self._request('S68-PEND', self.wo1, status='pending')
        self._request('S68-REJ', self.wo1, status='rejected')
        self._request('S68-DR', self.wo1, status='draft')
        stats = over_issue_stats()
        self.assertEqual(stats['status_counts']['approved'], 2)
        self.assertEqual(stats['status_counts']['pending'], 1)
        self.assertEqual(stats['status_counts']['rejected'], 1)
        self.assertEqual(stats['status_counts']['other'], 1)
        # 只有 approved(5) + used(8) 进数量
        self.assertEqual(stats['total_extra_qty'], Decimal('13'))

    # ---------- 排名 ----------

    def test_ranking_by_extra_qty(self):
        """工单/物料两维按 extra_qty 降序，qty 聚合到维内。"""
        g2 = self.goods
        self._request('S68-A', self.wo1, lines=[(g2, '3')])
        self._request('S68-B', self.wo2, lines=[(g2, '9')])
        stats = over_issue_stats()
        wo = stats['by_work_order']
        self.assertEqual(wo[0]['number'], 'S68-WO2')  # 9 > 3
        self.assertEqual(wo[0]['extra_qty'], Decimal('9'))
        self.assertEqual(wo[1]['number'], 'S68-WO1')
        self.assertEqual(stats['by_material'][0]['extra_qty'], Decimal('12'))


class SnapshotCommandS69TestCase(TenantTestBase):
    def test_command_captures_and_is_idempotent(self):
        """命令采集一天一个点：重复执行覆盖不新增。"""
        call_command('capture_todo_snapshot')
        self.assertEqual(TodoCenterSnapshot.objects.count(), 1)
        snap = TodoCenterSnapshot.objects.get()
        self.assertEqual(snap.note, 'cron')
        self.assertIn('wms', snap.group_totals)

        call_command('capture_todo_snapshot')
        self.assertEqual(TodoCenterSnapshot.objects.count(), 1)
        self.assertEqual(TodoCenterSnapshot.objects.get().note, 'cron')
