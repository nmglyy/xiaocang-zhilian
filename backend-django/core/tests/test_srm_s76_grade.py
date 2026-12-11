# -*- coding: utf-8 -*-
"""S76 绩效建议等级回写 Supplier.grade。"""
from datetime import date
from decimal import Decimal

from core.erp.base_model import Supplier
from core.erp.supplier_score_model import SupplierScoreCard
from core.erp.supplier_score_service import apply_suggested_grades
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class SrmS76GradeTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='srm_s76_user', password='secret')
        cls.supplier = Supplier.objects.create(
            number='S76-S1',
            name='S76供应商',
            is_active=True,
            coop_status='normal',
            grade='C',
        )

    def test_apply_suggested_grade(self):
        start = date(2026, 10, 1)
        end = date(2026, 10, 31)
        SupplierScoreCard.objects.create(
            supplier=self.supplier,
            period_start=start,
            period_end=end,
            score=Decimal('92'),
            suggested_grade='A',
            on_time_rate=Decimal('100'),
            qualified_rate=Decimal('100'),
            return_rate=Decimal('0'),
        )
        result = apply_suggested_grades(
            period='2026-10',
            supplier_ids=[str(self.supplier.id)],
            operator=self.user,
        )
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.grade, 'A')
        self.assertEqual(result['applied_count'], 1)
        self.assertEqual(result['applied'][0]['from'], 'C')
        self.assertEqual(result['applied'][0]['to'], 'A')

    def test_skip_blacklist(self):
        self.supplier.coop_status = 'blacklist'
        self.supplier.grade = 'B'
        self.supplier.save(update_fields=['coop_status', 'grade'])
        start = date(2026, 9, 1)
        end = date(2026, 9, 30)
        SupplierScoreCard.objects.create(
            supplier=self.supplier,
            period_start=start,
            period_end=end,
            score=Decimal('95'),
            suggested_grade='A',
            on_time_rate=Decimal('100'),
            qualified_rate=Decimal('100'),
            return_rate=Decimal('0'),
        )
        result = apply_suggested_grades(period='2026-09', operator=self.user)
        self.supplier.refresh_from_db()
        self.assertEqual(self.supplier.grade, 'B')
        self.assertEqual(result['applied_count'], 0)
