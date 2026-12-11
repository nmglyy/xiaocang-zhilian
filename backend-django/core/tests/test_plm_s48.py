# -*- coding: utf-8 -*-
"""S48：ECN 执行看板按处理人分组。

验收口径：
- 只统计待处理项（已完成/不适用不占工作量，算进来会把负荷算小）；
- 未指派单独成档并排最前——没人认领的积压才是管理上的真问题；
- 超期数按「事项滞留天数 >= 阈值」逐项计数，不是只判断最老那条；
- 占比之和在整除不尽时允许有 1~2 个百分点的舍入差，但不出现负数或 NaN。
"""
from datetime import timedelta

from django.utils import timezone

from core.erp.base_model import Warehouse
from core.erp.ecn_exec_service import ecn_exec_overview
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit
from core.tests.tenant_test_base import TenantTestBase


class EcnHandlerS48TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S48件')
        cls.goods = Goods.objects.create(
            number='S48-G', name='S48商品', unit=cls.unit
        )
        cls.wh = Warehouse.objects.create(number='S48-W', name='S48仓')

    def setUp(self):
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()

    # ---------- 构造 ----------

    def _ecn(self, number):
        return EcnOrder.objects.create(
            number=number, stage='ecn', product=self.goods, status='posted', reason='S48'
        )

    def _item(self, ecn, title, handler=None, status='pending', age_days=0):
        item = EcnExecItem.objects.create(
            ecn=ecn,
            category='manual',
            title=title,
            status=status,
            handler=handler,
        )
        if age_days:
            EcnExecItem.objects.filter(id=item.id).update(
                sys_create_datetime=timezone.now() - timedelta(days=age_days)
            )
        return item

    def _handler(self, data, name):
        for row in data['by_handler']:
            if row['handler'] == (name or ''):
                return row
        raise AssertionError(f'处理人 {name} 不在分组里')

    # ---------- 聚合 ----------

    def test_counts_pending_per_handler(self):
        e1, e2 = self._ecn('S48-E1'), self._ecn('S48-E2')
        self._item(e1, 'a1', handler='alice')
        self._item(e2, 'a2', handler='alice')
        self._item(e1, 'b1', handler='bob')

        data = ecn_exec_overview()
        alice = self._handler(data, 'alice')
        self.assertEqual(alice['pending'], 2)
        self.assertEqual(alice['ecn_count'], 2)
        self.assertEqual(self._handler(data, 'bob')['pending'], 1)
        self.assertEqual(alice['share'], 67)

    def test_unassigned_first(self):
        e1 = self._ecn('S48-E3')
        self._item(e1, 'no owner', handler=None)
        self._item(e1, 'busy', handler='bob')
        self._item(e1, 'busy2', handler='bob')
        self._item(e1, 'busy3', handler='bob')

        data = ecn_exec_overview()
        # bob 有 3 项仍排在未指派之后：没人认领比压得多更需要先处理
        self.assertEqual(data['by_handler'][0]['handler_display'], '未指派')
        self.assertTrue(data['by_handler'][0]['unassigned'])
        self.assertEqual(data['summary']['unassigned_pending'], 1)

    def test_done_items_not_counted(self):
        e1, e2 = self._ecn('S48-E4'), self._ecn('S48-E5')
        self._item(e1, 'pending one', handler='alice')
        self._item(e2, 'done one', handler='alice', status='done')
        self._item(e2, 'na one', handler='alice', status='na')

        alice = self._handler(ecn_exec_overview(), 'alice')
        self.assertEqual(alice['pending'], 1)
        # 只有待处理项所在的 ECN 才算「涉及变更」
        self.assertEqual(alice['ecn_count'], 1)

    def test_completed_handler_disappears(self):
        """全部做完的人不该继续挂在工作量榜上。"""
        e1 = self._ecn('S48-E6')
        self._item(e1, 'done', handler='carol', status='done')
        names = [h['handler'] for h in ecn_exec_overview()['by_handler']]
        self.assertNotIn('carol', names)

    def test_stale_counted_per_item(self):
        e1 = self._ecn('S48-E7')
        self._item(e1, 'old1', handler='alice', age_days=10)
        self._item(e1, 'old2', handler='alice', age_days=12)
        self._item(e1, 'new', handler='alice', age_days=1)

        alice = self._handler(ecn_exec_overview(stale_days=7), 'alice')
        self.assertEqual(alice['pending'], 3)
        self.assertEqual(alice['stale'], 2)
        self.assertEqual(alice['oldest_pending_days'], 12)

    def test_stale_threshold_respected(self):
        e1 = self._ecn('S48-E8')
        self._item(e1, 'old', handler='alice', age_days=10)
        self.assertEqual(self._handler(ecn_exec_overview(stale_days=30), 'alice')['stale'], 0)

    def test_handler_filter_limits_grouping(self):
        """S46 的个人视角下，分组里只应剩这个人自己。"""
        e1 = self._ecn('S48-E9')
        self._item(e1, 'a', handler='alice')
        self._item(e1, 'b', handler='bob')

        data = ecn_exec_overview(handler='alice')
        self.assertEqual([h['handler'] for h in data['by_handler']], ['alice'])
        self.assertEqual(data['summary']['unassigned_pending'], 0)

    def test_empty(self):
        data = ecn_exec_overview()
        self.assertEqual(data['by_handler'], [])
        self.assertEqual(data['summary']['unassigned_pending'], 0)

    def test_share_sums_roughly_to_100(self):
        e1 = self._ecn('S48-E10')
        for i in range(3):
            self._item(e1, f'a{i}', handler='alice')
        for i in range(1):
            self._item(e1, f'b{i}', handler='bob')
        self._item(e1, 'x', handler=None)

        data = ecn_exec_overview()
        total = sum(h['share'] for h in data['by_handler'])
        self.assertTrue(99 <= total <= 101, f'占比合计 {total}')
        self.assertTrue(all(h['share'] >= 0 for h in data['by_handler']))
