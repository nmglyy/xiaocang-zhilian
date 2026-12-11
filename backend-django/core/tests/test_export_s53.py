# -*- coding: utf-8 -*-
"""S53：工单 / 账龄列表导出。

验收口径：
- 格式化规则可测：数量去尾零、金额两位小数、空值留空而不是 "None"；
- 账龄导出**不加合计行**：Excel 对整列 SUM 时混一行汇总会翻倍；
- 工单导出复用列表的 filters，避免「页面筛了、导出没筛」。
"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.export_rows import (
    AGING_HEADER,
    WORK_ORDER_HEADER,
    _qty,
    aging_export,
    work_order_export,
)
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import WorkOrder
from core.tests.tenant_test_base import TenantTestBase


class ExportRowsS53TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S53件')
        cls.goods = Goods.objects.create(number='S53-G', name='S53成品', unit=cls.unit)
        cls.wh = Warehouse.objects.create(number='S53-W', name='S53成品仓')

    def setUp(self):
        WorkOrder.objects.all().delete()

    # ---------- 数值格式 ----------

    def test_qty_strips_trailing_zeros(self):
        self.assertEqual(_qty(Decimal('5.0000')), '5')
        self.assertEqual(_qty(Decimal('1.2500')), '1.25')
        self.assertEqual(_qty(0), '0')

    def test_qty_empty_not_none_string(self):
        """空值必须留空：写 "None" 会让 Excel 把整列变成文本。"""
        self.assertEqual(_qty(None), '')
        self.assertEqual(_qty(''), '')

    # ---------- 工单 ----------

    def test_work_order_export_row(self):
        WorkOrder.objects.create(
            number='S53-WO1',
            product=self.goods,
            warehouse=self.wh,
            plan_qty=Decimal('10.0000'),
            completed_qty=Decimal('2.5000'),
            status='processing',
            plan_date=date(2026, 11, 20),
            source_type='manual',
            source_number='SO-1',
        )
        header, rows = work_order_export(
            WorkOrder.objects.select_related('product', 'warehouse')
        )
        self.assertEqual(header, WORK_ORDER_HEADER)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row[0], 'S53-WO1')
        self.assertEqual(row[1], 'S53-G')
        self.assertEqual(row[2], 'S53成品')
        self.assertEqual(row[3], '生产中')
        self.assertEqual(row[4], '10')
        self.assertEqual(row[5], '2.5')
        self.assertEqual(row[6], 'S53成品仓')
        self.assertEqual(row[7], '2026-11-20')
        self.assertEqual(row[8], '')       # 未开工
        self.assertEqual(row[10], '手工')
        self.assertEqual(row[11], 'SO-1')

    def test_work_order_export_empty(self):
        header, rows = work_order_export(WorkOrder.objects.all())
        self.assertEqual(header, WORK_ORDER_HEADER)
        self.assertEqual(rows, [])

    # ---------- 账龄 ----------

    def test_aging_export_money_two_decimals(self):
        header, rows = aging_export(
            [
                {
                    'partner_number': 'C001',
                    'partner_name': 'S53客户',
                    'opening_amount': Decimal('100'),
                    'within_30': Decimal('200.5'),
                    'within_60': Decimal('0'),
                    'within_90': None,
                    'over_90': Decimal('30.456'),
                    'advance_amount': Decimal('-10'),
                    'total_amount': Decimal('330.956'),
                    'net_amount': Decimal('340.956'),
                }
            ]
        )
        self.assertEqual(header, AGING_HEADER)
        row = rows[0]
        self.assertEqual(row[0], 'C001')
        self.assertEqual(row[2], '100.00')
        self.assertEqual(row[3], '200.50')
        self.assertEqual(row[5], '')        # None → 空
        self.assertEqual(row[6], '30.46')    # 四位小数四舍五入到两位
        self.assertEqual(row[7], '-10.00')   # 预收为负，保留符号
        self.assertEqual(row[9], '340.96')

    def test_aging_export_no_summary_row(self):
        header, rows = aging_export(
            [{'partner_number': 'C001'}, {'partner_number': 'C002'}]
        )
        self.assertEqual(len(rows), 2)
        self.assertNotIn('合计', [c for r in rows for c in r if isinstance(c, str)])
