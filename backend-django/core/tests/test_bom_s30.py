# -*- coding: utf-8 -*-
"""S30 BOM 版本生命周期：发布状态 + 生效期 + 版本互斥 + 严格模式开关回退。

验收口径（roadmap §8 S30）：
- 存量 BOM 迁移后行为等价（is_active=True 即可用）
- 未到生效日 / 已过失效日 / 已停用的 BOM 不被解析
- 发布新版本后旧版本自动停用
- 严格模式开关关闭时退回旧行为（回滚能力）
"""
from datetime import date, timedelta

from django.test import override_settings

from common.business_exceptions import BusinessException
from core.erp.bom_lifecycle_service import (
    bom_lifecycle_snapshot,
    obsolete_bom,
    release_bom,
    resolve_bom_for_product,
)
from core.erp.bom_service import explode_bom, get_active_bom_for_product
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.manufacture_model import Bom, BomItem
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User

TODAY = date.today()
YESTERDAY = TODAY - timedelta(days=1)
TOMORROW = TODAY + timedelta(days=1)


class BomLifecycleS30TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='bom_s30_user', password='secret')
        cls.unit = GoodsUnit.objects.create(name='S30件')
        cls.product = Goods.objects.create(
            number='S30-P', name='S30成品', unit=cls.unit, can_purchase=True
        )
        cls.material = Goods.objects.create(
            number='S30-M', name='S30物料', unit=cls.unit, can_purchase=True
        )

    def _mk_bom(self, version, **kwargs):
        bom = Bom.objects.create(
            number=f'S30-BOM-{version}',
            product=self.product,
            version=version,
            **kwargs,
        )
        BomItem.objects.create(
            bom=bom,
            material=self.material,
            unit=self.unit,
            qty_per=1,
            loss_rate=0,
        )
        return bom

    # ---------- 存量等价 ----------

    def test_legacy_bom_still_resolves(self):
        """默认 released + 无日期 = 旧行为，MRP 不断粮。"""
        bom = self._mk_bom('1.0')
        self.assertEqual(bom.approval_status, 'released')
        self.assertIsNotNone(get_active_bom_for_product(str(self.product.id)))
        self.assertEqual(str(resolve_bom_for_product(str(self.product.id)).id), str(bom.id))

    # ---------- 生效期 ----------

    def test_future_effective_not_usable(self):
        self._mk_bom('2.0', effective_date=TOMORROW)
        self.assertIsNone(resolve_bom_for_product(str(self.product.id)))
        # 到生效日当天应可用（边界含当天）
        self.assertIsNotNone(resolve_bom_for_product(str(self.product.id), on_date=TOMORROW))

    def test_expired_not_usable(self):
        self._mk_bom('3.0', expiry_date=YESTERDAY)
        self.assertIsNone(resolve_bom_for_product(str(self.product.id)))
        self.assertIsNotNone(resolve_bom_for_product(str(self.product.id), on_date=YESTERDAY))

    def test_boundary_day_inclusive(self):
        self._mk_bom('4.0', effective_date=TODAY, expiry_date=TODAY)
        self.assertIsNotNone(resolve_bom_for_product(str(self.product.id)))

    # ---------- 状态机 ----------

    def test_release_supersedes_previous(self):
        old = self._mk_bom('1.0')
        new = self._mk_bom('5.0', approval_status='draft')
        self.assertIsNotNone(resolve_bom_for_product(str(self.product.id)))
        release_bom(new.id, effective_date=TODAY, operator=self.user)

        old.refresh_from_db()
        new.refresh_from_db()
        self.assertEqual(new.approval_status, 'released')
        self.assertEqual(old.approval_status, 'obsolete')
        self.assertFalse(old.is_active)
        # 旧版本失效日记为新版生效日前一天，便于历史追溯
        self.assertEqual(old.expiry_date, TODAY - timedelta(days=1))
        self.assertEqual(resolve_bom_for_product(str(self.product.id)).id, new.id)

    def test_draft_not_resolvable_until_released(self):
        self._mk_bom('6.0', approval_status='draft')
        self.assertIsNone(resolve_bom_for_product(str(self.product.id)))
        bom = Bom.objects.get(version='6.0')
        release_bom(bom.id, operator=self.user)
        self.assertIsNotNone(resolve_bom_for_product(str(self.product.id)))

    def test_obsolete_not_resolvable(self):
        bom = self._mk_bom('7.0')
        obsolete_bom(bom.id, operator=self.user, reason='客户取消')
        bom.refresh_from_db()
        self.assertEqual(bom.approval_status, 'obsolete')
        self.assertFalse(bom.is_active)
        self.assertIn('停用', bom.remark)
        self.assertIsNone(resolve_bom_for_product(str(self.product.id)))

    def test_release_rejects_bad_range(self):
        bom = self._mk_bom('8.0', approval_status='draft')
        with self.assertRaises(BusinessException) as ctx:
            release_bom(bom.id, effective_date=TODAY, expiry_date=YESTERDAY, operator=self.user)
        self.assertIn('失效日期', str(ctx.exception))

    # ---------- 严格模式开关 ----------

    @override_settings(BOM_LIFECYCLE_STRICT=False)
    def test_strict_off_falls_back_to_is_active(self):
        """回滚能力：关掉严格模式后，obsolete 但 is_active=True 的行仍可被解析。"""
        bom = self._mk_bom('9.0')
        Bom.objects.filter(id=bom.id).update(approval_status='obsolete')
        self.assertIsNotNone(resolve_bom_for_product(str(self.product.id)))

        with override_settings(BOM_LIFECYCLE_STRICT=True):
            self.assertIsNone(resolve_bom_for_product(str(self.product.id)))

    # ---------- 展算与快照 ----------

    def test_explode_skips_unreleased_child_bom(self):
        parent = self._mk_bom('10.0')
        # 子件（物料）的 BOM 为草稿 → 不展开 children
        child = Bom.objects.create(
            number='S30-CHILD', product=self.material, version='1.0', approval_status='draft'
        )
        BomItem.objects.create(
            bom=child,
            material=self.product,
            unit=self.unit,
            qty_per=1,
            loss_rate=0,
        )
        result = explode_bom(parent, qty=1)
        self.assertFalse(result['children'][0]['has_child_bom'])
        self.assertEqual(result['children'][0]['children'], [])

    def test_snapshot_reports_usability(self):
        bom = self._mk_bom('11.0', effective_date=TOMORROW)
        snap = bom_lifecycle_snapshot(bom)
        self.assertEqual(snap['approval_status'], 'released')
        self.assertFalse(snap['usable_today'])
        self.assertTrue(snap['strict_mode'])
