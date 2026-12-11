# -*- coding: utf-8 -*-
"""S59：超领审批独立页（分页 / 汇总 / 批量审批 / 导出）。

背景：菜单 `ErpOverIssue`（/manufacture/over-issue）与页面早就存在，但页面是
「整表拉回前端过滤 + 单张审批 + 驳回原因写死'驳回'」。待办中心 S55 让审批人
看得见「3 张等批」，点进来却还得一张张批——这轮补齐独立页该有的能力。

口径：
- 汇总与待办中心**同口径**：只数 pending（draft 催不动、已批/已用不是待办）；
- 批量驳回**必须填原因**：驳回是给申请人的一句话反馈，空话不如不回；
- 批量处理**部分成功**：批准队列里常混着已被别人处理掉的单，
  全有或全无会逼用户一张张挑出来再重来；逐单回报失败原因；
- 导出与列表同口径（不加 limit），供管理层线下跟进。
"""
from datetime import timedelta
from decimal import Decimal
import uuid

from django.utils import timezone

from common.business_exceptions import BusinessException
from core.erp.manufacture_model import WorkOrder
from core.erp.mfg_ext_model import OverIssueRequest, OverIssueRequestLine
from core.erp.over_issue_service import (
    batch_decide_over_issue,
    create_over_issue_request,
    extra_total,
    over_issue_export_rows,
    over_issue_qs,
    over_issue_summary,
    pending_days,
    submit_over_issue_request,
)
from core.tests.tenant_test_base import TenantTestBase


class OverIssuePageS59TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        from core.erp.base_model import Warehouse
        from core.erp.goods_model import Goods, GoodsUnit

        cls.unit = GoodsUnit.objects.create(name='S59件')
        cls.warehouse = Warehouse.objects.create(number='S59-W', name='S59仓')
        cls.material = Goods.objects.create(
            number='S59-M', name='S59物料', unit=cls.unit, can_purchase=True
        )
        cls.material2 = Goods.objects.create(
            number='S59-M2', name='S59物料2', unit=cls.unit, can_purchase=True
        )
        cls.wo1 = WorkOrder.objects.create(
            number='S59-WO1',
            product=Goods.objects.create(
                number='S59-P1', name='S59成品1', unit=cls.unit, can_produce=True
            ),
            warehouse=cls.warehouse,
            plan_qty=Decimal('10'),
            status='processing',
        )
        cls.wo2 = WorkOrder.objects.create(
            number='S59-WO2',
            product=Goods.objects.create(
                number='S59-P2', name='S59成品2', unit=cls.unit, can_produce=True
            ),
            warehouse=cls.warehouse,
            plan_qty=Decimal('10'),
            status='processing',
        )

    def setUp(self):
        OverIssueRequestLine.objects.all().delete()
        OverIssueRequest.objects.all().delete()

    # ---------- 构造 ----------

    def _req(self, wo=None, status='pending', number=None, days_ago=0, reason='急料'):
        req = OverIssueRequest.objects.create(
            number=number or f'S59-OR-{OverIssueRequest.objects.count() + 1}',
            work_order=wo or self.wo1,
            status=status,
            reason=reason,
        )
        if days_ago:
            OverIssueRequest.objects.filter(pk=req.pk).update(
                sys_create_datetime=timezone.now() - timedelta(days=days_ago)
            )
            req.refresh_from_db()
        return req

    def _line(self, req, extra='2'):
        return OverIssueRequestLine.objects.create(
            request=req, material_id=self.material.id, extra_qty=Decimal(extra)
        )

    # ---------- 分页与筛选 ----------

    def test_page_and_total(self):
        for i in range(5):
            self._req(number=f'S59-P{i}', status='pending' if i < 3 else 'approved')
        data = over_issue_qs(status=None).order_by('-sys_create_datetime')
        self.assertEqual(data.count(), 5)

    def test_status_filter(self):
        self._req(status='pending')
        self._req(status='approved')
        self._req(status='draft')
        self.assertEqual(over_issue_qs(status='pending').count(), 1)
        self.assertEqual(over_issue_qs(status='draft').count(), 1)

    def test_keyword_hits_number_and_wo_number(self):
        self._req(wo=self.wo1, number='S59-A1')
        self._req(wo=self.wo2, number='S59-B1')
        self.assertEqual(over_issue_qs(keyword='S59-A1').count(), 1)
        # 工单号也能搜到：审批人手里常常只有工单号
        self.assertEqual(over_issue_qs(keyword='S59-WO2').count(), 1)

    def test_work_order_filter(self):
        self._req(wo=self.wo1)
        self._req(wo=self.wo2)
        self.assertEqual(over_issue_qs(work_order_id=str(self.wo2.id)).count(), 1)

    # ---------- 汇总与待办同口径 ----------

    def test_summary_counts_only_pending(self):
        self._req(status='pending', days_ago=4)
        self._req(status='pending', days_ago=1)
        self._req(status='draft')
        self._req(status='approved')
        self._req(status='rejected')
        summary = over_issue_summary(over_issue_qs())
        self.assertEqual(summary['pending'], 2)
        self.assertEqual(summary['oldest_days'], 4)

    def test_summary_empty(self):
        self.assertEqual(over_issue_summary(over_issue_qs()), {'pending': 0, 'oldest_days': 0})

    def test_pending_days(self):
        req = self._req(status='pending', days_ago=3)
        self.assertEqual(pending_days(req), 3)
        req2 = self._req(status='approved')
        self.assertIsNone(pending_days(req2))

    # ---------- 行字段 ----------

    def test_extra_total(self):
        req = self._req()
        self._line(req, '2')
        # 同一超领单里同一物料只允许一行（唯一约束），第二行用另一物料
        other = OverIssueRequestLine(
            request=req, material_id=self.material2.id, extra_qty=Decimal('3.5')
        )
        other.save()
        self.assertEqual(extra_total(req), Decimal('5.5'))

    # ---------- 导出 ----------

    def test_export_rows_same_scope(self):
        self._req(number='S59-E1', status='pending', days_ago=2)
        self._req(number='S59-E2', status='rejected')
        header, rows = over_issue_export_rows(status='pending')
        self.assertEqual(header[0], '单号')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0][0], 'S59-E1')
        self.assertEqual(rows[0][6], '2')  # 滞留天数
        # 驳回原因列在导出里可追溯
        header2, rows2 = over_issue_export_rows(status='rejected')
        self.assertEqual(len(rows2), 1)

    # ---------- 批量审批 ----------

    def test_batch_approve_partial_success(self):
        a = self._req(status='pending')
        b = self._req(status='pending')
        c = self._req(status='approved')  # 已被别人处理掉
        result = batch_decide_over_issue(
            [str(a.id), str(b.id), str(c.id)], action='approve'
        )
        self.assertEqual(result['succeeded'], 2)
        self.assertEqual(len(result['failed']), 1)
        self.assertEqual(result['failed'][0]['number'], c.number)
        a.refresh_from_db()
        c.refresh_from_db()
        self.assertEqual(a.status, 'approved')
        self.assertEqual(c.status, 'approved')  # 原状态不被误改

    def test_batch_reject_requires_reason(self):
        req = self._req(status='pending')
        with self.assertRaises(BusinessException):
            batch_decide_over_issue([str(req.id)], action='reject', reason='  ')
        req.refresh_from_db()
        self.assertEqual(req.status, 'pending')

    def test_batch_reject_records_reason(self):
        req = self._req(status='pending')
        result = batch_decide_over_issue(
            [str(req.id)], action='reject', reason=' 容差足够，无需超领 '
        )
        self.assertEqual(result['succeeded'], 1)
        req.refresh_from_db()
        self.assertEqual(req.status, 'rejected')
        # 原因去空白入库：给申请人的话必须是完整的一句
        self.assertEqual(req.reject_reason, '容差足够，无需超领')

    def test_batch_missing_id_reported(self):
        result = batch_decide_over_issue(
            ['00000000-0000-0000-0000-000000000000'], action='approve'
        )
        self.assertEqual(result['succeeded'], 0)
        self.assertEqual(result['failed'][0]['error'], '单据不存在')

    def test_batch_dedup(self):
        req = self._req(status='pending')
        result = batch_decide_over_issue([str(req.id), str(req.id)], action='approve')
        self.assertEqual(result['total'], 1)

    def test_batch_empty_rejected(self):
        with self.assertRaises(BusinessException):
            batch_decide_over_issue([], action='approve')

    def test_batch_unknown_action_rejected(self):
        req = self._req(status='pending')
        with self.assertRaises(BusinessException):
            batch_decide_over_issue([str(req.id)], action='void')

    def test_batch_over_limit_rejected(self):
        ids = [str(uuid.uuid4()) for _ in range(201)]
        with self.assertRaises(BusinessException):
            batch_decide_over_issue(ids, action='approve')
