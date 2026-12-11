# -*- coding: utf-8 -*-
"""S61：待办直达契约铺开到预警中心 / 账龄 / ECN 执行看板。

沿用 S60 的链接契约（tab/type 与页面内部状态同键、参数白名单、
路径部分即授权路径），把剩下三组「点进来还要自己点三次」的入口补齐：
- 库存预警 → warning-center `?type=<key>`（type 与页面卡片同键）；
- 应收/应付逾期 → aging `?tab=receivable|payable`（与页面 activeTab 同值）；
- ECN 未收尾/超期 → ecn-exec `?only_pending=1&stale_days=<N>`
  （超期天数跟统计口径走：待办说「14 天+」，落地筛选也是 14 天+）。
"""
from urllib.parse import parse_qs, urlparse

from core.erp.todo_center_service import (
    _finance_items,
    _inventory_items,
    _plm_items,
)
from core.tests.tenant_test_base import TenantTestBase

WARNING_KEYS = ('shortage', 'overstock', 'expiring', 'stale')


def _query(link: str) -> dict:
    return {k: v[0] for k, v in parse_qs(urlparse(link).query).items()}


def _path(link: str) -> str:
    return urlparse(link).path


class TodoLinkS61TestCase(TenantTestBase):
    # ---------- 预警中心 ----------

    def test_warning_links_carry_type(self):
        items = {x['key']: x for x in _inventory_items()}
        for key in WARNING_KEYS:
            link = items[key]['link']
            self.assertEqual(_path(link), '/erp/report/warning-center', msg=link)
            self.assertEqual(_query(link), {'type': key}, msg=link)

    # ---------- 账龄 ----------

    def test_aging_links_carry_tab(self):
        items = {x['key']: x for x in _finance_items(30)}
        self.assertEqual(
            _query(items['ar_overdue']['link']), {'tab': 'receivable'}
        )
        self.assertEqual(
            _query(items['ap_overdue']['link']), {'tab': 'payable'}
        )
        # 路径即授权路径
        for key in ('ar_overdue', 'ap_overdue'):
            self.assertEqual(
                _path(items[key]['link']), '/erp/report/aging', msg=key
            )

    # ---------- ECN 执行看板 ----------

    def test_ecn_pending_link(self):
        item = next(x for x in _plm_items(7) if x['key'] == 'ecn_pending')
        self.assertEqual(_path(item['link']), '/plm/ecn-exec')
        self.assertEqual(_query(item['link']), {'only_pending': '1'})

    def test_ecn_stale_link_tracks_stale_days(self):
        """待办说「14 天+」，链接里的筛选也必须是 14——口径跟统计走。"""
        item = next(x for x in _plm_items(14) if x['key'] == 'ecn_stale')
        self.assertEqual(
            _query(item['link']), {'only_pending': '1', 'stale_days': '14'}
        )

    # ---------- 契约整体 ----------

    def test_all_links_are_path_only_authorized(self):
        """带参不能破坏授权：链接路径必须与 seed 里的菜单页面路径一致。"""
        allowed = {
            '/erp/report/warning-center',
            '/erp/report/aging',
            '/plm/ecn-exec',
            # negative_stock 的直达归 S60 契约管（见 test_todo_s60）
            '/erp/warehouse/location-reconcile',
        }
        links = [x['link'] for x in _inventory_items()]
        links += [x['link'] for x in _finance_items(30)]
        links += [x['link'] for x in _plm_items(7)]
        for link in links:
            self.assertIn(_path(link), allowed, msg=link)
