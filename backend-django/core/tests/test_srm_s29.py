# -*- coding: utf-8 -*-
"""S29 供应商绩效：准时率 / 来料合格率 / 退货率 → 综合分与建议等级，且单据可追溯。

验收口径（roadmap §4.3）：任一供应商可查「近 3 月准时率/合格率/退货率」三指标，
且能追溯到具体单据。
"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.purchase_model import (
    PurchaseIn,
    PurchaseInItem,
    PurchaseOrder,
    PurchaseReturn,
    PurchaseReturnItem,
)
from core.erp.qc_model import QcOrder
from core.erp.supplier_score_model import SupplierScoreCard
from core.erp.supplier_score_service import (
    compute_supplier_score,
    get_supplier_score,
    month_range,
    refresh_supplier_scores,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class SupplierScoreS29TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='score_s29_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S29件')
        cls.goods = Goods.objects.create(
            number='S29-G', name='S29物料', unit=cls.unit, can_purchase=True
        )
        cls.warehouse = Warehouse.objects.create(number='S29-WH', name='S29仓')
        cls.supplier = Supplier.objects.create(number='S29-S1', name='绩效供应商', is_active=True)

        def po(number, delivery):
            return PurchaseOrder.objects.create(
                number=number,
                supplier=cls.supplier,
                warehouse=cls.warehouse,
                order_date=date(2026, 10, 1),
                delivery_date=delivery,
                status='approved',
            )

        cls.po_1 = po('S29-PO-1', date(2026, 10, 10))
        cls.po_2 = po('S29-PO-2', date(2026, 10, 20))
        cls.po_3 = po('S29-PO-3', None)  # 无交期，不进准时率分母

        # 入库：1 准时、2 迟到、3 无交期
        cls.in_1 = cls._mk_in('S29-IN-1', cls.po_1, date(2026, 10, 9), 100)
        cls.in_2 = cls._mk_in('S29-IN-2', cls.po_2, date(2026, 10, 25), 100)
        cls.in_3 = cls._mk_in('S29-IN-3', cls.po_3, date(2026, 10, 15), 100)

        # IQC：合格 90 / 不良 10 → 90%
        QcOrder.objects.create(
            number='S29-QC-1',
            qc_type='iqc',
            product=cls.goods,
            supplier=cls.supplier,
            status='judged',
            judgment='concession',
            pass_qty=Decimal('90'),
            fail_qty=Decimal('10'),
            judge_date=date(2026, 10, 12),
            purchase_in_id=str(cls.in_1.id),
            purchase_in_number=cls.in_1.number,
        )
        # 退货 20（入库总量 300）→ 6.67%
        ret = PurchaseReturn.objects.create(
            number='S29-RT-1',
            supplier=cls.supplier,
            warehouse=cls.warehouse,
            return_date=date(2026, 10, 26),
            status='approved',
        )
        PurchaseReturnItem.objects.create(
            purchase_return=ret,
            goods=cls.goods,
            unit=cls.unit,
            quantity=Decimal('20'),
            price=Decimal('10'),
            total_amount=Decimal('200'),
        )

    @classmethod
    def _mk_in(cls, number, po, in_date, qty):
        pi = PurchaseIn.objects.create(
            number=number,
            purchase_order=po,
            supplier=cls.supplier,
            warehouse=cls.warehouse,
            in_date=in_date,
            status='approved',
        )
        PurchaseInItem.objects.create(
            purchase_in=pi,
            goods=cls.goods,
            unit=cls.unit,
            quantity=Decimal(qty),
            price=Decimal('10'),
            total_amount=Decimal(qty * 10),
            purchase_order_item=None,
        )
        return pi

    # ---------- 口径 ----------

    def test_three_metrics(self):
        data = compute_supplier_score(self.supplier.id, date(2026, 10, 1), date(2026, 10, 31))
        # 准时率：分母 2（有交期的两张），准时 1 → 50%
        self.assertEqual(data['receipt_count'], 2)
        self.assertEqual(data['on_time_count'], 1)
        self.assertEqual(data['on_time_rate'], Decimal('50.00'))
        # 合格率 90/100
        self.assertEqual(data['qualified_rate'], Decimal('90.00'))
        # 退货率 20/300
        self.assertEqual(data['return_rate'], Decimal('6.67'))
        # 综合分：0.4*50 + 0.4*90 + 0.2*(100-6.67) = 20 + 36 + 18.666 = 74.67
        self.assertEqual(data['score'], Decimal('74.67'))
        self.assertEqual(data['suggested_grade'], 'C')

    def test_detail_traceable_to_documents(self):
        data = compute_supplier_score(self.supplier.id, date(2026, 10, 1), date(2026, 10, 31))
        self.assertEqual([r['number'] for r in data['detail']['late_receipts']], ['S29-IN-2'])
        self.assertEqual(data['detail']['returns'], ['S29-RT-1'])
        # IQC 单是「让步接收」不在 reject/rework/scrap 内，不进不合格清单
        self.assertEqual(data['detail']['reject_iqc'], [])

    def test_no_data_uses_neutral_score(self):
        other = Supplier.objects.create(number='S29-EMPTY', name='无往来供应商', is_active=True)
        data = compute_supplier_score(other.id, date(2026, 10, 1), date(2026, 10, 31))
        self.assertEqual(data['receipt_count'], 0)
        # 三项全中性 60 → 综合 60，否则「没交货」会被扣成 0 而误伤新供应商
        self.assertEqual(data['score'], Decimal('60.00'))

    def test_month_range(self):
        self.assertEqual(
            month_range('2026-10'), (date(2026, 10, 1), date(2026, 10, 31))
        )
        self.assertEqual(month_range('2026-02')[1], date(2026, 2, 28))
        with self.assertRaises(BusinessException):
            month_range('2026/10')

    # ---------- 快照与查询 ----------

    def test_refresh_writes_snapshot_and_query(self):
        result = refresh_supplier_scores(period='2026-10', operator=self.user)
        self.assertEqual(result['refreshed'], 1)
        card = SupplierScoreCard.objects.get(supplier=self.supplier, period_start=date(2026, 10, 1))
        self.assertEqual(card.suggested_grade, 'C')

        detail = get_supplier_score(self.supplier.id, months=3)
        self.assertEqual(len(detail['cards']), 1)
        self.assertEqual(detail['cards'][0]['score'], '74.67')
        self.assertEqual(detail['latest_detail']['late_receipts'][0]['number'], 'S29-IN-2')

    def test_refresh_idempotent(self):
        refresh_supplier_scores(period='2026-10', operator=self.user)
        refresh_supplier_scores(period='2026-10', operator=self.user)
        self.assertEqual(
            SupplierScoreCard.objects.filter(
                supplier=self.supplier, period_start=date(2026, 10, 1)
            ).count(),
            1,
        )

    def test_refresh_skips_supplier_without_activity(self):
        Supplier.objects.create(number='S29-IDLE', name='闲置供应商', is_active=True)
        refresh_supplier_scores(period='2026-10', operator=self.user)
        self.assertFalse(
            SupplierScoreCard.objects.filter(supplier__number='S29-IDLE').exists()
        )
