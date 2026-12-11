# -*- coding: utf-8 -*-
"""S12：质检门禁默认放行；开启后不合格阻断缴库。"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import complete_work_order, issue_work_order_materials, release_work_order
from core.erp.qc_service import (
    assert_fqc_allows_complete,
    create_qc_order,
    defect_rate_stats,
    get_gate_config,
    judge_qc_order,
    update_gate_config,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class QcS12TestCase(TenantTestBase):
    """S122：本组测试关注门禁本身——基类默认关门的禁在此保留生产默认（开启）。

    qc_gates_keep_default=True 阻止基类关闭门禁。
    """

    qc_gates_keep_default = True
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='qc_s12', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-QC', name='质检仓')
        cls.supplier = Supplier.objects.create(number='S-QC', name='质检供应商', is_active=True)
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(
            number='P-QC', name='质检成品', unit=cls.unit, can_produce=True
        )
        cls.material = Goods.objects.create(
            number='M-QC', name='质检原料', unit=cls.unit, can_purchase=True
        )
        Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.material,
            total_quantity=Decimal('100'),
            initial_quantity=Decimal('100'),
            has_stock=True,
            unit_cost=Decimal('2'),
        )
        cls.bom = Bom.objects.create(
            number='BOM-QC', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )

    def _ready_wo(self, plan_qty='5'):
        wo = WorkOrder.objects.create(
            number=f'WO-QC-{WorkOrder.objects.count() + 1}',
            bom=self.bom,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal(plan_qty),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        issue_work_order_materials(wo)
        wo.refresh_from_db()
        return wo

    def test_default_gate_blocks_complete_without_fqc(self):
        """S122/审计#02：三门禁默认开启——无 FQC 判定完工被拦。"""
        cfg = get_gate_config()
        self.assertTrue(cfg.block_complete_on_fail)
        self.assertTrue(cfg.require_fqc_before_complete)
        wo = self._ready_wo('3')
        with self.assertRaises(BusinessException):
            assert_fqc_allows_complete(wo)
        with self.assertRaises(BusinessException):
            complete_work_order(wo, Decimal('3'))

    def test_block_on_fail_and_stats(self):
        update_gate_config(block_complete_on_fail=True, require_fqc_before_complete=True)
        wo = self._ready_wo('2')
        with self.assertRaises(BusinessException):
            assert_fqc_allows_complete(wo)

        qc = create_qc_order(
            qc_type='fqc',
            product_id=str(self.product.id),
            inspect_qty=Decimal('2'),
            work_order_id=str(wo.id),
            scheme='full',
            user=self.user,
        )
        judge_qc_order(qc, judgment='scrap', fail_qty=Decimal('2'), defect_code='D1', defect_reason='开裂')
        with self.assertRaises(BusinessException):
            assert_fqc_allows_complete(wo)

        judge_qc_order(qc, judgment='pass', pass_qty=Decimal('2'), fail_qty=Decimal('0'))
        # 重新判定：已是 judged 状态仍允许覆盖判定用于测试放行
        qc.refresh_from_db()
        assert_fqc_allows_complete(wo)

        iqc = create_qc_order(
            qc_type='iqc',
            product_id=str(self.material.id),
            inspect_qty=Decimal('10'),
            supplier_id=str(self.supplier.id),
            scheme='sample',
            sample_qty=Decimal('2'),
            user=self.user,
        )
        judge_qc_order(
            iqc,
            judgment='reject',
            fail_qty=Decimal('2'),
            pass_qty=Decimal('8'),
            defect_code='IQC1',
            defect_reason='杂质',
        )
        stats = defect_rate_stats(group_by='product')
        self.assertTrue(any(s['fail_qty'] > 0 for s in stats))
        # 恢复默认，避免污染并行用例
        update_gate_config(
            block_complete_on_fail=False,
            require_fqc_before_complete=False,
            require_ipqc_before_report=False,
        )

    def test_multi_items_and_fail_blocks_pass(self):
        """一张检验单可挂多个检验项；存在不合格项时不能判合格。"""
        qc = create_qc_order(
            qc_type='iqc',
            product_id=str(self.material.id),
            inspect_qty=Decimal('100'),
            supplier_id=str(self.supplier.id),
            scheme='full',
            user=self.user,
            lines=[
                {
                    'item_name': '外观',
                    'standard_value': '无划痕',
                    'actual_value': '无划痕',
                    'result': 'pass',
                },
                {
                    'item_name': '尺寸',
                    'standard_value': '10±0.1',
                    'actual_value': '10.5',
                    'result': 'fail',
                    'defect_qty': 3,
                },
            ],
        )
        self.assertEqual(qc.lines.count(), 2)

        with self.assertRaises(BusinessException):
            judge_qc_order(qc, judgment='pass', pass_qty=Decimal('100'), fail_qty=Decimal('0'))

        judge_qc_order(
            qc,
            judgment='reject',
            pass_qty=Decimal('97'),
            fail_qty=Decimal('3'),
            defect_code='SIZE',
            defect_reason='超差',
            lines=[
                {'item_name': '外观', 'result': 'pass'},
                {'item_name': '尺寸', 'result': 'fail', 'actual_value': '10.5', 'defect_qty': 3},
            ],
        )
        qc.refresh_from_db()
        self.assertEqual(qc.status, 'judged')
        self.assertEqual(qc.judgment, 'reject')
        self.assertEqual(qc.lines.count(), 2)

        # 明细整体替换：全部合格后可判合格
        judge_qc_order(
            qc,
            judgment='pass',
            pass_qty=Decimal('100'),
            fail_qty=Decimal('0'),
            lines=[
                {'item_name': '外观', 'result': 'pass'},
                {'item_name': '尺寸', 'result': 'pass', 'actual_value': '10.0'},
            ],
        )
        qc.refresh_from_db()
        self.assertEqual(qc.judgment, 'pass')
        self.assertEqual(qc.lines.filter(result='fail').count(), 0)
