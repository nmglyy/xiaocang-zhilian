#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
幂等写入贸易型 ERP 菜单（进销存 + 顶级财务）。

用法:
  python manage.py seed_erp_menus
  python manage.py seed_erp_menus --assign-superadmin
  python manage.py seed_erp_menus --dry-run
"""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import transaction

from common.fu_cache import MenuCacheManager
from core.menu.menu_model import Menu


def _m(name, title, path, order, component="", icon="", type_="menu", children=None, hide_in_menu=False):
    return {
        "name": name,
        "title": title,
        "path": path,
        "type": type_,
        "component": component,
        "icon": icon,
        "order": order,
        "hideInMenu": hide_in_menu,
        "children": children or [],
    }


# 顶级：进销存(3) | PLM(4) | 生产计划与管理(5) | 车间执行MES(6) | 财务管理(7) | 项目管理(8) | 供应商协同(9) | 人力资源(10)
ERP_MENU_TREE = [
    _m(
        "ErpRoot",
        "进销存",
        "/erp",
        3,
        type_="catalog",
        icon="lucide:boxes",
        children=[
            _m(
                "ErpTodoCenter",
                "待办中心",
                "/erp/todo-center",
                5,
                "/_core/erp/report/todo-center/index",
                "lucide:list-todo",
            ),
            _m(
                "ErpBase",
                "基础资料",
                "/erp/base",
                10,
                type_="catalog",
                icon="lucide:database",
                children=[
                    _m("ErpWarehouse", "仓库", "/erp/base/warehouse", 10, "/_core/erp/base/warehouse/index", "lucide:warehouse"),
                    _m("ErpClient", "客户", "/erp/base/client", 20, "/_core/erp/base/client/index", "lucide:user-round"),
                    _m("ErpSupplier", "供应商", "/erp/base/supplier", 30, "/_core/erp/base/supplier/index", "lucide:factory"),
                    _m("ErpAccount", "结算账户", "/erp/base/account", 40, "/_core/erp/base/account/index", "lucide:landmark"),
                    _m("ErpChargeItem", "收支项目", "/erp/base/chargeitem", 50, "/_core/erp/base/chargeitem/index", "lucide:list-tree"),
                    _m("ErpTaxRate", "税率", "/erp/base/tax-rate", 55, "/_core/erp/base/tax-rate/index", "lucide:percent"),
                    _m("ErpOpening", "期初设置", "/erp/base/opening", 90, "/_core/erp/base/opening/index", "lucide:flag"),
                ],
            ),
            _m(
                "ErpGoods",
                "商品库存",
                "/erp/goods",
                20,
                type_="catalog",
                icon="lucide:package",
                children=[
                    _m("ErpGoodsList", "商品管理", "/erp/goods/list", 10, "/_core/erp/goods/index", "lucide:package-search"),
                    _m("ErpGoodsCategory", "商品分类", "/erp/goods/category", 20, "/_core/erp/goods/category", "lucide:folder-tree"),
                    _m("ErpGoodsBrand", "商品品牌", "/erp/goods/brand", 25, "/_core/erp/goods/brand", "lucide:badge"),
                    _m("ErpGoodsUnit", "计量单位", "/erp/goods/unit", 30, "/_core/erp/goods/unit", "lucide:ruler"),
                    _m("ErpGoodsInventory", "库存查询", "/erp/goods/inventory", 40, "/_core/erp/goods/inventory", "lucide:boxes"),
                    _m("ErpGoodsBatch", "批次管理", "/erp/goods/batch", 50, "/_core/erp/goods/batch", "lucide:layers"),
                ],
            ),
            _m(
                "ErpPurchase",
                "采购管理",
                "/erp/purchase",
                30,
                type_="catalog",
                icon="lucide:shopping-cart",
                children=[
                    _m("ErpPurchaseOrder", "采购订单", "/erp/purchase/order", 10, "/_core/erp/purchase/index", "lucide:file-text"),
                    _m("ErpPurchaseIn", "采购入库", "/erp/purchase/in", 20, "/_core/erp/purchase/purchase-in/index", "lucide:package-plus"),
                    _m("ErpPurchaseReturn", "采购退货", "/erp/purchase/return", 30, "/_core/erp/purchase/purchase-return/index", "lucide:package-minus"),
                ],
            ),
            _m(
                "ErpSales",
                "销售管理",
                "/erp/sales",
                40,
                type_="catalog",
                icon="lucide:store",
                children=[
                    _m("ErpSalesOrder", "销售订单", "/erp/sales/order", 10, "/_core/erp/sales/index", "lucide:file-text"),
                    _m("ErpSalesOut", "销售出库", "/erp/sales/out", 20, "/_core/erp/sales/sales-out/index", "lucide:package-minus"),
                    _m("ErpSalesReturn", "销售退货", "/erp/sales/return", 30, "/_core/erp/sales/sales-return/index", "lucide:package-plus"),
                ],
            ),
            _m(
                "ErpWarehouseOps",
                "仓储作业",
                "/erp/warehouse",
                45,
                type_="catalog",
                icon="lucide:forklift",
                children=[
                    _m("ErpStockIn", "其他入库", "/erp/warehouse/stock-in", 10, "/_core/erp/warehouse/stock-in/index", "lucide:arrow-down-to-line"),
                    _m("ErpStockOut", "其他出库", "/erp/warehouse/stock-out", 20, "/_core/erp/warehouse/stock-out/index", "lucide:arrow-up-from-line"),
                    _m("ErpStockTransfer", "调拨单", "/erp/warehouse/stock-transfer", 30, "/_core/erp/warehouse/stock-transfer/index", "lucide:arrow-left-right"),
                    _m("ErpStockCheck", "盘点单", "/erp/warehouse/stock-check", 40, "/_core/erp/warehouse/stock-check/index", "lucide:clipboard-check"),
                    _m("ErpStockFlow", "库存流水", "/erp/warehouse/stock-flow", 50, "/_core/erp/warehouse/stock-flow/index", "lucide:activity"),
                    _m("ErpLocation", "库位档案", "/erp/warehouse/location", 55, "/_core/erp/warehouse/location/index", "lucide:layout-grid"),
                    _m("ErpLocationReconcile", "库存对账", "/erp/warehouse/location-reconcile", 56, "/_core/erp/warehouse/location-reconcile/index", "lucide:scale"),
                    _m("ErpWavePick", "波次拣货", "/erp/warehouse/wave-pick", 57, "/_core/erp/warehouse/wave-pick/index", "lucide:layers"),
                    _m("ErpEventLogs", "事件日志", "/erp/warehouse/event-logs", 60, "/_core/erp/warehouse/event-logs/index", "lucide:radio"),
                ],
            ),
            _m(
                "ErpPos",
                "门店POS",
                "/erp/pos",
                60,
                type_="catalog",
                icon="lucide:monitor-smartphone",
                children=[
                    _m("ErpPosStore", "门店管理", "/erp/pos/store", 10, "/_core/pos/store/index", "lucide:store"),
                    _m("ErpPosCoupon", "发券管理", "/erp/pos/coupon", 15, "/_core/pos/coupon/index", "lucide:ticket"),
                    _m("ErpPosOrder", "POS订单", "/erp/pos/order", 20, "/_core/pos/order/index", "lucide:receipt"),
                    _m("ErpPosPayment", "POS收款", "/erp/pos/payment", 30, "/_core/pos/payment/index", "lucide:credit-card"),
                    _m("ErpPosRefund", "POS退款", "/erp/pos/refund", 40, "/_core/pos/refund/index", "lucide:undo-2"),
                    _m("ErpPosDayClose", "收银日结", "/erp/pos/day-close", 50, "/_core/pos/day-close/index", "lucide:calendar-check-2"),
                    _m("ErpPosGrouponMap", "团购映射", "/erp/pos/groupon-map", 55, "/_core/pos/groupon-map/index", "lucide:link-2"),
                    _m("ErpPosConfig", "POS配置", "/erp/pos/config", 60, "/_core/pos/config/index", "lucide:settings"),
                ],
            ),
            _m(
                "ErpReport",
                "报表中心",
                "/erp/report",
                80,
                type_="catalog",
                icon="lucide:chart-column",
                children=[
                    _m("ErpSalesReport", "销售报表", "/erp/report/sales", 10, "/_core/erp/report/sales-report/index", "lucide:trending-up"),
                    _m("ErpPurchaseReport", "采购报表", "/erp/report/purchase", 20, "/_core/erp/report/purchase-report/index", "lucide:trending-down"),
                    _m("ErpStockReport", "库存报表", "/erp/report/stock", 30, "/_core/erp/report/stock-report/index", "lucide:chart-bar"),
                    _m("ErpInventoryHealth", "库存健康度", "/erp/report/inventory-health", 35, "/_core/erp/report/inventory-health/index", "lucide:activity"),
                    _m("ErpBatchReport", "批次报表", "/erp/report/batch", 40, "/_core/erp/report/batch-report/index", "lucide:layers"),
                    _m("ErpFinanceStatistics", "收付统计", "/erp/report/finance", 50, "/_core/erp/report/finance-statistics/index", "lucide:pie-chart"),
                    _m("ErpGrossMargin", "毛利报表", "/erp/report/gross-margin", 60, "/_core/erp/report/gross-margin/index", "lucide:percent"),
                    _m("ErpAging", "账龄分析", "/erp/report/aging", 70, "/_core/erp/report/aging/index", "lucide:calendar-clock"),
                    _m("ErpWarningCenter", "预警中心", "/erp/report/warning-center", 80, "/_core/erp/report/warning-center/index", "lucide:triangle-alert"),
                ],
            ),
            _m(
                "ErpIntegrations",
                "系统集成",
                "/erp/integrations",
                90,
                type_="catalog",
                icon="lucide:blocks",
                children=[
                    # S106：WorkBuddy 应用授权（授权/撤销应用接入）
                    _m("ErpAppManager", "应用管理", "/erp/integrations/app-manager", 10, "/_core/erp/app-manager/index", "lucide:layout-dashboard"),
                ],
            ),
        ],
    ),
    _m(
        "PlmRoot",
        "PLM",
        "/plm",
        4,
        type_="catalog",
        icon="lucide:drafting-compass",
        children=[
            _m(
                "PlmOverview",
                "PLM总览",
                "/plm/overview",
                5,
                "/_core/erp/plm/overview/index",
                "lucide:layout-dashboard",
            ),
            _m(
                "PlmStructure",
                "产品结构",
                "/plm/structure",
                10,
                type_="catalog",
                icon="lucide:list-tree",
                children=[
                    _m("ErpBom", "物料清单", "/plm/bom", 10, "/_core/erp/manufacture/bom/index", "lucide:list-tree"),
                    _m("ErpRouting", "工艺路线", "/plm/routing", 20, "/_core/erp/manufacture/routing/index", "lucide:git-branch"),
                    _m(
                        "PlmStructureCheck",
                        "结构对照",
                        "/plm/structure-check",
                        25,
                        "/_core/erp/plm/structure-check/index",
                        "lucide:columns-2",
                    ),
                    _m("ErpUomConversion", "单位换算", "/plm/uom", 30, "/_core/erp/manufacture/uom/index", "lucide:ruler"),
                    _m("ErpEcn", "工程变更 ECR/ECN", "/plm/ecn", 40, "/_core/erp/manufacture/ecn/index", "lucide:git-compare"),
                    _m("ErpEcnExec", "ECN 执行看板", "/plm/ecn-exec", 45, "/_core/erp/manufacture/ecn-exec/index", "lucide:list-checks"),
                    _m("PlmDrawing", "图纸文档", "/plm/drawing", 50, "/_core/erp/plm/drawing/index", "lucide:file-image"),
                    _m(
                        "PlmProductDocs",
                        "产品文档库",
                        "/plm/product-docs",
                        60,
                        "/_core/erp/plm/product-docs/index",
                        "lucide:library",
                    ),
                ],
            ),
        ],
    ),
    _m(
        "ErpManufacture",
        "生产计划与管理",
        "/manufacture",
        5,
        type_="catalog",
        icon="lucide:factory",
        children=[
            _m(
                "ErpManufactureOverview",
                "生产总览",
                "/manufacture/overview",
                5,
                "/_core/erp/manufacture/overview/index",
                "lucide:layout-dashboard",
            ),
            _m(
                "ErpMfgMaster",
                "资源主数据",
                "/manufacture/master",
                10,
                type_="catalog",
                icon="lucide:book-marked",
                children=[
                    _m("ErpWorkCenter", "工作中心", "/manufacture/work-center", 10, "/_core/erp/manufacture/work-center/index", "lucide:waypoints"),
                    _m("ErpWorkCalendar", "工厂日历", "/manufacture/calendar", 20, "/_core/erp/manufacture/calendar/index", "lucide:calendar-days"),
                    _m("ErpFactory", "工厂档案", "/manufacture/factory", 30, "/_core/erp/manufacture/factory/index", "lucide:building-2"),
                    _m("ErpPlanParam", "计划参数", "/manufacture/plan-param", 40, "/_core/erp/manufacture/plan-param/index", "lucide:sliders-horizontal"),
                ],
            ),
            _m(
                "ErpMfgPlan",
                "计划",
                "/manufacture/plan",
                20,
                type_="catalog",
                icon="lucide:calendar-range",
                children=[
                    _m("ErpDemandSource", "需求来源", "/manufacture/demand", 10, "/_core/erp/manufacture/demand/index", "lucide:target"),
                    _m("ErpMps", "主生产计划", "/manufacture/mps", 20, "/_core/erp/manufacture/mps/index", "lucide:calendar-range"),
                    _m("ErpMrp", "物料需求计划", "/manufacture/mrp", 30, "/_core/erp/manufacture/mrp/index", "lucide:network"),
                    _m("ErpLrp", "批次需求计划", "/manufacture/lrp", 40, "/_core/erp/manufacture/lrp/index", "lucide:git-merge"),
                    _m("ErpManufactureShortage", "欠料分析", "/manufacture/shortage", 50, "/_core/erp/manufacture/shortage/index", "lucide:triangle-alert"),
                    _m("ErpAtpCtp", "交期承诺", "/manufacture/atp-ctp", 60, "/_core/erp/manufacture/atp-ctp/index", "lucide:calendar-check"),
                    _m("ErpSchedule", "产能排程", "/manufacture/schedule", 70, "/_core/erp/manufacture/schedule/index", "lucide:calendar-clock"),
                ],
            ),
            _m(
                "ErpMfgDispatch",
                "制令与委外",
                "/manufacture/dispatch",
                30,
                type_="catalog",
                icon="lucide:clipboard-list",
                children=[
                    _m("ErpWorkOrder", "生产工单", "/manufacture/work-order", 10, "/_core/erp/manufacture/work-order/index", "lucide:clipboard-list"),
                    _m("ErpOverIssue", "超领审批", "/manufacture/over-issue", 20, "/_core/erp/manufacture/over-issue/index", "lucide:clipboard-check"),
                    _m("ErpSubcontract", "委外订单", "/manufacture/subcontract", 30, "/_core/erp/manufacture/subcontract/index", "lucide:factory"),
                ],
            ),
            _m(
                "ErpMfgCost",
                "成本与分析",
                "/manufacture/cost",
                40,
                type_="catalog",
                icon="lucide:badge-dollar-sign",
                children=[
                    _m("ErpLaborRate", "工时费率", "/manufacture/labor-rate", 10, "/_core/erp/manufacture/labor-rate/index", "lucide:timer"),
                    _m("ErpCostAlloc", "工费分摊", "/manufacture/cost-alloc", 20, "/_core/erp/manufacture/cost-alloc/index", "lucide:scale"),
                    _m("ErpStandardCost", "标准成本", "/manufacture/standard-cost", 30, "/_core/erp/manufacture/standard-cost/index", "lucide:badge-dollar-sign"),
                    _m("ErpMfgAnalysis", "生产分析", "/manufacture/analysis", 40, "/_core/erp/manufacture/analysis/index", "lucide:chart-column"),
                    _m("ErpMfgReports", "生产报表", "/manufacture/reports", 50, "/_core/erp/manufacture/reports/index", "lucide:file-spreadsheet"),
                ],
            ),
        ],
    ),
    _m(
        "MesRoot",
        "车间执行（MES）",
        "/mes",
        6,
        type_="catalog",
        icon="lucide:monitor-smartphone",
        children=[
            _m(
                "MesDashboard",
                "车间看板",
                "/mes/dashboard",
                5,
                "/_core/erp/mes/dashboard/index",
                "lucide:layout-dashboard",
            ),
            _m(
                "MesDispatch",
                "制令接收",
                "/mes/dispatch",
                10,
                "/_core/erp/mes/dispatch/index",
                "lucide:inbox",
            ),
            _m(
                "MesShop",
                "现场执行",
                "/mes/shop",
                20,
                type_="catalog",
                icon="lucide:clipboard-pen",
                children=[
                    _m("ErpShopReport", "工序报工", "/mes/report", 10, "/_core/erp/manufacture/report/index", "lucide:clipboard-pen"),
                    _m("ErpScanIssue", "扫码领料", "/mes/scan-issue", 20, "/_core/erp/manufacture/scan-issue/index", "lucide:scan-barcode"),
                    _m("ErpScanReport", "扫码报工", "/mes/scan-report", 30, "/_core/erp/manufacture/scan-report/index", "lucide:scan-line"),
                    _m("ErpBarcodePrint", "条码打印", "/mes/barcode", 40, "/_core/erp/manufacture/barcode/index", "lucide:qr-code"),
                    _m("ErpBatchBarcode", "批次条码", "/mes/batch-barcode", 50, "/_core/erp/manufacture/batch-barcode/index", "lucide:barcode"),
                    _m("ErpManufactureMobile", "车间移动端", "/mes/mobile", 60, "/_core/erp/manufacture/mobile/index", "lucide:smartphone"),
                ],
            ),
            _m(
                "MesQuality",
                "质量与设备",
                "/mes/quality",
                30,
                type_="catalog",
                icon="lucide:shield-check",
                children=[
                    _m("ErpQc", "质量检验", "/mes/qc", 10, "/_core/erp/manufacture/qc/index", "lucide:shield-check"),
                    _m("ErpEquipment", "设备台账", "/mes/equipment", 30, "/_core/erp/manufacture/equipment/index", "lucide:cpu"),
                    _m("ErpEquipmentOee", "设备OEE", "/mes/oee", 40, "/_core/erp/manufacture/oee/index", "lucide:activity"),
                ],
            ),
        ],
    ),
    _m(
        "FinanceRoot",
        "财务管理",
        "/finance",
        7,
        type_="catalog",
        icon="lucide:wallet",
        children=[
            _m("ErpFinanceDashboard", "财务首页", "/finance/dashboard", 5, "/_core/erp/finance/dashboard/index", "lucide:layout-dashboard"),
            _m("ErpBossDashboard", "经营看板", "/finance/boss-dashboard", 6, "/_core/erp/finance/boss-dashboard/index", "lucide:gauge"),
            _m("ErpAccountBooks", "账套管理", "/finance/account-books", 8, "/_core/erp/finance/account-books/index", "lucide:book-copy"),
            _m(
                "ErpFinanceCashier",
                "出纳",
                "/finance/cashier",
                10,
                type_="catalog",
                icon="lucide:banknote",
                children=[
                    _m("ErpReceipt", "收款单", "/finance/receipt", 10, "/_core/erp/finance/receipt/index", "lucide:banknote"),
                    _m("ErpPayment", "付款单", "/finance/payment", 20, "/_core/erp/finance/payment/index", "lucide:hand-coins"),
                    _m("ErpCharge", "其他收支", "/finance/charge", 30, "/_core/erp/finance/charge/index", "lucide:circle-dollar-sign"),
                    _m("ErpAccountTransfer", "账户转账", "/finance/account-transfer", 40, "/_core/erp/finance/account-transfer/index", "lucide:arrow-right-left"),
                    _m("ErpCashJournal", "现金日记账", "/finance/cash-journal", 50, "/_core/erp/finance/journals/index", "lucide:coins"),
                    _m("ErpBankJournal", "银行日记账", "/finance/bank-journal", 60, "/_core/erp/finance/journals/index", "lucide:landmark"),
                    _m("ErpBankReconciliation", "银行对账", "/finance/bank-reconciliation", 70, "/_core/erp/finance/bank-reconciliation/index", "lucide:list-checks"),
                ],
            ),
            _m(
                "ErpFinanceARAP",
                "往来",
                "/finance/arap",
                20,
                type_="catalog",
                icon="lucide:users",
                children=[
                    _m("ErpClientReceivable", "客户应收", "/finance/client-receivable", 10, "/_core/erp/finance/client-receivable/index", "lucide:users"),
                    _m("ErpSupplierPayable", "供应商应付", "/finance/supplier-payable", 20, "/_core/erp/finance/supplier-payable/index", "lucide:truck"),
                ],
            ),
            _m(
                "ErpFinanceLedger",
                "总账",
                "/finance/ledger",
                30,
                type_="catalog",
                icon="lucide:book-marked",
                children=[
                    _m("ErpLedgerSubjects", "会计科目", "/finance/ledger-subjects", 10, "/_core/erp/finance/ledger-subjects/index", "lucide:book-marked"),
                    _m("ErpAccountingProjects", "核算项目", "/finance/accounting-projects", 12, "/_core/erp/finance/accounting-projects/index", "lucide:folder-tree"),
                    _m("ErpOpeningBalances", "期初余额", "/finance/opening-balances", 15, "/_core/erp/finance/opening-balances/index", "lucide:flag"),
                    _m("ErpLedgerVouchers", "记账凭证", "/finance/ledger-vouchers", 20, "/_core/erp/finance/ledger-vouchers/index", "lucide:file-spreadsheet"),
                    _m("ErpExpenseAllocation", "费用分摊", "/finance/expense-allocation", 25, "/_core/erp/finance/expense-allocation/index", "lucide:pie-chart"),
                    _m("ErpTrialBalance", "试算平衡", "/finance/trial-balance", 30, "/_core/erp/finance/trial-balance/index", "lucide:scale"),
                    _m("ErpAccountingPeriod", "期末结账", "/finance/accounting-period", 40, "/_core/erp/finance/accounting-period/index", "lucide:calendar-check"),
                    _m("ErpBadDebtProvision", "坏账计提", "/finance/bad-debt-provision", 45, "/_core/erp/finance/bad-debt-provision/index", "lucide:shield-alert"),
                    _m("ErpLedgerReports", "账簿报表", "/finance/reports", 50, "/_core/erp/finance/reports/index", "lucide:chart-pie"),
                    _m("ErpFinanceAuditLogs", "财务操作日志", "/finance/audit-logs", 60, "/_core/erp/finance/audit-logs/index", "lucide:shield-check"),
                ],
            ),
            _m(
                "ErpFinancePlugins",
                "扩展",
                "/finance/plugins",
                40,
                type_="catalog",
                icon="lucide:puzzle",
                children=[
                    _m("ErpTaxInvoice", "税务发票", "/finance/tax-invoice", 10, "/_core/erp/finance/tax-invoice/index", "lucide:file-text"),
                    _m("ErpFixedAssets", "固定资产", "/finance/fixed-assets", 20, "/_core/erp/finance/fixed-assets/index", "lucide:building-2"),
                    _m("ErpTaxEstimate", "税务测算", "/finance/tax-estimate", 30, "/_core/erp/finance/tax-estimate/index", "lucide:calculator"),
                    _m("ErpFinanceSubjectMap", "科目映射", "/finance/subject-map", 40, "/_core/erp/finance/subject-map/index", "lucide:link-2"),
                    _m("ErpFinanceSyncLogs", "财务同步日志", "/finance/sync-logs", 50, "/_core/erp/finance/sync-logs/index", "lucide:scroll-text"),
                ],
            ),
        ],
    ),
    _m(
        "ErpProjectMgmt",
        "项目管理",
        "/project",
        8,
        type_="catalog",
        icon="lucide:folder-kanban",
        children=[
            _m(
                "ErpProjectCockpit",
                "组合驾驶舱",
                "/project/cockpit",
                5,
                "/_core/erp/project/cockpit/index",
                "lucide:gauge",
            ),
            _m(
                "ErpBusinessProject",
                "项目列表",
                "/project/list",
                10,
                "/_core/erp/project/index",
                "lucide:folder-kanban",
            ),
            _m(
                "ErpProjectAlerts",
                "预警中心",
                "/project/alerts",
                20,
                "/_core/erp/project/alerts/index",
                "lucide:bell-ring",
            ),
            _m(
                "ErpProjectResources",
                "资源负荷",
                "/project/resources",
                30,
                "/_core/erp/project/resources/index",
                "lucide:users",
            ),
            _m(
                "ErpProjectRisks",
                "风险台账",
                "/project/risks",
                40,
                "/_core/erp/project/risks/index",
                "lucide:shield-alert",
            ),
            _m(
                "ErpProjectAdjustments",
                "预算调整",
                "/project/adjustments",
                50,
                "/_core/erp/project/adjustments/index",
                "lucide:git-compare",
            ),
            _m(
                "ErpProjectContracts",
                "合同台账",
                "/project/contracts",
                60,
                "/_core/erp/project/contracts/index",
                "lucide:file-signature",
            ),
            _m(
                "ErpProjectTimesheets",
                "报工中心",
                "/project/timesheets",
                70,
                "/_core/erp/project/timesheets/index",
                "lucide:clock-3",
            ),
            _m(
                "ErpProjectCloseRequests",
                "结项申请",
                "/project/close-requests",
                80,
                "/_core/erp/project/close-requests/index",
                "lucide:flag",
            ),
            _m(
                "ErpBusinessProjectDetail",
                "项目详情",
                "/project/detail",
                90,
                "/_core/erp/project/detail/index",
                "lucide:file-text",
                hide_in_menu=True,
            ),
        ],
    ),
    _m(
        "HrRoot",
        "人力资源",
        "/hr",
        10,
        type_="catalog",
        icon="lucide:users-round",
        children=[
            _m(
                "HrEmployee",
                "员工档案",
                "/hr/employees",
                10,
                "/_core/hr/employees/index",
                "lucide:id-card",
            ),
            _m(
                "HrTransfer",
                "调岗管理",
                "/hr/transfers",
                12,
                "/_core/hr/transfers/index",
                "lucide:arrow-left-right",
            ),
            _m(
                "HrContract",
                "劳动合同",
                "/hr/contracts",
                14,
                "/_core/hr/contracts/index",
                "lucide:file-signature",
            ),
            _m(
                "HrProbation",
                "试用期转正",
                "/hr/probation",
                15,
                "/_core/hr/probation/index",
                "lucide:user-check",
            ),
            _m(
                "HrAttendance",
                "出勤可报工时",
                "/hr/attendance",
                20,
                "/_core/hr/attendance/index",
                "lucide:calendar-check",
            ),
            _m(
                "HrLeave",
                "请假管理",
                "/hr/leaves",
                22,
                "/_core/hr/leaves/index",
                "lucide:calendar-off",
            ),
            _m(
                "HrPayroll",
                "薪酬计提",
                "/hr/payroll",
                30,
                "/_core/hr/payroll/index",
                "lucide:wallet",
            ),
            _m(
                "HrPayrollPay",
                "薪酬发放",
                "/hr/payroll-pay",
                35,
                "/_core/hr/payroll-pay/index",
                "lucide:banknote",
            ),
            _m(
                "HrSocialRemit",
                "社保公积金缴纳",
                "/hr/social-remit",
                36,
                "/_core/hr/social-remit/index",
                "lucide:landmark",
            ),
            _m(
                "HrSocialScheme",
                "社保方案基数",
                "/hr/social-schemes",
                37,
                "/_core/hr/social-schemes/index",
                "lucide:percent",
            ),
            _m(
                "HrHeadcount",
                "编制与总额",
                "/hr/headcount",
                40,
                "/_core/hr/headcount/index",
                "lucide:users",
            ),
            _m(
                "HrCadre",
                "干部任免",
                "/hr/cadre",
                50,
                "/_core/hr/cadre/index",
                "lucide:badge-check",
            ),
            _m(
                "HrPerformance",
                "绩效结果",
                "/hr/performance",
                55,
                "/_core/hr/performance/index",
                "lucide:clipboard-check",
            ),
            _m(
                "HrRecruit",
                "招聘管理",
                "/hr/recruit",
                15,
                "/_core/hr/recruit/index",
                "lucide:user-plus",
            ),
        ],
    ),
    _m(
        "SrmRoot",
        "供应商协同",
        "/srm",
        9,
        type_="catalog",
        icon="lucide:handshake",
        children=[
            _m(
                "ErpSrmSupplierGrade",
                "供应商分级",
                "/srm/supplier-grade",
                10,
                "/_core/erp/srm/supplier-grade/index",
                "lucide:award",
            ),
            _m(
                "ErpSrmRfq",
                "询比价",
                "/srm/rfq",
                20,
                "/_core/erp/srm/rfq/index",
                "lucide:scale",
            ),
            _m(
                "ErpSrmSupplierScore",
                "供应商绩效",
                "/srm/supplier-score",
                30,
                "/_core/erp/srm/supplier-score/index",
                "lucide:gauge",
            ),
            _m(
                "ErpSrmPortalAccount",
                "门户账号",
                "/srm/portal-account",
                40,
                "/_core/erp/srm/portal-account/index",
                "lucide:key-round",
            ),
            _m(
                "ErpSrmAsn",
                "到货预报",
                "/srm/asn",
                50,
                "/_core/erp/srm/asn/index",
                "lucide:truck",
            ),
        ],
    ),
]


class Command(BaseCommand):
    help = "Seed full trading ERP menus (idempotent)"

    def add_arguments(self, parser):
        parser.add_argument(
            "--assign-superadmin",
            action="store_true",
            help="将本次涉及菜单授权给超级管理员角色（若存在）",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="仅打印将要创建/更新的菜单，不写库",
        )
        parser.add_argument(
            "--all-tenants",
            action="store_true",
            help="对 public + 所有租户 schema 各执行一次（django-tenants）",
        )

    def handle(self, *args, **options):
        if options.get("all_tenants"):
            from django_tenants.utils import get_tenant_model, schema_context

            Tenant = get_tenant_model()
            schemas = ["public"] + list(
                Tenant.objects.exclude(schema_name="public").values_list("schema_name", flat=True)
            )
            nested = {**options, "all_tenants": False}
            for schema in schemas:
                self.stdout.write(f"=== schema={schema}")
                with schema_context(schema):
                    self._seed_once(**nested)
            return

        self._seed_once(**options)

    @transaction.atomic
    def _seed_once(self, **options):
        dry_run = options["dry_run"]
        assign_superadmin = options["assign_superadmin"]
        created, updated, touched = [], [], []

        def upsert(node: dict, parent: Menu | None = None) -> Menu | None:
            # 仅按 name / path 定位。不要按 component：现金/银行日记账等会共用同一页面组件。
            existing = Menu.objects.filter(name=node["name"]).first()
            if not existing:
                existing = Menu.objects.filter(path=node["path"]).first()
            if existing and existing.name != node["name"]:
                # path 被旧菜单占用：改挂到正确 name（避免共享 component 覆盖）
                conflict = Menu.objects.filter(name=node["name"]).first()
                if conflict:
                    existing = conflict
                else:
                    existing.name = node["name"]
                    if not dry_run:
                        existing.save(update_fields=["name"])

            defaults = {
                "title": node["title"],
                "path": node["path"],
                "type": node["type"],
                "component": node.get("component") or None,
                "icon": node.get("icon") or None,
                "order": node.get("order", 0),
                "parent": parent,
                "hideInMenu": bool(node.get("hideInMenu", False)),
                "keepAlive": False,
                # 防止历史软删菜单无法被 seed 复活
                "is_deleted": False,
            }

            if existing:
                changed = False
                for key, value in defaults.items():
                    if getattr(existing, key) != value:
                        setattr(existing, key, value)
                        changed = True
                if changed:
                    if not dry_run:
                        existing.save()
                    updated.append(f"{node['title']} ({node['path']})")
                touched.append(existing)
                menu = existing
            else:
                created.append(f"{node['title']} ({node['path']})")
                if dry_run:
                    menu = None
                else:
                    menu = Menu.objects.create(**defaults, name=node["name"])
                    touched.append(menu)

            for child in node.get("children") or []:
                upsert(child, parent=menu)
            return menu

        for root in ERP_MENU_TREE:
            upsert(root, parent=None)

        # PLM/MES 拆分后废弃的空 catalog（子菜单已迁走）
        obsolete_names = (
            "ErpMfgShop",
            "ErpMfgOutsourceQc",
            "ErpMfgCapacity",
        )
        if not dry_run:
            obsolete_qs = Menu.objects.filter(name__in=obsolete_names, is_deleted=False)
            n = obsolete_qs.update(is_deleted=True, hideInMenu=True)
            if n:
                self.stdout.write(self.style.WARNING(f"已隐藏废弃菜单 {n} 条: {obsolete_names}"))

        if assign_superadmin and not dry_run:
            from core.role.role_model import Role
            from core.user.user_model import User

            menus = [m for m in touched if m and getattr(m, "pk", None)]
            role = (
                Role.objects.filter(code__iexact="superadmin").first()
                or Role.objects.filter(role_type=0, name__icontains="超级").first()
                or Role.objects.filter(role_type=0).order_by("priority").first()
                or Role.objects.filter(name__icontains="超级").first()
                or Role.objects.filter(code__iexact="normal_role").first()
                or Role.objects.order_by("priority", "name").first()
            )
            if role and menus:
                role.menu.add(*menus)
                self.stdout.write(self.style.SUCCESS(f"已授权角色: {role.name} (+{len(menus)} menus)"))
            else:
                self.stdout.write(self.style.WARNING("未找到可授权角色，跳过角色授权"))

            # 确保 superadmin 账号能看到菜单（is_superuser 或挂上角色）
            admin = User.objects.filter(username__iexact="superadmin").first()
            if admin:
                changed = False
                if hasattr(admin, "is_superuser") and not admin.is_superuser:
                    admin.is_superuser = True
                    admin.save(update_fields=["is_superuser"])
                    changed = True
                if role is not None:
                    admin.core_roles.add(role)
                    changed = True
                if changed:
                    self.stdout.write(self.style.SUCCESS(f"已修复用户授权: {admin.username}"))
            else:
                self.stdout.write(self.style.WARNING("未找到 superadmin 用户"))

        if not dry_run:
            try:
                MenuCacheManager.invalidate_menu_cache()
            except Exception as exc:  # Redis 不可用时仍保留菜单写入结果
                self.stdout.write(
                    self.style.WARNING(f"菜单缓存清理失败（已忽略）: {exc}")
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"created={len(created)} updated={len(updated)} dry_run={dry_run}"
            )
        )
        for line in created:
            self.stdout.write(f"  + {line}")
        for line in updated:
            self.stdout.write(f"  ~ {line}")
