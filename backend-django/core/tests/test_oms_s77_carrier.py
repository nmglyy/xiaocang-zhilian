# -*- coding: utf-8 -*-
"""S77 承运商轨迹同步（mock adapter）。"""
from datetime import date

from core.erp.base_model import Client, Warehouse
from core.erp.carrier_adapter import MockCarrierAdapter
from core.erp.sales_model import SalesOut
from core.erp.shipment_model import Shipment, ShipmentTrace
from core.erp.shipment_service import create_shipment, sync_traces_from_carrier
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class OmsCarrierS77TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='oms_s77_user', password='secret')
        cls.client_obj = Client.objects.create(number='S77-C', name='S77客户')
        cls.warehouse = Warehouse.objects.create(number='S77-W', name='S77仓')
        cls.out = SalesOut.objects.create(
            number='S77-OUT',
            client=cls.client_obj,
            warehouse=cls.warehouse,
            out_date=date(2026, 11, 15),
            status='approved',
            sys_creator=cls.user,
        )

    def test_sync_mock_traces_idempotent(self):
        # sum(ord) % 3 == 0 → mock 含「签收」节点
        tracking = 'AAA'  # 65*3=195 % 3 == 0
        shipment = create_shipment(
            str(self.out.id),
            carrier='顺丰',
            tracking_no=tracking,
            ship_date=date(2026, 11, 15),
            operator=self.user,
        )
        before = ShipmentTrace.objects.filter(shipment=shipment, is_deleted=False).count()
        r1 = sync_traces_from_carrier(
            str(shipment.id), operator=self.user, adapter=MockCarrierAdapter()
        )
        mid = ShipmentTrace.objects.filter(shipment=shipment, is_deleted=False).count()
        self.assertGreater(r1['created'], 0)
        self.assertGreater(mid, before)
        r2 = sync_traces_from_carrier(
            str(shipment.id), operator=self.user, adapter=MockCarrierAdapter()
        )
        self.assertEqual(r2['created'], 0)
        shipment.refresh_from_db()
        self.assertEqual(shipment.status, 'delivered')
