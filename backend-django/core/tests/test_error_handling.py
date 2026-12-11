#!/usr/bin/env python
# -*- coding: utf-8 -*-

import json
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.test import RequestFactory, SimpleTestCase
from ninja.errors import HttpError

from application.main import handle_business_exception, handle_http_error
from common.business_exceptions import BusinessException
from common.error_codes import ErrorCode
from core.tests.tenant_test_base import TenantTestBase
from core.erp.base_model import Account, Client, Supplier
from core.erp.common_schema import StatusUpdateSchema
from core.erp.dashboard_api import get_dashboard_overview, get_dashboard_rankings, get_dashboard_trends, get_dashboard_warnings
from core.erp.finance_api import (
    _build_payment_item_payload,
    _build_receipt_item_payload,
    update_payment_status,
    update_receipt_status,
)
from core.erp.finance_model import Payment, Receipt
from core.erp.finance_schema import PaymentItemSchemaIn, ReceiptItemSchemaIn
from core.erp.goods_model import Batch, Goods, GoodsUnit, Inventory
from core.erp.stock_flow_api import reverse_stock_flow
from core.erp.stock_flow_model import StockFlow
from core.erp.stock_flow_schema import StockFlowReverseIn
from core.erp.stock_operation_api import update_other_out_status
from core.erp.stock_operation_model import OtherOut, OtherOutItem
from core.erp.status_service import APPROVAL_TRANSITIONS, validate_status_transition
from core.erp.stock_operation_schema import OtherOutItemSchemaIn, OtherOutSchemaIn
from core.dept.dept_model import Dept
from core.erp.purchase_model import PurchaseOrder
from core.erp.purchase_model import PurchaseIn, PurchaseInItem, PurchaseReturn, PurchaseReturnItem, PurchaseOrderItem
from core.erp.sales_model import SalesOrder, SalesOut, SalesOutItem, SalesReturn, SalesReturnItem, SalesOrderItem
from core.erp.purchase_api import update_purchase_in_status
from core.erp.sales_api import update_sales_out_status
from core.erp.purchase_api import update_purchase_return_status
from core.erp.sales_api import update_sales_return_status
from core.erp.stock_operation_api import update_transfer_order_status, update_stock_check_status
from core.erp.stock_operation_model import TransferOrder, TransferOrderItem, StockCheckOrder, StockCheckOrderItem
from core.user.user_model import User
from core.role.role_model import Role
from core.workflow.ticket_models import TicketApprovalRecord, TicketCustomField, TicketRecord
from core.workflow.workflow_api import approve_ticket, create_business_ticket, reject_ticket
from core.workflow.workflow_models import State, Transition, Workflow, WorkflowBusinessBinding
from core.workflow.workflow_schema import ApprovalActionIn, ApprovalBatchSchemaOut, BusinessTicketCreateIn
from core.erp.base_model import Warehouse
from core.workflow.ticket_models import TicketApprovalBatch


class ErrorHandlingTestCase(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_business_exception_handler_returns_standard_payload(self):
        request = self.factory.get("/api/core/test")
        response = handle_business_exception(
            request,
            BusinessException(
                code=int(ErrorCode.ERP_STOCK_INSUFFICIENT),
                message="库存不足",
                status_code=400,
                data={"goods_id": "g-1"},
            ),
        )

        payload = json.loads(response.content)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(payload["code"], int(ErrorCode.ERP_STOCK_INSUFFICIENT))
        self.assertEqual(payload["msg"], "库存不足")
        self.assertEqual(payload["data"], {"goods_id": "g-1"})
        self.assertEqual(payload["detail"], "库存不足")

    def test_http_error_handler_maps_common_code(self):
        request = self.factory.get("/api/core/test")
        response = handle_http_error(request, HttpError(403, "无访问权限"))

        payload = json.loads(response.content)
        self.assertEqual(response.status_code, 403)
        self.assertEqual(payload["code"], int(ErrorCode.COMMON_FORBIDDEN))
        self.assertEqual(payload["msg"], "无访问权限")

    def test_validate_status_transition_raises_business_exception(self):
        with self.assertRaises(BusinessException) as ctx:
            validate_status_transition("draft", "approved", APPROVAL_TRANSITIONS, "付款单")

        self.assertEqual(ctx.exception.code, int(ErrorCode.ERP_STATUS_TRANSITION_FORBIDDEN))
        self.assertIn("不允许流转", ctx.exception.message)


class FinanceStatusEffectsTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username="tester", password="secret")
        cls.account = Account.objects.create(
            number="A001",
            name="测试账户",
            type="bank_account",
            balance_amount=Decimal("200.00"),
            initial_balance_amount=Decimal("200.00"),
            has_balance=True,
        )
        cls.supplier = Supplier.objects.create(number="S001", name="测试供应商")
        cls.customer = Client.objects.create(number="C001", name="测试客户")

    def _request(self, user=None):
        return SimpleNamespace(auth=user or self.user)

    def test_update_payment_status_completed_and_cancelled_syncs_balance(self):
        payment = Payment.objects.create(
            number="PAY001",
            supplier=self.supplier,
            # 数据权限按 owner_field='handler' 过滤，且 handler 存的是用户ID字符串
            # （见 core/erp/scope_utils.apply_owner_defaults），不写会被判 403
            handler=str(self.user.id),
            account=self.account,
            payment_date=date(2026, 3, 24),
            total_amount=Decimal("88.50"),
            status="approved",
        )

        update_payment_status(self._request(), payment.id, StatusUpdateSchema(status="completed"))
        payment.refresh_from_db()
        self.account.refresh_from_db()

        self.assertEqual(payment.status, "completed")
        self.assertEqual(payment.paid_amount, Decimal("88.50"))
        self.assertEqual(self.account.balance_amount, Decimal("111.50"))

        update_payment_status(self._request(), payment.id, StatusUpdateSchema(status="cancelled"))
        payment.refresh_from_db()
        self.account.refresh_from_db()

        self.assertEqual(payment.status, "cancelled")
        self.assertEqual(payment.paid_amount, Decimal("0"))
        self.assertEqual(self.account.balance_amount, Decimal("200.00"))

    def test_update_receipt_status_completed_and_cancelled_syncs_balance(self):
        receipt = Receipt.objects.create(
            number="REC001",
            client=self.customer,
            # 数据权限按 owner_field='handler' 过滤，且 handler 存的是用户ID字符串
            handler=str(self.user.id),
            account=self.account,
            receipt_date=date(2026, 3, 24),
            total_amount=Decimal("66.20"),
            status="approved",
        )

        update_receipt_status(self._request(), receipt.id, StatusUpdateSchema(status="completed"))
        receipt.refresh_from_db()
        self.account.refresh_from_db()

        self.assertEqual(receipt.status, "completed")
        self.assertEqual(receipt.received_amount, Decimal("66.20"))
        self.assertEqual(self.account.balance_amount, Decimal("266.20"))

        update_receipt_status(self._request(), receipt.id, StatusUpdateSchema(status="cancelled"))
        receipt.refresh_from_db()
        self.account.refresh_from_db()

        self.assertEqual(receipt.status, "cancelled")
        self.assertEqual(receipt.received_amount, Decimal("0"))
        self.assertEqual(self.account.balance_amount, Decimal("200.00"))

    def test_build_payment_item_payload_raises_document_not_found_error(self):
        with self.assertRaises(BusinessException) as ctx:
            _build_payment_item_payload(
                PaymentItemSchemaIn(amount=Decimal("10.00"), purchase_order_number="PO404")
            )

        self.assertEqual(ctx.exception.code, int(ErrorCode.ERP_DOCUMENT_NOT_FOUND))
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertIn("未找到采购订单", ctx.exception.message)

    def test_build_receipt_item_payload_raises_document_not_found_error(self):
        with self.assertRaises(BusinessException) as ctx:
            _build_receipt_item_payload(
                ReceiptItemSchemaIn(amount=Decimal("10.00"), sales_order_number="SO404")
            )

        self.assertEqual(ctx.exception.code, int(ErrorCode.ERP_DOCUMENT_NOT_FOUND))
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertIn("未找到销售订单", ctx.exception.message)


class StockWorkflowErrorHandlingTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username="workflow_tester", password="secret")
        cls.warehouse = Warehouse.objects.create(number="W001", name="测试仓库")
        cls.unit = GoodsUnit.objects.create(name="件")
        cls.goods = Goods.objects.create(number="G001", name="测试商品", unit=cls.unit)
        cls.inventory = Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.goods,
            initial_quantity=2,
            total_quantity=2,
            has_stock=True,
        )

    def _request(self, user=None):
        return SimpleNamespace(auth=user or self.user)

    def _create_workflow_with_single_approver(self, approver: str, with_reject_transition: bool = False):
        workflow = Workflow.objects.create(name="测试审批流", description="测试审批流")
        init_state = State.objects.create(
            name="待审批",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=1,
            participant=approver,
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=init_state,
            batch_no=1,
            batch_name="一级审批",
            approver_type_id=1,
            approvers=approver,
            pass_condition=100,
        )

        reject_state = None
        if with_reject_transition:
            reject_state = State.objects.create(
                name="已驳回",
                workflow_id=str(workflow.id),
                type_id=2,
                participant_type_id=0,
                participant="",
            )
            Transition.objects.create(
                name="驳回",
                workflow_id=str(workflow.id),
                source_state_id=str(init_state.id),
                destination_state_id=str(reject_state.id),
                attribute_type_id=2,
            )

        return workflow, init_state, reject_state

    def test_update_other_out_status_raises_stock_insufficient_error(self):
        other_out = OtherOut.objects.create(
            number="OUT001",
            type="other",
            warehouse=self.warehouse,
            out_date=date(2026, 3, 24),
            status="pending",
        )
        OtherOutItem.objects.create(
            other_out=other_out,
            goods=self.goods,
            unit=self.unit,
            quantity=5,
            price=Decimal("10.00"),
            amount=Decimal("50.00"),
        )

        with self.assertRaises(BusinessException) as ctx:
            update_other_out_status(self._request(), other_out.id, StatusUpdateSchema(status="approved"))

        self.assertEqual(ctx.exception.code, int(ErrorCode.ERP_STOCK_INSUFFICIENT))
        other_out.refresh_from_db()
        self.inventory.refresh_from_db()
        self.assertEqual(other_out.status, "pending")
        self.assertEqual(self.inventory.total_quantity, 2)

    def test_sales_out_approval_auto_splits_fifo_batches(self):
        batch_goods = Goods.objects.create(
            number="G-BATCH-001",
            name="批次商品",
            unit=self.unit,
            enable_batch_control=True,
        )
        inventory = Inventory.objects.create(
            warehouse=self.warehouse,
            goods=batch_goods,
            initial_quantity=10,
            total_quantity=10,
            has_stock=True,
        )
        first_batch = Batch.objects.create(
            number="BATCH-001",
            warehouse=self.warehouse,
            goods=batch_goods,
            inventory=inventory,
            initial_quantity=4,
            total_quantity=4,
            remain_quantity=4,
            quantity_out=0,
            production_date=date(2026, 1, 1),
        )
        second_batch = Batch.objects.create(
            number="BATCH-002",
            warehouse=self.warehouse,
            goods=batch_goods,
            inventory=inventory,
            initial_quantity=6,
            total_quantity=6,
            remain_quantity=6,
            quantity_out=0,
            production_date=date(2026, 1, 2),
        )
        sales_out = SalesOut.objects.create(
            number="SO-OUT-FIFO-001",
            # 数据权限按 creator_field='sys_creator_id' 过滤，不写会被判 403
            sys_creator=self.user,
            client=Client.objects.create(number="C-BATCH-001", name="批次客户"),
            warehouse=self.warehouse,
            out_date=date(2026, 3, 24),
            status="pending",
        )
        SalesOutItem.objects.create(
            sales_out=sales_out,
            goods=batch_goods,
            unit=self.unit,
            quantity=7,
            price=Decimal("10.00"),
            total_amount=Decimal("70.00"),
        )

        update_sales_out_status(self._request(), sales_out.id, StatusUpdateSchema(status="approved"))

        sales_out.refresh_from_db()
        inventory.refresh_from_db()
        first_batch.refresh_from_db()
        second_batch.refresh_from_db()
        flows = list(
            StockFlow.objects.filter(order_type="sales_out", order_id=str(sales_out.id))
            .order_by("flow_date", "sys_create_datetime")
        )

        self.assertEqual(sales_out.status, "approved")
        self.assertEqual(inventory.total_quantity, 3)
        self.assertEqual(len(flows), 2)
        self.assertEqual(flows[0].batch_id, first_batch.id)
        self.assertEqual(flows[0].change_quantity, -4)
        self.assertEqual(flows[1].batch_id, second_batch.id)
        self.assertEqual(flows[1].change_quantity, -3)
        self.assertEqual(first_batch.remain_quantity, 0)
        self.assertEqual(second_batch.remain_quantity, 3)

    def test_reverse_stock_flow_twice_raises_rollback_conflict(self):
        flow = StockFlow.objects.create(
            flow_date=datetime(2026, 3, 24, 10, 0, 0),
            warehouse=self.warehouse,
            goods=self.goods,
            business_type="other_in",
            order_type="other_in",
            order_id="doc-1",
            order_number="IN001",
            before_quantity=0,
            change_quantity=2,
            after_quantity=2,
            price=Decimal("10.00"),
            amount=Decimal("20.00"),
        )

        reverse_stock_flow(self._request(), flow.id, StockFlowReverseIn(remark="第一次红冲"))

        with self.assertRaises(BusinessException) as ctx:
            reverse_stock_flow(self._request(), flow.id, StockFlowReverseIn(remark="第二次红冲"))

        self.assertEqual(ctx.exception.code, int(ErrorCode.ERP_ROLLBACK_CONFLICT))
        flow.refresh_from_db()
        self.assertTrue(flow.is_reversed)

    def test_create_business_ticket_auto_approves_when_no_workflow_binding(self):
        payment = Payment.objects.create(
            number="PAY-NO-WF-001",
            supplier=Supplier.objects.create(number="S001-NO-WF", name="免审供应商"),
            account=Account.objects.create(
                number="A001-NO-WF",
                name="免审账户",
                type="bank_account",
                balance_amount=Decimal("100.00"),
                initial_balance_amount=Decimal("100.00"),
                has_balance=True,
            ),
            payment_date=date(2026, 3, 24),
            total_amount=Decimal("30.00"),
            status="draft",
        )

        response = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                business_type="payment",
                business_id=str(payment.id),
                title="付款单审批",
                data={},
            ),
        )

        payment.refresh_from_db()
        self.assertEqual(payment.status, "approved")
        self.assertEqual(response["ticket_id"], "")
        self.assertEqual(response["business_status"], "approved")

    def test_create_business_ticket_raises_pending_exists_when_duplicate_submission(self):
        workflow = Workflow.objects.create(name="财务审批", description="财务审批流")
        payment = Payment.objects.create(
            number="PAY-WF-001",
            supplier=Supplier.objects.create(number="S002", name="审批供应商"),
            account=Account.objects.create(
                number="A010",
                name="审批账户",
                type="bank_account",
                balance_amount=Decimal("100.00"),
                initial_balance_amount=Decimal("100.00"),
                has_balance=True,
            ),
            payment_date=date(2026, 3, 24),
            total_amount=Decimal("30.00"),
            status="draft",
        )
        ticket = TicketRecord.objects.create(
            title="付款单审批",
            workflow_id=str(workflow.id),
            sn="WF20260324001",
            state_id="state-1",
            participant_type_id=1,
            participant=self.user.username,
            relation=self.user.username,
        )
        TicketCustomField.objects.create(
            name="business_type",
            field_key="business_type",
            ticket_id=ticket.id,
            field_type_id=5,
            text_value="payment",
        )
        TicketCustomField.objects.create(
            name="business_id",
            field_key="business_id",
            ticket_id=ticket.id,
            field_type_id=5,
            text_value=payment.id,
        )
        TicketApprovalRecord.objects.create(
            ticket=ticket,
            workflow_id=str(workflow.id),
            state_id="state-1",
            state_name="待审批",
            approver_type_id=1,
            approver=self.user.username,
            approver_name=self.user.username,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
            batch_no=1,
            is_required=True,
        )

        with self.assertRaises(BusinessException) as ctx:
            create_business_ticket(
                self._request(),
                BusinessTicketCreateIn(
                    workflow_id=str(workflow.id),
                    business_type="payment",
                    business_id=str(payment.id),
                    title="再次提交审批",
                    data={},
                ),
            )

        self.assertEqual(ctx.exception.code, int(ErrorCode.WORKFLOW_PENDING_EXISTS))

    def test_create_business_ticket_and_approve_syncs_purchase_order_status(self):
        workflow, _, _ = self._create_workflow_with_single_approver(self.user.username)
        supplier = Supplier.objects.create(number="S003", name="采购审批供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("128.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单审批",
                data={},
            ),
        )

        purchase_order.refresh_from_db()
        self.assertEqual(purchase_order.status, "pending")

        approve_ticket(
            self._request(),
            business_ticket["ticket_id"],
            ApprovalActionIn(ticket_id=business_ticket["ticket_id"], action="approve", comment="同意"),
        )

        purchase_order.refresh_from_db()
        self.assertEqual(purchase_order.status, "approved")

    def test_create_business_ticket_uses_business_binding_when_workflow_not_provided(self):
        workflow, _, _ = self._create_workflow_with_single_approver(self.user.username)
        WorkflowBusinessBinding.objects.create(
            business_type="purchase_order",
            workflow=workflow,
            enabled=True,
            priority=1,
        )
        supplier = Supplier.objects.create(number="S003A", name="绑定采购供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-BIND-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("88.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单绑定审批",
                data={},
            ),
        )

        self.assertEqual(business_ticket["workflow_id"], str(workflow.id))
        purchase_order.refresh_from_db()
        self.assertEqual(purchase_order.status, "pending")

    def test_serial_batch_creates_next_approver_and_then_finishes(self):
        second_user = User.objects.create(username="workflow_reviewer", password="secret")
        workflow = Workflow.objects.create(name="串行审批流", description="串行审批流")
        init_state = State.objects.create(
            name="一级审批",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=1,
            participant=self.user.username,
        )
        end_state = State.objects.create(
            name="审批结束",
            workflow_id=str(workflow.id),
            type_id=2,
            participant_type_id=0,
            participant="",
        )
        Transition.objects.create(
            name="同意",
            workflow_id=str(workflow.id),
            source_state_id=str(init_state.id),
            destination_state_id=str(end_state.id),
            attribute_type_id=1,
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=init_state,
            batch_no=1,
            batch_name="串行一级审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_SERIAL,
            approver_type_id=1,
            approvers=f"{self.user.username},{second_user.username}",
            pass_condition=100,
        )

        supplier = Supplier.objects.create(number="S003B", name="串行供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-SERIAL-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("188.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单串行审批",
                data={},
            ),
        )

        ticket = TicketRecord.objects.get(id=business_ticket["ticket_id"])
        pending_records = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        )
        self.assertEqual(pending_records.count(), 1)
        self.assertEqual(pending_records.first().approver, self.user.username)

        approve_ticket(
            self._request(),
            business_ticket["ticket_id"],
            ApprovalActionIn(ticket_id=business_ticket["ticket_id"], action="approve", comment="一级通过"),
        )

        purchase_order.refresh_from_db()
        self.assertEqual(purchase_order.status, "pending")
        pending_records = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        )
        self.assertEqual(pending_records.count(), 1)
        self.assertEqual(pending_records.first().approver, second_user.username)

        approve_ticket(
            self._request(second_user),
            business_ticket["ticket_id"],
            ApprovalActionIn(ticket_id=business_ticket["ticket_id"], action="approve", comment="二级通过"),
        )

        purchase_order.refresh_from_db()
        self.assertEqual(purchase_order.status, "approved")

    def test_multi_state_workflow_creates_next_state_approval_records(self):
        second_user = User.objects.create(username="workflow_finance", password="secret")
        workflow = Workflow.objects.create(name="多节点审批流", description="多节点审批流")
        first_state = State.objects.create(
            name="部门审批",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=1,
            participant=self.user.username,
        )
        second_state = State.objects.create(
            name="财务审批",
            workflow_id=str(workflow.id),
            type_id=0,
            participant_type_id=1,
            participant=second_user.username,
        )
        end_state = State.objects.create(
            name="审批结束",
            workflow_id=str(workflow.id),
            type_id=2,
            participant_type_id=0,
            participant="",
        )
        Transition.objects.create(
            name="一级同意",
            workflow_id=str(workflow.id),
            source_state_id=str(first_state.id),
            destination_state_id=str(second_state.id),
            attribute_type_id=1,
        )
        Transition.objects.create(
            name="二级同意",
            workflow_id=str(workflow.id),
            source_state_id=str(second_state.id),
            destination_state_id=str(end_state.id),
            attribute_type_id=1,
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=first_state,
            batch_no=1,
            batch_name="部门审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_PARALLEL,
            approver_type_id=1,
            approvers=self.user.username,
            pass_condition=100,
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=second_state,
            batch_no=1,
            batch_name="财务审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_PARALLEL,
            approver_type_id=1,
            approvers=second_user.username,
            pass_condition=100,
        )

        supplier = Supplier.objects.create(number="S003C", name="多节点供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-MULTI-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("288.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单多节点审批",
                data={},
            ),
        )

        approve_ticket(
            self._request(),
            business_ticket["ticket_id"],
            ApprovalActionIn(ticket_id=business_ticket["ticket_id"], action="approve", comment="部门通过"),
        )

        ticket = TicketRecord.objects.get(id=business_ticket["ticket_id"])
        self.assertEqual(ticket.state_id, str(second_state.id))
        pending_records = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        )
        self.assertEqual(pending_records.count(), 1)
        self.assertEqual(pending_records.first().approver, second_user.username)

    def test_approval_batch_schema_supports_datetime_fields(self):
        workflow = Workflow.objects.create(name="审批批次输出", description="审批批次输出")
        state = State.objects.create(
            name="部门审批",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=1,
            participant=self.user.username,
        )
        batch = TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=state,
            batch_no=1,
            batch_name="一级审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_PARALLEL,
            approver_type_id=1,
            approvers=self.user.username,
            pass_condition=100,
        )

        payload = ApprovalBatchSchemaOut.model_validate(batch, from_attributes=True)
        self.assertIsNotNone(payload.sys_create_datetime)
        self.assertIsNotNone(payload.sys_update_datetime)

    def test_role_based_approval_batch_resolves_role_users(self):
        role = Role.objects.create(name="采购经理", code="purchase_manager")
        reviewer = User.objects.create(username="role_reviewer", password="secret")
        reviewer.core_roles.add(role)

        workflow = Workflow.objects.create(name="角色审批流", description="角色审批流")
        init_state = State.objects.create(
            name="角色审批",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=4,
            participant=str(role.id),
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=init_state,
            batch_no=1,
            batch_name="角色审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_PARALLEL,
            approver_type_id=4,
            approvers=str(role.id),
            pass_condition=100,
        )

        supplier = Supplier.objects.create(number="S003D", name="角色审批供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-ROLE-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("188.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单角色审批",
                data={},
            ),
        )

        ticket = TicketRecord.objects.get(id=business_ticket["ticket_id"])
        pending_records = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        )
        self.assertEqual(pending_records.count(), 1)
        self.assertEqual(pending_records.first().approver, reviewer.username)

    def test_current_dept_manager_approval_batch_resolves_dept_lead(self):
        dept_lead = User.objects.create(username="dept_lead", password="secret", name="本级经理")
        dept = Dept.objects.create(name="销售一部", code="SALES-1", lead=dept_lead)

        self.user.dept = dept
        self.user.save(update_fields=["dept", "sys_update_datetime"])

        workflow = Workflow.objects.create(name="本级部门审批流", description="本级部门审批流")
        init_state = State.objects.create(
            name="本级部门审批",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=7,
            participant="",
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=init_state,
            batch_no=1,
            batch_name="本级部门审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_PARALLEL,
            approver_type_id=7,
            approvers="",
            pass_condition=100,
        )

        supplier = Supplier.objects.create(number="S003F", name="本级审批供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-DEPT-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("199.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单本级部门审批",
                data={},
            ),
        )

        ticket = TicketRecord.objects.get(id=business_ticket["ticket_id"])
        pending_record = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        ).first()

        self.assertIsNotNone(pending_record)
        self.assertEqual(pending_record.approver, dept_lead.username)
        self.assertEqual(pending_record.approver_name, dept_lead.name)

    def test_upper_dept_manager_approval_batch_resolves_parent_lead(self):
        parent_lead = User.objects.create(username="parent_lead", password="secret", name="上级经理")
        parent_dept = Dept.objects.create(name="采购中心", code="PUR", lead=parent_lead)
        child_dept = Dept.objects.create(name="采购一部", code="PUR-1", parent=parent_dept)

        self.user.dept = child_dept
        self.user.save(update_fields=["dept", "sys_update_datetime"])

        workflow = Workflow.objects.create(name="上级部门审批流", description="上级部门审批流")
        init_state = State.objects.create(
            name="上级部门审批",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=5,
            participant="",
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=init_state,
            batch_no=1,
            batch_name="上级部门审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_PARALLEL,
            approver_type_id=5,
            approvers="",
            pass_condition=100,
        )

        supplier = Supplier.objects.create(number="S003E", name="上级审批供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-PARENT-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("199.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单上级部门审批",
                data={},
            ),
        )

        ticket = TicketRecord.objects.get(id=business_ticket["ticket_id"])
        pending_record = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        ).first()

        self.assertIsNotNone(pending_record)
        self.assertEqual(pending_record.approver, parent_lead.username)
        self.assertEqual(pending_record.approver_name, parent_lead.name)

    def test_empty_start_state_auto_skips_to_first_approval_node(self):
        workflow = Workflow.objects.create(name="空开始节点审批流", description="空开始节点审批流")
        start_state = State.objects.create(
            name="开始",
            workflow_id=str(workflow.id),
            type_id=1,
            participant_type_id=0,
            participant="",
        )
        approval_state = State.objects.create(
            name="部门审批",
            workflow_id=str(workflow.id),
            type_id=0,
            participant_type_id=1,
            participant=self.user.username,
        )
        end_state = State.objects.create(
            name="结束",
            workflow_id=str(workflow.id),
            type_id=2,
            participant_type_id=0,
            participant="",
        )
        Transition.objects.create(
            name="进入审批",
            workflow_id=str(workflow.id),
            source_state_id=str(start_state.id),
            destination_state_id=str(approval_state.id),
            attribute_type_id=1,
        )
        Transition.objects.create(
            name="审批通过",
            workflow_id=str(workflow.id),
            source_state_id=str(approval_state.id),
            destination_state_id=str(end_state.id),
            attribute_type_id=1,
        )
        TicketApprovalBatch.objects.create(
            workflow=workflow,
            state=approval_state,
            batch_no=1,
            batch_name="一级审批",
            approval_mode=TicketApprovalBatch.APPROVAL_MODE_PARALLEL,
            approver_type_id=1,
            approvers=self.user.username,
            pass_condition=100,
        )

        supplier = Supplier.objects.create(number="S003F", name="空开始节点供应商")
        purchase_order = PurchaseOrder.objects.create(
            number="PO-WF-START-001",
            supplier=supplier,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("166.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="purchase_order",
                business_id=str(purchase_order.id),
                title="采购订单空开始节点审批",
                data={},
            ),
        )

        ticket = TicketRecord.objects.get(id=business_ticket["ticket_id"])
        pending_record = TicketApprovalRecord.objects.filter(
            ticket=ticket,
            status=TicketApprovalRecord.APPROVAL_STATUS_PENDING,
        ).first()

        self.assertEqual(ticket.state_id, str(approval_state.id))
        self.assertIsNotNone(pending_record)
        self.assertEqual(pending_record.approver, self.user.username)
        purchase_order.refresh_from_db()
        self.assertEqual(purchase_order.status, "pending")

    def test_reject_ticket_syncs_sales_order_status_back_to_draft(self):
        workflow, _, reject_state = self._create_workflow_with_single_approver(self.user.username, with_reject_transition=True)
        customer = Client.objects.create(number="C002", name="销售审批客户")
        sales_order = SalesOrder.objects.create(
            number="SO-WF-001",
            client=customer,
            warehouse=self.warehouse,
            order_date=date(2026, 3, 24),
            total_amount=Decimal("256.00"),
            status="draft",
        )

        business_ticket = create_business_ticket(
            self._request(),
            BusinessTicketCreateIn(
                workflow_id=str(workflow.id),
                business_type="sales_order",
                business_id=str(sales_order.id),
                title="销售订单审批",
                data={},
            ),
        )

        sales_order.refresh_from_db()
        self.assertEqual(sales_order.status, "pending")

        reject_ticket(
            self._request(),
            business_ticket["ticket_id"],
            ApprovalActionIn(ticket_id=business_ticket["ticket_id"], action="reject", comment="退回修改"),
        )

        sales_order.refresh_from_db()
        self.assertEqual(sales_order.status, "draft")
        ticket = TicketRecord.objects.get(id=business_ticket["ticket_id"])
        self.assertEqual(ticket.state_id, str(reject_state.id))

    def test_purchase_in_approve_and_cancel_syncs_inventory_and_stock_flows(self):
        supplier = Supplier.objects.create(number="S004", name="采购入库供应商")
        purchase_in = PurchaseIn.objects.create(
            number="PIN-001",
            # 数据权限按 creator_field='sys_creator_id' 过滤
            sys_creator=self.user,
            supplier=supplier,
            warehouse=self.warehouse,
            in_date=date(2026, 3, 24),
            total_amount=Decimal("50.00"),
            status="pending",
        )
        PurchaseInItem.objects.create(
            purchase_in=purchase_in,
            goods=self.goods,
            unit=self.unit,
            quantity=5,
            price=Decimal("10.00"),
            total_amount=Decimal("50.00"),
        )

        update_purchase_in_status(self._request(), purchase_in.id, StatusUpdateSchema(status="approved"))

        purchase_in.refresh_from_db()
        inventory = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        flows = StockFlow.objects.filter(order_type="purchase_in", order_id=str(purchase_in.id)).order_by("flow_date")

        self.assertEqual(purchase_in.status, "approved")
        self.assertEqual(inventory.total_quantity, 7)
        self.assertEqual(flows.count(), 1)
        self.assertEqual(flows.first().change_quantity, 5)
        self.assertFalse(flows.first().is_reversed)

        update_purchase_in_status(self._request(), purchase_in.id, StatusUpdateSchema(status="cancelled"))

        purchase_in.refresh_from_db()
        inventory.refresh_from_db()
        flows = StockFlow.objects.filter(order_type="purchase_in", order_id=str(purchase_in.id)).order_by("flow_date")
        original_flow = flows.filter(reverse_flow__isnull=True).first()
        reverse_flow = flows.filter(reverse_flow=original_flow).first()

        self.assertEqual(purchase_in.status, "cancelled")
        self.assertEqual(inventory.total_quantity, 2)
        self.assertEqual(flows.count(), 2)
        self.assertTrue(original_flow.is_reversed)
        self.assertIsNotNone(reverse_flow)
        self.assertEqual(reverse_flow.change_quantity, -5)

    def test_sales_out_approve_and_cancel_syncs_inventory_and_stock_flows(self):
        customer = Client.objects.create(number="C003", name="销售出库客户")
        sales_out = SalesOut.objects.create(
            number="SOUT-001",
            # 数据权限按 creator_field='sys_creator_id' 过滤
            sys_creator=self.user,
            client=customer,
            warehouse=self.warehouse,
            out_date=date(2026, 3, 24),
            total_amount=Decimal("30.00"),
            status="pending",
        )
        SalesOutItem.objects.create(
            sales_out=sales_out,
            goods=self.goods,
            unit=self.unit,
            quantity=2,
            price=Decimal("15.00"),
            total_amount=Decimal("30.00"),
        )

        update_sales_out_status(self._request(), sales_out.id, StatusUpdateSchema(status="approved"))

        sales_out.refresh_from_db()
        inventory = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        flows = StockFlow.objects.filter(order_type="sales_out", order_id=str(sales_out.id)).order_by("flow_date")

        self.assertEqual(sales_out.status, "approved")
        self.assertEqual(inventory.total_quantity, 0)
        self.assertEqual(flows.count(), 1)
        self.assertEqual(flows.first().change_quantity, -2)
        self.assertFalse(flows.first().is_reversed)

        update_sales_out_status(self._request(), sales_out.id, StatusUpdateSchema(status="cancelled"))

        sales_out.refresh_from_db()
        inventory.refresh_from_db()
        flows = StockFlow.objects.filter(order_type="sales_out", order_id=str(sales_out.id)).order_by("flow_date")
        original_flow = flows.filter(reverse_flow__isnull=True).first()
        reverse_flow = flows.filter(reverse_flow=original_flow).first()

        self.assertEqual(sales_out.status, "cancelled")
        self.assertEqual(inventory.total_quantity, 2)
        self.assertEqual(flows.count(), 2)
        self.assertTrue(original_flow.is_reversed)
        self.assertIsNotNone(reverse_flow)
        self.assertEqual(reverse_flow.change_quantity, 2)

    def test_purchase_return_approve_and_cancel_syncs_inventory_and_stock_flows(self):
        supplier = Supplier.objects.create(number="S005", name="采购退货供应商")
        purchase_return = PurchaseReturn.objects.create(
            number="PRET-001",
            # 数据权限按 creator_field='sys_creator_id' 过滤
            sys_creator=self.user,
            supplier=supplier,
            warehouse=self.warehouse,
            return_date=date(2026, 3, 24),
            total_amount=Decimal("12.00"),
            status="pending",
            # S82 退货来源强制校验：本用例只验证库存/流水联动，
            # 显式声明无来源例外，否则审批时 assert_*_approvable 复检会被拒
            orphan_allowed=True,
            orphan_reason="存量夹具：验证审批库存/流水联动，不涉及来源绑定",
        )
        PurchaseReturnItem.objects.create(
            purchase_return=purchase_return,
            goods=self.goods,
            unit=self.unit,
            quantity=1,
            price=Decimal("12.00"),
            total_amount=Decimal("12.00"),
        )

        update_purchase_return_status(self._request(), purchase_return.id, StatusUpdateSchema(status="approved"))

        purchase_return.refresh_from_db()
        inventory = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        flows = StockFlow.objects.filter(order_type="purchase_return", order_id=str(purchase_return.id)).order_by("flow_date")

        self.assertEqual(purchase_return.status, "approved")
        self.assertEqual(inventory.total_quantity, 1)
        self.assertEqual(flows.count(), 1)
        self.assertEqual(flows.first().change_quantity, -1)

        update_purchase_return_status(self._request(), purchase_return.id, StatusUpdateSchema(status="cancelled"))

        purchase_return.refresh_from_db()
        inventory.refresh_from_db()
        flows = StockFlow.objects.filter(order_type="purchase_return", order_id=str(purchase_return.id)).order_by("flow_date")
        original_flow = flows.filter(reverse_flow__isnull=True).first()
        reverse_flow = flows.filter(reverse_flow=original_flow).first()

        self.assertEqual(purchase_return.status, "cancelled")
        self.assertEqual(inventory.total_quantity, 2)
        self.assertEqual(flows.count(), 2)
        self.assertTrue(original_flow.is_reversed)
        self.assertEqual(reverse_flow.change_quantity, 1)

    def test_sales_return_approve_and_cancel_syncs_inventory_and_stock_flows(self):
        customer = Client.objects.create(number="C004", name="销售退货客户")
        sales_return = SalesReturn.objects.create(
            number="SRET-001",
            # 数据权限按 creator_field='sys_creator_id' 过滤
            sys_creator=self.user,
            client=customer,
            warehouse=self.warehouse,
            return_date=date(2026, 3, 24),
            total_amount=Decimal("18.00"),
            status="pending",
            # S82 退货来源强制校验：同上，显式无来源例外
            orphan_allowed=True,
            orphan_reason="存量夹具：验证审批库存/流水联动，不涉及来源绑定",
        )
        SalesReturnItem.objects.create(
            sales_return=sales_return,
            goods=self.goods,
            unit=self.unit,
            quantity=3,
            price=Decimal("6.00"),
            total_amount=Decimal("18.00"),
        )

        update_sales_return_status(self._request(), sales_return.id, StatusUpdateSchema(status="approved"))

        sales_return.refresh_from_db()
        inventory = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        flows = StockFlow.objects.filter(order_type="sales_return", order_id=str(sales_return.id)).order_by("flow_date")

        self.assertEqual(sales_return.status, "approved")
        self.assertEqual(inventory.total_quantity, 5)
        self.assertEqual(flows.count(), 1)
        self.assertEqual(flows.first().change_quantity, 3)

        update_sales_return_status(self._request(), sales_return.id, StatusUpdateSchema(status="cancelled"))

        sales_return.refresh_from_db()
        inventory.refresh_from_db()
        flows = StockFlow.objects.filter(order_type="sales_return", order_id=str(sales_return.id)).order_by("flow_date")
        original_flow = flows.filter(reverse_flow__isnull=True).first()
        reverse_flow = flows.filter(reverse_flow=original_flow).first()

        self.assertEqual(sales_return.status, "cancelled")
        self.assertEqual(inventory.total_quantity, 2)
        self.assertEqual(flows.count(), 2)
        self.assertTrue(original_flow.is_reversed)
        self.assertEqual(reverse_flow.change_quantity, -3)

    def test_transfer_order_complete_and_cancel_syncs_both_warehouses_and_stock_flows(self):
        target_warehouse = Warehouse.objects.create(number="W002", name="目标仓库")
        TransferOrder.objects.filter().count()
        transfer_order = TransferOrder.objects.create(
            number="TR-001",
            out_warehouse=self.warehouse,
            in_warehouse=target_warehouse,
            transfer_date=date(2026, 3, 24),
            total_quantity=1,
            status="transferring",
        )
        TransferOrderItem.objects.create(
            transfer_order=transfer_order,
            goods=self.goods,
            unit=self.unit,
            quantity=1,
        )

        update_transfer_order_status(self._request(), transfer_order.id, StatusUpdateSchema(status="completed"))

        transfer_order.refresh_from_db()
        out_inventory = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        in_inventory = Inventory.objects.get(warehouse=target_warehouse, goods=self.goods)
        flows = StockFlow.objects.filter(order_type="transfer_order", order_id=str(transfer_order.id)).order_by("flow_date")

        self.assertEqual(transfer_order.status, "completed")
        self.assertEqual(out_inventory.total_quantity, 1)
        self.assertEqual(in_inventory.total_quantity, 1)
        self.assertEqual(flows.count(), 2)
        self.assertEqual(sorted(flow.change_quantity for flow in flows), [-1, 1])

        update_transfer_order_status(self._request(), transfer_order.id, StatusUpdateSchema(status="cancelled"))

        transfer_order.refresh_from_db()
        out_inventory.refresh_from_db()
        in_inventory.refresh_from_db()
        flows = StockFlow.objects.filter(order_type="transfer_order", order_id=str(transfer_order.id))

        self.assertEqual(transfer_order.status, "cancelled")
        self.assertEqual(out_inventory.total_quantity, 2)
        self.assertEqual(in_inventory.total_quantity, 0)
        self.assertEqual(flows.count(), 4)
        self.assertEqual(flows.filter(is_reversed=True).count(), 2)

    def test_transfer_order_complete_auto_splits_fifo_batches(self):
        target_warehouse = Warehouse.objects.create(number="W003", name="批次目标仓库")
        batch_goods = Goods.objects.create(
            number="GD-TR-BATCH",
            name="调拨批次商品",
            unit=self.unit,
            enable_batch_control=True,
        )
        out_inventory = Inventory.objects.create(
            warehouse=self.warehouse,
            goods=batch_goods,
            initial_quantity=10,
            total_quantity=10,
            has_stock=True,
        )
        Batch.objects.create(
            number="TB-001",
            warehouse=self.warehouse,
            goods=batch_goods,
            inventory=out_inventory,
            initial_quantity=4,
            total_quantity=4,
            remain_quantity=4,
            quantity_out=0,
            production_date=date(2026, 1, 1),
        )
        Batch.objects.create(
            number="TB-002",
            warehouse=self.warehouse,
            goods=batch_goods,
            inventory=out_inventory,
            initial_quantity=6,
            total_quantity=6,
            remain_quantity=6,
            quantity_out=0,
            production_date=date(2026, 1, 2),
        )
        transfer_order = TransferOrder.objects.create(
            number="TR-FIFO-001",
            out_warehouse=self.warehouse,
            in_warehouse=target_warehouse,
            transfer_date=date(2026, 3, 24),
            total_quantity=7,
            status="approved",
        )
        TransferOrderItem.objects.create(
            transfer_order=transfer_order,
            goods=batch_goods,
            unit=self.unit,
            quantity=7,
        )

        update_transfer_order_status(self._request(), transfer_order.id, StatusUpdateSchema(status="completed"))

        transfer_order.refresh_from_db()
        out_inventory.refresh_from_db()
        in_inventory = Inventory.objects.get(warehouse=target_warehouse, goods=batch_goods)
        source_batches = list(Batch.objects.filter(warehouse=self.warehouse, goods=batch_goods).order_by("number"))
        target_batches = list(Batch.objects.filter(warehouse=target_warehouse, goods=batch_goods).order_by("number"))
        flows = list(
            StockFlow.objects.filter(order_type="transfer_order", order_id=str(transfer_order.id))
            .order_by("flow_date", "sys_create_datetime")
        )

        self.assertEqual(transfer_order.status, "completed")
        self.assertEqual(out_inventory.total_quantity, 3)
        self.assertEqual(in_inventory.total_quantity, 7)
        self.assertEqual(len(source_batches), 2)
        self.assertEqual(source_batches[0].quantity_out, 4)
        self.assertEqual(source_batches[1].quantity_out, 3)
        self.assertEqual(len(target_batches), 2)
        self.assertEqual(target_batches[0].number, "TB-001")
        self.assertEqual(target_batches[0].remain_quantity, 4)
        self.assertEqual(target_batches[1].number, "TB-002")
        self.assertEqual(target_batches[1].remain_quantity, 3)
        self.assertEqual(len(flows), 4)
        self.assertEqual([flow.business_type for flow in flows], ["transfer_out", "transfer_in", "transfer_out", "transfer_in"])

    def test_transfer_inbound_does_not_inflate_source_batch(self):
        """
        手工指定批次调拨时，入库必须在**目标仓**新建批次承接。

        旧实现把来源批次ID当 preferred_batch_id 传给入库侧，ensure_in_batch 会按 id
        直接取到来源仓的批次并把数量加回去：调拨完来源仓批次反而变多、目标仓没库存。
        """
        target_warehouse = Warehouse.objects.create(number="W004", name="指定批次目标仓")
        batch_goods = Goods.objects.create(
            number="GD-TR-FIXED",
            name="指定批次商品",
            unit=self.unit,
            enable_batch_control=True,
        )
        out_inventory = Inventory.objects.create(
            warehouse=self.warehouse,
            goods=batch_goods,
            initial_quantity=10,
            total_quantity=10,
            has_stock=True,
        )
        source_batch = Batch.objects.create(
            number="TS-001",
            warehouse=self.warehouse,
            goods=batch_goods,
            inventory=out_inventory,
            initial_quantity=10,
            total_quantity=10,
            remain_quantity=10,
            quantity_out=0,
            production_date=date(2026, 1, 1),
        )
        transfer_order = TransferOrder.objects.create(
            number="TR-FIXED-001",
            out_warehouse=self.warehouse,
            in_warehouse=target_warehouse,
            transfer_date=date(2026, 3, 24),
            total_quantity=6,
            status="approved",
        )
        TransferOrderItem.objects.create(
            transfer_order=transfer_order,
            goods=batch_goods,
            unit=self.unit,
            quantity=6,
            batch=source_batch,
        )

        update_transfer_order_status(self._request(), transfer_order.id, StatusUpdateSchema(status="completed"))

        source_batch.refresh_from_db()
        out_inventory.refresh_from_db()
        # 来源仓：只减不加，批次总量不能被入库“加回来”
        self.assertEqual(source_batch.quantity_out, 6)
        self.assertEqual(source_batch.total_quantity, 10)
        self.assertEqual(source_batch.remain_quantity, 4)
        self.assertEqual(out_inventory.total_quantity, 4)

        # 目标仓：按同一批次号新建批次承接
        target_batches = list(Batch.objects.filter(warehouse=target_warehouse, goods=batch_goods))
        self.assertEqual(len(target_batches), 1)
        self.assertEqual(target_batches[0].number, "TS-001")
        self.assertEqual(target_batches[0].remain_quantity, 6)
        self.assertEqual(
            Inventory.objects.get(warehouse=target_warehouse, goods=batch_goods).total_quantity,
            6,
        )


class DashboardDataConsistencyTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username="dashboard_tester", password="secret")
        cls.warehouse = Warehouse.objects.create(number="WD01", name="驾驶舱仓库")
        cls.account = Account.objects.create(
            number="AD01",
            name="驾驶舱账户",
            type="bank_account",
            balance_amount=Decimal("500.00"),
            initial_balance_amount=Decimal("500.00"),
            has_balance=True,
        )
        cls.customer = Client.objects.create(number="CD01", name="驾驶舱客户", initial_arrears_amount=Decimal("10.00"))
        cls.supplier = Supplier.objects.create(number="SD01", name="驾驶舱供应商", initial_arrears_amount=Decimal("20.00"))
        cls.unit = GoodsUnit.objects.create(name="套")
        cls.goods = Goods.objects.create(number="GD01", name="驾驶舱商品", unit=cls.unit)
        cls.inventory = Inventory.objects.create(
            warehouse=cls.warehouse,
            goods=cls.goods,
            initial_quantity=2,
            total_quantity=2,
            has_stock=True,
        )

    def _request(self):
        return SimpleNamespace(auth=self.user)

    def test_dashboard_overview_uses_active_business_statuses_only(self):
        today = date.today()
        approved_sales = SalesOrder.objects.create(
            number="SO-DASH-OK",
            client=self.customer,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("88.00"),
            status="approved",
        )
        SalesOrder.objects.create(
            number="SO-DASH-DRAFT",
            client=self.customer,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("999.00"),
            status="draft",
        )
        approved_purchase = PurchaseOrder.objects.create(
            number="PO-DASH-OK",
            supplier=self.supplier,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("66.00"),
            status="completed",
        )
        PurchaseOrder.objects.create(
            number="PO-DASH-CANCEL",
            supplier=self.supplier,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("777.00"),
            status="cancelled",
        )
        Receipt.objects.create(
            number="REC-DASH-001",
            client=self.customer,
            account=self.account,
            receipt_date=today,
            total_amount=Decimal("30.00"),
            received_amount=Decimal("30.00"),
            status="completed",
        )
        Payment.objects.create(
            number="PAY-DASH-001",
            supplier=self.supplier,
            account=self.account,
            payment_date=today,
            total_amount=Decimal("20.00"),
            paid_amount=Decimal("20.00"),
            status="completed",
        )

        overview = get_dashboard_overview(self._request())

        self.assertEqual(overview["today_sales_amount"], Decimal("88.00"))
        self.assertEqual(overview["today_purchase_amount"], Decimal("66.00"))
        self.assertEqual(overview["sales_order_count"], 1)
        self.assertEqual(overview["purchase_order_count"], 1)
        # S115 审计#13：欠款口径已收敛到 AR/AP 子账（出入库口径）。
        # 本用例只有期初欠款、没有出库/入库单，订单金额与收付款
        # 均不影响欠款展示（旧订单口径会算出 68/66）。
        self.assertEqual(overview["receivable_amount"], Decimal("10.00"))
        self.assertEqual(overview["payable_amount"], Decimal("20.00"))
        self.assertEqual(str(approved_sales.status), "approved")
        self.assertEqual(str(approved_purchase.status), "completed")

    def test_dashboard_trends_and_rankings_ignore_draft_orders(self):
        today = date.today()
        approved_sales = SalesOrder.objects.create(
            number="SO-RANK-OK",
            client=self.customer,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("50.00"),
            status="approved",
        )
        draft_sales = SalesOrder.objects.create(
            number="SO-RANK-DRAFT",
            client=self.customer,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("500.00"),
            status="draft",
        )
        SalesOrderItem.objects.create(
            sales_order=approved_sales,
            goods=self.goods,
            unit=self.unit,
            quantity=2,
            price=Decimal("25.00"),
            total_amount=Decimal("50.00"),
        )
        SalesOrderItem.objects.create(
            sales_order=draft_sales,
            goods=self.goods,
            unit=self.unit,
            quantity=20,
            price=Decimal("25.00"),
            total_amount=Decimal("500.00"),
        )
        approved_purchase = PurchaseOrder.objects.create(
            number="PO-RANK-OK",
            supplier=self.supplier,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("40.00"),
            status="approved",
        )
        draft_purchase = PurchaseOrder.objects.create(
            number="PO-RANK-DRAFT",
            supplier=self.supplier,
            warehouse=self.warehouse,
            order_date=today,
            total_amount=Decimal("400.00"),
            status="draft",
        )
        PurchaseOrderItem.objects.create(
            purchase_order=approved_purchase,
            goods=self.goods,
            unit=self.unit,
            quantity=1,
            price=Decimal("40.00"),
            total_amount=Decimal("40.00"),
        )
        PurchaseOrderItem.objects.create(
            purchase_order=draft_purchase,
            goods=self.goods,
            unit=self.unit,
            quantity=10,
            price=Decimal("40.00"),
            total_amount=Decimal("400.00"),
        )

        trends = get_dashboard_trends(self._request(), 7)
        rankings = get_dashboard_rankings(self._request(), 5)
        today_point = next(point for point in trends["points"] if point.date == today)

        self.assertEqual(today_point.sales_amount, Decimal("50.00"))
        self.assertEqual(today_point.purchase_amount, Decimal("40.00"))
        self.assertEqual(rankings["top_goods"][0].amount, Decimal("50.00"))
        self.assertEqual(rankings["top_goods"][0].quantity, 2)
        self.assertEqual(rankings["top_clients"][0].amount, Decimal("50.00"))
        self.assertEqual(rankings["top_suppliers"][0].amount, Decimal("40.00"))

    def test_dashboard_stale_warnings_use_last_stock_flow_time(self):
        batch_goods = Goods.objects.create(number="GD-ST-01", name="呆滞商品", unit=self.unit, enable_batch_control=True)
        inventory = Inventory.objects.create(
            warehouse=self.warehouse,
            goods=batch_goods,
            initial_quantity=5,
            total_quantity=5,
            has_stock=True,
        )
        stale_batch = Batch.objects.create(
            number="B-ST-OLD",
            warehouse=self.warehouse,
            goods=batch_goods,
            inventory=inventory,
            initial_quantity=5,
            total_quantity=5,
            remain_quantity=5,
            quantity_out=0,
        )
        recent_batch = Batch.objects.create(
            number="B-ST-NEW",
            warehouse=self.warehouse,
            goods=batch_goods,
            inventory=inventory,
            initial_quantity=5,
            total_quantity=5,
            remain_quantity=5,
            quantity_out=0,
        )
        Batch.objects.filter(id=stale_batch.id).update(create_time=datetime(2025, 11, 1, 10, 0, 0))
        Batch.objects.filter(id=recent_batch.id).update(create_time=datetime(2025, 11, 1, 10, 0, 0))
        StockFlow.objects.create(
            flow_date=datetime.combine(date.today() - timedelta(days=5), time(10, 0, 0)),
            warehouse=self.warehouse,
            goods=batch_goods,
            batch=recent_batch,
            business_type="other_in",
            order_type="other_in",
            order_id="stale-check-1",
            order_number="ST-001",
            before_quantity=0,
            change_quantity=5,
            after_quantity=5,
            price=Decimal("10.00"),
            amount=Decimal("50.00"),
        )

        warnings = get_dashboard_warnings(self._request())

        stale_card = next(card for card in warnings["cards"] if card.key == "stale")
        stale_items = [item for item in warnings["items"] if item.key == "stale"]

        self.assertEqual(stale_card.count, 1)
        self.assertEqual(len(stale_items), 1)
        self.assertEqual(stale_items[0].business_number, "B-ST-OLD")

    def test_stock_check_complete_and_cancel_syncs_inventory_and_stock_flows(self):
        stock_check = StockCheckOrder.objects.create(
            number="SC-001",
            # 盘点单数据权限按 owner_field='handler' 过滤（存用户ID字符串）
            handler=str(self.user.id),
            warehouse=self.warehouse,
            check_date=date(2026, 3, 24),
            profit_quantity=1,
            profit_amount=Decimal("5.00"),
            loss_quantity=2,
            loss_amount=Decimal("10.00"),
            status="approved",
        )
        StockCheckOrderItem.objects.create(
            stock_check_order=stock_check,
            goods=self.goods,
            unit=self.unit,
            book_quantity=2,
            check_quantity=3,
            diff_quantity=1,
            type="profit",
            price=Decimal("5.00"),
            amount=Decimal("5.00"),
        )
        StockCheckOrderItem.objects.create(
            stock_check_order=stock_check,
            goods=self.goods,
            unit=self.unit,
            book_quantity=2,
            check_quantity=0,
            diff_quantity=-2,
            type="loss",
            price=Decimal("5.00"),
            amount=Decimal("10.00"),
        )

        update_stock_check_status(self._request(), stock_check.id, StatusUpdateSchema(status="completed"))

        stock_check.refresh_from_db()
        inventory = Inventory.objects.get(warehouse=self.warehouse, goods=self.goods)
        flows = StockFlow.objects.filter(order_type="stock_check", order_id=str(stock_check.id)).order_by("flow_date")

        self.assertEqual(stock_check.status, "completed")
        self.assertEqual(inventory.total_quantity, 1)
        self.assertEqual(flows.count(), 2)
        self.assertEqual(sorted(flow.change_quantity for flow in flows), [-2, 1])

        update_stock_check_status(self._request(), stock_check.id, StatusUpdateSchema(status="cancelled"))

        stock_check.refresh_from_db()
        inventory.refresh_from_db()
        flows = StockFlow.objects.filter(order_type="stock_check", order_id=str(stock_check.id))

        self.assertEqual(stock_check.status, "cancelled")
        self.assertEqual(inventory.total_quantity, 2)
        self.assertEqual(flows.count(), 4)
        self.assertEqual(flows.filter(is_reversed=True).count(), 2)
