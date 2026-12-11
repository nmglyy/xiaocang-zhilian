# -*- coding: utf-8 -*-
"""S118：StockFlow 跨系统幂等键（审计 #05 收口）。

原状：POS 用 meta 标记（stock_synced）做进程内幂等——中途崩溃后重试
标记丢失，同一订单会被二次扣库存+写流水；StockFlow 本身无唯一键。

修法：
1. StockFlow.flow_key（可选、null 不冲突）+ 唯一约束兜底并发双插；
2. create_flow 传键时先查已有流水 → 幂等回放（返回已有）；
3. apply_outbound_line / apply_inbound_line 在扣/加库存**之前**判键——
   命中即整行跳过，防双扣；
4. POS 出库/退款入库按 order/refund+item 传键，重试安全。
"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.outbound_service import apply_inbound_line, apply_outbound_line
from core.erp.stock_flow_model import StockFlow
from core.erp.stock_flow_service import StockFlowService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class StockFlowIdempotencyS118TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='flow_s118', password='x')
        cls.warehouse = Warehouse.objects.create(number='W-S118', name='S118仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.goods = Goods.objects.create(number='G-S118', name='S118货', unit=cls.unit)
        Inventory.objects.create(
            warehouse=cls.warehouse, goods=cls.goods,
            initial_quantity=100, total_quantity=100, has_stock=True,
        )

    def test_create_flow_replay_with_same_key(self):
        """同键重试 → 返回已有流水，不再产生第二条。"""
        f1 = StockFlowService.create_flow(
            warehouse_id=str(self.warehouse.id), goods_id=str(self.goods.id),
            business_type='sales_out', order_type='sales_out',
            order_id='o1', order_number='SO-S118-1',
            change_quantity=-5, flow_key='pos-out:o1:i1',
        )
        f2 = StockFlowService.create_flow(
            warehouse_id=str(self.warehouse.id), goods_id=str(self.goods.id),
            business_type='sales_out', order_type='sales_out',
            order_id='o1', order_number='SO-S118-1',
            change_quantity=-5, flow_key='pos-out:o1:i1',
        )
        self.assertEqual(f1.id, f2.id)
        self.assertEqual(StockFlow.objects.filter(flow_key='pos-out:o1:i1').count(), 1)

    def test_apply_outbound_key_replay_skips_deduction(self):
        """apply 层判键在扣库存之前：重试不双扣。"""
        w, g = str(self.warehouse.id), self.goods
        apply_outbound_line(
            warehouse_id=w, goods=g, quantity=10,
            business_type='sales_out', order_type='sales_out',
            order_id='o2', order_number='SO-S118-2',
            flow_date=__import__('django').utils.timezone.now(),
            flow_key='pos-out:o2:i1',
        )
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        self.assertEqual(Decimal(str(inv.total_quantity)), Decimal('90'))
        n_flows = StockFlow.objects.filter(flow_key='pos-out:o2:i1').count()
        self.assertEqual(n_flows, 1)

        # 重试：整行跳过，库存不再扣
        r = apply_outbound_line(
            warehouse_id=w, goods=g, quantity=10,
            business_type='sales_out', order_type='sales_out',
            order_id='o2', order_number='SO-S118-2',
            flow_date=__import__('django').utils.timezone.now(),
            flow_key='pos-out:o2:i1',
        )
        self.assertTrue(r.skipped)
        inv.refresh_from_db()
        self.assertEqual(Decimal(str(inv.total_quantity)), Decimal('90'))
        self.assertEqual(
            StockFlow.objects.filter(flow_key='pos-out:o2:i1').count(), 1
        )

    def test_apply_inbound_key_replay_skips_increase(self):
        """退货入库 +7；重试同键整行跳过，不再重复加库存。"""
        apply_inbound_line(
            warehouse_id=str(self.warehouse.id), goods=self.goods, quantity=7,
            business_type='sales_return', order_type='sales_return',
            order_id='r1', order_number='SR-S118-1',
            flow_date=__import__('django').utils.timezone.now(),
            flow_key='pos-refund-in:r1:i1',
        )
        inv = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        self.assertEqual(Decimal(str(inv.total_quantity)), Decimal('107'))
        apply_inbound_line(
            warehouse_id=str(self.warehouse.id), goods=self.goods, quantity=7,
            business_type='sales_return', order_type='sales_return',
            order_id='r1', order_number='SR-S118-1',
            flow_date=__import__('django').utils.timezone.now(),
            flow_key='pos-refund-in:r1:i1',
        )
        inv.refresh_from_db()
        self.assertEqual(Decimal(str(inv.total_quantity)), Decimal('107'))
        self.assertEqual(
            StockFlow.objects.filter(flow_key='pos-refund-in:r1:i1').count(), 1
        )

    def test_unique_constraint_allows_null_keys(self):
        """无键流水（内部凭证式）不受唯一约束影响。"""
        for i in range(3):
            StockFlowService.create_flow(
                warehouse_id=str(self.warehouse.id), goods_id=str(self.goods.id),
                business_type='other_in', order_type='other_in',
                order_id=f'x{i}', order_number=f'OT-S118-{i}',
                change_quantity=1,
            )
        self.assertEqual(StockFlow.objects.filter(flow_key__isnull=True).count(), 3)

    def test_different_keys_both_create(self):
        """不同键各自成流水（正常业务多行）。"""
        apply_outbound_line(
            warehouse_id=str(self.warehouse.id), goods=self.goods, quantity=1,
            business_type='sales_out', order_type='sales_out',
            order_id='o3', order_number='SO-S118-3',
            flow_date=__import__('django').utils.timezone.now(),
            flow_key='pos-out:o3:i1',
        )
        apply_outbound_line(
            warehouse_id=str(self.warehouse.id), goods=self.goods, quantity=1,
            business_type='sales_out', order_type='sales_out',
            order_id='o3', order_number='SO-S118-3',
            flow_date=__import__('django').utils.timezone.now(),
            flow_key='pos-out:o3:i2',
        )
        self.assertEqual(
            StockFlow.objects.filter(order_id='o3', is_deleted=False).count(), 2
        )
