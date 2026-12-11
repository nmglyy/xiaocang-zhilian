# -*- coding: utf-8 -*-
"""S79：待办中心就地办理加深 — 超领批准/驳回动作声明 + 波次推审核动作声明。

真正改状态仍走既有 over_issue / wave_pick 服务；本文件只锁契约：
抽屉 actions 白名单正确，避免前端按钮与后端声明漂移。
"""
from core.erp.todo_center_service import DETAIL_ACTIONS, todo_detail
from core.tests.tenant_test_base import TenantTestBase


class TodoInlineActionsS79TestCase(TenantTestBase):
    def test_detail_actions_whitelist(self):
        self.assertEqual(DETAIL_ACTIONS['ecn_pending'], ['complete'])
        self.assertEqual(DETAIL_ACTIONS['over_issue_pending'], ['approve', 'reject'])
        self.assertEqual(DETAIL_ACTIONS['wave_pick_pending_push'], ['push_approve'])
        # 库存/账款/待拣仍无就地改数动作
        self.assertEqual(DETAIL_ACTIONS.get('shortage', []), [])
        self.assertNotIn('wave_pick_released', DETAIL_ACTIONS)

    def test_todo_detail_exposes_actions(self):
        self.assertEqual(
            todo_detail('over_issue_pending')['actions'], ['approve', 'reject']
        )
        self.assertEqual(
            todo_detail('wave_pick_pending_push')['actions'], ['push_approve']
        )
        self.assertEqual(todo_detail('wave_pick_released')['actions'], [])
