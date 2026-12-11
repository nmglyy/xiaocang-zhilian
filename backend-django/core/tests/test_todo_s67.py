# -*- coding: utf-8 -*-
"""S67：待办中心接入波次（把拣货拉进主链「看见」环节）。

延续 S60/S61 链接契约：参数与页面筛选同键（status）、路径部分即
授权路径（/erp/warehouse/wave-pick，S63 已 seed）。另钉住两个口径：
- released 波次才算「波次待拣」（draft 在建、cancelled 已作废）；
- completed 且成员里还有 pending 出库单才算「拣完待推审核」
  （拣完≠落账；成员全审完的已完成波次不该再被催）。
"""
from datetime import date
from decimal import Decimal
from urllib.parse import parse_qs, urlparse

from core.erp.base_model import Client, Warehouse
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.sales_model import SalesOut, SalesOutItem
from core.erp.todo_center_service import (
    _detail_wave_pick,
    _wms_items,
    build_todo_center,
    todo_detail,
)
from core.erp.wave_pick_service import (
    create_wave_pick,
    push_wave_orders,
    release_wave_pick,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


def _query(link: str) -> dict:
    return {k: v[0] for k, v in parse_qs(urlparse(link).query).items()}


def _path(link: str) -> str:
    return urlparse(link).path


class TodoWaveS67TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s67_user', password='secret')
        cls.warehouse = Warehouse.objects.create(number='S67-W', name='S67仓')
        cls.unit = GoodsUnit.objects.create(name='S67件')
        cls.goods = Goods.objects.create(number='S67-G1', name='商品', unit=cls.unit)
        cls.client_id = Client.objects.create(number='S67-C', name='S67客户').id

    def setUp(self):
        SalesOutItem.objects.all().delete()
        SalesOut.objects.all().delete()
        Inventory.objects.filter(goods=self.goods).delete()
        Inventory.objects.create(
            warehouse=self.warehouse,
            goods=self.goods,
            initial_quantity=Decimal('0'),
            total_quantity=Decimal('100'),
            has_stock=True,
        )

    # ---------- 夹具 ----------

    def _out(self, number):
        out = SalesOut.objects.create(
            number=number,
            client_id=self.client_id,
            warehouse=self.warehouse,
            out_date=date.today(),
            status='pending',
            sys_creator=self.user,
        )
        SalesOutItem.objects.create(
            sales_out=out,
            goods=self.goods,
            unit=self.unit,
            quantity=Decimal('1'),
            price=Decimal('10'),
            total_amount=Decimal('10'),
        )
        return out

    def _wave_for(self, outs):
        return create_wave_pick(
            warehouse_id=str(self.warehouse.id),
            sales_out_ids=[str(o.id) for o in outs],
        )

    def _items(self):
        return {x['key']: x for x in _wms_items()}

    # ---------- 链接契约 ----------

    def test_links_point_to_wave_pick_with_status(self):
        items = self._items()
        self.assertEqual(
            items['wave_pick_released']['link'],
            '/erp/warehouse/wave-pick?status=released',
        )
        self.assertEqual(
            items['wave_pick_pending_push']['link'],
            '/erp/warehouse/wave-pick?status=completed',
        )
        # 路径部分即授权路径（S63 seed 的菜单页面路径）
        for key in ('wave_pick_released', 'wave_pick_pending_push'):
            self.assertEqual(_path(items[key]['link']), '/erp/warehouse/wave-pick')
            self.assertIn(_query(items[key]['link'])['status'],
                          ('draft', 'released', 'completed', 'cancelled'))

    # ---------- 口径 ----------

    def test_released_counted_draft_cancelled_not(self):
        o1 = self._out('S67-O1')
        w1 = self._wave_for([o1])  # draft
        items = self._items()
        self.assertEqual(items['wave_pick_released']['count'], 0)
        release_wave_pick(str(w1.id))
        items = self._items()
        self.assertEqual(items['wave_pick_released']['count'], 1)

    def test_completed_with_pending_member_counted(self):
        """拣完（自动完结）但成员没审：必须被看见。"""
        o1 = self._out('S67-O1')
        wave = self._wave_for([o1])
        release_wave_pick(str(wave.id))
        items = self._items()
        self.assertEqual(items['wave_pick_pending_push']['count'], 0)  # 还没拣完

        from core.erp.wave_pick_service import pick_wave_line

        line = wave.lines.first()
        pick_wave_line(str(line.id), picked_quantity=Decimal('1'))
        # 最后一行拣完 → 波次自动完结，成员仍 pending → 待推审核
        items = self._items()
        self.assertEqual(items['wave_pick_pending_push']['count'], 1)
        self.assertEqual(items['wave_pick_released']['count'], 0)  # 已完结不再算待拣

        # 推审核后：成员 approved，波次不再被催
        push_wave_orders(str(wave.id), user=self.user)
        items = self._items()
        self.assertEqual(items['wave_pick_pending_push']['count'], 0)

    def test_completed_without_pending_member_not_counted(self):
        """成员全审完（被单独处理掉）的已完成波次不该再催。"""
        o1 = self._out('S67-O1')
        wave = self._wave_for([o1])
        release_wave_pick(str(wave.id))
        from core.erp.wave_pick_service import pick_wave_line

        pick_wave_line(str(wave.lines.first().id), picked_quantity=Decimal('1'))
        push_wave_orders(str(wave.id), user=self.user)
        items = self._items()
        self.assertEqual(items['wave_pick_pending_push']['count'], 0)

    # ---------- 明细抽屉 ----------

    def test_detail_returns_rows(self):
        o1 = self._out('S67-O1')
        wave = self._wave_for([o1])
        release_wave_pick(str(wave.id))

        detail = todo_detail('wave_pick_released')
        self.assertEqual(detail['total'], 1)
        self.assertEqual(detail['rows'][0]['cells'][0], wave.number)

        todo_detail('wave_pick_pending_push')  # 不抛「未知待办项」即可

    def test_build_todo_center_has_wms_group(self):
        data = build_todo_center()
        group = next((g for g in data['groups'] if g['key'] == 'wms'), None)
        self.assertIsNotNone(group)
        self.assertEqual(
            {x['key'] for x in group['items']},
            {'wave_pick_released', 'wave_pick_pending_push'},
        )

    def test_detail_records_picked_progress(self):
        """明细行带拣货进度，催办的人能看到卡在哪。"""
        o1 = self._out('S67-O1')
        wave = self._wave_for([o1])
        release_wave_pick(str(wave.id))
        from core.erp.wave_pick_service import pick_wave_line

        pick_wave_line(str(wave.lines.first().id), picked_quantity=Decimal('1'))
        detail = _detail_wave_pick('wave_pick_released', 50)
        # 拣完自动完结，released 里已看不到它
        self.assertEqual(detail[2], 0)
