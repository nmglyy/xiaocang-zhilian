# -*- coding: utf-8 -*-
"""S112：成本分摊过账原子性（审计 #03 收口）。

审计 #03：`_post_alloc_voucher` 原来在整函数外包
`except Exception: return None`——凭证生成真失败（S110 辅助维度非法、
借贷不平、DB 错误）也被吞掉，`post_cost_alloc` 照样标 posted：
工单成本加了、账上却没有凭证，事后无任何痕迹可追。

本测试钉住的语义：
1. 凭证生成真失败 → 异常向上抛，事务整体回滚——分摊单保持 draft、
   工单成本回到过账前、不残留任何凭证；
2. 科目未配置（BusinessException）→ 合法跳过凭证，只记工单成本
   （允许「先分摊后补科目」的既有业务语义，S8 既有测试依赖它）；
3. 生成成功 → posted + 回填 voucher_id/voucher_number（既有行为回归）。

失败向量用「停用项目挂在工单上」——这是 S110 校验链真实会拦的场景，
不靠 mock 制造失败，证明修复对真实失败生效。
"""
from datetime import date
from decimal import Decimal
from unittest.mock import patch

from common.business_exceptions import BusinessException
from common.error_codes import ErrorCode
from core.erp.base_model import Warehouse
from core.erp.cost_alloc_model import EquivalentFactor, LaborRate
from core.erp.cost_card_service import create_and_post_alloc
from core.erp.goods_model import Goods, GoodsUnit
from core.erp.ledger_model import AccountingProject
from core.erp.ledger_service import ensure_default_book
from core.erp.manufacture_model import WorkOrder
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class CostAllocAtomicityS112TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        cls.user = User.objects.create(username='cost_s112', password='secret')
        cls.warehouse = Warehouse.objects.create(number='W-S112', name='S112仓')
        cls.unit = GoodsUnit.objects.create(name='件')
        cls.product = Goods.objects.create(number='P-S112', name='S112成品', unit=cls.unit)
        cls.project_ok = AccountingProject.objects.create(
            book=cls.book, code='P-S112-A', name='S112有效项目', is_enabled=True
        )
        cls.project_disabled = AccountingProject.objects.create(
            book=cls.book, code='P-S112-X', name='S112停用项目', is_enabled=False
        )
        # 生产成本/应付职工薪酬科目（默认种子只有 3104，4001/2211 需自建）
        from core.erp.ledger_model import AccountSubject

        AccountSubject.objects.create(
            book=cls.book, code='4001', name='生产成本',
            subject_type='cost', balance_direction='debit', level=1,
            is_leaf=True, is_enabled=True,
        )
        AccountSubject.objects.create(
            book=cls.book, code='2211', name='应付职工薪酬',
            subject_type='liability', balance_direction='credit', level=1,
            is_leaf=True, is_enabled=True,
        )
        LaborRate.objects.create(
            number='LR-S112-LAB', name='S112人工费率', rate_type='labor',
            hourly_rate=Decimal('100'), is_active=True,
        )
        EquivalentFactor.objects.create(
            number='EQ-S112', name='S112约当', material_pct=Decimal('100'),
            conversion_pct=Decimal('50'), is_default=True, is_active=True,
        )

    def _wo(self, number: str, *, project_id=None) -> WorkOrder:
        return WorkOrder.objects.create(
            number=number, product=self.product, warehouse=self.warehouse,
            plan_qty=Decimal('10'), project_id=project_id,
            sys_creator=self.user,
        )

    def _labor_lines(self, wo: WorkOrder, amount: str = '100') -> list[dict]:
        """显式明细（跳过 labor 预览对报工数据的依赖）。"""
        return [
            {
                'work_order_id': str(wo.id),
                'basis_value': Decimal('1'),
                'hours': Decimal('1'),
                'rate': Decimal(amount),
                'amount': Decimal(amount),
            }
        ]

    def _post_labor(self, wo: WorkOrder, *, auto_post: bool = True):
        return create_and_post_alloc(
            cost_type='labor',
            alloc_date=date(2026, 3, 31),
            lines=self._labor_lines(wo),
            auto_post=auto_post,
        )

    # ---------- 核心：凭证失败必须回滚 ----------

    def test_voucher_failure_rolls_back_everything(self):
        """停用项目 → create_voucher 的 S110 辅助校验抛错 → 不得标 posted。"""
        wo = self._wo('WO-S112-BAD', project_id=str(self.project_disabled.id))
        alloc = self._post_labor(wo, auto_post=False)
        self.assertEqual(alloc.status, 'draft')

        with self.assertRaises(BusinessException):
            self._post_labor(wo, auto_post=True)

        wo.refresh_from_db()
        alloc.refresh_from_db()
        # 审计 #03 的核心断言：凭证失败绝不允许标 posted
        self.assertNotEqual(alloc.status, 'posted')
        self.assertEqual(alloc.status, 'draft')
        # 工单成本被事务回滚，未吃到分摊金额
        self.assertEqual(wo.total_labor_cost, Decimal('0'))

    def test_db_error_in_voucher_also_rolls_back(self):
        """非业务异常（DB/未知错误）同样上抛，不留 posted 假象。"""
        wo = self._wo('WO-S112-DBERR')
        with patch(
            'core.erp.ledger_service.create_voucher',
            side_effect=RuntimeError('db exploded'),
        ):
            with self.assertRaises(RuntimeError):
                self._post_labor(wo, auto_post=True)
        wo.refresh_from_db()
        self.assertEqual(wo.total_labor_cost, Decimal('0'))
        from core.erp.cost_alloc_model import WoCostAlloc

        self.assertFalse(WoCostAlloc.objects.filter(status='posted').exists())

    # ---------- 合法跳过路径（既有语义，钉住防回归） ----------

    def test_missing_subject_skips_voucher_but_posts(self):
        """科目未配置 → 跳过凭证（只记工单成本），但状态照常 posted。"""
        wo = self._wo('WO-S112-NOSUBJ')
        with patch(
            'core.erp.ledger_service.get_subject',
            side_effect=BusinessException(ErrorCode.COMMON_NOT_FOUND, '未找到会计科目'),
        ):
            alloc = self._post_labor(wo, auto_post=True)
        self.assertEqual(alloc.status, 'posted')
        self.assertFalse(alloc.voucher_id)
        wo.refresh_from_db()
        self.assertEqual(wo.total_labor_cost, Decimal('100'))

    # ---------- 成功路径回归 ----------

    def test_successful_post_links_voucher(self):
        """科目齐备 + 有效项目 → 正常过账并回填凭证号。"""
        wo = self._wo('WO-S112-OK', project_id=str(self.project_ok.id))
        alloc = self._post_labor(wo, auto_post=True)
        self.assertEqual(alloc.status, 'posted')
        self.assertTrue(alloc.voucher_id)
        self.assertTrue(alloc.voucher_number)
        wo.refresh_from_db()
        self.assertEqual(wo.total_labor_cost, Decimal('100'))

    def test_void_after_post_reverses_cost(self):
        """过账后作废：工单成本回冲（既有 void 语义回归）。"""
        wo = self._wo('WO-S112-VOID')
        alloc = self._post_labor(wo, auto_post=True)
        from core.erp.cost_card_service import void_cost_alloc

        void_cost_alloc(alloc, remark='S112 回归')
        wo.refresh_from_db()
        self.assertEqual(wo.total_labor_cost, Decimal('0'))
