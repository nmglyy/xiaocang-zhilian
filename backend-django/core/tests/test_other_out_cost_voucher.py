# -*- coding: utf-8 -*-
"""F-13：领料出库按项目归集材料成本，并生成带 aux_project 的成本凭证。"""
from datetime import date
from decimal import Decimal

from django.test import RequestFactory

from core.erp.common_schema import StatusUpdateSchema
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.ledger_model import Voucher, VoucherEntry
from core.erp.stock_operation_api import update_other_out_status
from core.erp.stock_operation_model import OtherOut, OtherOutItem
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User
from core.erp.base_model import Warehouse
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountingProject


class OtherOutCostVoucherTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='other_out_tester', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-F13', name='领料仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.goods = Goods.objects.create(number='G-F13', name='领料商品', unit=cls.unit)
        cls.inventory = Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.goods,
            initial_quantity=10,
            total_quantity=10,
            has_stock=True,
            unit_cost=Decimal('20.0000'),
        )
        # S110：成本凭证 aux_project_id 需要真实核算项目
        cls.book = ensure_default_book()
        cls.project = AccountingProject.objects.create(
            book=cls.book, code='P-F13', name='研发项目A', is_enabled=True
        )

    def _request(self):
        request = RequestFactory().post('/')
        request.auth = self.user
        return request

    _NO_PROJECT = object()

    def _create_out(self, *, number: str, out_type: str = 'material',
                    project_id: str | object | None = _NO_PROJECT):
        # 默认挂真实核算项目（S110：假 ID 会被辅助维度校验整单拦截）；
        # 显式传 None 表示无项目
        if project_id is self._NO_PROJECT:
            project_id = str(self.project.id)
        other_out = OtherOut.objects.create(
            number=number,
            type=out_type,
            sys_creator=self.user,
            warehouse=self.warehouse,
            out_date=date(2026, 3, 24),
            total_quantity=2,
            status='pending',
            project_id=project_id,
            project_name='研发项目A' if project_id else None,
        )
        OtherOutItem.objects.create(
            other_out=other_out,
            goods=self.goods,
            unit=self.unit,
            quantity=2,
            price=Decimal('10.00'),
            amount=Decimal('20.00'),
        )
        return other_out

    def test_material_out_posts_cost_voucher_with_project(self):
        other_out = self._create_out(number='OUT-F13-001')

        update_other_out_status(self._request(), other_out.id, StatusUpdateSchema(status='approved'))

        other_out.refresh_from_db()
        item = other_out.items.first()
        self.assertEqual(item.cost_price, Decimal('20.0000'))

        voucher = Voucher.objects.filter(source_type='other_out', source_id=str(other_out.id)).first()
        self.assertIsNotNone(voucher)
        self.assertEqual(voucher.status, 'posted')

        entries = list(VoucherEntry.objects.filter(voucher=voucher))
        self.assertEqual(len(entries), 2)

        debit = next(e for e in entries if e.debit_amount > 0)
        credit = next(e for e in entries if e.credit_amount > 0)
        self.assertIn(debit.subject.code, {'4001', '5401'})
        self.assertEqual(debit.debit_amount, Decimal('40.00'))
        self.assertEqual(str(debit.aux_project_id), str(self.project.id))
        self.assertEqual(credit.subject.code, '1405')
        self.assertEqual(credit.credit_amount, Decimal('40.00'))
        self.assertEqual(credit.aux_inventory_id, str(self.goods.id))

    def test_non_material_out_posts_no_voucher(self):
        other_out = self._create_out(number='OUT-F13-002', out_type='shortage', project_id=None)

        update_other_out_status(self._request(), other_out.id, StatusUpdateSchema(status='approved'))

        self.assertFalse(
            Voucher.objects.filter(source_type='other_out', source_id=str(other_out.id)).exists(),
            '盘亏等其他出库不属于项目材料成本，不应生成成本凭证',
        )

    def test_cancel_voids_cost_voucher(self):
        other_out = self._create_out(number='OUT-F13-003')
        update_other_out_status(self._request(), other_out.id, StatusUpdateSchema(status='approved'))
        voucher = Voucher.objects.get(source_type='other_out', source_id=str(other_out.id))

        update_other_out_status(
            self._request(), other_out.id, StatusUpdateSchema(status='cancelled', reason='测试作废')
        )

        voucher.refresh_from_db()
        self.assertNotEqual(voucher.status, 'posted')
