# -*- coding: utf-8 -*-
"""S81：快递100 / 通用 HTTP adapter + 批量同步。"""
from datetime import date
from unittest.mock import MagicMock, patch

from core.erp.base_model import Client, Warehouse
from core.erp.carrier_adapter import (
    HttpCarrierAdapter,
    Kuaidi100CarrierAdapter,
    resolve_carrier_code,
)
from core.erp.sales_model import SalesOut
from core.erp.shipment_model import Shipment, ShipmentTrace
from core.erp.shipment_service import create_shipment, sync_open_shipments, sync_traces_from_carrier
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class OmsCarrierS81TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='oms_s81_user', password='secret')
        cls.client_obj = Client.objects.create(number='S81-C', name='S81客户')
        cls.warehouse = Warehouse.objects.create(number='S81-W', name='S81仓')
        cls.out = SalesOut.objects.create(
            number='S81-OUT',
            client=cls.client_obj,
            warehouse=cls.warehouse,
            out_date=date(2026, 11, 15),
            status='approved',
            sys_creator=cls.user,
        )

    def test_resolve_carrier_code(self):
        self.assertEqual(resolve_carrier_code('顺丰'), 'shunfeng')
        self.assertEqual(resolve_carrier_code('SF'), 'shunfeng')
        self.assertEqual(resolve_carrier_code('zhongtong'), 'zhongtong')

    def test_kuaidi100_parse_and_delivered(self):
        adapter = Kuaidi100CarrierAdapter('cust', 'key')
        payload = {
            'status': '200',
            'state': '3',
            'ischeck': '1',
            'data': [
                {
                    'ftime': '2026-11-15 18:00:00',
                    'context': '快件已签收，签收人：门卫',
                },
                {
                    'ftime': '2026-11-15 10:00:00',
                    'context': '快件已发往下一站',
                },
                {
                    'ftime': '2026-11-14 20:00:00',
                    'context': '【上海】已揽收',
                },
            ],
        }
        with patch('core.erp.carrier_adapter.requests.post') as post:
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.json.return_value = payload
            post.return_value = resp
            nodes = adapter.fetch_traces(carrier='圆通', tracking_no='YT123')
        self.assertGreaterEqual(len(nodes), 3)
        self.assertEqual(nodes[0].node, '揽收')
        self.assertEqual(nodes[-1].node, '签收')
        # 时间升序
        self.assertLessEqual(nodes[0].happened_at, nodes[-1].happened_at)

    def test_http_adapter_maps_traces(self):
        adapter = HttpCarrierAdapter('https://example.test/track', 'tok')
        with patch('core.erp.carrier_adapter.requests.post') as post:
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            resp.json.return_value = {
                'traces': [
                    {
                        'happened_at': '2026-11-15T12:00:00',
                        'node': '揽收',
                        'detail': '已取件',
                    }
                ]
            }
            post.return_value = resp
            nodes = adapter.fetch_traces(carrier='顺丰', tracking_no='SF1')
        self.assertEqual(len(nodes), 1)
        self.assertEqual(nodes[0].node, '揽收')
        args, kwargs = post.call_args
        self.assertEqual(kwargs['json']['carrier_code'], 'shunfeng')

    def test_sync_open_shipments_partial(self):
        s1 = create_shipment(
            str(self.out.id),
            carrier='顺丰',
            tracking_no='S81-T1',
            ship_date=date(2026, 11, 15),
            operator=self.user,
        )
        s2 = create_shipment(
            str(self.out.id),
            carrier='圆通',
            tracking_no='S81-T2',
            ship_date=date(2026, 11, 15),
            operator=self.user,
        )

        class Flaky:
            def fetch_traces(self, *, carrier, tracking_no):
                from core.erp.carrier_adapter import CarrierTraceNode
                from django.utils import timezone

                if tracking_no == 'S81-T2':
                    raise RuntimeError('timeout')
                return [
                    CarrierTraceNode(
                        happened_at=timezone.now(),
                        node='在途',
                        detail='ok',
                    )
                ]

        result = sync_open_shipments(limit=10, adapter=Flaky(), operator=self.user)
        self.assertEqual(result['synced'], 1)
        self.assertEqual(result['failed'], 1)
        self.assertGreaterEqual(result['created_total'], 1)
        self.assertTrue(
            ShipmentTrace.objects.filter(shipment_id=s1.id, detail='ok').exists()
        )
        # 失败单不写入
        self.assertFalse(
            ShipmentTrace.objects.filter(shipment_id=s2.id, detail='ok').exists()
        )

    def test_kuaidi100_missing_creds_surfaces_error(self):
        shipment = create_shipment(
            str(self.out.id),
            carrier='顺丰',
            tracking_no='S81-NOCFG',
            ship_date=date(2026, 11, 15),
            operator=self.user,
        )
        from common.business_exceptions import BusinessException

        with self.assertRaises(BusinessException):
            sync_traces_from_carrier(
                str(shipment.id),
                operator=self.user,
                adapter=Kuaidi100CarrierAdapter('', ''),
            )
