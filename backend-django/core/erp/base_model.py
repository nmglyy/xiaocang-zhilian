# -*- coding: utf-8 -*-
"""ERP base models."""

from django.db import models

from common.fu_model import RootModel


class Warehouse(RootModel):
    number = models.CharField(max_length=32, verbose_name='编号')
    name = models.CharField(max_length=64, verbose_name='名称')
    manager = models.ForeignKey(
        to='core.User',
        on_delete=models.CASCADE,
        null=True,
        related_name='warehouses',
        verbose_name='管理员',
    )
    phone = models.CharField(max_length=32, null=True, blank=True, verbose_name='电话')
    address = models.CharField(max_length=256, null=True, blank=True, verbose_name='地址')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='激活状态')

    class Meta:
        unique_together = [('number', 'name')]
        db_table = 'warehouse'

    def __str__(self):
        return f'{self.name} ({self.number})'

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'W001')


class Client(RootModel):
    LEVEL_CHOICES = [
        ('normal', '普通会员'),
        ('silver', '银卡会员'),
        ('gold', '金卡会员'),
        ('platinum', '白金会员'),
        ('diamond', '钻石会员'),
    ]

    number = models.CharField(max_length=32, verbose_name='编号')
    name = models.CharField(max_length=64, verbose_name='名称')
    level = models.CharField(max_length=32, choices=LEVEL_CHOICES, default='normal', verbose_name='等级')
    contact = models.CharField(max_length=64, null=True, blank=True, verbose_name='联系人')
    phone = models.CharField(max_length=32, null=True, blank=True, verbose_name='手机号')
    email = models.CharField(max_length=256, null=True, blank=True, verbose_name='邮箱')
    address = models.CharField(max_length=256, null=True, blank=True, verbose_name='地址')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='激活状态')
    initial_arrears_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='初期欠款金额')
    arrears_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='欠款金额')
    has_arrears = models.BooleanField(default=False, verbose_name='欠款状态')
    credit_limit = models.DecimalField(
        default=0,
        max_digits=16,
        decimal_places=2,
        verbose_name='信用额度',
        help_text='0 表示不限制',
    )

    class Meta:
        unique_together = [('number', 'name')]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'C001')


class Supplier(RootModel):
    number = models.CharField(max_length=32, verbose_name='编号')
    name = models.CharField(max_length=64, verbose_name='名称')
    contact = models.CharField(max_length=64, null=True, blank=True, verbose_name='联系人')
    phone = models.CharField(max_length=32, null=True, blank=True, verbose_name='手机号')
    email = models.CharField(max_length=256, null=True, blank=True, verbose_name='邮箱')
    address = models.CharField(max_length=256, null=True, blank=True, verbose_name='地址')
    bank_account = models.CharField(max_length=64, null=True, blank=True, verbose_name='银行账户')
    bank_name = models.CharField(max_length=64, null=True, blank=True, verbose_name='开户行')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='激活状态')
    GRADE_CHOICES = [
        ('A', 'A 级'),
        ('B', 'B 级'),
        ('C', 'C 级'),
        ('D', 'D 级'),
    ]
    COOP_STATUS_CHOICES = [
        ('normal', '正常'),
        ('frozen', '冻结'),
        ('blacklist', '黑名单'),
    ]
    grade = models.CharField(
        max_length=8,
        choices=GRADE_CHOICES,
        null=True,
        blank=True,
        db_index=True,
        verbose_name='供应商等级',
    )
    grade_updated_at = models.DateTimeField(null=True, blank=True, verbose_name='等级变更时间')
    category = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        verbose_name='供应商分组',
        help_text='自由分组名，如「五金」「包材」',
    )
    coop_status = models.CharField(
        max_length=16,
        choices=COOP_STATUS_CHOICES,
        default='normal',
        db_index=True,
        verbose_name='合作状态',
    )
    coop_status_updated_at = models.DateTimeField(null=True, blank=True, verbose_name='合作状态变更时间')
    settle_method = models.CharField(
        max_length=32,
        null=True,
        blank=True,
        verbose_name='结算方式',
        help_text='如「月结30」「货到付款」「预付50%」',
    )
    initial_arrears_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='初期欠款金额')
    arrears_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='欠款金额')
    has_arrears = models.BooleanField(default=False, verbose_name='欠款状态')
    credit_limit = models.DecimalField(
        default=0,
        max_digits=16,
        decimal_places=2,
        verbose_name='信用额度',
        help_text='0 表示不限制',
    )
    lead_time_days = models.PositiveIntegerField(
        default=0,
        verbose_name='默认采购提前期(天)',
        help_text='0=不覆盖；商品未设提前期时可回退用此值',
    )
    supplier_bank = models.ForeignKey(
        to='core.BankAccount',
        on_delete=models.CASCADE,
        related_name='supplier_bank',
        verbose_name='供应商银行账户',
        blank=True,
        null=True,
    )

    class Meta:
        unique_together = [('number', 'name')]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'S001')


class BankAccount(RootModel):
    account = models.CharField(verbose_name='账号', max_length=256)
    title = models.CharField(verbose_name='银行名', max_length=256)
    partner = models.ForeignKey(
        to='core.Supplier',
        on_delete=models.CASCADE,
        related_name='bank_accounts',
        verbose_name='供应商',
        blank=True,
        null=True,
    )

    class Meta:
        verbose_name = 'bank_account'
        verbose_name_plural = verbose_name


class Account(RootModel):
    TYPE_CHOICES = [
        ('cash', '现金'),
        ('alipay', '支付宝'),
        ('wechat', '微信'),
        ('bank_account', '银行账户'),
        ('other', '其他'),
    ]

    number = models.CharField(max_length=32, verbose_name='编号')
    name = models.CharField(max_length=64, verbose_name='名称')
    type = models.CharField(max_length=32, choices=TYPE_CHOICES, default='cash', verbose_name='账户类型')
    holder = models.CharField(max_length=64, null=True, blank=True, verbose_name='开户人')
    card_number = models.CharField(max_length=64, null=True, blank=True, verbose_name='开户账号')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='激活状态')
    initial_balance_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='初期余额')
    balance_amount = models.DecimalField(default=0, max_digits=16, decimal_places=2, verbose_name='余额')
    has_balance = models.BooleanField(default=False, verbose_name='余额状态')

    class Meta:
        unique_together = [('number', 'name')]

    @classmethod
    def get_number(cls):
        from core.erp.number_service import next_number
        return next_number(cls, 'A001')


class TaxRate(RootModel):
    """税率档案。price_includes_tax=True 表示商品标价已含税。"""

    name = models.CharField(max_length=64, verbose_name='名称')
    rate = models.DecimalField(default=0, max_digits=8, decimal_places=2, verbose_name='税率(%)')
    price_includes_tax = models.BooleanField(default=False, verbose_name='标价含税')
    is_active = models.BooleanField(default=True, verbose_name='启用')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'erp_tax_rate'
        ordering = ('rate', 'name')
        verbose_name = '税率'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.name} {self.rate}%'


class ChargeItem(RootModel):
    Type_CHOICES = [
        ('income', '收入'),
        ('expenditure', '支出'),
    ]

    name = models.CharField(max_length=64, verbose_name='名称')
    type = models.CharField(max_length=32, choices=Type_CHOICES, verbose_name='收支类型')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        unique_together = [('name', 'type')]
