# -*- coding: utf-8 -*-
"""S42：ECN 执行清单跨单看板。

验收口径：
- 汇总口径与单项清单一致（同一批 EcnExecItem）；
- 默认只列「仍有待处理项」的 ECN，已收尾的不占版面；
- 按最老待处理项滞留天数排序（挂最久的在最前），超过阈值标 stale；
- 类别分布按固定顺序输出，便于前端稳定渲染。
"""
from datetime import timedelta

from django.utils import timezone

from core.erp.ecn_exec_service import ecn_exec_overview
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit
from core.tests.tenant_test_base import TenantTestBase


class EcnExecOverviewS42TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S42件')
        cls.product = Goods.objects.create(
            number='S42-P', name='S42成品', unit=cls.unit, can_purchase=True
        )

    def setUp(self):
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()

    def _ecn(self, number):
        return EcnOrder.objects.create(
            number=number, stage='ecn', product=self.product, status='posted', reason='S42'
        )

    def _item(self, ecn, category='manual', status='pending', title='事项', age_days=0):
        item = EcnExecItem.objects.create(
            ecn=ecn, category=category, title=title, status=status
        )
        if age_days:
            EcnExecItem.objects.filter(id=item.id).update(
                sys_create_datetime=timezone.now() - timedelta(days=age_days)
            )
            item.refresh_from_db()
        return item

    # ---------- 汇总 ----------

    def test_summary_counts(self):
        ecn = self._ecn('S42-E1')
        self._item(ecn, 'wo', 'pending')
        self._item(ecn, 'material', 'done')
        self._item(ecn, 'doc', 'na')

        data = ecn_exec_overview()
        s = data['summary']
        self.assertEqual(s['ecn_total'], 1)
        self.assertEqual(s['items_total'], 3)
        self.assertEqual(s['pending'], 1)
        self.assertEqual(s['done'], 1)
        self.assertEqual(s['na'], 1)

    def test_only_pending_filters_finished_ecn(self):
        done_ecn = self._ecn('S42-E2')
        self._item(done_ecn, status='done')
        open_ecn = self._ecn('S42-E3')
        self._item(open_ecn, status='pending')

        default = ecn_exec_overview()
        self.assertEqual(
            [row['ecn_number'] for row in default['rows']], ['S42-E3']
        )
        self.assertEqual(default['summary']['ecn_total'], 2)

        full = ecn_exec_overview(only_pending=False)
        self.assertEqual(len(full['rows']), 2)

    def test_progress_and_pending_count(self):
        ecn = self._ecn('S42-E4')
        self._item(ecn, status='done')
        self._item(ecn, status='done')
        self._item(ecn, status='pending')
        self._item(ecn, status='pending')

        row = ecn_exec_overview()['rows'][0]
        self.assertEqual(row['total'], 4)
        self.assertEqual(row['pending'], 2)
        self.assertEqual(row['done'], 2)
        self.assertEqual(row['progress'], 50)

    # ---------- 排序与超期 ----------

    def test_sorted_by_oldest_pending(self):
        fresh = self._ecn('S42-E5')
        self._item(fresh, status='pending', age_days=1)
        old = self._ecn('S42-E6')
        self._item(old, status='pending', age_days=30)

        rows = ecn_exec_overview()['rows']
        self.assertEqual([r['ecn_number'] for r in rows], ['S42-E6', 'S42-E5'])
        self.assertEqual(rows[0]['oldest_pending_days'], 30)
        self.assertTrue(rows[0]['is_stale'])
        self.assertFalse(rows[1]['is_stale'])

    def test_stale_days_threshold_is_configurable(self):
        ecn = self._ecn('S42-E7')
        self._item(ecn, status='pending', age_days=5)

        self.assertFalse(ecn_exec_overview(stale_days=7)['rows'][0]['is_stale'])
        self.assertTrue(ecn_exec_overview(stale_days=3)['rows'][0]['is_stale'])
        self.assertEqual(ecn_exec_overview(stale_days=3)['summary']['stale_ecn'], 1)

    def test_stale_only_counts_pending_items(self):
        """已完成的旧项不应让 ECN 变成超期。"""
        ecn = self._ecn('S42-E8')
        self._item(ecn, status='done', age_days=60)
        self._item(ecn, status='pending', age_days=1)

        row = ecn_exec_overview(stale_days=7)['rows'][0]
        self.assertEqual(row['oldest_pending_days'], 1)
        self.assertFalse(row['is_stale'])

    # ---------- 类别分布 ----------

    def test_by_category_order(self):
        ecn = self._ecn('S42-E9')
        self._item(ecn, 'doc', 'pending')
        self._item(ecn, 'wo', 'pending')
        self._item(ecn, 'wo', 'done')

        cats = ecn_exec_overview()['by_category']
        self.assertEqual([c['category'] for c in cats], ['wo', 'doc'])
        self.assertEqual(cats[0]['total'], 2)
        self.assertEqual(cats[0]['pending'], 1)
        self.assertEqual(cats[0]['category_display'], '在制工单')

    def test_empty_state(self):
        data = ecn_exec_overview()
        self.assertEqual(data['rows'], [])
        self.assertEqual(data['by_category'], [])
        self.assertEqual(data['summary']['items_total'], 0)
