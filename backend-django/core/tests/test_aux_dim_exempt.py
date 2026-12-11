# -*- coding: utf-8 -*-
"""F-00：系统结转/减值凭证豁免部门·项目辅助；经营科目仍强制。"""
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from common.business_exceptions import BusinessException
from core.erp.ledger_service import (
    AUX_DIM_EXEMPT_SOURCE_TYPES,
    AUX_DIM_STRICT_SOURCE_TYPES,
    AUX_PROJECT_EXEMPT_SOURCE_TYPES,
    _entry,
    to_money,
    validate_balanced_entries,
)


def _subj(code: str, **flags):
    base = dict(
        aux_customer=False,
        aux_supplier=False,
        aux_dept=False,
        aux_employee=False,
        aux_project=False,
        aux_inventory=False,
        is_leaf=True,
    )
    base.update(flags)
    return SimpleNamespace(code=code, **base)


class AuxDimExemptTestCase(SimpleTestCase):
    def test_exempt_sources_cover_bad_debt_and_pl_close(self):
        self.assertIn('bad_debt_provision', AUX_DIM_EXEMPT_SOURCE_TYPES)
        self.assertIn('period_pl_close', AUX_DIM_EXEMPT_SOURCE_TYPES)

    def test_exempt_sources_cover_red_reversal_and_expense_alloc(self):
        """红冲与按部门分摊同样不带项目维，漏配即在同一校验上炸。"""
        self.assertIn('red_reversal', AUX_DIM_EXEMPT_SOURCE_TYPES)
        self.assertIn('expense_alloc', AUX_DIM_EXEMPT_SOURCE_TYPES)

    def test_expense_alloc_by_dept_passes_when_exempt(self):
        amt = to_money(Decimal('80'))
        admin = _subj('5601', aux_dept=True, aux_project=True)
        entries = [
            _entry(admin, debit=amt, summary='alloc', aux_dept_id='d1', aux_dept_name='部门一'),
            _entry(admin, credit=amt, summary='alloc', aux_dept_id='d1', aux_dept_name='部门一'),
        ]
        with self.assertRaises(BusinessException):
            validate_balanced_entries(entries, source_type='charge')
        d, c = validate_balanced_entries(entries, source_type='expense_alloc')
        self.assertEqual(d, amt)
        self.assertEqual(c, amt)

    def test_red_reversal_passes_when_exempt(self):
        amt = to_money(Decimal('30'))
        cogs = _subj('5401', aux_dept=True, aux_project=True)
        entries = [
            _entry(cogs, debit=amt, summary='red'),
            _entry(cogs, credit=amt, summary='red'),
        ]
        with self.assertRaises(BusinessException):
            validate_balanced_entries(entries, source_type='charge')
        validate_balanced_entries(entries, source_type='red_reversal')

    def test_bad_debt_isomorphic_passes_when_exempt(self):
        amt = to_money(Decimal('100'))
        loss = _subj('6701', aux_dept=True, aux_project=True)
        prov = _subj('1231')
        entries = [
            _entry(loss, debit=amt, summary='bd'),
            _entry(prov, credit=amt, summary='bd'),
        ]
        # 非豁免：应失败
        with self.assertRaises(BusinessException):
            validate_balanced_entries(entries, source_type='charge')
        # 豁免：通过
        d, c = validate_balanced_entries(entries, source_type='bad_debt_provision')
        self.assertEqual(d, amt)
        self.assertEqual(c, amt)

    def test_pl_close_isomorphic_passes_when_exempt(self):
        amt = to_money(Decimal('50'))
        rev = _subj('5001', aux_dept=True, aux_project=True)
        profit = _subj('3103')
        entries = [
            _entry(rev, debit=amt, summary='pl'),
            _entry(profit, credit=amt, summary='pl'),
        ]
        with self.assertRaises(BusinessException):
            validate_balanced_entries(entries, source_type='charge')
        validate_balanced_entries(entries, source_type='period_pl_close')

    def test_manual_allows_missing_project_but_still_requires_dept(self):
        """manual 允许无项目（总部管理费用等非项目费用），但科目要求部门时仍需部门。"""
        amt = to_money(Decimal('10'))
        rev = _subj('5001', aux_dept=True, aux_project=True)
        bank = _subj('1002')

        no_dept = [
            _entry(bank, debit=amt, summary='sale'),
            _entry(rev, credit=amt, summary='sale'),
        ]
        with self.assertRaises(BusinessException) as ctx:
            validate_balanced_entries(no_dept, source_type='manual')
        self.assertIn('部门核算', str(ctx.exception))

        with_dept = [
            _entry(bank, debit=amt, summary='sale'),
            _entry(rev, credit=amt, summary='sale', aux_dept_id='d1', aux_dept_name='总部'),
        ]
        validate_balanced_entries(with_dept, source_type='manual')

    def test_every_source_type_declares_side(self):
        """新增 source_type 必须声明属强制侧还是豁免侧，否则默认落入强制侧再炸一次。"""
        from core.erp.ledger_model import Voucher

        declared = (
            set(AUX_DIM_EXEMPT_SOURCE_TYPES)
            | set(AUX_PROJECT_EXEMPT_SOURCE_TYPES)
            | set(AUX_DIM_STRICT_SOURCE_TYPES)
        )
        for value, _label in Voucher.SOURCE_CHOICES:
            self.assertIn(value, declared, f'{value} 未声明强制/豁免归属')
