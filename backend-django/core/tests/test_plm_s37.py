# -*- coding: utf-8 -*-
"""S37：ECN 执行清单 —— 影响面 → 逐项可确认的执行任务。

验收口径（roadmap §8 S37）：
- ECN 生效后自动生成清单，含在制工单 / 旧料库存 / 产成品 / 文档四类；
- 生成幂等，不覆盖人工已勾选的状态；
- 进度可算（pending/done/na），非法状态被拒。
"""
from decimal import Decimal
from types import SimpleNamespace

from common.business_exceptions import BusinessException
from core.erp.ecn_exec_service import (
    build_ecn_exec_checklist,
    ecn_exec_progress,
    update_ecn_exec_item,
)
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.goods_model import Goods, GoodsUnit, Inventory
from core.erp.manufacture_model import Bom, BomItem, WorkOrder
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class EcnExecS37TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='plm_s37_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S37件')
        cls.product = Goods.objects.create(
            number='S37-P', name='S37成品', unit=cls.unit, can_purchase=True
        )
        cls.material = Goods.objects.create(
            number='S37-M', name='S37旧物料', unit=cls.unit, can_purchase=True
        )

    def setUp(self):
        self.from_bom = Bom.objects.create(
            number='S37-BOM-1.0', product=self.product, version='1.0'
        )
        BomItem.objects.create(
            bom=self.from_bom, material=self.material, unit=self.unit, qty_per=2, loss_rate=0
        )
        self.to_bom = Bom.objects.create(
            number='S37-BOM-2.0', product=self.product, version='2.0'
        )
        BomItem.objects.create(
            bom=self.to_bom, material=self.material, unit=self.unit, qty_per=1, loss_rate=0
        )
        self.ecn = EcnOrder.objects.create(
            number='S37-ECN-1',
            stage='ecn',
            product=self.product,
            from_bom=self.from_bom,
            to_bom=self.to_bom,
            status='draft',
            reason='降本替换',
        )

    def _request(self):
        return SimpleNamespace(auth=self.user)

    def _open_wo(self, number='S37-WO-1'):
        return WorkOrder.objects.create(
            number=number,
            product=self.product,
            bom=self.from_bom,
            warehouse=self._wh(),
            plan_qty=Decimal('10'),
            status='released',
        )

    # ---------- 生成 ----------

    def test_generate_covers_wo_material_product(self):
        """在制工单 + 旧料库存 + 产成品现存 → 三类各一项。"""
        self._open_wo()
        Inventory.objects.create(
            warehouse=self._wh(),
            goods=self.material,
            total_quantity=Decimal('40'),
            has_stock=True,
        )
        Inventory.objects.create(
            warehouse=self._wh(),
            goods=self.product,
            total_quantity=Decimal('6'),
            has_stock=True,
        )

        result = build_ecn_exec_checklist(self.ecn)
        self.assertGreaterEqual(result['created'], 3)

        items = EcnExecItem.objects.filter(ecn=self.ecn)
        cats = set(items.values_list('category', flat=True))
        self.assertIn('wo', cats)
        self.assertIn('material', cats)
        self.assertIn('product', cats)

        wo_item = items.filter(category='wo').first()
        self.assertIn('S37-WO-1', wo_item.title)
        self.assertEqual(wo_item.qty, Decimal('10'))

        mat_item = items.filter(category='material').first()
        self.assertEqual(mat_item.qty, Decimal('40'))

    def test_generate_is_idempotent(self):
        """重复生成不重复建项。"""
        self._open_wo()
        Inventory.objects.create(
            warehouse=self._wh(),
            goods=self.material,
            total_quantity=Decimal('40'),
            has_stock=True,
        )
        first = build_ecn_exec_checklist(self.ecn)
        count_after_first = EcnExecItem.objects.filter(ecn=self.ecn).count()

        second = build_ecn_exec_checklist(self.ecn)
        self.assertEqual(second['created'], 0)
        self.assertEqual(count_after_first, EcnExecItem.objects.filter(ecn=self.ecn).count())
        self.assertGreater(first['created'], 0)

    def test_regenerate_keeps_manual_status(self):
        """已勾选「完成/不适用」的项，重新生成后状态保留。"""
        self._open_wo()
        build_ecn_exec_checklist(self.ecn)
        item = EcnExecItem.objects.filter(ecn=self.ecn, category='wo').first()
        update_ecn_exec_item(item, status='done', handler='张三')

        build_ecn_exec_checklist(self.ecn)
        item.refresh_from_db()
        self.assertEqual(item.status, 'done')
        self.assertEqual(item.handler, '张三')
        self.assertIsNotNone(item.done_at)

    def test_progress_counts_and_complete(self):
        """进度口径：done/na 均算已处理，pending 归零即完成。"""
        self._open_wo()
        build_ecn_exec_checklist(self.ecn)
        items = list(EcnExecItem.objects.filter(ecn=self.ecn))
        self.assertGreaterEqual(len(items), 1)

        update_ecn_exec_item(items[0], status='done', handler='李四')
        remainder = EcnExecItem.objects.filter(ecn=self.ecn, status='pending')
        for extra in remainder:
            update_ecn_exec_item(extra, status='na')

        progress = ecn_exec_progress(self.ecn)
        self.assertEqual(progress['pending'], 0)
        self.assertTrue(progress['is_complete'])
        self.assertEqual(progress['done'] + progress['na'], progress['total'])

    def test_invalid_status_rejected(self):
        """非法状态返回业务异常。"""
        self._open_wo()
        build_ecn_exec_checklist(self.ecn)
        item = EcnExecItem.objects.filter(ecn=self.ecn).first()
        with self.assertRaises(BusinessException):
            update_ecn_exec_item(item, status='whatever')

    def test_post_ecn_auto_builds_checklist(self):
        """ECN 生效即自动生成清单（走 API 挂点）。"""
        from core.erp.mfg_ext_api import api_post_ecn

        self._open_wo()
        self.assertFalse(EcnExecItem.objects.filter(ecn=self.ecn).exists())

        api_post_ecn(self._request(), str(self.ecn.id))

        self.ecn.refresh_from_db()
        self.assertEqual(self.ecn.status, 'posted')
        self.assertTrue(EcnExecItem.objects.filter(ecn=self.ecn).exists())

    def _wh(self):
        from core.erp.base_model import Warehouse

        wh, _ = Warehouse.objects.get_or_create(number='S37-W', defaults={'name': 'S37仓'})
        return wh
