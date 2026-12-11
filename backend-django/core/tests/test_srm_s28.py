# -*- coding: utf-8 -*-
"""S28 RFQ 询比价：多供应商报价 → 加权比价 → 转采购订单；关单后禁报价。

域路线图 erp-domain-roadmap-2026-11.md §4.3 验收口径：
一张 RFQ 三个供应商报价，比价按加权分排序，一键转采购订单（每供应商一张）。
"""
from datetime import date
from decimal import Decimal

from django.test import override_settings

from common.business_exceptions import BusinessException
from core.erp.base_model import Supplier, Warehouse
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.purchase_model import PurchaseOrder
from core.erp.rfq_model import RfqOrder, RfqQuoteLine
from core.erp.rfq_service import (
    close_rfq,
    compare_quotes,
    convert_to_purchase_orders,
    create_rfq,
    record_quote,
    send_rfq,
    void_rfq,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class RfqS28TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='rfq_s28_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='S28-WH', name='S28仓')
        cls.unit = GoodsUnit.objects.create(name='S28件')
        cls.goods = Goods.objects.create(
            number='S28-G', name='S28物料', unit=cls.unit, can_purchase=True
        )
        cls.supp_a = Supplier.objects.create(number='S28-SA', name='A供应商', grade='A', is_active=True)
        cls.supp_b = Supplier.objects.create(number='S28-SB', name='B供应商', grade='B', is_active=True)
        cls.supp_c = Supplier.objects.create(number='S28-SC', name='C供应商', grade='C', is_active=True)

    def _make_rfq(self) -> RfqOrder:
        rfq = create_rfq(
            name='S28 比价',
            lines=[{'goods_id': str(self.goods.id), 'unit_id': str(self.unit.id), 'quantity': 100}],
            operator=self.user,
        )
        return send_rfq(rfq.id, operator=self.user)

    def _quote_all(self, rfq):
        line = rfq.lines.first()
        record_quote(
            rfq.id, line_id=line.id, supplier_id=self.supp_a.id,
            price=Decimal('10.00'), lead_time_days=7, operator=self.user,
        )
        record_quote(
            rfq.id, line_id=line.id, supplier_id=self.supp_b.id,
            price=Decimal('9.00'), lead_time_days=10, operator=self.user,
        )
        record_quote(
            rfq.id, line_id=line.id, supplier_id=self.supp_c.id,
            price=Decimal('9.00'), lead_time_days=30, operator=self.user,
        )
        rfq.refresh_from_db()
        return rfq.lines.first()

    # ---------- 状态机与报价 ----------

    def test_quote_requires_sent_status(self):
        rfq = create_rfq(
            lines=[{'goods_id': str(self.goods.id), 'unit_id': str(self.unit.id), 'quantity': 1}],
            operator=self.user,
        )
        line = rfq.lines.first()
        with self.assertRaises(BusinessException) as ctx:
            record_quote(
                rfq.id, line_id=line.id, supplier_id=self.supp_a.id,
                price=Decimal('10'), operator=self.user,
            )
        self.assertIn('状态', str(ctx.exception))

    def test_quote_upsert_same_supplier(self):
        rfq = self._make_rfq()
        line = rfq.lines.first()
        record_quote(
            rfq.id, line_id=line.id, supplier_id=self.supp_a.id,
            price=Decimal('10'), operator=self.user,
        )
        record_quote(
            rfq.id, line_id=line.id, supplier_id=self.supp_a.id,
            price=Decimal('8'), operator=self.user,
        )
        self.assertEqual(
            RfqQuoteLine.objects.filter(line=line, supplier=self.supp_a, is_deleted=False).count(),
            1,
        )
        rfq.refresh_from_db()
        self.assertEqual(rfq.status, 'quoted')

    def test_blacklist_supplier_cannot_quote(self):
        rfq = self._make_rfq()
        self.supp_a.coop_status = 'blacklist'
        self.supp_a.save(update_fields=['coop_status'])
        line = rfq.lines.first()
        with self.assertRaises(BusinessException) as ctx:
            record_quote(
                rfq.id, line_id=line.id, supplier_id=self.supp_a.id,
                price=Decimal('10'), operator=self.user,
            )
        self.assertIn('黑名单', str(ctx.exception))
        self.supp_a.coop_status = 'normal'
        self.supp_a.save(update_fields=['coop_status'])

    # ---------- 比价 ----------

    def test_compare_quotes_weighted_ranking(self):
        rfq = self._make_rfq()
        line = self._quote_all(rfq)
        result = compare_quotes(rfq.id)
        rows = result['lines'][0]['quotes']
        # 加权分实算：A = 0.6*90 + 0.2*100 + 0.2*100 = 94；
        # B = 0.6*100 + 0.2*70 + 0.2*80 = 90；C = 0.6*100 + 0.2*23.3 + 0.2*60 ≈ 76.7
        # A 级+最短交期价格略高者第一，交期最差的 C 垫底
        names = [r['supplier_name'] for r in rows]
        self.assertEqual(names, ['A供应商', 'B供应商', 'C供应商'], str(rows))
        self.assertGreater(rows[0]['score'], rows[1]['score'])
        self.assertGreater(rows[1]['score'], rows[2]['score'])

    # ---------- 转采购订单 ----------

    def test_convert_creates_po_per_supplier(self):
        rfq = self._make_rfq()
        line = self._quote_all(rfq)
        result = convert_to_purchase_orders(
            rfq.id,
            [{'line_id': str(line.id), 'supplier_id': str(self.supp_b.id)}],
            warehouse_id=str(self.warehouse.id),
            operator=self.user,
        )
        self.assertEqual(len(result['po_numbers']), 1)
        po = PurchaseOrder.objects.get(number=result['po_numbers'][0])
        self.assertEqual(str(po.supplier_id), str(self.supp_b.id))
        item = po.items.first()
        self.assertEqual(item.price, Decimal('9.00'))
        self.assertEqual(item.quantity, Decimal('100'))
        rfq.refresh_from_db()
        self.assertEqual(rfq.status, 'closed')
        self.assertIn(po.number, rfq.converted_po_number)

    def test_convert_after_closed_rejected(self):
        rfq = self._make_rfq()
        line = self._quote_all(rfq)
        close_rfq(rfq.id, operator=self.user)
        with self.assertRaises(BusinessException):
            convert_to_purchase_orders(
                rfq.id,
                [{'line_id': str(line.id), 'supplier_id': str(self.supp_b.id)}],
                warehouse_id=str(self.warehouse.id),
                operator=self.user,
            )

    def test_quote_rejected_after_closed(self):
        rfq = self._make_rfq()
        line = rfq.lines.first()
        close_rfq(rfq.id, operator=self.user)
        with self.assertRaises(BusinessException) as ctx:
            record_quote(
                rfq.id, line_id=line.id, supplier_id=self.supp_a.id,
                price=Decimal('10'), operator=self.user,
            )
        self.assertIn('状态', str(ctx.exception))

    def test_void_rejects_quote_and_close(self):
        rfq = self._make_rfq()
        void_rfq(rfq.id, operator=self.user)
        line = rfq.lines.first()
        with self.assertRaises(BusinessException):
            record_quote(
                rfq.id, line_id=line.id, supplier_id=self.supp_a.id,
                price=Decimal('10'), operator=self.user,
            )
        with self.assertRaises(BusinessException):
            close_rfq(rfq.id, operator=self.user)
