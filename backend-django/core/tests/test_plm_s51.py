# -*- coding: utf-8 -*-
"""S51：待办中心 ECN 明细的「处理人列 + 抽屉内指派」。

验收口径：
- 明细行带处理人（没有这一列，用户无从判断该不该改派、改派给谁）；
- 清空处理人是显式动作：空串 = 清空退回未指派，None = 不动处理人——
  旧实现 `data.handler or 当前用户` 会把想清空的请求悄悄变成指派给自己；
- 「完成」语义不变：不传 handler 时由 API 层补当前操作人。
"""
from core.erp.base_model import Warehouse
from core.erp.ecn_exec_service import update_ecn_exec_item
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.todo_center_service import todo_detail
from core.tests.tenant_test_base import TenantTestBase


class TodoEcnAssignS51TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S51件')
        cls.goods = Goods.objects.create(
            number='S51-G', name='S51商品', unit=cls.unit
        )
        cls.wh = Warehouse.objects.create(number='S51-W', name='S51仓')

    def setUp(self):
        EcnExecItem.objects.all().delete()
        EcnOrder.objects.all().delete()

    def _ecn_with_item(self, number, handler=None, title='改工单'):
        ecn = EcnOrder.objects.create(
            number=number, stage='ecn', product=self.goods, status='posted', reason='S51'
        )
        EcnExecItem.objects.create(
            ecn=ecn, category='manual', title=title, status='pending', handler=handler
        )
        return ecn

    # ---------- 明细处理人列 ----------

    def test_detail_has_handler_column_unassigned(self):
        self._ecn_with_item('S51-E1')
        data = todo_detail('ecn_pending')
        self.assertEqual(data['columns'][-1], '处理人')
        self.assertEqual(data['rows'][0]['cells'][-1], '未指派')

    def test_detail_shows_handler(self):
        self._ecn_with_item('S51-E2', handler='s51_alice')
        data = todo_detail('ecn_pending')
        self.assertEqual(data['rows'][0]['cells'][-1], 's51_alice')

    def test_detail_handler_column_regression_with_scope(self):
        """S46 的个人视角过滤在新列下仍然生效。"""
        self._ecn_with_item('S51-E3', handler='s51_alice')
        self._ecn_with_item('S51-E4', handler='s51_bob')

        mine = todo_detail('ecn_pending', handler='s51_alice')
        self.assertEqual(mine['total'], 1)
        self.assertEqual(mine['rows'][0]['cells'][-1], 's51_alice')

    # ---------- 更新语义 ----------

    def test_clear_handler_with_empty_string(self):
        ecn = self._ecn_with_item('S51-E5', handler='s51_alice')
        item = EcnExecItem.objects.get(ecn=ecn)
        update_ecn_exec_item(item, handler='')
        self.assertIsNone(EcnExecItem.objects.get(id=item.id).handler)

    def test_none_keeps_handler(self):
        """None = 不修改：只改备注时不能顺手把处理人抹掉。"""
        ecn = self._ecn_with_item('S51-E6', handler='s51_alice')
        item = EcnExecItem.objects.get(ecn=ecn)
        update_ecn_exec_item(item, remark='only remark')
        self.assertEqual(EcnExecItem.objects.get(id=item.id).handler, 's51_alice')

    def test_assign_without_status(self):
        ecn = self._ecn_with_item('S51-E7')
        item = EcnExecItem.objects.get(ecn=ecn)
        update_ecn_exec_item(item, handler='s51_bob')
        after = EcnExecItem.objects.get(id=item.id)
        self.assertEqual(after.handler, 's51_bob')
        # 指派不改状态
        self.assertEqual(after.status, 'pending')

    def test_complete_records_handler_and_time(self):
        ecn = self._ecn_with_item('S51-E8', handler='s51_alice')
        item = EcnExecItem.objects.get(ecn=ecn)
        update_ecn_exec_item(item, status='done', handler='s51_alice')
        after = EcnExecItem.objects.get(id=item.id)
        self.assertEqual(after.status, 'done')
        self.assertIsNotNone(after.done_at)
        self.assertEqual(after.handler, 's51_alice')
