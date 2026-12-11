# -*- coding: utf-8 -*-
"""S14：设备台账 / OEE / MES 幂等上报。"""
from datetime import date
from decimal import Decimal

from django.test import override_settings

from common.business_exceptions import BusinessException
from core.erp.equipment_model import EquipmentEvent
from core.erp.equipment_service import (
    calc_oee,
    create_equipment,
    mes_ingest,
    record_equipment_event,
    update_equipment_status,
)
from core.erp.routing_model import WorkCenter
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class EquipmentS14TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='eq_s14', password='secret')
        cls.wc = WorkCenter.objects.create(
            number='WC-EQ', name='装配中心', daily_capacity=8, shift_count=1, efficiency=100
        )
        cls.eq = create_equipment(
            number='EQ-S14-1',
            name='贴片机',
            work_center_id=str(cls.wc.id),
            rated_speed=Decimal('100'),
            user=cls.user,
        )

    def test_status_and_oee(self):
        update_equipment_status(self.eq, 'running')
        self.eq.refresh_from_db()
        self.assertEqual(self.eq.status, 'running')

        record_equipment_event(
            equipment=self.eq,
            event_type='output',
            good_qty=Decimal('80'),
            scrap_qty=Decimal('20'),
            run_minutes=Decimal('60'),
            down_minutes=Decimal('0'),
            planned_minutes=Decimal('60'),
        )
        oee = calc_oee(self.eq, start=date.today(), end=date.today())
        self.assertFalse(oee['incomplete'])
        self.assertEqual(oee['availability'], Decimal('1.0000'))
        self.assertEqual(oee['quality'], Decimal('0.8000'))
        # performance = 100 / (1h * 100) = 1
        self.assertEqual(oee['performance'], Decimal('1.0000'))
        self.assertEqual(oee['oee'], Decimal('0.8000'))

    def test_oee_marks_missing_rated_speed(self):
        eq2 = create_equipment(name='无额定', rated_speed=0, user=self.user)
        record_equipment_event(
            equipment=eq2,
            good_qty=10,
            run_minutes=30,
            planned_minutes=30,
        )
        oee = calc_oee(eq2)
        self.assertTrue(oee['incomplete'])
        self.assertIn('rated_speed_missing', oee['incomplete_reasons'])
        self.assertIsNone(oee['oee'])

    @override_settings(MES_API_TOKEN='test-mes-token')
    def test_mes_ingest_idempotent(self):
        key = 'mes-key-0001-abcd'
        e1 = mes_ingest(
            equipment_number='EQ-S14-1',
            good_qty=5,
            run_minutes=10,
            planned_minutes=10,
            idempotency_key=key,
        )
        e2 = mes_ingest(
            equipment_number='EQ-S14-1',
            good_qty=99,
            run_minutes=99,
            planned_minutes=99,
            idempotency_key=key,
        )
        self.assertEqual(str(e1.id), str(e2.id))
        self.assertEqual(EquipmentEvent.objects.filter(idempotency_key=key).count(), 1)
        self.assertEqual(e2.good_qty, Decimal('5.0000'))

        with self.assertRaises(BusinessException):
            mes_ingest(
                equipment_number='NO-SUCH',
                idempotency_key='mes-key-0002-xxxx',
                good_qty=1,
            )
