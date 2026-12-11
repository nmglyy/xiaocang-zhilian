# -*- coding: utf-8 -*-
"""S43：应收应付逾期预警（聚合 + 推送 + 预览）。

验收口径：
- 只把 age_days 超过阈值的**出库/入库单**算逾期；期初无发生日期不纳入（否则永久告警）；
- 按客商聚合，金额与最大账龄正确；
- 应收/应付同一套口径；
- dry_run 只出文案不发消息；无逾期时不产生通知记录；
- 收件人从菜单授权反查，取不到回退超管。
"""
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace

from core.erp.arap_overdue_notify_service import (
    build_message,
    notify_finance_overdue,
    overdue_partners,
    overdue_summary,
    resolve_finance_recipients,
)
from core.erp.base_model import Client, Supplier, Warehouse
from core.erp.purchase_model import PurchaseIn
from core.erp.sales_model import SalesOut
from core.menu.menu_model import Menu
from core.role.role_model import Role
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User

TODAY = date.today()


class ArapOverdueNotifyS43TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.warehouse = Warehouse.objects.create(number='S43-W', name='S43仓')
        # 注意不能叫 self.client：TenantTestBase 继承 TestCase，client 是 Django 测试客户端
        cls.erp_client = Client.objects.create(number='S43-C', name='S43客户')
        cls.erp_client2 = Client.objects.create(number='S43-C2', name='S43客户二')
        cls.supplier = Supplier.objects.create(number='S43-S', name='S43供应商')

    def setUp(self):
        SalesOut.objects.all().delete()
        PurchaseIn.objects.all().delete()

    def _out(self, number, days_ago, amount, client=None, received='0'):
        return SalesOut.objects.create(
            number=number,
            client=client or self.erp_client,
            warehouse=self.warehouse,
            out_date=TODAY - timedelta(days=days_ago),
            total_amount=Decimal(str(amount)),
            received_amount=Decimal(str(received)),
            status='approved',
        )

    def _in(self, number, days_ago, amount, paid='0'):
        return PurchaseIn.objects.create(
            number=number,
            supplier=self.supplier,
            warehouse=self.warehouse,
            in_date=TODAY - timedelta(days=days_ago),
            total_amount=Decimal(str(amount)),
            paid_amount=Decimal(str(paid)),
            status='approved',
        )

    # ---------- 聚合 ----------

    def test_aggregates_by_customer(self):
        self._out('SO-1', 40, '100')
        self._out('SO-2', 100, '200')
        self._out('SO-3', 5, '300')  # 未逾期

        data = overdue_partners('receivable', days=30)
        self.assertEqual(data['partner_count'], 1)
        self.assertEqual(data['document_count'], 2)
        self.assertEqual(Decimal(data['amount']), Decimal('300'))
        self.assertEqual(data['max_age'], 100)
        self.assertEqual(len(data['items']), 1)
        self.assertEqual(Decimal(data['items'][0]['amount']), Decimal('300'))

    def test_threshold_filters_documents(self):
        self._out('SO-1', 40, '100')
        self._out('SO-2', 100, '200')

        self.assertEqual(overdue_partners('receivable', days=90)['document_count'], 1)
        self.assertEqual(overdue_partners('receivable', days=30)['document_count'], 2)
        self.assertEqual(overdue_partners('receivable', days=200)['document_count'], 0)

    def test_opening_balance_excluded(self):
        """期初没有发生日期，无法判逾期，必须排除。"""
        self.erp_client.initial_arrears_amount = Decimal('1000')
        self.erp_client.save(update_fields=['initial_arrears_amount'])
        self._out('SO-1', 40, '100')

        data = overdue_partners('receivable', days=30)
        self.assertEqual(Decimal(data['amount']), Decimal('100'))

    def test_partially_received_uses_open_amount(self):
        self._out('SO-1', 60, '500', received='200')
        data = overdue_partners('receivable', days=30)
        self.assertEqual(Decimal(data['amount']), Decimal('300'))

    def test_payable_same_shape(self):
        self._in('PI-1', 80, '700', paid='100')
        data = overdue_partners('payable', days=30)
        self.assertEqual(data['partner_count'], 1)
        self.assertEqual(Decimal(data['amount']), Decimal('600'))
        self.assertEqual(data['max_age'], 80)

    def test_multi_customer_sorted_by_age(self):
        self._out('SO-1', 45, '100')
        self._out('SO-2', 200, '50', client=self.erp_client2)

        items = overdue_summary(days=30)['receivable']['items']
        self.assertEqual([i['partner_name'] for i in items], ['S43客户二', 'S43客户'])
        self.assertEqual(items[0]['max_age'], 200)

    # ---------- 文案 ----------

    def test_message_contains_amount_and_top(self):
        self._out('SO-1', 60, '1000')
        self._in('PI-1', 45, '500')
        summary = overdue_summary(days=30)
        title, content = build_message(summary)

        self.assertIn('应收 1 家', title)
        self.assertIn('应付 1 家', title)
        self.assertIn('1000', content)
        self.assertIn('S43客户', content)
        self.assertIn('S43供应商', content)

    # ---------- 推送 ----------

    def test_no_overdue_skips(self):
        result = notify_finance_overdue(days=30)
        self.assertTrue(result['success'])
        self.assertEqual(result['skipped'], 'no_overdue')

    def test_dry_run_does_not_send(self):
        from core.crm.crm_model import CrmNotifyLog

        self._out('SO-1', 60, '1000')
        before = CrmNotifyLog.objects.count()
        result = notify_finance_overdue(days=30, recipient_ids=['u-1'], dry_run=True)

        self.assertTrue(result['dry_run'])
        self.assertEqual(result['recipient_count'], 1)
        self.assertTrue(result['content'])
        self.assertEqual(CrmNotifyLog.objects.count(), before)

    def test_recipients_from_menu_auth(self):
        menu = Menu.objects.create(
            name='账龄分析',
            title='账龄分析',
            authCode='ErpAging',
            path='/erp/report/aging',
        )
        role = Role.objects.create(name='财务角色', code='s43_finance', status=True)
        role.menu.add(menu)
        user = User.objects.create(username='s43_fin', password='secret', is_superuser=False)
        user.core_roles.add(role)

        ids = resolve_finance_recipients()
        self.assertIn(str(user.id), ids)

    def test_recipients_fallback_to_superuser(self):
        admin = User.objects.create(username='s43_admin', password='secret', is_superuser=True)
        ids = resolve_finance_recipients(menu_codes=('MenuNotExists',))
        self.assertIn(str(admin.id), ids)

    def test_notify_creates_log_once_per_day(self):
        """同一收件人 24h 内第二次会被策略限流，不重复打扰。"""
        from core.crm.crm_model import CrmNotifyLog

        user = User.objects.create(username='s43_recv', password='secret')
        self._out('SO-1', 60, '1000')

        first = notify_finance_overdue(days=30, recipient_ids=[str(user.id)])
        self.assertTrue(first['success'])
        count_after_first = CrmNotifyLog.objects.filter(
            intent='finance_arap_overdue', recipient_id=str(user.id)
        ).count()
        self.assertGreaterEqual(count_after_first, 1)

        notify_finance_overdue(days=30, recipient_ids=[str(user.id)])
        logs = CrmNotifyLog.objects.filter(
            intent='finance_arap_overdue', recipient_id=str(user.id)
        )
        # 第二次命中限流：只有一条成功记录，新增的是 rate_limited
        self.assertEqual(logs.filter(success=True).count(), 1)
