# -*- coding: utf-8 -*-
"""S7：工序报工与移转。"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.erp.manufacture_service import release_work_order
from core.erp.routing_model import Routing, RoutingOp, WorkCenter, WorkOrderOp, Workshop
from core.erp.shop_report_service import (
    report_work_order_op,
    skip_work_order_op,
    transfer_work_order_op,
    void_op_transfer,
    void_shop_report,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ShopReportS7TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='shop_s7', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S7', name='报工仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S7', name='报工成品', unit=cls.unit)
        cls.material = Goods.objects.create(number='M-S7', name='报工原料', unit=cls.unit)
        cls.bom = Bom.objects.create(
            number='BOM-S7', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        BomItem.objects.create(
            bom=cls.bom, material=cls.material, unit=cls.unit, qty_per=Decimal('1'), loss_rate=0, sort=1
        )
        cls.workshop = Workshop.objects.create(number='WS-S7', name='报工车间', is_active=True)
        cls.wc = WorkCenter.objects.create(
            number='WC-S7', name='报工中心', workshop=cls.workshop, is_active=True
        )
        cls.routing = Routing.objects.create(
            number='RT-S7', product=cls.product, version='1.0', is_active=True, sys_creator=cls.user
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=10, name='下料', work_center=cls.wc, std_hours=Decimal('0.5')
        )
        RoutingOp.objects.create(
            routing=cls.routing, seq=20, name='加工', work_center=cls.wc, std_hours=Decimal('1')
        )
        RoutingOp.objects.create(
            routing=cls.routing,
            seq=30,
            name='外协抛光',
            work_center=cls.wc,
            std_hours=Decimal('0.2'),
            is_outsource=True,
        )

    def _released_wo(self, plan_qty='10'):
        wo = WorkOrder.objects.create(
            number=f'WO-S7-{WorkOrder.objects.count() + 1}',
            bom=self.bom,
            routing=self.routing,
            product=self.product,
            warehouse=self.warehouse,
            plan_qty=Decimal(plan_qty),
            status='draft',
            sys_creator=self.user,
        )
        release_work_order(wo)
        wo.refresh_from_db()
        return wo

    def test_report_transfer_conservation(self):
        wo = self._released_wo('10')
        ops = list(WorkOrderOp.objects.filter(work_order=wo).order_by('seq'))
        self.assertEqual(len(ops), 3)

        report = report_work_order_op(
            wo, str(ops[0].id), good_qty=8, scrap_qty=2, labor_hours=1, operator_name='张三'
        )
        self.assertEqual(report.status, 'posted')
        ops[0].refresh_from_db()
        self.assertEqual(ops[0].input_qty, Decimal('10.0000'))
        self.assertEqual(ops[0].good_qty, Decimal('8.0000'))
        self.assertEqual(ops[0].scrap_qty, Decimal('2.0000'))
        self.assertEqual(ops[0].wip_qty, Decimal('0.0000'))
        self.assertEqual(ops[0].transferable_qty, Decimal('8.0000'))
        self.assertEqual(ops[0].status, 'started')

        wo.refresh_from_db()
        self.assertEqual(wo.status, 'processing')

        transfer = transfer_work_order_op(wo, str(ops[0].id), Decimal('8'))
        self.assertEqual(transfer.status, 'posted')
        ops[0].refresh_from_db()
        ops[1].refresh_from_db()
        self.assertEqual(ops[0].transferred_qty, Decimal('8.0000'))
        self.assertEqual(ops[0].status, 'done')
        self.assertEqual(ops[1].input_qty, Decimal('8.0000'))
        self.assertEqual(ops[1].status, 'started')

        report_work_order_op(wo, str(ops[1].id), good_qty=7, scrap_qty=1, labor_hours=2)
        ops[1].refresh_from_db()
        self.assertEqual(ops[1].wip_qty, Decimal('0.0000'))
        self.assertEqual(ops[1].transferable_qty, Decimal('7.0000'))

    def test_void_report_blocked_after_transfer(self):
        wo = self._released_wo('5')
        op1 = WorkOrderOp.objects.filter(work_order=wo).order_by('seq').first()
        report = report_work_order_op(wo, str(op1.id), good_qty=5, scrap_qty=0)
        transfer_work_order_op(wo, str(op1.id), Decimal('5'))
        with self.assertRaises(BusinessException):
            void_shop_report(str(report.id))

    def test_void_transfer_then_void_report(self):
        wo = self._released_wo('4')
        op1 = WorkOrderOp.objects.filter(work_order=wo).order_by('seq').first()
        report = report_work_order_op(wo, str(op1.id), good_qty=4)
        transfer = transfer_work_order_op(wo, str(op1.id), Decimal('4'))
        void_op_transfer(str(transfer.id))
        void_shop_report(str(report.id))
        op1.refresh_from_db()
        self.assertEqual(op1.good_qty, Decimal('0.0000'))
        self.assertEqual(op1.transferred_qty, Decimal('0.0000'))

    def test_cannot_report_over_wip(self):
        wo = self._released_wo('3')
        op1 = WorkOrderOp.objects.filter(work_order=wo).order_by('seq').first()
        with self.assertRaises(BusinessException):
            report_work_order_op(wo, str(op1.id), good_qty=4)

    def test_skip_outsource_op(self):
        wo = self._released_wo('2')
        op3 = WorkOrderOp.objects.filter(work_order=wo, seq=30).first()
        skip_work_order_op(wo, str(op3.id), remark='外协跳过')
        op3.refresh_from_db()
        self.assertEqual(op3.status, 'skipped')
