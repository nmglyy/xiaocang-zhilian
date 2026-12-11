#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""CRM 核心模型：客户扩展、线索、商机、跟进活动。"""
from django.db import models

from common.fu_model import RootModel


class CrmAccountProfile(RootModel):
    """ERP Client 的 CRM 扩展档案（1:1）。"""

    SOURCE_CHOICES = [
        ("manual", "手工录入"),
        ("import", "导入"),
        ("wecom", "企业微信"),
        ("outbound", "外呼"),
        ("referral", "转介绍"),
        ("store", "门店"),
        ("other", "其他"),
    ]
    STAGE_CHOICES = [
        ("prospect", "潜客"),
        ("intent", "意向"),
        ("won", "成交"),
        ("dormant", "沉睡"),
        ("lost", "流失"),
    ]
    POOL_CHOICES = [
        ("private", "私海"),
        ("public", "公海"),
    ]

    client = models.OneToOneField(
        to="core.Client",
        on_delete=models.CASCADE,
        related_name="crm_profile",
        verbose_name="客户",
    )
    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_owned_accounts",
        db_constraint=False,
        verbose_name="负责人",
    )
    source = models.CharField(max_length=32, choices=SOURCE_CHOICES, default="manual", verbose_name="来源")
    stage = models.CharField(max_length=32, choices=STAGE_CHOICES, default="prospect", verbose_name="生命周期")
    pool_status = models.CharField(max_length=16, choices=POOL_CHOICES, default="private", verbose_name="公私海")
    tags = models.JSONField(default=list, blank=True, verbose_name="标签")
    tag_meta = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="标签来源",
        help_text='{"高价值":{"origin":"rule|channel|manual|wecom","updated_at":"..."}}',
    )
    wecom_tags_synced_at = models.DateTimeField(
        null=True, blank=True, verbose_name="最近从企微同步标签时间"
    )
    collaborator_ids = models.JSONField(default=list, blank=True, verbose_name="协作人用户ID列表")
    notify_preference = models.CharField(
        max_length=32,
        default="wecom_first",
        verbose_name="触达偏好",
        help_text="wecom_first / phone_first / reject_marketing",
    )
    wecom_external_userid = models.CharField(max_length=128, null=True, blank=True, db_index=True, verbose_name="企微外部联系人")
    wecom_follow_userids = models.JSONField(default=list, blank=True, verbose_name="添加该客户的员工userid")
    wecom_friend_status = models.CharField(
        max_length=16,
        default="active",
        db_index=True,
        verbose_name="企微好友状态",
        help_text="active=正常 / lost=已流失(删好友)",
    )
    wecom_lost_at = models.DateTimeField(null=True, blank=True, verbose_name="企微流失时间")
    wecom_lost_by_userid = models.CharField(max_length=64, null=True, blank=True, verbose_name="流失相关员工userid")
    wecom_contact_way_code = models.CharField(max_length=64, null=True, blank=True, db_index=True, verbose_name="获客活码渠道编码")
    last_follow_at = models.DateTimeField(null=True, blank=True, verbose_name="最近跟进时间")
    next_follow_at = models.DateTimeField(null=True, blank=True, verbose_name="下次跟进时间")
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name="备注")
    # 公海池（C-09）
    pool_entered_at = models.DateTimeField(null=True, blank=True, verbose_name="进入公海时间")
    pool_protected_until = models.DateTimeField(null=True, blank=True, verbose_name="保护期截止")
    last_claimed_at = models.DateTimeField(null=True, blank=True, verbose_name="最近领取时间")

    class Meta:
        db_table = "crm_account_profile"
        verbose_name = "CRM客户档案"
        verbose_name_plural = verbose_name


class CrmContact(RootModel):
    """客户联系人（一客户多人）。主联系人回写 ERP Client.contact/phone。"""

    ROLE_CHOICES = [
        ("decision", "决策人"),
        ("buyer", "采购"),
        ("finance", "财务"),
        ("tech", "技术"),
        ("other", "其他"),
    ]

    client = models.ForeignKey(
        to="core.Client",
        on_delete=models.CASCADE,
        related_name="crm_contacts",
        verbose_name="客户",
    )
    name = models.CharField(max_length=64, verbose_name="姓名")
    phone = models.CharField(max_length=32, null=True, blank=True, db_index=True, verbose_name="手机号")
    email = models.CharField(max_length=128, null=True, blank=True, verbose_name="邮箱")
    title = models.CharField(max_length=64, null=True, blank=True, verbose_name="职务")
    role = models.CharField(max_length=16, choices=ROLE_CHOICES, default="other", db_index=True, verbose_name="角色")
    is_primary = models.BooleanField(default=False, db_index=True, verbose_name="主联系人")
    wecom_external_userid = models.CharField(
        max_length=128, null=True, blank=True, db_index=True, verbose_name="企微外部联系人"
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_contact"
        verbose_name = "CRM联系人"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["client", "is_deleted"]),
            models.Index(fields=["client", "is_primary"]),
        ]


class CrmLead(RootModel):
    """线索。"""

    STATUS_CHOICES = [
        ("open", "跟进中"),
        ("converted", "已转化"),
        ("discarded", "已废弃"),
    ]
    SOURCE_CHOICES = CrmAccountProfile.SOURCE_CHOICES

    name = models.CharField(max_length=64, verbose_name="联系人/线索名")
    company = models.CharField(max_length=128, null=True, blank=True, verbose_name="公司")
    phone = models.CharField(max_length=32, null=True, blank=True, db_index=True, verbose_name="手机号")
    email = models.CharField(max_length=128, null=True, blank=True, verbose_name="邮箱")
    source = models.CharField(max_length=32, choices=SOURCE_CHOICES, default="manual", verbose_name="来源")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="open", db_index=True, verbose_name="状态")
    intent_category = models.CharField(max_length=128, null=True, blank=True, verbose_name="意向品类")
    budget = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True, verbose_name="预算")
    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_leads",
        db_constraint=False,
        verbose_name="负责人",
    )
    client = models.ForeignKey(
        to="core.Client",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_leads",
        verbose_name="转化客户",
    )
    discard_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name="废弃原因")
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name="备注")
    last_follow_at = models.DateTimeField(null=True, blank=True, verbose_name="最近跟进时间")
    next_follow_at = models.DateTimeField(null=True, blank=True, verbose_name="下次跟进时间")

    class Meta:
        db_table = "crm_lead"
        verbose_name = "CRM线索"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["status", "owner"]),
            models.Index(fields=["phone", "is_deleted"]),
        ]


class CrmOpportunityStage(RootModel):
    """商机阶段（可配置）。"""

    code = models.CharField(max_length=32, unique=True, verbose_name="阶段编码")
    name = models.CharField(max_length=64, verbose_name="阶段名称")
    win_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name="默认赢单率%")
    is_won = models.BooleanField(default=False, verbose_name="是否赢单阶段")
    is_lost = models.BooleanField(default=False, verbose_name="是否输单阶段")
    is_active = models.BooleanField(default=True, verbose_name="启用")
    require_amount = models.BooleanField(default=False, verbose_name="进入本阶段需填写金额")
    require_next_follow = models.BooleanField(default=False, verbose_name="进入本阶段需下次跟进时间")
    min_amount = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True, verbose_name="进入本阶段最低金额"
    )

    class Meta:
        db_table = "crm_opportunity_stage"
        verbose_name = "CRM商机阶段"
        ordering = ("-sort", "sys_create_datetime")


class CrmOpportunity(RootModel):
    """商机。"""

    STATUS_CHOICES = [
        ("open", "进行中"),
        ("won", "赢单"),
        ("lost", "输单"),
    ]

    name = models.CharField(max_length=128, verbose_name="商机名称")
    client = models.ForeignKey(
        to="core.Client",
        on_delete=models.PROTECT,
        related_name="crm_opportunities",
        verbose_name="客户",
    )
    lead = models.ForeignKey(
        to="core.CrmLead",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="opportunities",
        verbose_name="来源线索",
    )
    stage = models.ForeignKey(
        to="core.CrmOpportunityStage",
        on_delete=models.PROTECT,
        related_name="opportunities",
        verbose_name="阶段",
    )
    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_opportunities",
        db_constraint=False,
        verbose_name="负责人",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="预计金额")
    win_rate = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name="赢单率%")
    expected_close_date = models.DateField(null=True, blank=True, verbose_name="预计成交日")
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="open", db_index=True, verbose_name="状态")
    lost_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name="输单原因")
    lost_reason_code = models.CharField(max_length=32, null=True, blank=True, db_index=True, verbose_name="输单原因编码")
    sales_order = models.ForeignKey(
        to="core.SalesOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_opportunities",
        verbose_name="关联销售订单",
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name="备注")
    last_follow_at = models.DateTimeField(null=True, blank=True, verbose_name="最近跟进时间")
    next_follow_at = models.DateTimeField(null=True, blank=True, verbose_name="下次跟进时间")
    stage_entered_at = models.DateTimeField(null=True, blank=True, verbose_name="进入当前阶段时间")

    class Meta:
        db_table = "crm_opportunity"
        verbose_name = "CRM商机"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["status", "owner"]),
            models.Index(fields=["client", "is_deleted"]),
        ]


class CrmActivity(RootModel):
    """跟进 / 任务 / 拜访活动。"""

    TYPE_CHOICES = [
        ("follow", "跟进记录"),
        ("task", "待办任务"),
        ("visit", "拜访"),
        ("collection", "催收任务"),
    ]
    RELATED_CHOICES = [
        ("client", "客户"),
        ("lead", "线索"),
        ("opportunity", "商机"),
    ]
    STATUS_CHOICES = [
        ("open", "未完成"),
        ("done", "已完成"),
        ("cancelled", "已取消"),
    ]

    activity_type = models.CharField(max_length=16, choices=TYPE_CHOICES, default="follow", db_index=True, verbose_name="类型")
    related_type = models.CharField(max_length=16, choices=RELATED_CHOICES, verbose_name="关联类型")
    related_id = models.CharField(max_length=36, db_index=True, verbose_name="关联ID")
    title = models.CharField(max_length=128, verbose_name="标题")
    content = models.TextField(null=True, blank=True, verbose_name="内容")
    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_activities",
        db_constraint=False,
        verbose_name="负责人",
    )
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default="done", db_index=True, verbose_name="状态")
    due_at = models.DateTimeField(null=True, blank=True, verbose_name="截止/计划时间")
    done_at = models.DateTimeField(null=True, blank=True, verbose_name="完成时间")
    next_follow_at = models.DateTimeField(null=True, blank=True, verbose_name="下次跟进时间")
    channel = models.CharField(max_length=32, null=True, blank=True, verbose_name="渠道")  # phone/wecom/visit/other
    overdue_notified_at = models.DateTimeField(null=True, blank=True, verbose_name="逾期通知时间")
    checkin_at = models.DateTimeField(null=True, blank=True, verbose_name="签到时间")
    checkin_lat = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name="签到纬度")
    checkin_lng = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name="签到经度")
    checkin_address = models.CharField(max_length=256, null=True, blank=True, verbose_name="签到地址")
    extra = models.JSONField(default=dict, blank=True, verbose_name="扩展信息")

    class Meta:
        db_table = "crm_activity"
        verbose_name = "CRM活动"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["related_type", "related_id"]),
            models.Index(fields=["activity_type", "status", "owner"]),
            models.Index(fields=["due_at", "status", "owner"]),
        ]


class CrmTicket(RootModel):
    """售后服务工单（C-13 V1）。不直接改库存/退款，仅受理与协同跟踪。"""

    TYPE_CHOICES = [
        ("consult", "咨询解答"),
        ("complaint", "投诉建议"),
        ("return", "退货退款"),
        ("exchange", "换货"),
        ("repair", "质保维修"),
        ("install", "安装调试"),
        ("maintenance", "保养巡检"),
        ("pickup", "上门取送"),
    ]
    PRIORITY_CHOICES = [
        ("urgent", "紧急"),
        ("high", "高"),
        ("medium", "中"),
        ("low", "低"),
    ]
    STATUS_CHOICES = [
        ("new", "新建"),
        ("assigned", "已分派"),
        ("processing", "处理中"),
        ("pending_visit", "待上门"),
        ("visiting", "上门中"),
        ("pending_parts", "待备件"),
        ("pending_return", "待退换审核"),
        ("pending_confirm", "待客户确认"),
        ("closed", "已结案"),
        ("escalated", "已升级"),
    ]
    CHANNEL_CHOICES = [
        ("manual", "后台手工"),
        ("wecom", "企业微信"),
        ("phone", "电话"),
        ("store", "门店"),
        ("revisit", "回访转单"),
        ("other", "其他"),
    ]
    WARRANTY_CHOICES = [
        ("in", "保内"),
        ("out", "保外"),
        ("unknown", "未知"),
    ]
    ORDER_REF_CHOICES = [
        ("sales_order", "ERP销售单"),
        ("pos_order", "POS订单"),
        ("sales_out", "销售出库"),
        ("none", "无"),
    ]
    EXCEPTION_CHOICES = [
        ("customer_absent", "客户不在"),
        ("refuse_repair", "拒修"),
        ("reschedule", "改约"),
        ("other", "其他异常"),
    ]

    ticket_no = models.CharField(max_length=32, unique=True, db_index=True, verbose_name="服务单号")
    ticket_type = models.CharField(max_length=16, choices=TYPE_CHOICES, default="consult", db_index=True, verbose_name="类型")
    priority = models.CharField(max_length=16, choices=PRIORITY_CHOICES, default="medium", db_index=True, verbose_name="优先级")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default="new", db_index=True, verbose_name="状态")
    channel = models.CharField(max_length=16, choices=CHANNEL_CHOICES, default="manual", verbose_name="来源渠道")
    client = models.ForeignKey(
        to="core.Client",
        on_delete=models.PROTECT,
        related_name="crm_tickets",
        verbose_name="客户",
    )
    contact_name = models.CharField(max_length=64, null=True, blank=True, verbose_name="联系人")
    contact_phone = models.CharField(max_length=32, null=True, blank=True, verbose_name="联系电话")
    subject = models.CharField(max_length=128, verbose_name="主题")
    description = models.TextField(null=True, blank=True, verbose_name="问题描述")
    order_ref_type = models.CharField(max_length=16, choices=ORDER_REF_CHOICES, default="none", verbose_name="关联单据类型")
    order_ref_id = models.CharField(max_length=36, null=True, blank=True, verbose_name="关联单据ID")
    order_ref_no = models.CharField(max_length=64, null=True, blank=True, verbose_name="关联单据号")
    goods_name = models.CharField(max_length=128, null=True, blank=True, verbose_name="商品")
    serial_no = models.CharField(max_length=64, null=True, blank=True, verbose_name="序列号")
    warranty_status = models.CharField(max_length=16, choices=WARRANTY_CHOICES, default="unknown", verbose_name="质保状态")
    warranty_start_date = models.DateField(null=True, blank=True, verbose_name="质保起算日")
    warranty_months = models.PositiveIntegerField(default=12, verbose_name="质保月数")
    warranty_source = models.CharField(max_length=32, null=True, blank=True, verbose_name="质保起算来源")
    parts_items = models.JSONField(default=list, blank=True, verbose_name="备件耗用明细")
    related_other_out_id = models.CharField(max_length=36, null=True, blank=True, verbose_name="关联其他出库ID")
    related_other_out_no = models.CharField(max_length=64, null=True, blank=True, verbose_name="关联其他出库单号")
    assignee = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_assigned_tickets",
        db_constraint=False,
        verbose_name="处理人/工程师",
    )
    appointment_at = models.DateTimeField(null=True, blank=True, verbose_name="预约上门时间")
    address = models.CharField(max_length=256, null=True, blank=True, verbose_name="上门地址")
    # C-18 派工上门
    accepted_at = models.DateTimeField(null=True, blank=True, verbose_name="工程师接单时间")
    checkin_at = models.DateTimeField(null=True, blank=True, verbose_name="签到时间")
    checkout_at = models.DateTimeField(null=True, blank=True, verbose_name="签退时间")
    checkin_lat = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name="签到纬度")
    checkin_lng = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True, verbose_name="签到经度")
    checkin_address = models.CharField(max_length=256, null=True, blank=True, verbose_name="签到地址")
    service_note = models.TextField(null=True, blank=True, verbose_name="服务纪要")
    fault_phenomenon = models.CharField(max_length=256, null=True, blank=True, verbose_name="故障现象")
    treatment_measures = models.CharField(max_length=512, null=True, blank=True, verbose_name="处理措施")
    parts_replaced = models.CharField(max_length=256, null=True, blank=True, verbose_name="更换配件")
    exception_code = models.CharField(
        max_length=32, choices=EXCEPTION_CHOICES, null=True, blank=True, verbose_name="上门异常"
    )
    exception_note = models.CharField(max_length=256, null=True, blank=True, verbose_name="异常说明")
    sla_first_response_at = models.DateTimeField(null=True, blank=True, verbose_name="首响截止")
    sla_resolve_at = models.DateTimeField(null=True, blank=True, verbose_name="解决截止")
    first_responded_at = models.DateTimeField(null=True, blank=True, verbose_name="实际首响时间")
    resolved_at = models.DateTimeField(null=True, blank=True, verbose_name="实际解决时间")
    related_erp_return_id = models.CharField(max_length=36, null=True, blank=True, verbose_name="关联ERP退货单")
    related_pos_refund_id = models.CharField(max_length=36, null=True, blank=True, verbose_name="关联POS退款单")
    close_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name="结案原因")
    result_note = models.TextField(null=True, blank=True, verbose_name="处理结果")
    satisfaction = models.DecimalField(max_digits=3, decimal_places=1, null=True, blank=True, verbose_name="满意度评分")
    sla_notified_at = models.DateTimeField(null=True, blank=True, verbose_name="SLA超时通知时间")
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_ticket"
        verbose_name = "CRM售后工单"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=["status", "assignee"]),
            models.Index(fields=["client", "is_deleted"]),
            models.Index(fields=["ticket_type", "priority"]),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import allocate_document_number

        return allocate_document_number(
            key="CrmTicket",
            default_number="SV001",
            seed_model=cls,
            number_field="ticket_no",
        )


class CrmTagRule(RootModel):
    """自动标签规则（C-20）。"""

    RULE_TYPES = [
        ("dormant_days", "沉睡天数（无消费/无跟进）"),
        ("min_orders", "累计订单数"),
        ("min_consumption", "累计消费金额"),
        ("avg_order", "客单价"),
        ("stage", "生命周期等于"),
        ("manual_only", "仅手工（占位）"),
    ]

    code = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="规则编码")
    name = models.CharField(max_length=128, verbose_name="规则名称")
    rule_type = models.CharField(max_length=32, choices=RULE_TYPES, verbose_name="规则类型")
    tag = models.CharField(max_length=64, verbose_name="打上标签")
    params = models.JSONField(default=dict, blank=True, verbose_name="参数")
    also_set_stage = models.CharField(max_length=32, null=True, blank=True, verbose_name="同时设置生命周期")
    remove_if_unmatched = models.BooleanField(default=False, verbose_name="不满足时移除标签")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_tag_rule"
        verbose_name = "CRM标签规则"
        verbose_name_plural = verbose_name
        ordering = ("-sort", "sys_create_datetime")


class CrmSegment(RootModel):
    """客户分群（C-20）。"""

    name = models.CharField(max_length=128, verbose_name="分群名称")
    code = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="分群编码")
    filters = models.JSONField(default=dict, blank=True, verbose_name="筛选条件")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")
    last_run_at = models.DateTimeField(null=True, blank=True, verbose_name="最近预览/发券时间")
    last_member_count = models.IntegerField(default=0, verbose_name="最近成员数")

    class Meta:
        db_table = "crm_segment"
        verbose_name = "CRM客户分群"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)


class CrmAssignRule(RootModel):
    """新客分配规则（P1-5 轻量）：按来源/活码/标签匹配后指定人、轮询或进公海。"""

    STRATEGY_FIXED = "fixed"
    STRATEGY_ROUND_ROBIN = "round_robin"
    STRATEGY_TO_PUBLIC = "to_public"
    STRATEGY_CHOICES = (
        (STRATEGY_FIXED, "指定负责人"),
        (STRATEGY_ROUND_ROBIN, "成员轮询"),
        (STRATEGY_TO_PUBLIC, "直接进公海"),
    )

    name = models.CharField(max_length=128, verbose_name="规则名称")
    priority = models.PositiveIntegerField(
        default=100,
        db_index=True,
        verbose_name="优先级",
        help_text="数字越小越先匹配",
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    match_source = models.CharField(
        max_length=32,
        blank=True,
        default="",
        verbose_name="匹配来源",
        help_text="空=不限；如 wecom",
    )
    match_contact_way_code = models.CharField(
        max_length=64,
        blank=True,
        default="",
        db_index=True,
        verbose_name="匹配活码编码",
        help_text="空=不限",
    )
    match_lead_tag = models.CharField(
        max_length=128,
        blank=True,
        default="",
        verbose_name="匹配线索标签",
        help_text="空=不限；对应活码 lead_tag",
    )
    strategy = models.CharField(
        max_length=32,
        choices=STRATEGY_CHOICES,
        default=STRATEGY_FIXED,
        db_index=True,
        verbose_name="分配策略",
    )
    assignee_user_ids = models.JSONField(
        default=list,
        blank=True,
        verbose_name="负责人用户ID列表",
        help_text="fixed 取第一个；round_robin 在列表内轮询",
    )
    rr_cursor = models.PositiveIntegerField(default=0, verbose_name="轮询游标")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_assign_rule"
        verbose_name = "CRM分配规则"
        verbose_name_plural = verbose_name
        ordering = ("priority", "sys_create_datetime")


class CrmWecomMaterial(RootModel):
    """企微轻量素材库（文本 / 链接 / 图片），供欢迎语等引用。"""

    TYPE_TEXT = "text"
    TYPE_LINK = "link"
    TYPE_IMAGE = "image"
    TYPE_CHOICES = (
        (TYPE_TEXT, "文本"),
        (TYPE_LINK, "链接"),
        (TYPE_IMAGE, "图片"),
    )

    name = models.CharField(max_length=128, verbose_name="素材名称")
    msg_type = models.CharField(
        max_length=16, default=TYPE_TEXT, choices=TYPE_CHOICES, db_index=True, verbose_name="类型"
    )
    text = models.TextField(blank=True, default="", verbose_name="文本内容")
    link_title = models.CharField(max_length=128, null=True, blank=True, verbose_name="链接标题")
    link_url = models.CharField(max_length=512, null=True, blank=True, verbose_name="链接URL")
    link_picurl = models.CharField(max_length=512, null=True, blank=True, verbose_name="链接封面")
    link_desc = models.CharField(max_length=256, null=True, blank=True, verbose_name="链接描述")
    image_url = models.CharField(
        max_length=512,
        null=True,
        blank=True,
        verbose_name="图片源URL",
        help_text="公网可访问的图片地址；发送欢迎语时会 uploadimg 到企微",
    )
    image_pic_url = models.CharField(
        max_length=512,
        null=True,
        blank=True,
        verbose_name="企微图片URL",
        help_text="media/uploadimg 返回的永久链接缓存",
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_wecom_material"
        verbose_name = "CRM企微素材"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)


class CrmWecomCorpTag(RootModel):
    """企微企业客户标签缓存与本地名称映射（P1-1）。"""

    wecom_group_id = models.CharField(max_length=64, db_index=True, verbose_name="企微标签组ID")
    wecom_group_name = models.CharField(max_length=128, blank=True, default="", verbose_name="企微标签组名")
    wecom_tag_id = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="企微标签ID")
    wecom_tag_name = models.CharField(max_length=128, verbose_name="企微标签名")
    local_name = models.CharField(
        max_length=64,
        db_index=True,
        verbose_name="本地标签名",
        help_text="写入 CRM profile.tags 的名称；默认等于企微标签名",
    )
    order = models.IntegerField(default=0, verbose_name="排序")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    last_synced_at = models.DateTimeField(null=True, blank=True, verbose_name="最近拉取时间")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_wecom_corp_tag"
        verbose_name = "CRM企微企业标签"
        verbose_name_plural = verbose_name
        ordering = ("wecom_group_name", "order", "local_name")


class CrmWecomContactWay(RootModel):
    """企微获客活码 / 渠道码（C-21）。state 对应企微 contact_way.state。"""

    RECEPTION_ASSIGNED = "assigned"
    RECEPTION_ROUND_ROBIN = "round_robin"
    RECEPTION_STRATEGY_CHOICES = (
        (RECEPTION_ASSIGNED, "全部接待人（企微分流）"),
        (RECEPTION_ROUND_ROBIN, "轮询单人接待"),
    )

    name = models.CharField(max_length=128, verbose_name="活码名称")
    code = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="渠道编码")
    state = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="企微State")
    config_id = models.CharField(max_length=128, null=True, blank=True, verbose_name="企微config_id")
    qr_code = models.CharField(max_length=512, null=True, blank=True, verbose_name="二维码URL")
    wecom_userids = models.JSONField(default=list, blank=True, verbose_name="接待员工userid列表")
    reception_strategy = models.CharField(
        max_length=32,
        default=RECEPTION_ASSIGNED,
        choices=RECEPTION_STRATEGY_CHOICES,
        verbose_name="接待策略",
        help_text="assigned=同步全部接待人；round_robin=二维码仅挂当前轮询员工",
    )
    reception_daily_limit = models.PositiveIntegerField(
        null=True,
        blank=True,
        verbose_name="单人每日接待上限",
        help_text="空=不限制；轮询时跳过已达上限的员工",
    )
    rr_cursor = models.PositiveIntegerField(default=0, verbose_name="轮询游标")
    reception_daily_stats = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="当日接待计数",
        help_text='{"date":"YYYY-MM-DD","counts":{"userid":n}}',
    )
    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_contact_ways",
        db_constraint=False,
        verbose_name="默认线索负责人",
    )
    lead_source = models.CharField(max_length=32, default="wecom", verbose_name="线索来源")
    lead_tag = models.CharField(max_length=64, null=True, blank=True, verbose_name="自动标签")
    skip_verify = models.BooleanField(default=True, verbose_name="免验证添加")
    welcome_enabled = models.BooleanField(default=False, verbose_name="启用欢迎语")
    welcome_material = models.ForeignKey(
        to="core.CrmWecomMaterial",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="contact_ways",
        db_constraint=False,
        verbose_name="欢迎语素材",
        help_text="选中后优先用素材内容；未选则用下方自定义字段",
    )
    welcome_text = models.TextField(blank=True, default="", verbose_name="欢迎语文本")
    welcome_link_title = models.CharField(max_length=128, null=True, blank=True, verbose_name="欢迎语链接标题")
    welcome_link_url = models.CharField(max_length=512, null=True, blank=True, verbose_name="欢迎语链接URL")
    welcome_link_picurl = models.CharField(max_length=512, null=True, blank=True, verbose_name="欢迎语链接封面")
    welcome_link_desc = models.CharField(max_length=256, null=True, blank=True, verbose_name="欢迎语链接描述")
    # 加好友最短 SOP（非画布）：欢迎语之后 → 建跟进待办 / 写下次跟进
    sop_enabled = models.BooleanField(
        default=True,
        verbose_name="启用加好友SOP",
        help_text="加好友成功后自动建跟进待办并写入下次跟进时间",
    )
    sop_create_task = models.BooleanField(default=True, verbose_name="SOP创建跟进待办")
    sop_follow_hours = models.PositiveIntegerField(
        default=24,
        verbose_name="SOP跟进时限(小时)",
        help_text="待办截止 / 下次跟进 = 加好友后 N 小时，范围 1～720",
    )
    sop_task_title = models.CharField(
        max_length=128,
        blank=True,
        default="",
        verbose_name="SOP待办标题",
        help_text="空则用默认「企微新好友首跟」",
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    lead_count = models.IntegerField(default=0, verbose_name="获客线索数")
    lost_count = models.IntegerField(default=0, verbose_name="流失次数")
    last_lead_at = models.DateTimeField(null=True, blank=True, verbose_name="最近获客时间")
    last_lost_at = models.DateTimeField(null=True, blank=True, verbose_name="最近流失时间")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_wecom_contact_way"
        verbose_name = "CRM企微活码"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)


class CrmWecomTransferLog(RootModel):
    """企微客户继承提交日志（P1-2 在职 / P1-3 离职）。"""

    KIND_ON_JOB = "on_job"
    KIND_RESIGNED = "resigned"
    KIND_CHOICES = (
        (KIND_ON_JOB, "在职继承"),
        (KIND_RESIGNED, "离职继承"),
    )

    STATUS_SUBMITTED = "submitted"
    STATUS_PARTIAL = "partial"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = (
        (STATUS_SUBMITTED, "已提交"),
        (STATUS_PARTIAL, "部分成功"),
        (STATUS_FAILED, "失败"),
    )

    transfer_kind = models.CharField(
        max_length=16,
        default=KIND_ON_JOB,
        choices=KIND_CHOICES,
        db_index=True,
        verbose_name="继承类型",
    )
    handover_userid = models.CharField(max_length=64, db_index=True, verbose_name="原跟进员工userid")
    takeover_userid = models.CharField(max_length=64, db_index=True, verbose_name="接替员工userid")
    external_userids = models.JSONField(default=list, blank=True, verbose_name="外部联系人列表")
    profile_ids = models.JSONField(default=list, blank=True, verbose_name="本地档案ID列表")
    transfer_success_msg = models.CharField(max_length=200, blank=True, default="", verbose_name="继承成功提示语")
    status = models.CharField(
        max_length=16, default=STATUS_SUBMITTED, choices=STATUS_CHOICES, db_index=True, verbose_name="状态"
    )
    success_count = models.IntegerField(default=0, verbose_name="成功数")
    fail_count = models.IntegerField(default=0, verbose_name="失败数")
    wecom_response = models.JSONField(default=dict, blank=True, verbose_name="企微原始响应")
    result_detail = models.JSONField(default=dict, blank=True, verbose_name="结果明细")

    class Meta:
        db_table = "crm_wecom_transfer_log"
        verbose_name = "CRM企微继承日志"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)


class CrmWecomGroupChat(RootModel):
    """企微客户群缓存（P2-1）。"""

    chat_id = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="客户群ID")
    name = models.CharField(max_length=128, blank=True, default="", verbose_name="群名")
    owner_userid = models.CharField(max_length=64, blank=True, default="", db_index=True, verbose_name="群主userid")
    notice = models.TextField(blank=True, default="", verbose_name="群公告")
    member_count = models.PositiveIntegerField(default=0, verbose_name="成员数")
    external_member_count = models.PositiveIntegerField(default=0, verbose_name="外部成员数")
    create_time = models.DateTimeField(null=True, blank=True, verbose_name="群创建时间")
    status = models.PositiveSmallIntegerField(
        default=0,
        db_index=True,
        verbose_name="跟进状态",
        help_text="0正常 1离职待继承 2继承中 3继承完成",
    )
    tags = models.JSONField(default=list, blank=True, verbose_name="本地群标签")
    member_snapshot = models.JSONField(default=list, blank=True, verbose_name="成员快照")
    last_synced_at = models.DateTimeField(null=True, blank=True, verbose_name="最近同步时间")
    # P2-3 简易群 SOP：入群后建跟进待办
    sop_enabled = models.BooleanField(default=False, verbose_name="启用入群SOP")
    sop_follow_hours = models.PositiveIntegerField(
        default=24,
        verbose_name="入群跟进时限(小时)",
        help_text="外部成员入群后 N 小时建待办，范围 1～720",
    )
    sop_task_title = models.CharField(
        max_length=128,
        blank=True,
        default="",
        verbose_name="入群SOP待办标题",
        help_text="空则用默认「客户群新成员首跟」",
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_wecom_group_chat"
        verbose_name = "CRM企微客户群"
        verbose_name_plural = verbose_name
        ordering = ("-last_synced_at", "-sys_create_datetime")


class CrmWecomGroupJoinWay(RootModel):
    """企微群活码 / 入群方式（P2-2）。"""

    name = models.CharField(max_length=128, verbose_name="名称")
    state = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="渠道State")
    config_id = models.CharField(max_length=64, null=True, blank=True, db_index=True, verbose_name="企微配置ID")
    qr_code = models.CharField(max_length=512, null=True, blank=True, verbose_name="二维码URL")
    scene = models.PositiveSmallIntegerField(default=2, verbose_name="场景", help_text="1小程序 2二维码")
    chat_id_list = models.JSONField(default=list, blank=True, verbose_name="客户群ID列表")
    auto_create_room = models.BooleanField(default=False, verbose_name="群满自动建群")
    room_base_name = models.CharField(max_length=40, blank=True, default="", verbose_name="自动建群名前缀")
    room_base_id = models.PositiveIntegerField(default=1, verbose_name="自动建群起始序号")
    wecom_remark = models.CharField(max_length=30, blank=True, default="", verbose_name="企微备注")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="本地备注")

    class Meta:
        db_table = "crm_wecom_group_join_way"
        verbose_name = "CRM企微群活码"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)


class CrmWecomMassTask(RootModel):
    """企微群发任务（P2-4）：客户群发 / 客户群群发。"""

    CHAT_SINGLE = "single"
    CHAT_GROUP = "group"
    CHAT_CHOICES = (
        (CHAT_SINGLE, "客户群发"),
        (CHAT_GROUP, "客户群群发"),
    )
    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = (
        (STATUS_DRAFT, "草稿"),
        (STATUS_SUBMITTED, "已提交"),
        (STATUS_FAILED, "失败"),
    )

    name = models.CharField(max_length=128, verbose_name="任务名称")
    chat_type = models.CharField(
        max_length=16, choices=CHAT_CHOICES, default=CHAT_SINGLE, db_index=True, verbose_name="群发类型"
    )
    sender_userid = models.CharField(max_length=64, blank=True, default="", verbose_name="执行员工userid")
    text = models.TextField(blank=True, default="", verbose_name="文本内容")
    link_title = models.CharField(max_length=128, blank=True, default="", verbose_name="链接标题")
    link_url = models.CharField(max_length=512, blank=True, default="", verbose_name="链接URL")
    link_picurl = models.CharField(max_length=512, blank=True, default="", verbose_name="链接封面")
    link_desc = models.CharField(max_length=256, blank=True, default="", verbose_name="链接描述")
    external_userids = models.JSONField(default=list, blank=True, verbose_name="外部联系人列表")
    chat_id_list = models.JSONField(default=list, blank=True, verbose_name="客户群ID列表")
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True, verbose_name="状态"
    )
    msgid = models.CharField(max_length=64, blank=True, default="", db_index=True, verbose_name="企微msgid")
    fail_list = models.JSONField(default=list, blank=True, verbose_name="失败列表")
    wecom_response = models.JSONField(default=dict, blank=True, verbose_name="企微响应")
    error_message = models.CharField(max_length=512, blank=True, default="", verbose_name="错误信息")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_wecom_mass_task"
        verbose_name = "CRM企微群发任务"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)


class CrmWecomMomentTask(RootModel):
    """企微朋友圈发表任务（P2-5）。"""

    STATUS_DRAFT = "draft"
    STATUS_SUBMITTED = "submitted"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = (
        (STATUS_DRAFT, "草稿"),
        (STATUS_SUBMITTED, "已提交"),
        (STATUS_FAILED, "失败"),
    )

    name = models.CharField(max_length=128, verbose_name="任务名称")
    text = models.TextField(blank=True, default="", verbose_name="朋友圈文案")
    link_title = models.CharField(max_length=128, blank=True, default="", verbose_name="链接标题")
    link_url = models.CharField(max_length=512, blank=True, default="", verbose_name="链接URL")
    link_picurl = models.CharField(max_length=512, blank=True, default="", verbose_name="链接封面")
    link_desc = models.CharField(max_length=256, blank=True, default="", verbose_name="链接描述")
    sender_userids = models.JSONField(default=list, blank=True, verbose_name="发表员工userid列表")
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_DRAFT, db_index=True, verbose_name="状态"
    )
    jobid = models.CharField(max_length=64, blank=True, default="", db_index=True, verbose_name="企微jobid")
    wecom_response = models.JSONField(default=dict, blank=True, verbose_name="企微响应")
    error_message = models.CharField(max_length=512, blank=True, default="", verbose_name="错误信息")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_wecom_moment_task"
        verbose_name = "CRM企微朋友圈任务"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)


class CrmNotifyPolicy(RootModel):
    """通知编排策略（C-23）：意图 → 通道优先级（站内/企微/短信）。不含语音。"""

    intent = models.CharField(max_length=64, unique=True, db_index=True, verbose_name="意图编码")
    name = models.CharField(max_length=128, verbose_name="策略名称")
    channel_priority = models.JSONField(
        default=list,
        blank=True,
        verbose_name="通道优先级",
        help_text='如 ["wechat","site","sms"]；V1 仅 site/wechat/sms',
    )
    fallback_until_success = models.BooleanField(
        default=True, verbose_name="成功即停", help_text="前一通道成功则不再发后续；失败则降级"
    )
    rate_limit_hours = models.PositiveIntegerField(default=1, verbose_name="频控小时")
    quiet_start = models.IntegerField(
        null=True, blank=True, verbose_name="免打扰开始小时(0-23)", help_text="空=不启用"
    )
    quiet_end = models.IntegerField(null=True, blank=True, verbose_name="免打扰结束小时(0-23)")
    allow_in_quiet = models.JSONField(
        default=list, blank=True, verbose_name="免打扰仍允许通道", help_text='默认 ["site"]'
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_notify_policy"
        verbose_name = "CRM通知策略"
        verbose_name_plural = verbose_name
        ordering = ("intent",)


class CrmNotifyLog(RootModel):
    """通知编排发送日志。"""

    intent = models.CharField(max_length=64, db_index=True, verbose_name="意图")
    recipient_id = models.CharField(max_length=36, db_index=True, verbose_name="接收人")
    title = models.CharField(max_length=256, verbose_name="标题")
    content = models.TextField(null=True, blank=True, verbose_name="内容")
    channels_tried = models.JSONField(default=list, blank=True, verbose_name="尝试通道")
    channel_results = models.JSONField(default=dict, blank=True, verbose_name="通道结果")
    success = models.BooleanField(default=False, db_index=True, verbose_name="是否成功")
    skipped_reason = models.CharField(max_length=128, null=True, blank=True, verbose_name="跳过原因")
    link_type = models.CharField(max_length=64, null=True, blank=True, verbose_name="关联类型")
    link_id = models.CharField(max_length=36, null=True, blank=True, verbose_name="关联ID")

    class Meta:
        db_table = "crm_notify_log"
        verbose_name = "CRM通知日志"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)
        indexes = [
            models.Index(fields=["intent", "recipient_id", "sys_create_datetime"]),
        ]


class CrmWecomEventLog(RootModel):
    """企微客户联系事件日志（可运维重放）。"""

    change_type = models.CharField(max_length=64, db_index=True, verbose_name="事件类型")
    external_userid = models.CharField(max_length=128, null=True, blank=True, db_index=True, verbose_name="外部联系人")
    wecom_userid = models.CharField(max_length=64, null=True, blank=True, db_index=True, verbose_name="员工userid")
    state = models.CharField(max_length=128, null=True, blank=True, verbose_name="活码State")
    payload = models.JSONField(default=dict, blank=True, verbose_name="原始载荷")
    result = models.JSONField(default=dict, blank=True, verbose_name="处理结果")
    status = models.CharField(
        max_length=16,
        default="ok",
        db_index=True,
        verbose_name="状态",
        help_text="ok / error / ignored",
    )
    error_message = models.CharField(max_length=512, null=True, blank=True, verbose_name="错误信息")

    class Meta:
        db_table = "crm_wecom_event_log"
        verbose_name = "企微事件日志"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)
        indexes = [
            models.Index(fields=["change_type", "sys_create_datetime"]),
            models.Index(fields=["status", "sys_create_datetime"]),
        ]


class CrmQuote(RootModel):
    """商机报价单（方案 A / P2）：接受后可转销售订单。"""

    STATUS_CHOICES = [
        ("draft", "草稿"),
        ("sent", "已发出"),
        ("accepted", "已接受"),
        ("rejected", "已拒绝"),
        ("expired", "已过期"),
        ("cancelled", "已作废"),
    ]

    quote_no = models.CharField(max_length=32, unique=True, db_index=True, verbose_name="报价单号")
    name = models.CharField(max_length=128, verbose_name="报价标题")
    client = models.ForeignKey(
        to="core.Client",
        on_delete=models.PROTECT,
        related_name="crm_quotes",
        verbose_name="客户",
    )
    opportunity = models.ForeignKey(
        to="core.CrmOpportunity",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="quotes",
        verbose_name="关联商机",
    )
    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_quotes",
        db_constraint=False,
        verbose_name="负责人",
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default="draft", db_index=True, verbose_name="状态"
    )
    valid_until = models.DateField(null=True, blank=True, verbose_name="有效期至")
    amount = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="报价总额")
    contact_name = models.CharField(max_length=64, null=True, blank=True, verbose_name="联系人")
    contact_phone = models.CharField(max_length=32, null=True, blank=True, verbose_name="联系电话")
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name="备注")
    sales_order = models.ForeignKey(
        to="core.SalesOrder",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="crm_quotes",
        verbose_name="转出销售单",
    )
    accepted_at = models.DateTimeField(null=True, blank=True, verbose_name="接受时间")
    sent_at = models.DateTimeField(null=True, blank=True, verbose_name="发出时间")

    class Meta:
        db_table = "crm_quote"
        verbose_name = "CRM报价单"
        verbose_name_plural = verbose_name
        ordering = ("-sys_create_datetime",)
        indexes = [
            models.Index(fields=["status", "owner"]),
            models.Index(fields=["client", "is_deleted"]),
            models.Index(fields=["opportunity", "is_deleted"]),
        ]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import allocate_document_number

        return allocate_document_number(
            key="CrmQuote",
            default_number="QT001",
            seed_model=cls,
            number_field="quote_no",
        )


class CrmQuoteLine(RootModel):
    """报价明细。"""

    quote = models.ForeignKey(
        to="core.CrmQuote",
        on_delete=models.CASCADE,
        related_name="lines",
        verbose_name="报价单",
    )
    goods = models.ForeignKey(
        to="core.Goods",
        on_delete=models.PROTECT,
        related_name="crm_quote_lines",
        verbose_name="商品",
    )
    goods_name = models.CharField(max_length=128, verbose_name="商品名称快照")
    unit = models.ForeignKey(
        to="core.GoodsUnit",
        on_delete=models.PROTECT,
        related_name="crm_quote_lines",
        verbose_name="单位",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name="数量")
    price = models.DecimalField(max_digits=12, decimal_places=2, verbose_name="单价")
    discount_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name="折扣率%")
    tax_rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name="税率%")
    discount_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name="折扣额")
    tax_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name="税额")
    total_amount = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name="行金额")
    line_no = models.PositiveIntegerField(default=1, verbose_name="行号")
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name="备注")

    class Meta:
        db_table = "crm_quote_line"
        verbose_name = "CRM报价明细"
        verbose_name_plural = verbose_name
        ordering = ("line_no", "sys_create_datetime")


class CrmLostReason(RootModel):
    """输单原因字典。"""

    code = models.CharField(max_length=32, unique=True, verbose_name="编码")
    name = models.CharField(max_length=64, verbose_name="名称")
    is_active = models.BooleanField(default=True, db_index=True, verbose_name="启用")

    class Meta:
        db_table = "crm_lost_reason"
        verbose_name = "CRM输单原因"
        ordering = ("-sort", "sys_create_datetime")


class CrmOwnerTarget(RootModel):
    """销售月目标（人效对照）。"""

    owner = models.ForeignKey(
        to="core.User",
        on_delete=models.CASCADE,
        related_name="crm_owner_targets",
        db_constraint=False,
        verbose_name="负责人",
    )
    year = models.PositiveIntegerField(verbose_name="年")
    month = models.PositiveIntegerField(verbose_name="月")
    amount_target = models.DecimalField(max_digits=14, decimal_places=2, default=0, verbose_name="金额目标")

    class Meta:
        db_table = "crm_owner_target"
        verbose_name = "CRM销售月目标"
        constraints = [
            models.UniqueConstraint(fields=["owner", "year", "month"], name="uniq_crm_owner_target_month"),
        ]

