#!/usr/bin/env python
# -*- coding: utf-8 -*-
from core.dept.dept_model import Dept
from core.dict.dict_model import Dict
from core.dict_item.dict_item_model import DictItem
from core.menu.menu_model import Menu
from core.message.announcement_model import Announcement, AnnouncementRead
from core.message.message_model import Message
from core.permission.permission_model import Permission
from core.post.post_model import Post
from core.role.role_model import Role
from core.user.user_model import User
from core.erp.base_model import Warehouse, Client, Supplier, BankAccount, Account, ChargeItem, TaxRate
from core.erp.number_service import DocumentNumberSequence
from core.erp.opening_model import OpeningLock
from core.erp.goods_model import GoodsCategory, GoodsUnit, GoodsBrand, Goods, GoodsImage, Batch, Inventory
from core.erp.inventory_health_model import InventoryHealthAlert
from core.erp.purchase_model import PurchaseOrder, PurchaseOrderItem, PurchaseIn, PurchaseInItem, PurchaseReturn, PurchaseReturnItem
from core.erp.sales_model import SalesOrder, SalesOrderItem, SalesOut, SalesOutItem, SalesReturn, SalesReturnItem
from core.erp.stock_operation_model import OtherIn, OtherInItem, OtherOut, OtherOutItem, TransferOrder, TransferOrderItem, StockCheckOrder, StockCheckOrderItem
from core.erp.stock_flow_model import StockFlow
from core.erp.finance_model import Payment, PaymentItem, Receipt, ReceiptItem, Charge, AccountTransfer
from core.erp.ledger_model import (
    AccountBook,
    AccountingProject,
    AccountSubject,
    Voucher,
    VoucherAttachment,
    VoucherEntry,
    AccountingPeriod,
    SubjectBalance,
    ReportLineMap,
    JournalEntry,
    FixedAsset,
    TaxEstimate,
    VoucherTemplate,
    BankStatementLine,
    FixedAssetChange,
    BadDebtProvision,
    ExpenseAllocation,
    ExpenseAllocationLine,
)
from core.erp.writeoff_model import WriteOff
from core.erp.arap_model import AdvanceApplication, AdvanceApplicationLine, AdvanceBalance
from core.erp.finance_audit_model import FinanceAuditLog
from core.erp.finance_sync_model import AccountSubjectMap, FinanceSyncLog
from core.erp.invoice_model import TaxInvoice, TaxInvoiceItem, TaxInvoiceAttachment
from core.erp.manufacture_model import (
    Bom,
    BomItem,
    BomSubstitute,
    WorkOrder,
    WorkOrderIssue,
    WorkOrderIssueLine,
    WorkOrderMaterial,
)
from core.erp.routing_model import (
    OpTransfer,
    Routing,
    RoutingOp,
    ShopReport,
    WorkCalendar,
    WorkCalendarDay,
    WorkCenter,
    WorkOrderOp,
    Workshop,
)
from core.erp.cost_alloc_model import (
    EquivalentFactor,
    LaborRate,
    WoCostAlloc,
    WoCostAllocLine,
)
from core.erp.barcode_model import BarcodeRule, BatchBarcode, WorkOrderBarcode
from core.erp.mrp_model import (
    DemandSource,
    MpsPlan,
    MpsPlanLine,
    MrpException,
    MrpRun,
    MrpSuggestion,
)
from core.erp.subcontract_model import (
    SubcontractByproduct,
    SubcontractIssue,
    SubcontractIssueLine,
    SubcontractLoss,
    SubcontractOrder,
    SubcontractReceipt,
)
from core.erp.qc_model import QcAqlPlan, QcDefectStat, QcGateConfig, QcOrder, QcOrderLine
from core.erp.schedule_model import ScheduleRun
from core.erp.equipment_model import Equipment, EquipmentEvent, OeeRecord
from core.erp.mfg_ext_model import (
    Factory,
    ManufactureSetting,
    OverIssueRequest,
    OverIssueRequestLine,
    PlanParam,
    StandardCost,
    StandardCostReval,
    WorkOrderChangeLog,
)
from core.erp.ecn_model import EcnExecItem, EcnOrder
from core.erp.drawing_model import DrawingDoc
from core.erp.rfq_model import RfqOrder, RfqLine, RfqQuoteLine
from core.erp.supplier_score_model import SupplierScoreCard
from core.erp.portal_model import SupplierPortalUser, SupplierAsn, SupplierAsnLine
from core.erp.event_model import EventLog
from core.erp.shipment_model import Shipment, ShipmentTrace
from core.erp.reconcile_model import InventoryReconcileSnapshot
from core.erp.todo_model import TodoCenterSnapshot
from core.erp.wms_model import StockLocationQty, StorageLocation
from core.erp.wave_pick_model import WavePick, WavePickLine, WavePickOrder
from core.erp.app_auth_model import AppGrant, ConnectedApp
from core.erp.uom_model import GoodsUnitConversion
from core.erp.project_model import (
    BusinessProject,
    ProjectAlert,
    ProjectBudgetChangeLog,
    ProjectBudgetLine,
    ProjectBudgetSnapshot,
    ProjectMember,
    ProjectRisk,
    ProjectTimesheet,
    ProjectWbs,
    ProjectMilestone,
    ProjectReceiptPlan,
    ProjectRevenueConfirm,
)
from core.hr.employee_model import Employee
from core.hr.attendance_model import AttendanceDay
from core.hr.payroll_model import PayrollAccrual, PayrollAccrualLine
from core.hr.headcount_model import HeadcountQuota, WageYearCap, EmployeeChangeLog
from core.hr.payment_model import PayrollPayment
from core.hr.cadre_model import CadreAppointment
from core.hr.transfer_model import EmployeeTransfer
from core.hr.social_scheme_model import SocialContributionScheme, EmployeeSocialProfile
from core.hr.leave_model import LeaveRecord
from core.hr.contract_model import LaborContract
from core.hr.probation_model import ProbationConfirm
from core.workflow.workflow_models import Workflow, WorkflowAdmin, State, Transition, CustomField, WorkflowScript, CustomNotice, WorkflowUserPermission, WorkflowBusinessBinding
from core.workflow.ticket_models import (
    TicketRecord,
    TicketFlowLog,
    TicketCustomField,
    TicketUser,
    TicketApprovalRecord,
    TicketApprovalBatch,
    WorkflowApprovalNotifyLog,
)
from core.pos.pos_model import PosCart, PosOrder,PosOrderItem,PosPayment,PosCustomer,PosCoupon,PosPointsRecord,PosRefund,PosCheckoutRecord,PosInventoryLog,PosBalanceRecord,PosAuthLog,PosGrouponWriteOff,PosGrouponDealMap
from core.pos.payment_model import PosGatewayPayment, PosGatewayRefund
from core.pos.store_model import PosStore
from core.system_config.system_config_model import SystemConfigItem
from core.crm.crm_model import (
    CrmAccountProfile,
    CrmContact,
    CrmLead,
    CrmOpportunityStage,
    CrmOpportunity,
    CrmActivity,
    CrmTicket,
    CrmTagRule,
    CrmSegment,
    CrmAssignRule,
    CrmWecomContactWay,
    CrmWecomCorpTag,
    CrmWecomMaterial,
    CrmWecomGroupChat,
    CrmWecomGroupJoinWay,
    CrmWecomMassTask,
    CrmWecomMomentTask,
    CrmWecomTransferLog,
    CrmNotifyPolicy,
    CrmNotifyLog,
    CrmQuote,
    CrmQuoteLine,
    CrmLostReason,
    CrmOwnerTarget,
)
from core.ai.ai_models import AiSession, AiMessage, AiAuditLog
