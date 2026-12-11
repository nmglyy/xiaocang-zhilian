#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
菜单 name → 该页会调用的 API 路径前缀。

匹配规则（见 match_menu_for_path）：
- 完整相等，或 prefix + '/' / '{' 后接子路径
- 不用裸 startswith，避免 /api/core/goods 误匹配 /api/core/goods-category
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

# menu.name -> API path prefixes（OpenAPI 全路径，挂在 /api/core 下）
MENU_API_PREFIXES: Dict[str, List[str]] = {
    # —— 系统 ——
    "新用户管理": ["/api/core/user", "/api/core/userinfo", "/api/core/user-all", "/api/core/change-password"],
    "SystemRole": ["/api/core/role"],
    "SystemMenu": ["/api/core/menu"],
    "SystemDept": ["/api/core/dept"],
    "SystemPermission": ["/api/core/permission"],
    "SystemPost": ["/api/core/post"],
    "SystemDict": ["/api/core/dict", "/api/core/dict_item", "/api/core/dict-item"],
    "LoginLog": ["/api/core/login_log", "/api/core/login-log"],
    "FileManager": ["/api/core/file_manager", "/api/core/file-manager"],
    "ServerMonitor": ["/api/core/server_monitor", "/api/core/server-monitor"],
    "RedisMoniter": ["/api/core/redis_monitor", "/api/core/redis-monitor"],
    "RedisManagement": ["/api/core/redis_manager", "/api/core/redis-manager"],
    "DatabaseMonitor": ["/api/core/database_monitor", "/api/core/database-monitor"],
    "DatabaseManagement": ["/api/core/database_manager", "/api/core/database-manager"],
    "RDBManagement": ["/api/core/database_manager", "/api/core/database-manager"],
    "SystemWorkflow": ["/api/core/workflow", "/api/core/ticket"],
    "SystemConfig": [
        "/api/core/system-config",
        "/api/core/dingtalk-sync",
        "/api/core/wecom-sync",
        "/api/core/feishu-sync",
    ],
    "AnnouncementManage": ["/api/core/announcement"],
    "AnnouncementList": ["/api/core/announcement"],
    "Message": ["/api/core/message"],
    "MessageList": ["/api/core/message"],
    "scheduledTasks": ["/api/scheduler"],
    # —— ERP 基础 ——
    "ErpWarehouse": ["/api/core/warehouse", "/api/core/warehouseall"],
    "ErpClient": ["/api/core/client", "/api/core/client-options"],
    "ErpSupplier": ["/api/core/supplier", "/api/core/supplier-options"],

    # —— SRM（顶级 /srm · 供应商协同，S27） ——
    "HrRoot": [
        "/api/core/hr/employees",
        "/api/core/hr/transfers",
        "/api/core/hr/labor-contracts",
        "/api/core/hr/probation-confirms",
        "/api/core/hr/oa-notify",
        "/api/core/hr/attendance-days",
        "/api/core/hr/leave-records",
        "/api/core/hr/payroll-accruals",
        "/api/core/hr/labor-payroll-diff",
        "/api/core/hr/headcount-quotas",
        "/api/core/hr/wage-caps",
        "/api/core/hr/control-strategy",
        "/api/core/hr/payroll-payments",
        "/api/core/hr/social-remittances",
        "/api/core/hr/social-schemes",
        "/api/core/hr/employee-social-profiles",
        "/api/core/hr/job-requisitions",
        "/api/core/hr/candidates",
        "/api/core/hr/performance-results",
    ],
    "HrEmployee": [
        "/api/core/hr/employees",
        "/api/core/hr/transfers",
        "/api/core/hr/labor-contracts",
        "/api/core/hr/probation-confirms",
        "/api/core/hr/cadre-appointments",
        "/api/core/hr/performance-results",
        "/api/core/hr/employee-social-profiles",
    ],
    "HrTransfer": [
        "/api/core/hr/transfers",
        "/api/core/hr/employees",
        "/api/core/dept",
        "/api/core/post",
    ],
    "HrContract": [
        "/api/core/hr/labor-contracts",
        "/api/core/hr/employees",
        "/api/core/hr/oa-notify",
    ],
    "HrProbation": [
        "/api/core/hr/probation-confirms",
        "/api/core/hr/employees",
    ],
    "HrSocialScheme": [
        "/api/core/hr/social-schemes",
        "/api/core/hr/employee-social-profiles",
        "/api/core/hr/employees",
        "/api/core/hr/payroll-accruals",
    ],
    "HrAttendance": [
        "/api/core/hr/attendance-days",
        "/api/core/hr/leave-records",
        "/api/core/hr/employees",
    ],
    "HrLeave": [
        "/api/core/hr/leave-records",
        "/api/core/hr/employees",
        "/api/core/hr/attendance-days",
    ],
    "HrPayroll": [
        "/api/core/hr/payroll-accruals",
        "/api/core/hr/labor-payroll-diff",
        "/api/core/hr/employees",
        "/api/core/hr/wage-caps",
        "/api/core/hr/control-strategy",
        "/api/core/hr/payroll-payments",
        "/api/core/hr/cadre-appointments",
        "/api/core/hr/social-schemes",
        "/api/core/hr/employee-social-profiles",
    ],
    "HrCadre": [
        "/api/core/hr/cadre-appointments",
        "/api/core/hr/employees",
        "/api/core/hr/performance-results",
    ],
    "HrPerformance": [
        "/api/core/hr/performance-results",
        "/api/core/hr/employees",
        "/api/core/hr/cadre-appointments",
    ],
    "HrPayrollPay": [
        "/api/core/hr/payroll-payments",
        "/api/core/hr/payroll-accruals",
        "/api/core/account",
        "/api/core/account-options",
    ],
    "HrSocialRemit": [
        "/api/core/hr/social-remittances",
        "/api/core/hr/payroll-accruals",
        "/api/core/account",
        "/api/core/account-options",
    ],
    "HrRecruit": [
        "/api/core/hr/job-requisitions",
        "/api/core/hr/candidates",
        "/api/core/hr/employees",
        "/api/core/dept",
        "/api/core/post",
    ],
    "HrHeadcount": [
        "/api/core/hr/headcount-quotas",
        "/api/core/hr/wage-caps",
        "/api/core/hr/control-strategy",
        "/api/core/hr/employees",
        "/api/core/dept",
        "/api/core/post",
    ],
    "SrmRoot": [
        "/api/core/srm/supplier",
        "/api/core/supplier",
    ],
    "ErpSrmSupplierGrade": [
        "/api/core/srm/supplier",
        "/api/core/supplier",
    ],
    "ErpSrmRfq": [
        "/api/core/srm/rfq",
        "/api/core/supplier-options",
        "/api/core/warehouseall",
    ],
    "ErpSrmSupplierScore": [
        "/api/core/srm/supplier",
        "/api/core/srm/score",
        "/api/core/supplier",
    ],
    "ErpSrmPortalAccount": [
        "/api/core/srm/portal-account",
        "/api/core/supplier",
    ],
    "ErpSrmAsn": [
        "/api/core/srm/asn",
        "/api/core/purchase-in",
    ],
    "ErpAccount": ["/api/core/account", "/api/core/account-options", "/api/core/bank-account"],
    "ErpChargeItem": ["/api/core/charge-item", "/api/core/charge-item-options"],
    "ErpTaxRate": ["/api/core/tax-rate", "/api/core/tax-rate-options"],
    "ErpOpening": ["/api/core/erp/opening"],
    # —— 商品 ——
    "ErpGoodsList": ["/api/core/goods", "/api/core/goods-all", "/api/core/goods-image"],
    "ErpGoodsCategory": [
        "/api/core/goods-category",
        "/api/core/goods-category-tree",
        "/api/core/goods-category-options",
    ],
    "ErpGoodsUnit": ["/api/core/goods-unit", "/api/core/goods-unit-options"],
    "ErpGoodsInventory": ["/api/core/inventory", "/api/core/warnings"],
    "ErpGoodsBatch": ["/api/core/batch"],
    # —— 采购 / 销售 ——
    "ErpPurchaseOrder": ["/api/core/purchase-order"],
    "ErpPurchaseIn": ["/api/core/purchase-in"],
    "ErpPurchaseReturn": ["/api/core/purchase-return", "/api/core/refunds"],
    "ErpSalesOrder": ["/api/core/sales-order"],
    "ErpSalesOut": ["/api/core/sales-out", "/api/core/shipment"],
    "ErpSalesReturn": ["/api/core/sales-return", "/api/core/refunds"],
    # —— 仓储 ——
    "ErpStockIn": ["/api/core/stock-in"],
    "ErpStockOut": ["/api/core/stock-out"],
    "ErpStockTransfer": ["/api/core/stock-transfer"],
    "ErpStockCheck": ["/api/core/stock-check"],
    "ErpStockFlow": ["/api/core/stock-flow"],
    "ErpLocation": [
        "/api/core/storage-location",
        "/api/core/location-stock",
        "/api/core/warehouseall",
    ],
    "ErpLocationReconcile": [
        "/api/core/location-stock",
        "/api/core/batch-stock",
        "/api/core/inventory/negative",
        "/api/core/reconcile",
        "/api/core/warehouseall",
    ],
    "ErpEventLogs": ["/api/core/event-logs"],
    # S63 波次拣货：页面还要拉仓库下拉（warehouseall）
    "ErpWavePick": ["/api/core/wave-pick", "/api/core/warehouseall"],
    # S106 应用管理：管理端点全在 /api/appauth 前缀下
    "ErpAppManager": ["/api/appauth"],
    # —— 财务（出纳 / 往来 / 总账 / 扩展）——
    "ErpFinanceDashboard": [
        "/api/core/ledger/dashboard",
        "/api/core/ledger/features",
    ],
    "ErpBossDashboard": ["/api/core/ledger/boss-dashboard"],
    "ErpAccountBooks": ["/api/core/ledger/books"],
    "ErpReceipt": ["/api/core/receipt"],
    "ErpPayment": ["/api/core/payment"],
    "ErpCharge": ["/api/core/charge"],
    "ErpAccountTransfer": ["/api/core/account-transfer"],
    "ErpCashJournal": ["/api/core/ledger/journals"],
    "ErpBankJournal": ["/api/core/ledger/journals"],
    "ErpBankReconciliation": [
        "/api/core/ledger/bank-statements",
        "/api/core/ledger/bank-reconciliation",
        "/api/core/ledger/import/bank-statements",
        "/api/core/ledger/import/template",
    ],
    "ErpBadDebtProvision": [
        "/api/core/ledger/bad-debt/preview",
        "/api/core/ledger/bad-debt/provision",
        "/api/core/ledger/bad-debt/void",
        "/api/core/ledger/bad-debt/records",
    ],
    "ErpClientReceivable": [
        "/api/core/finance/client-receivable",
        "/api/core/finance/open-items",
        "/api/core/finance/advance",
        "/api/core/finance/statement",
        "/api/core/finance/writeoff",
    ],
    "ErpSupplierPayable": [
        "/api/core/finance/supplier-payable",
        "/api/core/finance/open-items",
        "/api/core/finance/advance",
        "/api/core/finance/statement",
        "/api/core/finance/writeoff",
    ],
    "ErpLedgerSubjects": [
        "/api/core/ledger/subjects",
        "/api/core/ledger/import/subjects",
        "/api/core/ledger/import/template",
    ],
    "ErpAccountingProjects": ["/api/core/ledger/projects"],
    "ErpExpenseAllocation": ["/api/core/ledger/expense-allocations"],
    "ErpOpeningBalances": ["/api/core/ledger/opening-balances"],
    "ErpLedgerVouchers": [
        "/api/core/ledger/vouchers",
        "/api/core/ledger/voucher-templates",
        "/api/core/ledger/export/vouchers",
        "/api/core/ledger/import/vouchers",
        "/api/core/ledger/import/template",
    ],
    "ErpTrialBalance": ["/api/core/ledger/trial-balance"],
    "ErpAccountingPeriod": ["/api/core/ledger/periods"],
    "ErpLedgerReports": [
        "/api/core/ledger/reports",
        "/api/core/ledger/export/subject-balance",
    ],
    "ErpTaxInvoice": [
        "/api/core/tax-invoice",
        "/api/core/invoice",
        "/api/core/ledger/tax-invoices",
    ],
    "ErpFixedAssets": [
        "/api/core/ledger/fixed-assets",
        "/api/core/ledger/fixed-assets/depreciation-detail",
    ],
    "ErpTaxEstimate": [
        "/api/core/ledger/tax-estimates",
        "/api/core/ledger/tax-worksheet",
    ],
    "ErpFinanceSubjectMap": [
        "/api/core/ledger/finance-sync/subject-maps",
        "/api/core/ledger/finance-sync/test-connection",
    ],
    "ErpFinanceSyncLogs": ["/api/core/ledger/finance-sync/logs"],
    "ErpFinanceAuditLogs": ["/api/core/finance/audit-logs"],
    # —— PLM（顶级 /plm） ——
    "PlmRoot": ["/api/core/bom", "/api/core/routing", "/api/core/ecn", "/api/core/drawing"],
    "PlmOverview": [
        "/api/core/plm/overview",
        "/api/core/plm/structure-check",
        "/api/core/bom",
        "/api/core/ecn",
        "/api/core/drawing",
    ],
    "PlmStructureCheck": [
        "/api/core/plm/structure-check",
        "/api/core/plm/structure-gate/:id",
        "/api/core/plm/overview",
        "/api/core/bom",
        "/api/core/routing",
        "/api/core/drawing",
    ],
    "PlmDrawing": [
        "/api/core/drawing",
        "/api/core/drawing/:id",
        "/api/core/drawing/:id/submit",
        "/api/core/drawing/:id/approve",
        "/api/core/drawing/:id/reject",
        "/api/core/drawing/:id/release",
        "/api/core/drawing/:id/obsolete",
        "/api/core/file_manager/upload",
        "/api/core/file_manager/proxy/:id",
        "/api/core/file_manager/stream/:id",
        "/api/core/file_manager/file_info/:id",
        "/api/core/bom",
        "/api/core/routing",
        "/api/core/pm/projects/all",
    ],
    "PlmProductDocs": [
        "/api/core/plm/product/:id/documents",
        "/api/core/drawing",
        "/api/core/goods",
    ],
    "ErpBom": [
        "/api/core/bom",
        "/api/core/bom/:id/explode",
        "/api/core/plm/structure-gate/:id",
        "/api/core/drawing",
        "/api/core/ecn",
        "/api/core/ecn/:id/impact",
        "/api/core/ecn/:id/submit",
        "/api/core/ecn/:id/approve",
        "/api/core/ecn/:id/reject",
        "/api/core/ecn/:id/to-ecn",
        "/api/core/ecn/:id/post",
        "/api/core/ecn/:id/void",
        "/api/core/pm/projects/all",
    ],
    "ErpRouting": ["/api/core/routing", "/api/core/drawing"],

    # —— 生产（顶级 /manufacture · ERP 计划与制令） ——
    "ErpManufacture": ["/api/core/work-order", "/api/core/manufacture"],
    "ErpManufactureOverview": ["/api/core/manufacture/overview", "/api/core/work-order"],
    "ErpManufactureShortage": ["/api/core/manufacture/shortage", "/api/core/work-order"],
    # —— MES（顶级 /mes） ——
    "MesRoot": [
        "/api/core/mes/dashboard",
        "/api/core/mes/dispatch",
        "/api/core/work-order",
        "/api/core/shop-report",
    ],
    "MesDashboard": [
        "/api/core/mes/dashboard",
        "/api/core/manufacture/overview",
        "/api/core/equipment",
        "/api/core/oee-record",
    ],
    "MesDispatch": [
        "/api/core/mes/dispatch",
        "/api/core/mes/dispatch/:id/claim",
        "/api/core/mes/defect-to-ecn",
        "/api/core/work-order",
        "/api/core/ecn",
    ],
    "ErpWorkCenter": ["/api/core/work-center", "/api/core/workshop"],
    "ErpWorkCalendar": ["/api/core/work-calendar"],
    "ErpWorkOrder": [
        "/api/core/work-order",
        "/api/core/plm/structure-gate/:id",
        "/api/core/work-order/:id/issue",
        "/api/core/work-order/:id/issues",
        "/api/core/work-order/:id/returns",
        "/api/core/work-order/:id/shortage",
        "/api/core/work-order/:id/release",
        "/api/core/work-order/:id/complete",
        "/api/core/work-order/:id/close",
        "/api/core/work-order/:id/cancel",
        "/api/core/work-order/:id/rework",
        "/api/core/work-order/:id/change",
        "/api/core/work-order/:id/change-logs",
        "/api/core/work-order/:id/report",
        "/api/core/work-order/:id/reports",
        "/api/core/work-order/:id/reports/:id/void",
        "/api/core/work-order/:id/transfer",
        "/api/core/work-order/:id/transfers",
        "/api/core/work-order/:id/transfers/:id/void",
        "/api/core/work-order/:id/ops/:id/skip",
        "/api/core/work-order/:id/cost-card",
        "/api/core/subcontract/op",
        "/api/core/over-issue",
        "/api/core/over-issue/:id/approve",
        "/api/core/over-issue/:id/reject",
        "/api/core/over-issue/:id/submit",
    ],
    "ErpShopReport": [
        "/api/core/work-order",
        "/api/core/work-order/:id/report",
        "/api/core/work-order/:id/reports",
        "/api/core/work-order/:id/reports/:id/void",
        "/api/core/work-order/:id/transfer",
        "/api/core/work-order/:id/transfers",
        "/api/core/work-order/:id/transfers/:id/void",
        "/api/core/work-order/:id/ops/:id/skip",
    ],
    "ErpLaborRate": [
        "/api/core/labor-rate",
        "/api/core/equivalent-factor",
        "/api/core/work-center",
    ],
    "ErpCostAlloc": [
        "/api/core/cost-alloc",
        "/api/core/cost-alloc/preview",
        "/api/core/cost-alloc/:id/post",
        "/api/core/cost-alloc/:id/void",
        "/api/core/work-order",
        "/api/core/work-order/:id/cost-card",
        "/api/core/labor-rate",
    ],
    "ErpBarcodePrint": [
        "/api/core/barcode-rule",
        "/api/core/barcode/print",
        "/api/core/work-order",
        "/api/core/work-order/:id/barcodes",
        "/api/core/work-order/:id/barcodes/generate",
    ],
    "ErpScanIssue": [
        "/api/core/barcode/resolve",
        "/api/core/work-order",
        "/api/core/work-order/:id/scan-issue-preview",
        "/api/core/work-order/:id/scan-issue/match",
        "/api/core/work-order/:id/scan-issue",
        "/api/core/work-order/:id/barcodes",
    ],
    "ErpScanReport": [
        "/api/core/barcode/resolve",
        "/api/core/work-order",
        "/api/core/work-order/:id/scan-report-preview",
        "/api/core/work-order/:id/scan-report",
        "/api/core/work-order/:id/barcodes",
        "/api/core/shop-report",
    ],
    "ErpBatchBarcode": [
        "/api/core/batch-barcode",
        "/api/core/batch-barcode/print",
        "/api/core/batch/:id/barcodes",
        "/api/core/batch/:id/barcodes/generate",
        "/api/core/batch",
        "/api/core/barcode/resolve",
    ],
    "ErpManufactureMobile": [
        "/api/core/barcode/resolve",
        "/api/core/work-order",
        "/api/core/work-order/:id/scan-issue-preview",
        "/api/core/work-order/:id/scan-issue",
        "/api/core/work-order/:id/scan-report-preview",
        "/api/core/work-order/:id/scan-report",
    ],
    "ErpDemandSource": [
        "/api/core/demand-source",
        "/api/core/demand-source/sync-sales",
    ],
    "ErpMps": ["/api/core/mps", "/api/core/mps/:id/lines/:id/lock"],
    "ErpMrp": [
        "/api/core/mrp/runs",
        "/api/core/mrp/run",
        "/api/core/mrp/release",
        "/api/core/mrp/exceptions/handle",
        "/api/core/mps",
        "/api/core/demand-source",
        "/api/core/work-order",
    ],
    "ErpLrp": [
        "/api/core/mrp/runs",
        "/api/core/mrp/run",
        "/api/core/mrp/release",
    ],
    "ErpSubcontract": [
        "/api/core/subcontract",
        "/api/core/subcontract/:id",
        "/api/core/subcontract/:id/confirm",
        "/api/core/subcontract/:id/cancel",
        "/api/core/subcontract/:id/issue",
        "/api/core/subcontract/:id/receive",
        "/api/core/subcontract/:id/close",
        "/api/core/subcontract/:id/loss",
        "/api/core/subcontract/:id/byproduct",
        "/api/core/subcontract/:id/to-purchase",
        "/api/core/subcontract/op",
        "/api/core/subcontract/payable-statement",
        "/api/core/work-order",
        "/api/core/supplier",
        "/api/core/supplier-options",
        "/api/core/warehouse",
    ],
    "ErpUomConversion": [
        "/api/core/uom-conversion",
        "/api/core/uom-conversion/:id",
        "/api/core/uom-conversion/convert",
        "/api/core/goods",
        "/api/core/goods-unit",
        "/api/core/goods-unit-options",
    ],
    "ErpQc": [
        "/api/core/qc",
        "/api/core/qc/:id",
        "/api/core/qc/:id/judge",
        "/api/core/qc/:id/cancel",
        "/api/core/qc/gate-config",
        "/api/core/qc/defect-stats",
        "/api/core/qc/trace",
        "/api/core/qc/aql-plan",
        "/api/core/qc/aql-plan/resolve",
        "/api/core/work-order",
        "/api/core/supplier-options",
    ],
    "ErpSchedule": [
        "/api/core/schedule/load",
        "/api/core/schedule/run",
        "/api/core/schedule/runs",
        "/api/core/schedule/runs/:id",
        "/api/core/schedule/work-order/:id",
        "/api/core/schedule/work-order/:id/priority",
        "/api/core/schedule/overload-hints",
        "/api/core/work-order",
        "/api/core/work-center",
    ],
    "ErpEquipment": [
        "/api/core/equipment",
        "/api/core/equipment/:id",
        "/api/core/equipment/:id/status",
        "/api/core/equipment/:id/events",
        "/api/core/equipment/:id/oee",
        "/api/core/equipment-oee",
        "/api/core/work-center",
    ],
    "ErpEquipmentOee": [
        "/api/core/oee-record",
        "/api/core/oee-record/:id",
        "/api/core/equipment",
    ],
    "ErpPlanParam": [
        "/api/core/plan-param",
        "/api/core/plan-param/:id",
        "/api/core/manufacture/setting",
        "/api/core/goods-category",
        "/api/core/goods-category-options",
    ],
    "ErpMfgAnalysis": [
        "/api/core/manufacture/report/efficiency-yield",
        "/api/core/manufacture/report/cost-analysis",
        "/api/core/manufacture/report/cost-variance",
        "/api/core/manufacture/report/bom-cost-rollup",
        "/api/core/work-order",
        "/api/core/work-center",
    ],
    "ErpMfgReports": [
        "/api/core/manufacture/report/wip-complete",
        "/api/core/manufacture/report/efficiency-yield",
        "/api/core/manufacture/report/cost-analysis",
        "/api/core/work-order",
        "/api/core/work-center",
    ],
    "ErpFactory": [
        "/api/core/factory",
        "/api/core/factory/active",
        "/api/core/factory/:id",
        "/api/core/workshop",
    ],
    "ErpAtpCtp": [
        "/api/core/manufacture/atp-ctp",
        "/api/core/plan-param",
        "/api/core/work-order",
    ],
    "ErpStandardCost": [
        "/api/core/standard-cost",
        "/api/core/standard-cost-reval",
        "/api/core/standard-cost-reval/:id/post",
        "/api/core/manufacture/report/bom-cost-rollup",
    ],
    "ErpEcn": [
        "/api/core/ecn",
        "/api/core/ecn/:id/impact",
        "/api/core/ecn/:id/submit",
        "/api/core/ecn/:id/approve",
        "/api/core/ecn/:id/reject",
        "/api/core/ecn/:id/to-ecn",
        "/api/core/ecn/:id/post",
        "/api/core/ecn/:id/void",
        "/api/core/ecn/:id/exec-checklist",
        "/api/core/ecn/exec-item",
        "/api/core/pm/projects/all",
        "/api/core/bom",
    ],
    "ErpEcnExec": [
        "/api/core/ecn/exec-overview",
        "/api/core/ecn/:id/exec-checklist",
        "/api/core/ecn/exec-item",
        # S49：整单指派 + 处理人候选
        "/api/core/ecn/exec-handlers",
        "/api/core/ecn/:id/exec-assign",
    ],
    "ErpOverIssue": [
        "/api/core/over-issue",
        "/api/core/over-issue/:id/submit",
        "/api/core/over-issue/:id/approve",
        "/api/core/over-issue/:id/reject",
        "/api/core/work-order",
        "/api/core/manufacture/setting",
    ],
    # —— 项目管理（顶级） ——
    "ErpProjectMgmt": [
        "/api/core/pm/projects",
        "/api/core/pm/portfolio",
        "/api/core/pm/alerts",
        "/api/core/pm/resources/load",
        "/api/core/pm/budgets",
        "/api/core/pm/timesheets",
        "/api/core/pm/milestones",
        "/api/core/pm/wbs",
        "/api/core/pm/members",
        "/api/core/pm/snapshots",
        "/api/core/pm/risks",
        "/api/core/pm/budget-adjustments",
        "/api/core/pm/contracts",
        "/api/core/pm/close-requests",
    ],
    "ErpProjectCockpit": [
        "/api/core/pm/portfolio",
        "/api/core/pm/alerts",
        "/api/core/pm/projects",
    ],
    "ErpBusinessProject": [
        "/api/core/pm/projects",
        "/api/core/pm/budgets",
        "/api/core/pm/timesheets",
        "/api/core/pm/milestones",
        "/api/core/pm/wbs",
        "/api/core/pm/members",
        "/api/core/pm/snapshots",
        "/api/core/pm/alerts",
    ],
    "ErpBusinessProjectDetail": [
        "/api/core/pm/projects",
        "/api/core/pm/budgets",
        "/api/core/pm/timesheets",
        "/api/core/pm/milestones",
        "/api/core/pm/wbs",
        "/api/core/pm/members",
        "/api/core/pm/snapshots",
        "/api/core/pm/alerts",
        "/api/core/pm/receipt-plans",
        "/api/core/pm/revenue-confirms",
        "/api/core/pm/risks",
        "/api/core/pm/budget-adjustments",
        "/api/core/pm/contracts",
        "/api/core/pm/close-requests",
    ],
    "ErpProjectAlerts": [
        "/api/core/pm/alerts",
        "/api/core/pm/projects",
    ],
    "ErpProjectResources": [
        "/api/core/pm/resources/load",
        "/api/core/pm/members",
        "/api/core/pm/timesheets",
        "/api/core/pm/projects",
    ],
    "ErpProjectRisks": [
        "/api/core/pm/risks",
        "/api/core/pm/projects",
    ],
    "ErpProjectAdjustments": [
        "/api/core/pm/budget-adjustments",
        "/api/core/pm/budgets",
        "/api/core/pm/projects",
    ],
    "ErpProjectContracts": [
        "/api/core/pm/contracts",
        "/api/core/pm/projects",
    ],
    "ErpProjectTimesheets": [
        "/api/core/pm/timesheets",
        "/api/core/pm/projects",
        "/api/core/hr/employees",
    ],
    "ErpProjectCloseRequests": [
        "/api/core/pm/close-requests",
        "/api/core/pm/projects",
    ],
    # —— 报表 / 驾驶舱 ——
    "ErpSalesReport": ["/api/core/statistic/sales", "/api/core/erp/statistic/sales"],
    "ErpPurchaseReport": ["/api/core/statistic/purchase", "/api/core/erp/statistic/purchase"],
    "ErpStockReport": ["/api/core/statistic/stock", "/api/core/erp/statistic/stock"],
    "ErpInventoryHealth": ["/api/core/inventory-health"],
    "ErpBatchReport": ["/api/core/statistic/batch", "/api/core/erp/statistic/batch"],
    "ErpFinanceStatistics": ["/api/core/statistic/finance", "/api/core/erp/statistic/finance"],
    "ErpGrossMargin": ["/api/core/statistic/gross-margin", "/api/core/erp/statistic/gross-margin"],
    "ErpAging": [
        "/api/core/statistic/aging",
        "/api/core/erp/statistic/aging",
        # 账龄页面实际调用的是 /api/core/report/aging/*（statistic_api 挂载在 /api/core）
        "/api/core/report/aging",
    ],
    "ErpTodoCenter": [
        "/api/core/todo-center",
        # 待办中心可就地「标记完成/指派」ECN 执行项；这是该能力必需的最小授权，
        # 不含 ECN 审批/生效，避免顺带放开整个变更单
        "/api/core/ecn/exec-item",
        "/api/core/ecn/exec-handlers",
        # S79：抽屉内批准/驳回超领、波次推审核（不含建波次/改库存）
        "/api/core/over-issue/:id/approve",
        "/api/core/over-issue/:id/reject",
        "/api/core/wave-pick/:id/push-approve",
    ],
    "ErpWarningCenter": ["/api/core/statistic/warning", "/api/core/erp/statistic/warning", "/api/core/warnings"],
    "Analytics": ["/api/core/erp/dashboard"],
    "Dashboard": ["/api/core/erp/dashboard"],
    # —— CRM ——
    "CrmWorkbench": ["/api/core/crm/workbench", "/api/core/crm/calendar"],
    "CrmAccount": ["/api/core/crm/account", "/api/core/crm/contact", "/api/core/crm/dedupe", "/api/core/crm/stage"],
    "CrmLead": ["/api/core/crm/lead"],
    "CrmOpportunity": ["/api/core/crm/opportunity", "/api/core/crm/stage"],
    "CrmQuote": ["/api/core/crm/quote"],
    "CrmActivity": ["/api/core/crm/activity"],
    "CrmVisit": ["/api/core/crm/visit"],
    "CrmCollection": ["/api/core/crm/collection"],
    "CrmPool": ["/api/core/crm/pool"],
    "CrmTicket": ["/api/core/crm/ticket"],
    "CrmEngineer": ["/api/core/crm/engineer"],
    "CrmCustomer360": ["/api/core/crm/customer"],
    "CrmDashboard": ["/api/core/crm/dashboard"],
    "CrmReport": ["/api/core/crm/report"],
    "CrmSegment": ["/api/core/crm/segment"],
    "CrmWecomOps": ["/api/core/crm/wecom"],
    "CrmContactWay": ["/api/core/crm/contact-way"],
    "CrmNotify": ["/api/core/crm/notify"],
    "CrmWecomSidebar": ["/api/core/crm/wecom-sidebar"],
    # —— POS ——
    "ErpPosStore": ["/api/pos/pos-store", "/api/pos/pos-stores"],
    "ErpPosCoupon": ["/api/pos/pos-coupon"],
    "ErpPosOrder": ["/api/pos/pos-order"],
    "ErpPosPayment": ["/api/pos/pos-payment"],
    "ErpPosRefund": ["/api/pos/pos-refund"],
    "ErpPosDayClose": ["/api/pos/day-close"],
    "ErpPosGrouponMap": ["/api/pos/groupon/deal-map"],
    "ErpPosConfig": ["/api/pos/pos-config"],
}


def _prefix_hits(path: str, prefix: str) -> bool:
    if path == prefix:
        return True
    if path.startswith(prefix + "/"):
        return True
    # OpenAPI 可能是 /api/core/goods{id} 少见；常见 /api/core/goods/{id}
    if path.startswith(prefix + "{"):
        return True
    return False


def match_menu_for_path(path: str) -> Optional[Tuple[str, str]]:
    """返回 (menu_name, matched_prefix)，最长前缀优先。"""
    matched = match_menus_for_path(path)
    if not matched:
        return None
    return matched[0]


def match_menus_for_path(path: str) -> List[Tuple[str, str]]:
    """
    返回所有「最长前缀并列」的 (menu_name, matched_prefix)。
    例：现金/银行日记账共用 /api/core/ledger/journals，两边菜单都挂权限。
    """
    best_score = -1
    hits: List[Tuple[str, str]] = []
    for menu_name, prefixes in MENU_API_PREFIXES.items():
        menu_best_prefix: Optional[str] = None
        menu_best_score = -1
        for prefix in prefixes:
            if not _prefix_hits(path, prefix):
                continue
            score = len(prefix)
            if score > menu_best_score:
                menu_best_score = score
                menu_best_prefix = prefix
        if menu_best_prefix is None:
            continue
        if menu_best_score > best_score:
            best_score = menu_best_score
            hits = [(menu_name, menu_best_prefix)]
        elif menu_best_score == best_score:
            hits.append((menu_name, menu_best_prefix))
    return hits


def build_permission_code(menu_name: str, method: str, path: str) -> str:
    """稳定唯一、且符合 code 字段约束（<=64，仅 [a-zA-Z0-9_:]）。"""
    import hashlib
    import re

    slug = path
    for p in ("/api/core/", "/api/scheduler/", "/api/"):
        if slug.startswith(p):
            slug = slug[len(p) :]
            break
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", slug).strip("_").lower()
    digest = hashlib.md5(f"{menu_name}|{method}|{path}".encode("utf-8")).hexdigest()[:6]
    core = f"{method.lower()}_{slug}"
    if len(core) > 57:
        core = core[:50]
    return f"{core}_{digest}"[:64]
