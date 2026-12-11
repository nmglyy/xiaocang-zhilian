# -*- coding: utf-8 -*-
"""云财务总账：账套、科目、凭证、期间、日记账、报表余额、固定资产、税务测算。"""
from django.db import models

from common.fu_model import RootModel


class AccountBook(RootModel):
    """账套（租户内多账套；一个租户 = 企业）。"""

    STANDARD_CHOICES = [
        ('small', '小企业会计准则'),
        ('enterprise', '企业会计准则'),
    ]
    TAXPAYER_CHOICES = [
        ('general', '一般纳税人'),
        ('small_scale', '小规模纳税人'),
    ]
    STATUS_CHOICES = [
        ('active', '启用'),
        ('disabled', '停用'),
    ]

    name = models.CharField(max_length=128, verbose_name='账套名称')
    company_name = models.CharField(max_length=256, blank=True, default='', verbose_name='企业名称')
    tax_no = models.CharField(max_length=64, blank=True, default='', verbose_name='税号')
    standard = models.CharField(
        max_length=16, choices=STANDARD_CHOICES, default='small', verbose_name='会计准则'
    )
    taxpayer_type = models.CharField(
        max_length=16, choices=TAXPAYER_CHOICES, default='general', verbose_name='纳税性质'
    )
    industry = models.CharField(max_length=64, blank=True, default='', verbose_name='所属行业')
    start_year = models.PositiveSmallIntegerField(verbose_name='启用年')
    start_month = models.PositiveSmallIntegerField(default=1, verbose_name='启用月')
    base_currency = models.CharField(max_length=8, default='CNY', verbose_name='本位币')
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='active', db_index=True, verbose_name='状态'
    )
    is_default = models.BooleanField(default=False, db_index=True, verbose_name='默认账套')
    require_approve = models.BooleanField(default=True, verbose_name='凭证须先审核再记账')
    accountant = models.CharField(max_length=64, blank=True, default='', verbose_name='会计主管')
    closed_through_year = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name='已结至年')
    closed_through_month = models.PositiveSmallIntegerField(null=True, blank=True, verbose_name='已结至月')
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_account_book'
        ordering = ('-is_default', 'sys_create_datetime')
        verbose_name = '账套'
        verbose_name_plural = verbose_name

    def __str__(self):
        return self.name


class BookMember(RootModel):
    """账套成员授权（S121/审计#35）：用户 ↔ 账套 + 角色。

    未配置任何成员的账套视为「未配置态」放行（升级零破坏）；
    一旦配置了成员即强制校验——非成员用户访问该账套 → 403。
    superuser 恒放行。
    """

    ROLE_CHOICES = [
        ('read', '只读'),
        ('write', '可记账'),
    ]

    book = models.ForeignKey(
        AccountBook,
        on_delete=models.CASCADE,
        related_name='memberships',
        verbose_name='账套',
    )
    user = models.ForeignKey(
        'core.User',
        on_delete=models.CASCADE,
        related_name='book_memberships',
        verbose_name='用户',
    )
    role = models.CharField(
        max_length=16, choices=ROLE_CHOICES, default='write', verbose_name='角色'
    )

    class Meta:
        db_table = 'erp_book_member'
        constraints = [
            models.UniqueConstraint(
                fields=['book', 'user'],
                condition=models.Q(is_deleted=False),
                name='uniq_book_member_alive',
            ),
        ]
        verbose_name = '账套成员'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.book_id}:{self.user_id}:{self.role}'


class AccountingProject(RootModel):
    """辅助核算：项目档案。"""

    book = models.ForeignKey(
        AccountBook,
        on_delete=models.CASCADE,
        related_name='projects',
        verbose_name='账套',
    )
    code = models.CharField(max_length=32, verbose_name='项目编码')
    name = models.CharField(max_length=128, verbose_name='项目名称')
    is_enabled = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_accounting_project'
        ordering = ('code',)
        verbose_name = '核算项目'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['book', 'code'], name='uniq_erp_accounting_project_book_code'),
        ]


class AccountSubject(RootModel):
    """会计科目（按账套隔离）。"""

    TYPE_CHOICES = [
        ('asset', '资产'),
        ('liability', '负债'),
        ('equity', '权益'),
        ('cost', '成本'),
        ('income', '收入'),
        ('expense', '费用'),
    ]
    DIRECTION_CHOICES = [
        ('debit', '借方'),
        ('credit', '贷方'),
    ]

    book = models.ForeignKey(
        AccountBook,
        on_delete=models.CASCADE,
        related_name='subjects',
        null=True,
        blank=True,
        verbose_name='账套',
    )
    code = models.CharField(max_length=32, verbose_name='科目编码')
    name = models.CharField(max_length=64, verbose_name='科目名称')
    subject_type = models.CharField(max_length=16, choices=TYPE_CHOICES, verbose_name='科目类型')
    balance_direction = models.CharField(
        max_length=8, choices=DIRECTION_CHOICES, default='debit', verbose_name='余额方向'
    )
    level = models.PositiveSmallIntegerField(default=1, verbose_name='级次')
    parent = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='children',
        verbose_name='上级科目',
    )
    is_leaf = models.BooleanField(default=True, verbose_name='末级科目')
    is_system = models.BooleanField(default=False, verbose_name='系统预置')
    is_enabled = models.BooleanField(default=True, verbose_name='启用')
    # 辅助核算
    aux_customer = models.BooleanField(default=False, verbose_name='客户核算')
    aux_supplier = models.BooleanField(default=False, verbose_name='供应商核算')
    aux_dept = models.BooleanField(default=False, verbose_name='部门核算')
    aux_employee = models.BooleanField(default=False, verbose_name='员工核算')
    aux_project = models.BooleanField(default=False, verbose_name='项目核算')
    aux_inventory = models.BooleanField(default=False, verbose_name='存货核算')
    # 特性标记
    is_cash_journal = models.BooleanField(default=False, verbose_name='现金日记账')
    is_bank_journal = models.BooleanField(default=False, verbose_name='银行日记账')
    enable_qty = models.BooleanField(default=False, verbose_name='数量核算')
    enable_fx = models.BooleanField(default=False, verbose_name='外币核算')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_account_subject'
        ordering = ('code',)
        verbose_name = '会计科目'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['book', 'code'], name='uniq_erp_account_subject_book_code'),
        ]

    def __str__(self):
        return f'{self.code} {self.name}'


class Voucher(RootModel):
    """记账凭证。"""

    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('approved', '已审核'),
        ('posted', '已过账'),
        ('void', '已作废'),
    ]
    WORD_CHOICES = [
        ('记', '记账凭证'),
        ('收', '收款凭证'),
        ('付', '付款凭证'),
        ('转', '转账凭证'),
    ]
    SOURCE_CHOICES = [
        ('manual', '手工'),
        ('receipt', '收款单'),
        ('payment', '付款单'),
        ('advance_apply', '预收预付冲抵'),
        ('charge', '其他收支'),
        ('account_transfer', '账户转账'),
        ('purchase_in', '采购入库'),
        ('purchase_return', '采购退货'),
        ('other_out', '其他出库'),
        ('sales_out', '销售出库'),
        ('sales_return', '销售退货'),
        ('return_refund', '退货退款'),
        ('tax_invoice_certify', '进项认证结转'),
        ('tax_invoice_sales', '销项发票'),
        ('tax_invoice_purchase', '进项发票'),
        ('period_pl_close', '损益结转'),
        ('cash_journal', '现金日记账'),
        ('bank_journal', '银行日记账'),
        ('fixed_asset_depr', '固定资产折旧'),
        ('expense_alloc', '费用分摊'),
        ('red_reversal', '红字冲销'),
        ('pm_timesheet', '项目报工'),
        ('hr_payroll', '薪酬计提'),
        ('hr_payroll_pay', '薪酬发放'),
        ('hr_social_remit', '社保公积金缴纳'),
        ('pm_revenue', '项目收入确认'),
        ('work_order_return', '工单退料'),
        ('production_in', '完工入库'),
        ('subcontract_issue', '委外发料'),
        ('subcontract_receipt', '委外收货'),
        ('standard_cost_reval', '标准成本重估'),
    ]

    book = models.ForeignKey(
        AccountBook,
        on_delete=models.CASCADE,
        related_name='vouchers',
        null=True,
        blank=True,
        verbose_name='账套',
    )
    number = models.CharField(max_length=64, verbose_name='凭证号')
    voucher_word = models.CharField(
        max_length=8, choices=WORD_CHOICES, default='记', verbose_name='凭证字'
    )
    voucher_date = models.DateField(verbose_name='凭证日期')
    attachment_count = models.PositiveSmallIntegerField(default=0, verbose_name='附单据数')
    summary = models.CharField(max_length=256, null=True, blank=True, verbose_name='摘要')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='draft', verbose_name='状态')
    source_type = models.CharField(
        max_length=32, choices=SOURCE_CHOICES, default='manual', verbose_name='来源类型'
    )
    source_id = models.CharField(max_length=64, null=True, blank=True, verbose_name='来源单据ID')
    source_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='来源单号')
    total_debit = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='借方合计')
    total_credit = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='贷方合计')
    approved_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='审核人')
    approved_at = models.DateTimeField(null=True, blank=True, verbose_name='审核时间')
    posted_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='记账人')
    posted_at = models.DateTimeField(null=True, blank=True, verbose_name='记账时间')
    reversed_from = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reversals',
        verbose_name='冲销原凭证',
    )
    remark = models.CharField(max_length=512, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_voucher'
        ordering = ('-voucher_date', '-sys_create_datetime')
        verbose_name = '记账凭证'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['book', 'number'], name='erp_voucher_book_number_idx'),
            models.Index(
                fields=['book', 'voucher_date', 'status'], name='erp_voucher_book_date_st_idx'
            ),
            models.Index(fields=['source_type', 'source_id'], name='erp_voucher_source__2ae171_idx'),
        ]

    def __str__(self):
        return self.number

    @classmethod
    def get_number(cls, book=None, voucher_date=None, voucher_word='记'):
        from core.erp.ledger_service import next_voucher_number

        return next_voucher_number(book=book, voucher_date=voucher_date, voucher_word=voucher_word)


class VoucherAttachment(RootModel):
    """凭证附件（扫描件 / PDF / 图片），file 存 FileManager.id。"""

    voucher = models.ForeignKey(
        Voucher,
        on_delete=models.CASCADE,
        related_name='attachments',
        verbose_name='凭证',
    )
    file = models.CharField(max_length=36, verbose_name='文件ID', help_text='关联 FileManager.id')
    name = models.CharField(max_length=256, verbose_name='文件名称')
    file_ext = models.CharField(max_length=32, null=True, blank=True, verbose_name='扩展名')
    mime_type = models.CharField(max_length=128, null=True, blank=True, verbose_name='MIME')
    sort = models.IntegerField(default=0, verbose_name='排序')

    class Meta:
        db_table = 'erp_voucher_attachment'
        ordering = ('sort', 'sys_create_datetime')
        verbose_name = '凭证附件'
        verbose_name_plural = verbose_name


class VoucherEntry(RootModel):
    """凭证分录。"""

    voucher = models.ForeignKey(
        Voucher,
        on_delete=models.CASCADE,
        related_name='entries',
        verbose_name='凭证',
    )
    subject = models.ForeignKey(
        AccountSubject,
        on_delete=models.PROTECT,
        related_name='voucher_entries',
        verbose_name='会计科目',
    )
    summary = models.CharField(max_length=256, null=True, blank=True, verbose_name='摘要')
    debit_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='借方金额')
    credit_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='贷方金额')
    quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='数量')
    unit_price = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单价')
    # 辅助核算快照 / 引用
    aux_customer_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='客户ID')
    aux_customer_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='客户')
    aux_supplier_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='供应商ID')
    aux_supplier_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='供应商')
    aux_dept_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='部门ID')
    aux_dept_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='部门')
    aux_employee_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='员工ID')
    aux_employee_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='员工')
    aux_project_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='项目ID')
    aux_project_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='项目')
    aux_inventory_id = models.CharField(max_length=36, null=True, blank=True, verbose_name='存货ID')
    aux_inventory_name = models.CharField(max_length=128, null=True, blank=True, verbose_name='存货')
    cash_flow_item = models.CharField(max_length=64, null=True, blank=True, verbose_name='现金流项目')
    line_no = models.PositiveSmallIntegerField(default=1, verbose_name='行号')

    class Meta:
        db_table = 'erp_voucher_entry'
        ordering = ('line_no', 'sys_create_datetime')
        verbose_name = '凭证分录'
        verbose_name_plural = verbose_name


class AccountingPeriod(RootModel):
    """会计期间（按账套 + 自然月）。"""

    STATUS_CHOICES = [
        ('open', '未结账'),
        ('closed', '已结账'),
    ]

    book = models.ForeignKey(
        AccountBook,
        on_delete=models.CASCADE,
        related_name='periods',
        null=True,
        blank=True,
        verbose_name='账套',
    )
    year = models.PositiveSmallIntegerField(verbose_name='年')
    month = models.PositiveSmallIntegerField(verbose_name='月')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='open', verbose_name='状态')
    pl_closed = models.BooleanField(default=False, verbose_name='已结转损益')
    closed_at = models.DateTimeField(null=True, blank=True, verbose_name='结账时间')
    closed_by = models.CharField(max_length=64, null=True, blank=True, verbose_name='结账人')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_accounting_period'
        ordering = ('-year', '-month')
        verbose_name = '会计期间'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['book', 'year', 'month'], name='uniq_erp_accounting_period_book_ym'
            ),
        ]

    def __str__(self):
        return f'{self.year}-{self.month:02d}'

    @property
    def period_key(self) -> str:
        return f'{self.year}-{self.month:02d}'


class SubjectBalance(RootModel):
    """科目余额缓存（过账/反过账维护）。"""

    book = models.ForeignKey(
        AccountBook, on_delete=models.CASCADE, related_name='balances', verbose_name='账套'
    )
    year = models.PositiveSmallIntegerField(verbose_name='年')
    month = models.PositiveSmallIntegerField(verbose_name='月')
    subject = models.ForeignKey(
        AccountSubject, on_delete=models.CASCADE, related_name='balances', verbose_name='科目'
    )
    opening_debit = models.DecimalField(default=0, max_digits=16, decimal_places=2)
    opening_credit = models.DecimalField(default=0, max_digits=16, decimal_places=2)
    period_debit = models.DecimalField(default=0, max_digits=16, decimal_places=2)
    period_credit = models.DecimalField(default=0, max_digits=16, decimal_places=2)
    closing_debit = models.DecimalField(default=0, max_digits=16, decimal_places=2)
    closing_credit = models.DecimalField(default=0, max_digits=16, decimal_places=2)
    aux_customer_id = models.CharField(max_length=36, null=True, blank=True)
    aux_supplier_id = models.CharField(max_length=36, null=True, blank=True)
    aux_dept_id = models.CharField(max_length=36, null=True, blank=True)
    aux_employee_id = models.CharField(max_length=36, null=True, blank=True)
    aux_project_id = models.CharField(max_length=36, null=True, blank=True)
    aux_inventory_id = models.CharField(max_length=36, null=True, blank=True)

    class Meta:
        db_table = 'erp_subject_balance'
        verbose_name = '科目余额'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(
                fields=['book', 'year', 'month', 'subject'],
                name='erp_subj_bal_book_ym_subj_idx',
            ),
        ]


class ReportLineMap(RootModel):
    """报表行项目映射（科目区间 → 报表行）。"""

    REPORT_CHOICES = [
        ('balance_sheet', '资产负债表'),
        ('income_statement', '利润表'),
        ('cash_flow', '现金流量表'),
    ]

    book = models.ForeignKey(
        AccountBook, on_delete=models.CASCADE, related_name='report_maps', null=True, blank=True
    )
    report_type = models.CharField(max_length=32, choices=REPORT_CHOICES)
    line_code = models.CharField(max_length=32, verbose_name='行编码')
    line_name = models.CharField(max_length=128, verbose_name='行名称')
    section = models.CharField(max_length=64, blank=True, default='', verbose_name='区块')
    subject_codes = models.JSONField(default=list, blank=True, verbose_name='科目编码列表')
    subject_type = models.CharField(max_length=16, blank=True, default='', verbose_name='按科目类型汇总')
    # FIN-P1-05：合计/计算行公式，元素为行编码，前缀 '-' 表示减，如 ['I5001','-I5401']
    # 公式行须排在被引用的行之后（按 sort 保证）
    formula = models.JSONField(default=list, blank=True, verbose_name='计算公式')
    sign = models.SmallIntegerField(default=1, verbose_name='符号')

    class Meta:
        db_table = 'erp_report_line_map'
        ordering = ('report_type', 'sort', 'line_code')
        verbose_name = '报表行映射'
        verbose_name_plural = verbose_name


class JournalEntry(RootModel):
    """现金/银行日记账。"""

    JOURNAL_CHOICES = [
        ('cash', '现金日记账'),
        ('bank', '银行日记账'),
    ]
    DIRECTION_CHOICES = [
        ('in', '收入'),
        ('out', '支出'),
    ]

    book = models.ForeignKey(AccountBook, on_delete=models.CASCADE, related_name='journals')
    journal_type = models.CharField(max_length=8, choices=JOURNAL_CHOICES, db_index=True)
    entry_date = models.DateField(verbose_name='日期')
    direction = models.CharField(max_length=8, choices=DIRECTION_CHOICES, verbose_name='收支')
    counterparty = models.CharField(max_length=128, blank=True, default='', verbose_name='对方户名')
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='金额')
    summary = models.CharField(max_length=256, blank=True, default='', verbose_name='摘要')
    subject = models.ForeignKey(
        AccountSubject,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='journal_entries',
        verbose_name='对方科目',
    )
    bank_account_name = models.CharField(max_length=128, blank=True, default='', verbose_name='银行账户')
    voucher = models.ForeignKey(
        Voucher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='journal_sources',
        verbose_name='生成凭证',
    )
    # S84：业务单据溯源（收款/付款/退款等），用于资金流水与银行对账唯一关联
    source_type = models.CharField(max_length=32, blank=True, default='', db_index=True, verbose_name='来源类型')
    source_id = models.CharField(max_length=36, blank=True, default='', db_index=True, verbose_name='来源单据ID')
    source_number = models.CharField(max_length=64, blank=True, default='', verbose_name='来源单号')
    remark = models.CharField(max_length=256, null=True, blank=True)

    class Meta:
        db_table = 'erp_journal_entry'
        ordering = ('-entry_date', '-sys_create_datetime')
        verbose_name = '日记账'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['source_type', 'source_id'],
                condition=models.Q(is_deleted=False) & ~models.Q(source_id=''),
                name='uniq_erp_journal_source_active',
            ),
        ]


class FixedAsset(RootModel):
    """固定资产卡片。"""

    DEPR_METHODS = [
        ('straight_line', '平均年限法'),
    ]
    STATUS_CHOICES = [
        ('in_use', '在用'),
        ('disposed', '已清理'),
    ]

    book = models.ForeignKey(AccountBook, on_delete=models.CASCADE, related_name='fixed_assets')
    code = models.CharField(max_length=32, verbose_name='资产编码')
    name = models.CharField(max_length=128, verbose_name='资产名称')
    category = models.CharField(max_length=64, blank=True, default='', verbose_name='类别')
    entry_date = models.DateField(verbose_name='入账日期')
    original_value = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='原值')
    residual_rate = models.DecimalField(default=5, max_digits=6, decimal_places=2, verbose_name='残值率%')
    useful_months = models.PositiveIntegerField(default=60, verbose_name='使用月数')
    depr_method = models.CharField(max_length=32, choices=DEPR_METHODS, default='straight_line')
    dept_name = models.CharField(max_length=128, blank=True, default='', verbose_name='使用部门')
    # FIN-P0-06：折旧入账费用科目（如 4101 制造费用/5601 销售费用/5602 管理费用）
    # 为空时按「资产类别 + 使用部门」关键字自动推断
    depr_expense_code = models.CharField(
        max_length=32, blank=True, default='', verbose_name='折旧费用科目编码'
    )
    accumulated_depr = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='累计折旧')
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default='in_use')
    remark = models.CharField(max_length=256, null=True, blank=True)

    class Meta:
        db_table = 'erp_fixed_asset'
        ordering = ('code',)
        verbose_name = '固定资产'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(fields=['book', 'code'], name='uniq_erp_fixed_asset_book_code'),
        ]


class TaxEstimate(RootModel):
    """税务测算台账（不对接税局）。"""

    TAX_TYPES = [
        ('vat', '增值税'),
        ('cit', '企业所得税'),
    ]

    book = models.ForeignKey(AccountBook, on_delete=models.CASCADE, related_name='tax_estimates')
    tax_type = models.CharField(max_length=16, choices=TAX_TYPES)
    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    input_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='进项/成本')
    output_amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='销项/收入')
    tax_rate = models.DecimalField(default=0, max_digits=6, decimal_places=2, verbose_name='税率%')
    estimated_tax = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='测算税额')
    remark = models.CharField(max_length=256, null=True, blank=True)

    class Meta:
        db_table = 'erp_tax_estimate'
        ordering = ('-year', '-month')
        verbose_name = '税务测算'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['book', 'tax_type', 'year', 'month'],
                name='uniq_erp_tax_estimate_book_type_ym',
            ),
        ]


class BadDebtProvision(RootModel):
    """
    坏账计提台账（FIN-P1-02）。

    每个月最多一条：记录当期账龄分布、计提比例、应有坏账准备余额、期初已计提
    和本期实际计提/冲回金额，并关联生成的凭证。凭证作废后本记录一并作废，
    保证「重新计提」不会把旧凭证的金额重复累计进去。
    """

    book = models.ForeignKey(AccountBook, on_delete=models.CASCADE, related_name='bad_debt_provisions')
    year = models.PositiveSmallIntegerField()
    month = models.PositiveSmallIntegerField()
    as_of_date = models.DateField(verbose_name='账龄截止日')
    rates = models.JSONField(default=dict, blank=True, verbose_name='各账龄区间计提比例%')
    bucket_amounts = models.JSONField(default=dict, blank=True, verbose_name='各账龄区间应收余额')
    receivable_total = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='应收合计')
    required_balance = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='应有坏账准备')
    opening_balance = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='期初已计提')
    provision_amount = models.DecimalField(
        default=0, max_digits=14, decimal_places=2, verbose_name='本期计提（负数为冲回）'
    )
    voucher = models.ForeignKey(
        Voucher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bad_debt_provisions',
        verbose_name='计提凭证',
    )
    remark = models.CharField(max_length=256, null=True, blank=True)

    class Meta:
        db_table = 'erp_bad_debt_provision'
        ordering = ('-year', '-month')
        verbose_name = '坏账计提'
        verbose_name_plural = verbose_name
        constraints = [
            models.UniqueConstraint(
                fields=['book', 'year', 'month'],
                name='uniq_erp_bad_debt_provision_book_ym',
            ),
        ]


class VoucherTemplate(RootModel):
    """常用凭证模板。"""

    book = models.ForeignKey(AccountBook, on_delete=models.CASCADE, related_name='voucher_templates')
    name = models.CharField(max_length=128, verbose_name='模板名称')
    voucher_word = models.CharField(max_length=8, default='记', verbose_name='凭证字')
    summary = models.CharField(max_length=256, blank=True, default='', verbose_name='默认摘要')
    entries = models.JSONField(default=list, blank=True, verbose_name='分录模板')
    is_enabled = models.BooleanField(default=True)

    class Meta:
        db_table = 'erp_voucher_template'
        ordering = ('name',)
        verbose_name = '凭证模板'
        verbose_name_plural = verbose_name


class BankStatementLine(RootModel):
    """银行对账单行（对账勾对）。"""

    book = models.ForeignKey(AccountBook, on_delete=models.CASCADE, related_name='bank_statements')
    entry_date = models.DateField(verbose_name='对账日期')
    direction = models.CharField(
        max_length=8, choices=[('in', '收入'), ('out', '支出')], verbose_name='收支'
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2, verbose_name='金额')
    summary = models.CharField(max_length=256, blank=True, default='', verbose_name='摘要')
    counterparty = models.CharField(max_length=128, blank=True, default='', verbose_name='对方')
    bank_account_name = models.CharField(max_length=128, blank=True, default='', verbose_name='银行账户')
    is_matched = models.BooleanField(default=False, db_index=True, verbose_name='已勾对')
    matched_journal = models.ForeignKey(
        JournalEntry,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='bank_matches',
        verbose_name='勾对日记账',
    )
    remark = models.CharField(max_length=256, null=True, blank=True)

    class Meta:
        db_table = 'erp_bank_statement_line'
        ordering = ('-entry_date', '-sys_create_datetime')
        verbose_name = '银行对账单'
        verbose_name_plural = verbose_name


class FixedAssetChange(RootModel):
    """固定资产变动（购入/清理/调拨）。"""

    CHANGE_TYPES = [
        ('purchase', '购入'),
        ('dispose', '清理'),
        ('transfer', '调拨'),
    ]

    book = models.ForeignKey(AccountBook, on_delete=models.CASCADE, related_name='asset_changes')
    asset = models.ForeignKey(FixedAsset, on_delete=models.CASCADE, related_name='changes')
    change_type = models.CharField(max_length=16, choices=CHANGE_TYPES)
    change_date = models.DateField(verbose_name='变动日期')
    amount = models.DecimalField(default=0, max_digits=14, decimal_places=2, verbose_name='金额')
    dept_name = models.CharField(max_length=128, blank=True, default='', verbose_name='部门')
    voucher = models.ForeignKey(
        Voucher, on_delete=models.SET_NULL, null=True, blank=True, related_name='asset_changes'
    )
    remark = models.CharField(max_length=256, null=True, blank=True)

    class Meta:
        db_table = 'erp_fixed_asset_change'
        ordering = ('-change_date',)
        verbose_name = '固定资产变动'
        verbose_name_plural = verbose_name


class ExpenseAllocation(RootModel):
    """
    费用分摊单（对齐用友/金蝶：公共费用按比例摊到部门或项目并生成凭证）。

    记账规则：贷 费用科目（无辅助） / 借 费用科目（各部门或项目辅助）。
    """

    DIM_CHOICES = [
        ('dept', '按部门'),
        ('project', '按项目'),
    ]
    METHOD_CHOICES = [
        ('ratio', '按比例'),
        ('equal', '平均分摊'),
    ]
    STATUS_CHOICES = [
        ('draft', '草稿'),
        ('posted', '已生成凭证'),
        ('void', '已作废'),
    ]

    book = models.ForeignKey(
        AccountBook, on_delete=models.CASCADE, related_name='expense_allocations'
    )
    number = models.CharField(max_length=64, verbose_name='分摊单号')
    alloc_date = models.DateField(verbose_name='分摊日期')
    year = models.PositiveSmallIntegerField(verbose_name='年')
    month = models.PositiveSmallIntegerField(verbose_name='月')
    dim = models.CharField(max_length=16, choices=DIM_CHOICES, default='dept', verbose_name='分摊维度')
    method = models.CharField(
        max_length=16, choices=METHOD_CHOICES, default='ratio', verbose_name='分摊方式'
    )
    subject = models.ForeignKey(
        AccountSubject,
        on_delete=models.PROTECT,
        related_name='expense_allocations',
        verbose_name='费用科目',
    )
    total_amount = models.DecimalField(
        default=0, max_digits=16, decimal_places=2, verbose_name='分摊总额'
    )
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default='draft', db_index=True
    )
    voucher = models.ForeignKey(
        Voucher,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='expense_allocations',
        verbose_name='生成凭证',
    )
    remark = models.CharField(max_length=256, null=True, blank=True)

    class Meta:
        db_table = 'erp_expense_allocation'
        ordering = ('-alloc_date', '-sys_create_datetime')
        verbose_name = '费用分摊单'
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['book', 'year', 'month', 'status'], name='erp_exp_alloc_ym_st_idx'),
        ]


class ExpenseAllocationLine(RootModel):
    """费用分摊明细行。"""

    allocation = models.ForeignKey(
        ExpenseAllocation,
        on_delete=models.CASCADE,
        related_name='lines',
        verbose_name='分摊单',
    )
    target_id = models.CharField(max_length=36, verbose_name='部门/项目ID')
    target_name = models.CharField(max_length=128, verbose_name='部门/项目名称')
    weight = models.DecimalField(
        default=1, max_digits=12, decimal_places=4, verbose_name='权重/比例'
    )
    amount = models.DecimalField(
        default=0, max_digits=16, decimal_places=2, verbose_name='分摊金额'
    )
    line_no = models.PositiveSmallIntegerField(default=1, verbose_name='行号')

    class Meta:
        db_table = 'erp_expense_allocation_line'
        ordering = ('line_no', 'sys_create_datetime')
        verbose_name = '费用分摊明细'
        verbose_name_plural = verbose_name
