# -*- coding: utf-8 -*-
"""S110：凭证辅助核算维度有效性（审计 #36/#37 收口）。

覆盖三类防线：
1. create_voucher/update_draft_voucher 对所有**非空** aux_*_id 校验
   存在/未删除/状态正常（项目还须属于当前账套）——手工与业务自动同一把尺；
2. 伪造 ID（import:xxx / import:pending）直接判非法，钉死审计 #37 的洞；
3. Excel 导入按名称/编码解析真实 ID：解析成功落真实 ID；重名/不存在/
   留空逐行报错退回人工，绝不伪造 ID 兜底。

科目夹具：直接建带 aux 开关的测试科目（默认科目集不含测试专用辅助科目）。
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl

from common.business_exceptions import BusinessException
from core.dept.dept_model import Dept
from core.erp.base_model import Client, Supplier
from core.erp.goods_model import Goods
from core.hr.employee_model import Employee
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import AccountSubject, AccountingProject
from core.erp.ledger_model import VoucherEntry
from core.erp.ledger_p01_service import import_vouchers_excel
from core.erp.ledger_service import (
    SUBJ_CASH,
    _entry,
    create_voucher,
    ensure_default_subjects,
    get_or_create_period,
    get_subject,
)
from core.tests.tenant_test_base import TenantTestBase

YEAR, MONTH = 2026, 3
BOGUS = '11111111-1111-1111-1111-111111111111'


class LedgerAuxDimensionS110TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.book = ensure_default_book()
        ensure_default_subjects(book=cls.book)
        get_or_create_period(YEAR, MONTH, book=cls.book)
        cls.cash = get_subject(SUBJ_CASH, book=cls.book)

        # 注意：不能叫 cls.client——会被 Django TestCase 内置 HTTP 测试客户端遮蔽
        cls.customer = Client.objects.create(name='S110客户', number='C-S110', is_active=True)
        cls.supplier = Supplier.objects.create(name='S110供应商', number='S-S110', is_active=True)
        cls.dept = Dept.objects.create(name='S110部门', status=True)
        cls.employee = Employee.objects.create(name='S110员工', code='E-S110', status='active')
        cls.project = AccountingProject.objects.create(
            book=cls.book, code='P-S110', name='S110项目', is_enabled=True
        )
        cls.goods = Goods.objects.create(name='S110存货', number='G-S110')

        # 停用/无效维度
        cls.client_disabled = Client.objects.create(
            name='S110停用客户', number='C-S110-X', is_active=False
        )
        cls.employee_left = Employee.objects.create(
            name='S110离职员工', code='E-S110-L', status='left'
        )
        cls.project_disabled = AccountingProject.objects.create(
            book=cls.book, code='P-S110-X', name='S110停用项目', is_enabled=False
        )

        # 测试科目：带各维度辅助开关
        cls.subj = AccountSubject.objects.create(
            book=cls.book, code='9901', name='测试客商往来',
            subject_type='asset', balance_direction='debit', level=1,
            is_leaf=True, is_enabled=True, aux_customer=True,
        )
        cls.subj_emp = AccountSubject.objects.create(
            book=cls.book, code='9902', name='测试应付职工薪酬',
            subject_type='liability', balance_direction='credit', level=1,
            is_leaf=True, is_enabled=True, aux_employee=True,
        )
        cls.subj_proj = AccountSubject.objects.create(
            book=cls.book, code='9903', name='测试项目成本',
            subject_type='expense', balance_direction='debit', level=1,
            is_leaf=True, is_enabled=True, aux_project=True,
        )
        cls.subj_inv = AccountSubject.objects.create(
            book=cls.book, code='9904', name='测试存货',
            subject_type='asset', balance_direction='debit', level=1,
            is_leaf=True, is_enabled=True, aux_inventory=True,
        )

    def _post(self, entries, **kwargs):
        return create_voucher(
            voucher_date=date(YEAR, MONTH, 10),
            summary='S110 回归',
            entries=entries,
            source_type=kwargs.pop('source_type', 'manual'),
            book=self.book,
            **kwargs,
        )

    def _assert_rejected(self, entries, message_part='辅助核算维度无效'):
        with self.assertRaises(BusinessException) as ctx:
            self._post(entries)
        self.assertIn(message_part, ctx.exception.message)

    # ---------- 手工凭证：无效维度整单拒绝 ----------

    def test_rejects_nonexistent_customer(self):
        entries = [
            _entry(self.subj, debit=Decimal('100'), aux_customer_id=BOGUS),
            _entry(self.cash, credit=Decimal('100')),
        ]
        self._assert_rejected(entries)

    def test_rejects_disabled_client(self):
        entries = [
            _entry(self.subj, debit=Decimal('100'),
                   aux_customer_id=str(self.client_disabled.id)),
            _entry(self.cash, credit=Decimal('100')),
        ]
        self._assert_rejected(entries)

    def test_rejects_left_employee(self):
        entries = [
            _entry(self.subj_emp, debit=Decimal('100'),
                   aux_employee_id=str(self.employee_left.id)),
            _entry(self.cash, credit=Decimal('100')),
        ]
        self._assert_rejected(entries)

    def test_rejects_disabled_project(self):
        entries = [
            _entry(self.subj_proj, debit=Decimal('100'),
                   aux_project_id=str(self.project_disabled.id)),
            _entry(self.cash, credit=Decimal('100')),
        ]
        self._assert_rejected(entries)

    def test_rejects_project_of_other_book(self):
        from core.erp.ledger_book import AccountBook

        other = AccountBook.objects.create(
            name='他账套S110', start_year=2026, start_month=1
        )
        alien = AccountingProject.objects.create(
            book=other, code='P-ALIEN', name='他账套项目', is_enabled=True
        )
        entries = [
            _entry(self.subj_proj, debit=Decimal('100'),
                   aux_project_id=str(alien.id)),
            _entry(self.cash, credit=Decimal('100')),
        ]
        self._assert_rejected(entries)

    def test_rejects_fake_import_ids(self):
        """审计 #37 的洞：import:* 伪造 ID 必须被拦（不再能穿透落账）。"""
        for fake in ('import:某客户', 'import:pending'):
            entries = [
                _entry(self.subj, debit=Decimal('100'), aux_customer_id=fake),
                _entry(self.cash, credit=Decimal('100')),
            ]
            self._assert_rejected(entries)

    def test_valid_dimensions_pass(self):
        entries = [
            _entry(self.subj, debit=Decimal('100'),
                   aux_customer_id=str(self.customer.id),
                   aux_customer_name=self.customer.name),
            _entry(self.cash, credit=Decimal('100')),
        ]
        voucher = self._post(entries)
        entry = voucher.entries.filter(subject=self.subj).first()
        self.assertEqual(str(entry.aux_customer_id), str(self.customer.id))

    def test_exempt_source_still_validates_fake_id(self):
        """豁免来源=不强制携带，但带了假 ID 照样拦——同一把尺。"""
        entries = [
            _entry(self.subj, debit=Decimal('100'), aux_customer_id=BOGUS),
            _entry(self.cash, credit=Decimal('100')),
        ]
        with self.assertRaises(BusinessException):
            create_voucher(
                voucher_date=date(YEAR, MONTH, 10),
                summary='豁免来源携带假 ID',
                entries=entries,
                source_type='expense_alloc',  # AUX_DIM_EXEMPT_SOURCE_TYPES
                book=self.book,
            )

    # ---------- Excel 导入：名称解析真实 ID，不留伪造 ID ----------

    def _xlsx(self, rows: list[dict]) -> bytes:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['日期', '摘要', '科目编码', '借方', '贷方', '客户', '存货'])
        for r in rows:
            ws.append([
                r.get('日期', f'{YEAR}-{MONTH:02d}-10'),
                r.get('摘要', '导入'),
                r.get('科目编码'),
                r.get('借方', ''),
                r.get('贷方', ''),
                r.get('客户', ''),
                r.get('存货', ''),
            ])
        buf = io.BytesIO()
        wb.save(buf)
        return buf.getvalue()

    def test_import_resolves_name_to_real_id(self):
        data = self._xlsx([
            {'科目编码': '9901', '借方': '100', '客户': 'S110客户'},
            {'科目编码': '1001', '借方': '', '贷方': '100'},
        ])
        result = import_vouchers_excel(data, book=self.book)
        self.assertEqual(result['success_count'], 1, result)
        self.assertEqual(result['error_count'], 0)
        entry = VoucherEntry.objects.filter(subject=self.subj).order_by('-id').first()
        self.assertEqual(str(entry.aux_customer_id), str(self.customer.id))
        self.assertFalse(
            VoucherEntry.objects.filter(aux_customer_id__startswith='import:').exists(),
            '导入不允许再产生伪造辅助 ID',
        )

    def test_import_rejects_unknown_name(self):
        data = self._xlsx([
            {'科目编码': '9901', '借方': '100', '客户': '不存在的客户'},
            {'科目编码': '1001', '贷方': '100'},
        ])
        result = import_vouchers_excel(data, book=self.book)
        self.assertEqual(result['success_count'], 0)
        self.assertEqual(result['error_count'], 1)
        self.assertIn('不存在', result['errors'][0]['message'])

    def test_import_rejects_missing_name_when_subject_needs_aux(self):
        data = self._xlsx([
            {'科目编码': '9901', '借方': '100', '客户': ''},
            {'科目编码': '1001', '贷方': '100'},
        ])
        result = import_vouchers_excel(data, book=self.book)
        self.assertEqual(result['success_count'], 0)
        self.assertIn('填写名称', result['errors'][0]['message'])

    def test_import_resolves_goods_by_name(self):
        data = self._xlsx([
            {'科目编码': '9904', '借方': '100', '存货': 'S110存货'},
            {'科目编码': '1001', '贷方': '100'},
        ])
        result = import_vouchers_excel(data, book=self.book)
        self.assertEqual(result['success_count'], 1, result)
        entry = VoucherEntry.objects.filter(subject=self.subj_inv).order_by('-id').first()
        self.assertEqual(str(entry.aux_inventory_id), str(self.goods.id))
