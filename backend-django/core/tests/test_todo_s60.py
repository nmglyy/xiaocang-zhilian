# -*- coding: utf-8 -*-
"""S60：待办中心差异行带参直达对账页。

链接契约（与前端 location-reconcile 页面的 `applyRouteQuery` 对齐）：
- `tab` ∈ location/batch/negative/history，对应页签；
- `only_diff=1` 打开「只看差异」；
- 负库存直达 `tab=negative`。

之前 link 只有页面路径：待办说「有 12 处差异」，点进来落在默认页签、
全量列表，还得手动切页签、开「只看差异」——最后一公里留给了人。
"""
from urllib.parse import parse_qs, urlparse

from core.erp.todo_center_service import (
    _inventory_items,
    _reconcile_items,
)
from core.tests.tenant_test_base import TenantTestBase


def _query(link: str) -> dict:
    return {k: v[0] for k, v in parse_qs(urlparse(link).query).items()}


def _path(link: str) -> str:
    return urlparse(link).path


class TodoLinkS60TestCase(TenantTestBase):
    def test_location_diff_link(self):
        item = next(x for x in _reconcile_items() if x['key'] == 'location_diff')
        self.assertEqual(
            item['link'],
            '/erp/warehouse/location-reconcile?tab=location&only_diff=1',
        )

    def test_batch_diff_link(self):
        item = next(x for x in _reconcile_items() if x['key'] == 'batch_diff')
        self.assertEqual(
            item['link'],
            '/erp/warehouse/location-reconcile?tab=batch&only_diff=1',
        )

    def test_negative_stock_link(self):
        item = next(x for x in _inventory_items() if x['key'] == 'negative_stock')
        self.assertEqual(
            item['link'],
            '/erp/warehouse/location-reconcile?tab=negative',
        )

    def test_links_stay_on_authorized_path(self):
        """带参不能破坏授权：路径部分必须仍是菜单里的页面路径。"""
        links = [x['link'] for x in _reconcile_items()]
        links += [
            x['link'] for x in _inventory_items() if x['key'] == 'negative_stock'
        ]
        for link in links:
            self.assertEqual(
                _path(link), '/erp/warehouse/location-reconcile', msg=link
            )
            self.assertIn('tab=', link, msg=link)

    def test_query_only_known_keys(self):
        """链接只带约定参数，前端 applyRouteQuery 才能放心忽略未知值。"""
        for item in _reconcile_items():
            self.assertTrue(set(_query(item['link'])) <= {'tab', 'only_diff'})
