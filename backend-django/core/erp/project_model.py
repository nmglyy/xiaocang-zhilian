# -*- coding: utf-8 -*-
"""业务项目管理：主数据 + 预算 + 报工 + 里程碑（绑定核算项目）。"""
from django.db import models

from common.fu_model import RootModel


class BusinessProject(RootModel):
    """业务项目（执行维度），一对一绑定账套核算项目。"""

    STATUS_CHOICES = [
        ('draft', '立项'),
        ('active', '执行'),
        ('completed', '完工'),
        ('closed', '关闭'),
    ]
    # 合法状态跃迁（P0 基础状态机）
    STATUS_TRANSITIONS = {
        'draft': {'active', 'closed'},
        'active': {'completed', 'closed', 'draft'},
        'completed': {'closed', 'active'},
        'closed': {'active'},
    }
    TYPE_CHOICES = [
        ('investment', '投资'),
        ('engineering', '工程'),
        ('it_service', 'IT服务'),
        ('research', '科研'),
        ('other', '其他'),
    ]

    book = models.ForeignKey(
        'core.AccountBook',
        on_delete=models.CASCADE,
        related_name='business_projects',
        verbose_name='账套',
    )
    code = models.CharField(max_length=32, verbose_name='项目编码')
    name = models.CharField(max_length=128, verbose_name='项目名称')
    project_type = models.CharField(
        max_length=32,
        choices=TYPE_CHOICES,
        default='other',
        db_index=True,
        verbose_name='项目类型',
    )
    client = models.ForeignKey(
        'core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='business_projects',
        verbose_name='客户',
    )
    dept = models.ForeignKey(
        'core.Dept',
        on_delete=models.SET_NULL,
        db_constraint=False,
        null=True,
        blank=True,
        related_name='business_projects',
        verbose_name='参与组织/部门',
    )
    owner_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='负责人ID')
    owner_name = models.CharField(max_length=64, null=True, blank=True, verbose_name='负责人')
    start_date = models.DateField(null=True, blank=True, verbose_name='开始日期')
    end_date = models.DateField(null=True, blank=True, verbose_name='结束日期')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    accounting_project = models.OneToOneField(
        'core.AccountingProject',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='business_project',
        verbose_name='核算项目',
    )
    budget_version = models.PositiveIntegerField(default=1, verbose_name='预算版本号')
    # 五算当前编制阶段：估算 → 概算 → 预算（核算=凭证实际；决算=快照）
    BUDGET_STAGE_CHOICES = [
        ('estimate', '估算'),
        ('rough', '概算'),
        ('budget', '预算'),
    ]
    budget_stage = models.CharField(
        max_length=16,
        choices=BUDGET_STAGE_CHOICES,
        default='budget',
        db_index=True,
        verbose_name='预算编制阶段',
    )
    is_archived = models.BooleanField(default=False, db_index=True, verbose_name='已归档')
    archived_at = models.DateTimeField(null=True, blank=True, verbose_name='归档时间')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_business_project'
        ordering = ('-sys_create_datetime',)
        verbose_name = '业务项目'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['book', 'code'], name='uniq_erp_business_project_book_code'
            ),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'


class ProjectMember(RootModel):
    """项目成员与细粒度权限（可见 / 编预算 / 归集成本 / 结项）。"""

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='members',
        verbose_name='项目',
    )
    user_id = models.CharField(max_length=36, verbose_name='用户ID')
    user_name = models.CharField(max_length=64, verbose_name='用户姓名')
    can_view = models.BooleanField(default=True, verbose_name='可见')
    can_budget = models.BooleanField(default=False, verbose_name='编预算')
    can_cost = models.BooleanField(default=False, verbose_name='归集成本')
    can_close = models.BooleanField(default=False, verbose_name='结项')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_member'
        ordering = ('user_name', 'sys_create_datetime')
        verbose_name = '项目成员'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['project', 'user_id']),
        ]


class ProjectBudgetLine(RootModel):
    """项目预算行（费用类型维度）。"""

    DIRECTION_CHOICES = [
        ('income', '收入预算'),
        ('expenditure', '支出预算'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='budget_lines',
        verbose_name='项目',
    )
    direction = models.CharField(
        max_length=16,
        choices=DIRECTION_CHOICES,
        default='expenditure',
        db_index=True,
        verbose_name='预算方向',
    )
    expense_type = models.CharField(max_length=64, verbose_name='费用类型')
    subject_code = models.CharField(max_length=32, null=True, blank=True, verbose_name='科目编码')
    budget_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='预算金额')
    budget_year = models.PositiveIntegerField(
        null=True, blank=True, db_index=True, verbose_name='预算年度'
    )
    phase = models.CharField(
        max_length=32,
        null=True,
        blank=True,
        db_index=True,
        verbose_name='预算阶段',
        help_text='如 Q1/一期/设计阶段，空=全项目',
    )
    wbs = models.ForeignKey(
        'core.ProjectWbs',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='budget_lines',
        verbose_name='所属WBS',
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')
    sort = models.PositiveSmallIntegerField(default=1, verbose_name='排序')

    class Meta:
        db_table = 'erp_project_budget_line'
        ordering = ('sort', 'sys_create_datetime')
        verbose_name = '项目预算行'
        verbose_name_plural = verbose_name


class ProjectBudgetSnapshot(RootModel):
    """五算阶段快照：估算/概算/预算固化，或结项决算。"""

    STAGE_CHOICES = [
        ('estimate', '估算'),
        ('rough', '概算'),
        ('budget', '预算'),
        ('settlement', '决算'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='budget_snapshots',
        verbose_name='项目',
    )
    stage = models.CharField(max_length=16, choices=STAGE_CHOICES, verbose_name='五算阶段')
    version = models.PositiveIntegerField(default=1, verbose_name='阶段内版本')
    budget_income = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='收入预算合计'
    )
    budget_expenditure = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='支出预算合计'
    )
    actual_revenue = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='实际收入'
    )
    actual_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='实际成本'
    )
    actual_expense = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='实际费用'
    )
    labor_cost = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='报工人工'
    )
    gross_margin = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='简易毛利'
    )
    lines_json = models.JSONField(default=list, blank=True, verbose_name='预算行快照')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_budget_snapshot'
        ordering = ('-sys_create_datetime',)
        verbose_name = '项目五算快照'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['project', 'stage']),
        ]


class ProjectBudgetChangeLog(RootModel):
    """预算变更审计痕迹（版本递增时落一条）。"""

    ACTION_CHOICES = [
        ('create', '新增'),
        ('update', '修改'),
        ('delete', '删除'),
        ('adjust', '调整单生效'),
        ('approve', '审批通过'),
        ('reject', '审批驳回'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='budget_change_logs',
        verbose_name='项目',
    )
    version = models.PositiveIntegerField(verbose_name='变更后版本号')
    action = models.CharField(max_length=16, choices=ACTION_CHOICES, verbose_name='动作')
    line_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='预算行ID')
    summary = models.CharField(max_length=256, verbose_name='摘要')
    before_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, null=True, blank=True, verbose_name='变更前金额'
    )
    after_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, null=True, blank=True, verbose_name='变更后金额'
    )
    lines_snapshot = models.JSONField(null=True, blank=True, verbose_name='变更后预算行快照')

    class Meta:
        db_table = 'erp_project_budget_change_log'
        ordering = ('-version', '-sys_create_datetime')
        verbose_name = '项目预算变更日志'
        verbose_name_plural = verbose_name


class ProjectBudgetAdjustment(RootModel):
    """预算调整单：提交 → 审批/驳回；通过后落行并升版本。可接工作流。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('submitted', '待审'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='budget_adjustments',
        verbose_name='项目',
    )
    title = models.CharField(max_length=128, verbose_name='标题')
    reason = models.CharField(max_length=512, null=True, blank=True, verbose_name='调整原因')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    # 变更明细：[{op:add|update|delete, line_id?, direction, expense_type, subject_code,
    #             budget_amount, budget_year, phase, wbs_id, remark}]
    lines_json = models.JSONField(default=list, verbose_name='调整明细')
    before_version = models.PositiveIntegerField(null=True, blank=True, verbose_name='调整前版本')
    after_version = models.PositiveIntegerField(null=True, blank=True, verbose_name='调整后版本')
    submitted_at = models.DateTimeField(null=True, blank=True, verbose_name='提交时间')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    approver_name = models.CharField(max_length=64, null=True, blank=True, verbose_name='审批人')
    reject_reason = models.CharField(max_length=256, null=True, blank=True, verbose_name='驳回原因')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_budget_adjustment'
        ordering = ('-sys_create_datetime',)
        verbose_name = '项目预算调整单'
        verbose_name_plural = verbose_name

    @property
    def number(self) -> str:
        """供工作单标题展示（无独立编号字段）。"""
        short = str(self.id).replace('-', '')[:8] if self.id else '--------'
        return f'BA-{short.upper()}'


class ProjectCloseRequest(RootModel):
    """结项申请：可绑定工作流审批，通过后将项目置为关闭。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('pending', '待审'),
        ('approved', '已通过'),
        ('rejected', '已驳回'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='close_requests',
        verbose_name='项目',
    )
    reason = models.CharField(max_length=512, null=True, blank=True, verbose_name='结项说明')
    force_close = models.BooleanField(default=False, verbose_name='强制关闭（忽略阻断项）')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审批时间')
    approver_name = models.CharField(max_length=64, null=True, blank=True, verbose_name='审批人')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_close_request'
        ordering = ('-sys_create_datetime',)
        verbose_name = '项目结项申请'
        verbose_name_plural = verbose_name

    @property
    def number(self) -> str:
        short = str(self.id).replace('-', '')[:8] if self.id else '--------'
        return f'PC-{short.upper()}'


class ProjectSalesContract(RootModel):
    """项目销售合同（条款主数据，可关联销售订单）。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('active', '履约中'),
        ('closed', '已关闭'),
        ('cancelled', '已作废'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='sales_contracts',
        verbose_name='项目',
    )
    number = models.CharField(max_length=64, verbose_name='合同编号')
    name = models.CharField(max_length=128, verbose_name='合同名称')
    client = models.ForeignKey(
        'core.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='project_sales_contracts',
        verbose_name='客户',
    )
    sign_date = models.DateField(null=True, blank=True, verbose_name='签订日')
    start_date = models.DateField(null=True, blank=True, verbose_name='生效日')
    end_date = models.DateField(null=True, blank=True, verbose_name='到期日')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='合同金额')
    tax_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='税额')
    payment_terms = models.CharField(max_length=512, null=True, blank=True, verbose_name='付款条款')
    delivery_terms = models.CharField(max_length=512, null=True, blank=True, verbose_name='交付条款')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True, verbose_name='状态'
    )
    sales_order_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='关联销售订单ID')
    sales_order_number = models.CharField(
        max_length=64, null=True, blank=True, verbose_name='关联销售订单号'
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_sales_contract'
        ordering = ('-sign_date', '-sys_create_datetime')
        verbose_name = '项目销售合同'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['project', 'number'], name='uniq_erp_project_sales_contract_number'
            ),
        ]


class ProjectTimesheet(RootModel):
    """项目报工。"""

    RATE_SOURCE_CHOICES = [
        ('hr_employee', 'HR员工费率'),
        ('hr_grade', 'HR职级费率'),
        ('work_center', '工作中心费率'),
        ('manual', '手工录入'),
        ('none', '未指定'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='timesheets',
        verbose_name='项目',
    )
    user_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='人员ID')
    user_name = models.CharField(max_length=64, verbose_name='人员姓名')
    employee = models.ForeignKey(
        'core.Employee',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='project_timesheets',
        verbose_name='员工档案',
    )
    work_date = models.DateField(verbose_name='报工日期')
    hours = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='工时')
    hourly_rate = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='小时费率'
    )
    rate_source = models.CharField(
        max_length=16,
        choices=RATE_SOURCE_CHOICES,
        default='none',
        blank=True,
        verbose_name='费率来源',
    )
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_timesheet'
        ordering = ('-work_date', '-sys_create_datetime')
        verbose_name = '项目报工'
        verbose_name_plural = verbose_name

    @property
    def labor_cost(self):
        from decimal import Decimal

        return (self.hours or Decimal('0')) * (self.hourly_rate or Decimal('0'))


class ProjectWbs(RootModel):
    """项目 WBS 分解节点（树）。"""

    STATUS_CHOICES = [
        ('pending', '未开始'),
        ('doing', '进行中'),
        ('done', '已完成'),
        ('cancelled', '已取消'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='wbs_nodes',
        verbose_name='项目',
    )
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
        verbose_name='父节点',
    )
    code = models.CharField(max_length=64, verbose_name='WBS编码')
    name = models.CharField(max_length=128, verbose_name='名称')
    owner_name = models.CharField(max_length=64, null=True, blank=True, verbose_name='责任人')
    plan_start = models.DateField(null=True, blank=True, verbose_name='计划开始')
    plan_end = models.DateField(null=True, blank=True, verbose_name='计划结束')
    progress_pct = models.DecimalField(
        default=0, max_digits=5, decimal_places=2, verbose_name='完成百分比'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', verbose_name='状态'
    )
    sort = models.PositiveSmallIntegerField(default=1, verbose_name='排序')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_wbs'
        ordering = ('sort', 'code', 'sys_create_datetime')
        verbose_name = '项目WBS'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['project', 'code']),
        ]


class ProjectWbsDependency(RootModel):
    """WBS 前置依赖：predecessor 完成后 successor 方可开始（FS）。"""

    TYPE_CHOICES = [
        ('FS', '完成-开始'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='wbs_dependencies',
        verbose_name='项目',
    )
    predecessor = models.ForeignKey(
        ProjectWbs,
        on_delete=models.CASCADE,
        related_name='successor_links',
        verbose_name='前置WBS',
    )
    successor = models.ForeignKey(
        ProjectWbs,
        on_delete=models.CASCADE,
        related_name='predecessor_links',
        verbose_name='后续WBS',
    )
    dep_type = models.CharField(
        max_length=8, choices=TYPE_CHOICES, default='FS', verbose_name='依赖类型'
    )
    lag_days = models.IntegerField(default=0, verbose_name='滞后天数')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_wbs_dependency'
        ordering = ('sys_create_datetime',)
        verbose_name = 'WBS前置依赖'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['predecessor', 'successor'],
                name='uniq_erp_project_wbs_dep_pair',
            ),
        ]


class ProjectMilestone(RootModel):
    """项目里程碑/进度。"""

    STATUS_CHOICES = [
        ('pending', '未开始'),
        ('doing', '进行中'),
        ('done', '已完成'),
        ('cancelled', '已取消'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='milestones',
        verbose_name='项目',
    )
    wbs = models.ForeignKey(
        ProjectWbs,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='milestones',
        verbose_name='所属WBS',
    )
    name = models.CharField(max_length=128, verbose_name='里程碑')
    plan_date = models.DateField(null=True, blank=True, verbose_name='计划日期')
    progress_pct = models.DecimalField(
        default=0, max_digits=5, decimal_places=2, verbose_name='完成百分比'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', verbose_name='状态'
    )
    sort = models.PositiveSmallIntegerField(default=1, verbose_name='排序')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_milestone'
        ordering = ('sort', 'plan_date', 'sys_create_datetime')
        verbose_name = '项目里程碑'
        verbose_name_plural = verbose_name


class ProjectReceiptPlan(RootModel):
    """项目收款计划（合同现金链）。"""

    STATUS_CHOICES = [
        ('pending', '待收'),
        ('partial', '部分收款'),
        ('received', '已收齐'),
        ('cancelled', '已取消'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='receipt_plans',
        verbose_name='项目',
    )
    contract = models.ForeignKey(
        'core.ProjectSalesContract',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='receipt_plans',
        verbose_name='销售合同',
    )
    sales_order_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='销售订单ID')
    sales_order_number = models.CharField(
        max_length=64, null=True, blank=True, verbose_name='销售订单号'
    )
    name = models.CharField(max_length=128, verbose_name='期次名称')
    plan_date = models.DateField(null=True, blank=True, verbose_name='计划收款日')
    plan_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='计划金额')
    received_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='已收金额'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='pending', verbose_name='状态'
    )
    sort = models.PositiveSmallIntegerField(default=1, verbose_name='排序')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_receipt_plan'
        ordering = ('sort', 'plan_date', 'sys_create_datetime')
        verbose_name = '项目收款计划'
        verbose_name_plural = verbose_name


class ProjectRevenueConfirm(RootModel):
    """项目收入确认（里程碑或完工百分比）。"""

    METHOD_CHOICES = [
        ('milestone', '里程碑'),
        ('percent', '完工百分比'),
        ('manual', '手工金额'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('posted', '已入账'),
        ('void', '已作废'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='revenue_confirms',
        verbose_name='项目',
    )
    contract = models.ForeignKey(
        'core.ProjectSalesContract',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='revenue_confirms',
        verbose_name='收入确认合同',
    )
    method = models.CharField(
        max_length=16, choices=METHOD_CHOICES, default='manual', verbose_name='确认方式'
    )
    milestone = models.ForeignKey(
        ProjectMilestone,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='revenue_confirms',
        verbose_name='关联里程碑',
    )
    confirm_date = models.DateField(verbose_name='确认日期')
    progress_pct = models.DecimalField(
        default=0, max_digits=5, decimal_places=2, verbose_name='确认进度%'
    )
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='确认金额')
    contract_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='合同总额口径'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态'
    )
    voucher_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='凭证ID')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_revenue_confirm'
        ordering = ('-confirm_date', '-sys_create_datetime')
        verbose_name = '项目收入确认'
        verbose_name_plural = verbose_name


class ProjectAlert(RootModel):
    """项目预警（扫描生成，可确认/关闭）。"""

    TYPE_CHOICES = [
        ('over_budget', '超预算'),
        ('receipt_overdue', '收款逾期'),
        ('milestone_overdue', '里程碑延期'),
        ('no_settlement', '缺决算'),
    ]
    SEVERITY_CHOICES = [
        ('info', '提示'),
        ('warning', '警告'),
        ('critical', '严重'),
    ]
    STATUS_CHOICES = [
        ('open', '未处理'),
        ('acked', '已确认'),
        ('closed', '已关闭'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='alerts',
        verbose_name='项目',
    )
    alert_type = models.CharField(max_length=32, choices=TYPE_CHOICES, verbose_name='预警类型')
    severity = models.CharField(
        max_length=16, choices=SEVERITY_CHOICES, default='warning', verbose_name='级别'
    )
    title = models.CharField(max_length=128, verbose_name='标题')
    message = models.CharField(max_length=512, null=True, blank=True, verbose_name='说明')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='open', verbose_name='状态'
    )
    fingerprint = models.CharField(max_length=64, db_index=True, verbose_name='去重指纹')
    metric_value = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, null=True, blank=True, verbose_name='指标值'
    )

    class Meta:
        db_table = 'erp_project_alert'
        ordering = ('-sys_create_datetime',)
        verbose_name = '项目预警'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['project', 'status', 'alert_type']),
        ]


class ProjectRisk(RootModel):
    """项目风险台账：登记 → 措施 → 闭环。"""

    LEVEL_CHOICES = [
        ('low', '低'),
        ('medium', '中'),
        ('high', '高'),
        ('critical', '重大'),
    ]
    STATUS_CHOICES = [
        ('open', '开放'),
        ('mitigating', '应对中'),
        ('closed', '已闭环'),
        ('accepted', '已接受'),
    ]

    project = models.ForeignKey(
        BusinessProject,
        on_delete=models.CASCADE,
        related_name='risks',
        verbose_name='项目',
    )
    wbs = models.ForeignKey(
        'core.ProjectWbs',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='risks',
        verbose_name='关联WBS',
    )
    title = models.CharField(max_length=128, verbose_name='风险标题')
    description = models.CharField(max_length=512, null=True, blank=True, verbose_name='描述')
    level = models.CharField(
        max_length=16, choices=LEVEL_CHOICES, default='medium', verbose_name='风险等级'
    )
    probability = models.DecimalField(
        default=50, max_digits=5, decimal_places=2, verbose_name='发生概率%'
    )
    impact = models.DecimalField(
        default=50, max_digits=5, decimal_places=2, verbose_name='影响程度%'
    )
    owner_name = models.CharField(max_length=64, null=True, blank=True, verbose_name='责任人')
    mitigation = models.CharField(max_length=512, null=True, blank=True, verbose_name='应对措施')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='open', verbose_name='状态'
    )
    due_date = models.DateField(null=True, blank=True, verbose_name='计划闭环日')
    closed_at = models.DateField(null=True, blank=True, verbose_name='实际闭环日')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_project_risk'
        ordering = ('-sys_create_datetime',)
        verbose_name = '项目风险'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['project', 'status', 'level']),
        ]
