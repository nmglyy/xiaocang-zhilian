# -*- coding: utf-8 -*-
"""S56：对账差异查因（只读）。

验收口径：
- 账面与库位合计的差必须与对账列表同一口径（直接读同一批数据）；
- 流水按时间倒序展示，但断链判定必须按正序做——倒序判会把断点标在前一笔；
- 断链 = 本笔 before ≠ 上一笔 after；窗口首笔无法验证，不标断链；
- 不生成任何单据：这是一个只读的诊断接口。
"""
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.reconcile_drill_service import goods_flow_trace
from core.erp.stock_flow_model import StockFlow
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.tests.tenant_test_base import TenantTestBase


class ReconcileTraceS56TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S56件')
        cls.goods = Goods.objects.create(
            number='S56-G', name='S56商品', unit=cls.unit
        )
        cls.wh = Warehouse.objects.create(number='S56-W', name='S56仓')
        cls.loc_a = StorageLocation.objects.create(
            warehouse=cls.wh, code='S56-A1', name='A区1'
        )
        cls.loc_b = StorageLocation.objects.create(
            warehouse=cls.wh, code='S56-B1', name='B区1'
        )

    def setUp(self):
        Inventory.objects.all().delete()
        StockLocationQty.objects.all().delete()
        StockFlow.objects.all().delete()

    # ---------- 构造 ----------

    def _inv(self, qty='10'):
        return Inventory.objects.create(
            warehouse=self.wh, goods=self.goods, total_quantity=Decimal(qty)
        )

    def _loc(self, loc, qty):
        return StockLocationQty.objects.create(
            warehouse=self.wh, goods=self.goods, location=loc, quantity=Decimal(qty)
        )

    def _flow(self, idx, before, after, *, reversed_=False, loc=None, remark=None):
        return StockFlow.objects.create(
            warehouse=self.wh,
            goods=self.goods,
            location=loc,
            business_type='purchase_in' if Decimal(after) >= Decimal(before) else 'sales_out',
            order_type='purchase_in',
            order_id=f'ord-{idx}',
            order_number=f'PO-S56-{idx:02d}',
            flow_date=timezone.now() + timedelta(minutes=idx),
            before_quantity=Decimal(str(before)),
            change_quantity=Decimal(str(after)) - Decimal(str(before)),
            after_quantity=Decimal(str(after)),
            is_reversed=reversed_,
            remark=remark,
        )

    # ---------- 账面 vs 库位 ----------

    def test_missing_inventory(self):
        with self.assertRaises(BusinessException):
            goods_flow_trace(str(self.goods.id), str(self.wh.id))

    def test_book_vs_location_diff(self):
        self._inv('10')
        self._loc(self.loc_a, '3')
        self._loc(self.loc_b, '5')
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id))

        self.assertEqual(data['book_quantity'], Decimal('10.0000'))
        self.assertEqual(data['location_quantity'], Decimal('8'))
        self.assertEqual(data['diff_quantity'], Decimal('2.0000'))
        # 库位按数量倒序：先看占得多的
        self.assertEqual([x['location_code'] for x in data['locations']], ['S56-B1', 'S56-A1'])

    def test_diff_can_be_negative(self):
        self._inv('2')
        self._loc(self.loc_a, '5')
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id))
        self.assertEqual(data['diff_quantity'], Decimal('-3.0000'))

    # ---------- 流水 ----------

    def test_flows_newest_first(self):
        self._inv('10')
        self._flow(1, 0, 4)
        self._flow(2, 4, 10)
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id))
        self.assertEqual(
            [r['order_number'] for r in data['flows']], ['PO-S56-02', 'PO-S56-01']
        )
        self.assertEqual(data['flows'][0]['business_type_display'], '采购入库')

    def test_chain_continuous_has_no_break(self):
        self._inv('10')
        self._flow(1, 0, 4)
        self._flow(2, 4, 7)
        self._flow(3, 7, 10)
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id))
        self.assertEqual(data['summary']['broken_count'], 0)
        self.assertFalse(any(r['broken'] for r in data['flows']))

    def test_chain_break_flagged_on_the_later_flow(self):
        """断链要标在「后一笔」：是它的 before 对不上历史，而不是前一笔错了。"""
        self._inv('100')
        self._flow(1, 0, 4)
        self._flow(2, 4, 7)
        self._flow(3, 99, 100)  # 中间 7→99 没有流水
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id))

        self.assertEqual(data['summary']['broken_count'], 1)
        by_number = {r['order_number']: r for r in data['flows']}
        self.assertTrue(by_number['PO-S56-03']['broken'])
        self.assertFalse(by_number['PO-S56-02']['broken'])
        # 窗口内第一笔无法验证前值
        self.assertFalse(by_number['PO-S56-01']['broken'])

    def test_summary_quantities(self):
        self._inv('10')
        self._flow(1, 0, 6)
        self._flow(2, 6, 4)
        self._flow(3, 4, 10, reversed_=True)
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id))
        self.assertEqual(data['summary']['flow_count'], 3)
        self.assertEqual(data['summary']['in_qty'], Decimal('12.0000'))
        self.assertEqual(data['summary']['out_qty'], Decimal('2.0000'))
        self.assertEqual(data['summary']['reversed_count'], 1)

    def test_limit_keeps_latest(self):
        self._inv('10')
        self._flow(1, 0, 1)
        self._flow(2, 1, 2)
        self._flow(3, 2, 3)
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id), limit=2)
        self.assertEqual(data['summary']['flow_count'], 2)
        # 截断保留最近两笔，而不是最早两笔
        self.assertEqual(
            [r['order_number'] for r in data['flows']], ['PO-S56-03', 'PO-S56-02']
        )

    def test_limit_clamped(self):
        self._inv('10')
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id), limit=99999)
        self.assertEqual(data['summary']['flow_count'], 0)

    def test_flow_carries_location_and_batch_info(self):
        self._inv('10')
        self._flow(1, 0, 10, loc=self.loc_a, remark='首件')
        data = goods_flow_trace(str(self.goods.id), str(self.wh.id))
        row = data['flows'][0]
        self.assertEqual(row['location_code'], 'S56-A1')
        self.assertEqual(row['remark'], '首件')
        self.assertIsNone(row['batch_number'])
