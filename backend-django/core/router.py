#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: router.py
@Desc: Core Router - 核心模块路由配置 - 统一管理 core 模块的所有路由
"""
"""
Core Router - 核心模块路由配置
统一管理 core 模块的所有路由
"""
from ninja import Router

from core.auth.auth_api import router as auth_router
from core.database_manager.database_manager_api import router as database_manager_router
from core.database_monitor.database_monitor_api import router as database_monitor_router
from core.dept.dept_api import router as dept_router
from core.dict.dict_api import router as dict_router
from core.dict_item.dict_item_api import router as dict_item_router
from core.file_manager.file_manager_api import router as file_manager_router
from core.login_log.login_log_api import router as login_log_router
from core.menu.menu_api import router as menu_router
from core.message.announcement_api import router as announcement_router
from core.message.message_api import router as message_router
from core.oauth.oauth_api import router as oauth_router
from core.permission.permission_api import router as permission_router
from core.post.post_api import router as post_router
from core.redis_manager.redis_manager_api import router as redis_manager_router
from core.redis_monitor.redis_monitor_api import router as redis_monitor_router
from core.role.role_api import router as role_router
from core.server_monitor.server_monitor_api import router as server_monitor_router
from core.user.user_api import router as user_router
from core.erp.base_api import router as erp_base_router
from core.erp.goods_api import router as erp_goods_router
from core.erp.purchase_api import router as erp_purchase_router
from core.erp.srm_api import router as erp_srm_router
from core.erp.portal_admin_api import router as erp_portal_admin_router
from core.erp.sales_api import router as erp_sales_router
from core.erp.finance_api import router as erp_finance_router
from core.erp.refund_api import router as erp_refund_router
from core.erp.finance_audit_api import router as erp_finance_audit_router
from core.erp.writeoff_api import router as erp_writeoff_router
from core.erp.stock_operation_api import router as erp_stock_operation_router
from core.erp.stock_flow_api import router as erp_stock_flow_router
from core.erp.wms_api import router as erp_wms_router
from core.erp.statistic_api import router as erp_statistic_router
from core.erp.todo_center_api import router as erp_todo_center_router
from core.erp.dashboard_api import router as erp_dashboard_router
from core.erp.inventory_health_api import router as erp_inventory_health_router
from core.erp.opening_api import router as erp_opening_router
from core.erp.ledger_api import router as erp_ledger_router
from core.erp.finance_sync_api import router as erp_finance_sync_router
from core.erp.invoice_api import router as erp_invoice_router
from core.erp.manufacture_api import router as erp_manufacture_router
from core.erp.routing_api import router as erp_routing_router
from core.erp.cost_alloc_api import router as erp_cost_alloc_router
from core.erp.barcode_api import router as erp_barcode_router
from core.erp.mrp_api import router as erp_mrp_router
from core.erp.subcontract_api import router as erp_subcontract_router
from core.erp.qc_api import router as erp_qc_router
from core.erp.schedule_api import router as erp_schedule_router
from core.erp.equipment_api import router as erp_equipment_router
from core.erp.drawing_api import router as erp_drawing_router
from core.erp.mes_api import router as erp_mes_router
from core.erp.mfg_ext_api import router as erp_mfg_ext_router
from core.erp.uom_api import router as erp_uom_router
from core.erp.wave_pick_api import router as erp_wave_pick_router
from core.erp.project_api import router as erp_project_router
from core.hr.employee_api import router as hr_employee_router
from core.hr.attendance_api import router as hr_attendance_router
from core.hr.payroll_api import router as hr_payroll_router
from core.hr.headcount_api import router as hr_headcount_router
from core.hr.payment_api import router as hr_payment_router
from core.hr.remittance_api import router as hr_remittance_router
from core.hr.recruit_api import router as hr_recruit_router
from core.hr.performance_api import router as hr_performance_router
from core.hr.cadre_api import router as hr_cadre_router
from core.hr.transfer_api import router as hr_transfer_router
from core.hr.social_scheme_api import router as hr_social_scheme_router
from core.hr.leave_api import router as hr_leave_router
from core.hr.contract_api import router as hr_contract_router
from core.hr.probation_api import router as hr_probation_router
from core.hr.hr_oa_notify_api import router as hr_oa_notify_router
# 注意：workflow模块放在最后导入，避免循环导入
from core.workflow.workflow_api import router as workflow_router
from core.system_config.system_config_api import router as system_config_router
from core.system_config.sync_api import (
    dingtalk_router as dingtalk_sync_router,
    wecom_router as wecom_sync_router,
    feishu_router as feishu_sync_router,
)
from core.crm.crm_api import router as crm_router
from core.ai.ai_api import router as ai_router
from core.ai.mcp_bridge_api import router as mcp_bridge_router

# 创建核心模块的总路由
core_router = Router()

# 注册子路由
core_router.add_router("", auth_router, tags=["Core-Auth"])
core_router.add_router("", user_router, tags=["Core-User"])
core_router.add_router("", role_router, tags=["Core-Role"])
core_router.add_router("", permission_router, tags=["Core-Permission"])
core_router.add_router("", dept_router, tags=["Core-Dept"])
core_router.add_router("", post_router, tags=["Core-Post"])
core_router.add_router("", menu_router, tags=["Core-Menu"])
core_router.add_router("", dict_router, tags=["Core-Dict"])
core_router.add_router("", dict_item_router, tags=["Core-DictItem"])
core_router.add_router("", login_log_router, tags=["Core-LoginLog"])
core_router.add_router("", server_monitor_router, tags=["Core-ServerMonitor"])
core_router.add_router("", redis_monitor_router, tags=["Core-RedisMonitor"])
core_router.add_router("", redis_manager_router, tags=["Core-RedisManager"])
core_router.add_router("", database_monitor_router, tags=["Core-DatabaseMonitor"])
core_router.add_router("", database_manager_router, tags=["Core-DatabaseManager"])
core_router.add_router("", file_manager_router, tags=["Core-FileManager"])
core_router.add_router("/oauth", oauth_router, tags=["Core-OAuth"])
core_router.add_router("/message", message_router, tags=["Core-Message"])
core_router.add_router("/announcement", announcement_router, tags=["Core-Announcement"])
# ERP模块路由
core_router.add_router("", erp_base_router, tags=["ERP-Base"])
core_router.add_router("", erp_goods_router, tags=["ERP-Goods"])
core_router.add_router("", erp_purchase_router, tags=["ERP-Purchase"])
core_router.add_router("", erp_srm_router, tags=["ERP-SRM"])
core_router.add_router("", erp_portal_admin_router, tags=["ERP-SRM-Portal"])
core_router.add_router("", erp_sales_router, tags=["ERP-Sales"])
core_router.add_router("", erp_finance_router, tags=["ERP-Finance"])
core_router.add_router("", erp_refund_router, tags=["ERP-Refund"])
core_router.add_router("", erp_writeoff_router, tags=["ERP-WriteOff"])
core_router.add_router("", erp_finance_audit_router, tags=["ERP-FinanceAudit"])
core_router.add_router("", erp_stock_operation_router, tags=["ERP-StockOperation"])
core_router.add_router("", erp_wms_router, tags=["ERP-WMS"])
core_router.add_router("", erp_stock_flow_router, tags=["ERP-StockFlow"])
core_router.add_router("", erp_statistic_router, tags=["ERP-Statistic"])
core_router.add_router("", erp_todo_center_router, tags=["ERP-TodoCenter"])
core_router.add_router("", erp_dashboard_router, tags=["ERP-Dashboard"])
core_router.add_router("", erp_inventory_health_router, tags=["ERP-InventoryHealth"])
core_router.add_router("", erp_opening_router, tags=["ERP-Opening"])
core_router.add_router("", erp_ledger_router, tags=["ERP-Ledger"])
core_router.add_router("", erp_finance_sync_router, tags=["ERP-FinanceSync"])
core_router.add_router("", erp_invoice_router, tags=["ERP-Invoice"])
core_router.add_router("", erp_manufacture_router, tags=["ERP-Manufacture"])
core_router.add_router("", erp_routing_router, tags=["ERP-Routing"])
core_router.add_router("", erp_cost_alloc_router, tags=["ERP-CostAlloc"])
core_router.add_router("", erp_barcode_router, tags=["ERP-Barcode"])
core_router.add_router("", erp_mrp_router, tags=["ERP-MRP"])
core_router.add_router("", erp_subcontract_router, tags=["ERP-Subcontract"])
core_router.add_router("", erp_qc_router, tags=["ERP-QC"])
core_router.add_router("", erp_schedule_router, tags=["ERP-Schedule"])
core_router.add_router("", erp_equipment_router, tags=["ERP-Equipment"])
core_router.add_router("", erp_drawing_router, tags=["ERP-PLM"])
core_router.add_router("", erp_mes_router, tags=["ERP-MES"])
core_router.add_router("", erp_mfg_ext_router, tags=["ERP-ManufactureExt"])
core_router.add_router("", erp_uom_router, tags=["ERP-UOM"])
core_router.add_router("", erp_wave_pick_router, tags=["ERP-WavePick"])
core_router.add_router("", erp_project_router, tags=["ERP-Project"])
core_router.add_router("", hr_employee_router, tags=["HR-Employee"])
core_router.add_router("", hr_attendance_router, tags=["HR-Attendance"])
core_router.add_router("", hr_payroll_router, tags=["HR-Payroll"])
core_router.add_router("", hr_headcount_router, tags=["HR-Headcount"])
core_router.add_router("", hr_payment_router, tags=["HR-PayrollPay"])
core_router.add_router("", hr_remittance_router, tags=["HR-SocialRemit"])
core_router.add_router("", hr_recruit_router, tags=["HR-Recruit"])
core_router.add_router("", hr_performance_router, tags=["HR-Performance"])
core_router.add_router("", hr_cadre_router, tags=["HR-Cadre"])
core_router.add_router("", hr_transfer_router, tags=["HR-Transfer"])
core_router.add_router("", hr_social_scheme_router, tags=["HR-SocialScheme"])
core_router.add_router("", hr_leave_router, tags=["HR-Leave"])
core_router.add_router("", hr_contract_router, tags=["HR-Contract"])
core_router.add_router("", hr_probation_router, tags=["HR-Probation"])
core_router.add_router("", hr_oa_notify_router, tags=["HR-OaNotify"])
# 系统配置 / 组织同步
core_router.add_router("", system_config_router, tags=["Core-SystemConfig"])
core_router.add_router("/dingtalk-sync", dingtalk_sync_router, tags=["Core-DingtalkSync"])
core_router.add_router("/wecom-sync", wecom_sync_router, tags=["Core-WecomSync"])
core_router.add_router("/feishu-sync", feishu_sync_router, tags=["Core-FeishuSync"])
# CRM
core_router.add_router("", crm_router, tags=["CRM"])
# AI 业务助手
core_router.add_router("", ai_router, tags=["Core-AI"])
core_router.add_router("", mcp_bridge_router, tags=["Core-MCP"])
# Workflow
core_router.add_router("", workflow_router, tags=["Workflow"])
