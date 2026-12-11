# -*- coding: utf-8 -*-
"""F-05：预算占用层级 — 采购链不重复加码；审核态内流转不再加本单。"""
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from common.business_exceptions import BusinessException
from core.erp.budget_control import (
    budget_additional_for_doc,
    check_budget_allows,
    payment_budget_additional,
)


class BudgetAdditionalForDocTestCase(SimpleTestCase):
    @patch('core.erp.budget_control.budget_occupy_layer', return_value='po_commit')
    def test_po_commit_pin_with_po_is_zero(self, _layer):
        pin = SimpleNamespace(purchase_order_id='po1', total_amount=Decimal('100'))
        self.assertEqual(budget_additional_for_doc('purchase_in', pin), Decimal('0'))

    @patch('core.erp.budget_control.budget_occupy_layer', return_value='po_commit')
    def test_po_commit_pin_without_po_full(self, _layer):
        pin = SimpleNamespace(purchase_order_id=None, total_amount=Decimal('80'))
        self.assertEqual(budget_additional_for_doc('purchase_in', pin), Decimal('80'))

    @patch('core.erp.budget_control.budget_occupy_layer', return_value='po_commit')
    def test_po_commit_order_full(self, _layer):
        po = SimpleNamespace(total_amount=Decimal('200'))
        self.assertEqual(budget_additional_for_doc('purchase_order', po), Decimal('200'))

    @patch('core.erp.budget_control.budget_occupy_layer', return_value='actual')
    def test_actual_layer_purchase_zero(self, _layer):
        po = SimpleNamespace(total_amount=Decimal('200'))
        pin = SimpleNamespace(purchase_order_id=None, total_amount=Decimal('80'))
        self.assertEqual(budget_additional_for_doc('purchase_order', po), Decimal('0'))
        self.assertEqual(budget_additional_for_doc('purchase_in', pin), Decimal('0'))

    @patch('core.erp.budget_control.budget_occupy_layer', return_value='actual')
    def test_actual_layer_charge_still_counts(self, _layer):
        charge = SimpleNamespace(type='expenditure', total_amount=Decimal('30'), amount=0)
        self.assertEqual(budget_additional_for_doc('charge', charge), Decimal('30'))

    def test_payment_only_unlinked_lines(self):
        payment = SimpleNamespace(
            items=[
                SimpleNamespace(
                    purchase_in_id='pin1',
                    purchase_order_id=None,
                    settle_type='purchase_in',
                    amount=Decimal('50'),
                ),
                SimpleNamespace(
                    purchase_in_id=None,
                    purchase_order_id=None,
                    settle_type='advance',
                    amount=Decimal('20'),
                ),
                SimpleNamespace(
                    purchase_in_id=None,
                    purchase_order_id=None,
                    settle_type='opening',
                    amount=Decimal('10'),
                ),
            ]
        )
        self.assertEqual(payment_budget_additional(payment), Decimal('30'))


class CheckBudgetEnteringTestCase(SimpleTestCase):
    @patch('core.erp.budget_control.assert_project_accepts_cost')
    @patch('core.erp.budget_control.budget_control_mode', return_value='hard')
    @patch('core.erp.budget_control.budget_occupy_layer', return_value='po_commit')
    @patch('core.erp.budget_control.resolve_business_project_by_accounting_id')
    @patch('core.erp.budget_control.project_expenditure_budget', return_value=Decimal('100'))
    @patch('core.erp.budget_control.project_occupied_base', return_value=Decimal('90'))
    def test_approved_to_completed_does_not_readd(
        self, _occ, _budget, mock_resolve, _layer, _mode, _assert
    ):
        mock_resolve.return_value = SimpleNamespace(code='P1', id='bp1')
        po = SimpleNamespace(id='po1', total_amount=Decimal('50'))
        # 已在审核态内流转：不应因本单 50 触发 hard
        warn = check_budget_allows(
            accounting_project_id='ap1',
            doc_label='采购订单',
            new_status='completed',
            old_status='approved',
            occupy_kind='purchase_order',
            doc=po,
        )
        self.assertIsNone(warn)

    @patch('core.erp.budget_control.assert_project_accepts_cost')
    @patch('core.erp.budget_control.budget_control_mode', return_value='hard')
    @patch('core.erp.budget_control.budget_occupy_layer', return_value='po_commit')
    @patch('core.erp.budget_control.resolve_business_project_by_accounting_id')
    @patch('core.erp.budget_control.project_expenditure_budget', return_value=Decimal('100'))
    @patch('core.erp.budget_control.project_occupied_base', return_value=Decimal('90'))
    def test_entering_approved_blocks_when_over(
        self, _occ, _budget, mock_resolve, _layer, _mode, _assert
    ):
        mock_resolve.return_value = SimpleNamespace(code='P1', id='bp1')
        po = SimpleNamespace(id='po1', total_amount=Decimal('50'))
        with self.assertRaises(BusinessException) as ctx:
            check_budget_allows(
                accounting_project_id='ap1',
                doc_label='采购订单',
                new_status='approved',
                old_status='draft',
                occupy_kind='purchase_order',
                doc=po,
            )
        self.assertIn('超额', str(ctx.exception))
