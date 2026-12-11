# -*- coding: utf-8 -*-
"""S52：CSV 导出横向铺开（待办明细 + ECN 看板）。

验收口径：
- 导出与页面**同口径**（同一份数据函数），不能出现「页面 3 条、导出 5 条」；
- CSV 带 BOM，Excel 双击不乱码；含逗号的单元格要正确加引号；
- 明细导出复用 todo_detail，个人视角（scope=mine）在导出里同样生效。
"""
import csv as csv_mod
from datetime import timedelta
from io import StringIO

from django.utils import timezone

from core.erp.base_model import Warehouse
from core.erp.csv_export import csv_response
from core.erp.ecn_exec_service import ecn_overview_export_rows
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.todo_center_service import todo_detail
from core.erp.wms_api import _csv_response
from core.tests.tenant_test_base import TenantTestBase


class ExportS52TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S52件')
        cls.goods = Goods.objects.create(
            number='S52-G', name='S52商品', unit=cls.unit
        )
        cls.wh = Warehouse.objects.create(number='S52-W', name='S52仓')

    def setUp(self):
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()

    def _ecn_item(self, number, handler=None, status='pending', title='改工单'):
        ecn = EcnOrder.objects.create(
            number=number, stage='ecn', product=self.goods, status='posted', reason='S52'
        )
        EcnExecItem.objects.create(
            ecn=ecn, category='manual', title=title, status=status, handler=handler
        )
        return ecn

    # ---------- csv 助手 ----------

    def test_csv_response_bom_and_content(self):
        resp = csv_response('x.csv', ['名称', '数量'], [['夹子,铁', '3']])
        self.assertEqual(resp['Content-Type'], 'text/csv; charset=utf-8')
        self.assertIn('attachment', resp['Content-Disposition'])
        body = resp.content.decode('utf-8')
        self.assertTrue(body.startswith('\ufeff'))
        # 含逗号的单元格被引号包裹，Excel 才不会拆错列
        self.assertIn('"夹子,铁"', body)

    def test_wms_alias_still_works(self):
        """S39 既有引用走别名，行为不变。"""
        resp = _csv_response('y.csv', ['a'], [['1']])
        self.assertTrue(resp.content.decode('utf-8').startswith('\ufeff'))

    def test_csv_reader_roundtrip(self):
        resp = csv_response('z.csv', ['a', 'b'], [['1', '2']])
        reader = list(csv_mod.reader(StringIO(resp.content.decode('utf-8-sig'))))
        self.assertEqual(reader, [['a', 'b'], ['1', '2']])

    # ---------- 待办明细导出 ----------

    def test_detail_limit_cap_relaxed_for_export(self):
        for i in range(3):
            self._ecn_item(f'S52-E{i}', handler='s52_alice')
        # 抽屉默认 50 不变；1000 这种导出量级不再被旧上限 200 压掉
        data = todo_detail('ecn_pending', limit=1000)
        self.assertEqual(data['total'], 3)
        self.assertEqual(len(data['rows']), 3)
        self.assertFalse(data['truncated'])

    def test_detail_limit_extreme_is_clamped(self):
        self._ecn_item('S52-E9')
        data = todo_detail('ecn_pending', limit=99999)
        self.assertEqual(len(data['rows']), 1)

    # ---------- ECN 看板导出 ----------

    def test_overview_export_rows_content(self):
        ecn = self._ecn_item('S52-E10', handler='s52_alice')
        unassigned = EcnExecItem.objects.create(
            ecn=ecn, category='doc', title='无主事项', status='pending'
        )
        EcnExecItem.objects.create(
            ecn=ecn, category='material', title='已完成', status='done'
        )
        EcnExecItem.objects.filter(id=unassigned.id).update(
            sys_create_datetime=timezone.now() - timedelta(days=10)
        )

        header, rows = ecn_overview_export_rows(stale_days=7)
        self.assertEqual(header[0], '变更单号')
        self.assertEqual(header[-1], '处理人（待处理数）')
        self.assertEqual(len(rows), 1)

        row = rows[0]
        self.assertEqual(row[0], ecn.number)
        self.assertEqual(row[4], '2')   # 待处理
        self.assertEqual(row[5], '1')   # 完成
        self.assertEqual(row[8], '10')  # 最久滞留
        self.assertEqual(row[9], '是')  # 超期
        # chips 与页面行内标签同构；顺序按待处理数降序
        self.assertIn('s52_alice:1', row[10])
        self.assertIn('未指派:1', row[10])

    def test_overview_export_only_pending_default(self):
        done_ecn = self._ecn_item('S52-E11', status='done', title='全部完成')
        _, rows = ecn_overview_export_rows(only_pending=True)
        self.assertEqual([r[0] for r in rows], [])

        # 关闭 only_pending 后已收尾单也导出，便于存档完整清单
        _, rows_all = ecn_overview_export_rows(only_pending=False)
        self.assertIn(done_ecn.number, [r[0] for r in rows_all])
        finished = next(r for r in rows_all if r[0] == done_ecn.number)
        self.assertEqual(finished[4], '0')

    def test_overview_export_progress_percent(self):
        ecn = self._ecn_item('S52-E12')
        EcnExecItem.objects.create(
            ecn=ecn, category='manual', title='b', status='pending'
        )
        EcnExecItem.objects.create(
            ecn=ecn, category='manual', title='a', status='done'
        )
        _, rows = ecn_overview_export_rows()
        # _ecn_item 自带 1 条 pending，加 1 pending + 1 done → 1/3 = 33
        self.assertEqual(rows[0][7], '33')
