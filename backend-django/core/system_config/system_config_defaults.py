#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""系统配置默认字段定义（决定前端表单有哪些输入项）"""

SECRET_KEYS = {
    "client_secret",
    "app_secret",
    "app_key",
    "smtp_password",
    "aliyun_access_key_secret",
    "tencent_secret_key",
    "webhook_secret",
    "corp_secret",
    "encrypt_key",
    "verification_token",
    "callback_token",
    "callback_aes_key",
    # 支付
    "api_v3_key",
    "private_key",
    "app_private_key",
    "public_key",
    # 团购
    "sign_key",
    "app_auth_token",
    # 财务外推
    "tplus_app_key",
    "tplus_app_secret",
    "k3_password",
}

# group -> {key: default_value}
CONFIG_DEFAULTS = {
    # ---- SSO / OAuth ----
    "oauth_gitee": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
    },
    "oauth_github": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
    },
    "oauth_qq": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
    },
    "oauth_google": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
    },
    "oauth_wechat": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
    },
    "oauth_microsoft": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
    },
    "oauth_dingtalk": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
        # H5 移动端 OAuth 回调（需在钉钉开放平台同步登记）
        "h5_redirect_uri": "https://heyi.ld3.cc/m/",
        "corp_id": "",
    },
    "oauth_feishu": {
        "client_id": "",
        "client_secret": "",
        "redirect_uri": "",
    },
    "oauth_wecom": {
        "corp_id": "",
        "agent_id": "",
        "client_secret": "",
        "redirect_uri": "",
        # H5 移动端 OAuth 回调（需在企微应用「网页授权」同步登记）
        "h5_redirect_uri": "https://heyi.ld3.cc/m/",
    },
    # ---- Notify ----
    "notify_email": {
        "smtp_host": "",
        "smtp_port": "465",
        "smtp_user": "",
        "smtp_password": "",
        "smtp_use_tls": "true",
        "from_email": "",
    },
    "notify_sms": {
        "provider": "aliyun",
        "aliyun_access_key_id": "",
        "aliyun_access_key_secret": "",
        "aliyun_sign_name": "",
        "aliyun_template_code": "",
        "tencent_secret_id": "",
        "tencent_secret_key": "",
        "tencent_sdk_app_id": "",
        "tencent_sign_name": "",
        "tencent_template_id": "",
    },
    "notify_dingtalk": {
        "app_key": "",
        "app_secret": "",
        "agent_id": "",
        "webhook_secret": "",
    },
    "notify_feishu": {
        "app_id": "",
        "app_secret": "",
    },
    "notify_wecom": {
        "corp_id": "",
        "agent_id": "",
        "app_secret": "",
    },
    "notify_wechat_mp": {
        "app_id": "",
        "app_secret": "",
        "template_id": "",
    },
    # ---- Org Sync ----
    "sync_dingtalk": {
        "corp_id": "",
        "app_key": "",
        "app_secret": "",
        "sync_dept_id": "",
        "sync_root_dept_id": "",
        "enable_dept_event": "false",
        "enable_user_event": "false",
        "callback_url": "",
        "callback_token": "",
        "callback_aes_key": "",
        "callback_registered": "false",
        "dept_sync_total": "0",
        "dept_sync_success": "0",
        "dept_sync_fail": "0",
        "dept_sync_time": "",
        "user_sync_total": "0",
        "user_sync_success": "0",
        "user_sync_fail": "0",
        "user_sync_time": "",
    },
    "sync_wecom": {
        "corp_id": "",
        "corp_secret": "",
        # 打卡应用 Secret（可选；空则复用 corp_secret，需具备打卡权限）
        "checkin_secret": "",
        "sync_dept_id": "",
        "sync_root_dept_id": "",
        "enable_dept_event": "false",
        "enable_user_event": "false",
        "callback_url": "",
        "callback_token": "",
        "callback_aes_key": "",
        "callback_registered": "false",
        "dept_sync_total": "0",
        "dept_sync_success": "0",
        "dept_sync_fail": "0",
        "dept_sync_time": "",
        "user_sync_total": "0",
        "user_sync_success": "0",
        "user_sync_fail": "0",
        "user_sync_time": "",
    },
    "sync_feishu": {
        "app_id": "",
        "app_secret": "",
        "sync_dept_id": "",
        "sync_root_dept_id": "",
        "enable_dept_event": "false",
        "enable_user_event": "false",
        "callback_url": "",
        "encrypt_key": "",
        "verification_token": "",
        "callback_registered": "false",
        "dept_sync_total": "0",
        "dept_sync_success": "0",
        "dept_sync_fail": "0",
        "dept_sync_time": "",
        "user_sync_total": "0",
        "user_sync_success": "0",
        "user_sync_fail": "0",
        "user_sync_time": "",
    },
    # ---- Payment ----
    "pay_wechat": {
        "enabled": "false",
        "sandbox": "true",
        "mchid": "",
        "appid": "",
        "api_v3_key": "",
        "serial_no": "",
        "private_key": "",
        "notify_url": "",
    },
    "pay_alipay": {
        "enabled": "false",
        "sandbox": "true",
        "debug": "true",
        "app_id": "",
        "app_private_key": "",
        "public_key": "",
        "notify_url": "",
        "sign_type": "RSA2",
    },
    # ---- 团购核销 ----
    "groupon_meituan": {
        "enabled": "false",
        "sandbox": "true",
        "developer_id": "",
        "sign_key": "",
        "app_auth_token": "",
        "business_id": "1",
        "poi_id": "",
    },
    "groupon_douyin": {
        "enabled": "false",
        "sandbox": "true",
        "app_id": "",
        "app_secret": "",
        "poi_id": "",
        "account_id": "",
    },
    # ---- 进销存 ----
    "erp_inventory": {
        # 销售/采购订单审核通过后，自动按剩余数量生成草稿出入库单（可编辑后再提交审核）
        "auto_stock_on_order_approved": "false",
    },
    # ---- 项目管理（P0 业财主线）----
    "erp_project": {
        # 销售订单/出库、采购订单/入库、收付款、其他收支审核或完成时是否强制项目号
        "require_project_on_docs": "false",
        # 结项时未完成里程碑：true=阻断，false=仅警告
        "close_block_open_milestones": "true",
        # 结项时无预算行：仅警告（不阻断）
        "close_warn_no_budget": "true",
        # 预算控制：none=关闭 / soft=超预算预警不阻断 / hard=超预算阻断
        "budget_control_mode": "none",
        # 占用层级：po_commit=已发生+未清采购承诺（入库/核销付款不重复加码）/ actual=仅总账已发生
        "budget_occupy_layer": "po_commit",
        # 报工是否自动生成凭证（借 费用科目 / 贷 应付职工薪酬）
        "timesheet_post_to_gl": "false",
        "timesheet_debit_subject": "5602",
        "timesheet_credit_subject": "2211",
        # 开启后按项目成员权限过滤可见/预算/成本/结项（负责人与超管始终放行；无成员的项目仍开放）
        "member_acl_enabled": "false",
        # 结项时无决算快照：true=阻断，false=仅警告（见 close_warn_no_settlement）
        "close_require_settlement": "false",
        "close_warn_no_settlement": "true",
        # 预警阈值
        "alert_budget_overrun_pct": "100",
        "alert_receipt_overdue_days": "0",
        # 关闭后禁止挂接新成本（采购/费用审批、报工等）
        "block_cost_on_closed": "true",
        # 新预警是否推站内消息给负责人/成员
        "alert_push_message": "true",
        # EAC 算法：progress | budget_remain | max_ac_budget
        "eac_formula": "progress",
    },
    # ---- 税务发票 ----
    "erp_invoice": {
        # 本地 OCR：PDF 抽文本 + RapidOCR（进程内或 HTTP 旁路）
        "ocr_enabled": "true",
        # auto | local | http（推荐 http，对接 deploy/ocr）
        "ocr_mode": "http",
        "ocr_http_url": "http://ocr:9000/ocr",
        # general=一般纳税人（出入库拆税+进项认证）；small=小规模（不拆进项抵扣）
        "taxpayer_type": "general",
        # 票单勾稽容差（元）
        "match_tolerance": "0.05",
        # 进项认证前是否必须勾稽通过
        "require_match_before_certify": "true",
        # 税局查验独立开关，默认关
        "tax_bureau_verify_enabled": "false",
        "tax_bureau_verify_endpoint": "",
        "tax_bureau_verify_app_id": "",
        "tax_bureau_verify_app_key": "",
    },
    # ---- 财务凭证外推（畅捷通 T+ / 金蝶星空 K3Cloud，租户二选一）----
    "erp_finance_sync": {
        "enabled": "false",
        # none | tplus | k3cloud
        "target": "none",
        # 触发来源，逗号分隔
        "source_types": "receipt,payment,charge",
        # 缺科目映射时：fail=记失败；skip=跳过
        "missing_map_policy": "fail",
        # ---- 畅捷通 T+ ----
        "tplus_base_url": "",
        "tplus_app_key": "",
        "tplus_app_secret": "",
        "tplus_org_id": "",
        "tplus_doc_type": "",
        # ---- 金蝶星空 K3Cloud ----
        "k3_base_url": "",
        "k3_acct_id": "",
        "k3_username": "",
        "k3_password": "",
        "k3_lcid": "2052",
        "k3_account_book": "",
        "k3_voucher_group": "PRE001",
        # 保存后是否 Submit/Audit（默认仅 Save）
        "auto_submit": "false",
    },
    # ---- 审批 IM 卡片推送（复用 notify_wecom / notify_dingtalk 凭证）----
    "erp_workflow_notify": {
        # 总开关：开启后，待审节点向审批人推送企微/钉钉工作通知卡片
        "enabled": "true",
        # 渠道：wecom,dingtalk（逗号分隔）
        "channels": "wecom,dingtalk",
        # 业务类型白名单，空=全部；默认仅采购订单
        "business_types": "purchase_order",
        "card_title_tpl": "【待审批】{label} {number}",
        "detail_base_url": "https://heyi.ld3.cc",
        # UniApp H5 根地址（卡片默认跳这里，免进 PC 后台）
        "h5_base_url": "https://heyi.ld3.cc/m",
        # web | h5 | auto —— 钉钉/企微卡片优先 H5
        "prefer_client": "h5",
    },
    # ---- HR 人事单据 OA 卡片（复用 notify_wecom / notify_dingtalk）----
    "hr_oa_notify": {
        "enabled": "true",
        # wecom,dingtalk,site（逗号分隔；wecom 在 NotifyService 内映射 wechat）
        "channels": "wecom,dingtalk,site",
        # 额外接收人 User.id，逗号分隔（如 HR 专员）；员工本人绑定账号也会收到
        "extra_user_ids": "",
        "detail_base_url": "https://heyi.ld3.cc",
        "contract_expiring_days": "30",
    },
}

# OAuth group → settings 回退映射
OAUTH_SETTINGS_FALLBACK = {
    "oauth_gitee": {
        "client_id": "GITEE_CLIENT_ID",
        "client_secret": "GITEE_CLIENT_SECRET",
        "redirect_uri": "GITEE_REDIRECT_URI",
    },
    "oauth_github": {
        "client_id": "GITHUB_CLIENT_ID",
        "client_secret": "GITHUB_CLIENT_SECRET",
        "redirect_uri": "GITHUB_REDIRECT_URI",
    },
    "oauth_qq": {
        "client_id": "QQ_APP_ID",
        "client_secret": "QQ_APP_KEY",
        "redirect_uri": "QQ_REDIRECT_URI",
    },
    "oauth_google": {
        "client_id": "GOOGLE_CLIENT_ID",
        "client_secret": "GOOGLE_CLIENT_SECRET",
        "redirect_uri": "GOOGLE_REDIRECT_URI",
    },
    "oauth_wechat": {
        "client_id": "WECHAT_APP_ID",
        "client_secret": "WECHAT_APP_SECRET",
        "redirect_uri": "WECHAT_REDIRECT_URI",
    },
    "oauth_microsoft": {
        "client_id": "MICROSOFT_CLIENT_ID",
        "client_secret": "MICROSOFT_CLIENT_SECRET",
        "redirect_uri": "MICROSOFT_REDIRECT_URI",
    },
    "oauth_dingtalk": {
        "client_id": "DINGTALK_APP_ID",
        "client_secret": "DINGTALK_APP_SECRET",
        "redirect_uri": "DINGTALK_REDIRECT_URI",
        "h5_redirect_uri": "DINGTALK_H5_REDIRECT_URI",
    },
    "oauth_feishu": {
        "client_id": "FEISHU_APP_ID",
        "client_secret": "FEISHU_APP_SECRET",
        "redirect_uri": "FEISHU_REDIRECT_URI",
    },
    "oauth_wecom": {
        "corp_id": "WECOM_CORP_ID",
        "agent_id": "WECOM_AGENT_ID",
        "client_secret": "WECOM_SECRET",
        "redirect_uri": "WECOM_REDIRECT_URI",
        "h5_redirect_uri": "WECOM_H5_REDIRECT_URI",
    },
}

# 支付配置 → settings 回退
PAYMENT_SETTINGS_FALLBACK = {
    "pay_wechat": {
        "mchid": "WECHAT_PAY_MCHID",
        "appid": "WECHAT_PAY_APPID",
        "api_v3_key": "WECHAT_PAY_API_V3_KEY",
        "serial_no": "WECHAT_PAY_SERIAL_NO",
        "private_key": "WECHAT_PAY_PRIVATE_KEY",
        "notify_url": "WECHAT_PAY_NOTIFY_URL",
        "sandbox": "PAYMENT_SANDBOX",
    },
    "pay_alipay": {
        "app_id": "ALIPAY_APP_ID",
        "app_private_key": "ALIPAY_APP_PRIVATE_KEY",
        "public_key": "ALIPAY_PUBLIC_KEY",
        "notify_url": "ALIPAY_NOTIFY_URL",
        "sign_type": "ALIPAY_SIGN_TYPE",
        "debug": "ALIPAY_DEBUG",
        "sandbox": "PAYMENT_SANDBOX",
    },
    # ---- 库存健康度红黄线 ----
    "inventory_health": {
        "days": "30",
        "stale_days": "90",
        "dos_low_yellow": "14",
        "dos_low_red": "7",
        "dos_high_yellow": "60",
        "dos_high_red": "90",
        "age_yellow": "60",
        "age_red": "90",
        "stale_amount_yellow": "5000",
        "stale_amount_red": "20000",
        "target_dos": "30",
        "due_days_red": "3",
        "due_days_yellow": "7",
        "default_lead_time_days": "7",
        "default_safety_days": "7",
    },
}

PROVIDER_TO_OAUTH_GROUP = {
    "gitee": "oauth_gitee",
    "github": "oauth_github",
    "qq": "oauth_qq",
    "google": "oauth_google",
    "wechat": "oauth_wechat",
    "microsoft": "oauth_microsoft",
    "dingtalk": "oauth_dingtalk",
    "feishu": "oauth_feishu",
    "wecom": "oauth_wecom",
}
