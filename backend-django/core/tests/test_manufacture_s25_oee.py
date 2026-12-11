# -*- coding: utf-8 -*-
"""S25 OeeRecord 落库。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.erp.equipment_model import Equipment
from core.erp.equipment_service import (
    delete_oee_record,
    list_oee_records,
    upsert_oee_record,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class ManufactureS25OeeTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='oee_s25_tester', password='secret')
        cls.eq = Equipment.objects.create(
            number='EQ-S25-001',
            name='冲压机',
            rated_speed=Decimal('60'),
            is_active=True,
            sys_creator=cls.user,
        )

    def test_upsert_and_oee_product(self):
        rec = upsert_oee_record(
            equipment_id=str(self.eq.id),
            record_date=date(2026, 11, 6),
            availability=Decimal('0.9'),
            performance=Decimal('0.8'),
            quality=Decimal('0.95'),
        )
        self.assertEqual(rec.oee, Decimal('0.6840'))
        self.assertFalse(rec.data_incomplete)
        rows = list_oee_records(equipment_id=str(self.eq.id))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['oee'], Decimal('0.6840'))

        # upsert same day
        rec2 = upsert_oee_record(
            equipment_id=str(self.eq.id),
            record_date=date(2026, 11, 6),
            availability=Decimal('1'),
            performance=Decimal('1'),
            quality=Decimal('1'),
        )
        self.assertEqual(str(rec.id), str(rec2.id))
        self.assertEqual(rec2.oee, Decimal('1.0000'))

    def test_incomplete_when_missing_rate(self):
        rec = upsert_oee_record(
            equipment_id=str(self.eq.id),
            record_date=date(2026, 11, 5),
            availability=Decimal('0.9'),
            performance=None,
            quality=Decimal('1'),
        )
        self.assertTrue(rec.data_incomplete)
        self.assertIsNone(rec.oee)
        rows = list_oee_records(equipment_id=str(self.eq.id), start=date(2026, 11, 5))
        self.assertEqual(rows[0]['incomplete_label'], '数据不足')

    def test_rate_out_of_range(self):
        with self.assertRaises(BusinessException):
            upsert_oee_record(
                equipment_id=str(self.eq.id),
                record_date=date(2026, 11, 4),
                availability=Decimal('1.2'),
                performance=Decimal('1'),
                quality=Decimal('1'),
            )

    def test_delete(self):
        rec = upsert_oee_record(
            equipment_id=str(self.eq.id),
            record_date=date(2026, 11, 3),
            availability=Decimal('1'),
            performance=Decimal('1'),
            quality=Decimal('1'),
        )
        delete_oee_record(str(rec.id))
        self.assertEqual(list_oee_records(equipment_id=str(self.eq.id), start=date(2026, 11, 3)), [])
