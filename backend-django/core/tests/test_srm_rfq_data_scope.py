# -*- coding: utf-8 -*-
"""询比价列表依赖 data_scope 资源 rfq_order，未注册会 500。"""
from common.data_scope import RESOURCE_REGISTRY, apply_data_scope, get_resource_spec
from core.erp.rfq_model import RfqOrder
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class RfqDataScopeTestCase(TenantTestBase):
    def test_rfq_order_registered(self):
        self.assertIn('rfq_order', RESOURCE_REGISTRY)
        spec = get_resource_spec('rfq_order')
        self.assertEqual(spec.creator_field, 'sys_creator_id')

    def test_apply_data_scope_superuser_ok(self):
        user = User.objects.create(
            username='rfq_scope_admin', password='x', is_superuser=True
        )
        qs = RfqOrder.objects.filter(is_deleted=False)
        # 超管走 ALL，不碰 Redis；关键是不再因未知 resource KeyError
        scoped = apply_data_scope(qs, user, 'rfq_order')
        list(scoped[:1])
