#!/usr/bin/env python
# -*- coding: utf-8 -*-


from django.db import models
from common.fu_model import RootModel
import re

class GoodsCategory(RootModel):
    """产品分类（支持多级）"""

    name = models.CharField(max_length=64, verbose_name='名称')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='children',
        db_constraint=False,
        verbose_name='上级分类',
    )

    class Meta:
        db_table = "goods_category"
        verbose_name = "产品分类"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['parent', 'is_deleted']),
        ]

class GoodsUnit(RootModel):
    """产品单位"""

    name = models.CharField(max_length=64, verbose_name='名称')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'goods_unit'
        verbose_name = '产品单位'
        verbose_name_plural = verbose_name
        ordering = ['-sys_create_datetime']


class GoodsBrand(RootModel):
    """产品品牌"""

    name = models.CharField(max_length=64, verbose_name='名称')
    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')

    class Meta:
        db_table = 'goods_brand'
        verbose_name = '产品品牌'
        verbose_name_plural = verbose_name
        ordering = ['-sys_create_datetime']


class Goods(RootModel):
    """产品"""

    class GoodsType(models.TextChoices):
        PHYSICAL = 'physical', '实物'
        SERVICE = 'service', '服务'
        PACKAGE = 'package', '套餐'  # 配合 BOM

    class SupplyType(models.TextChoices):
        """计划供给属性（M1-12）：决定 MRP 做/买/委外/穿透。"""

        MAKE = 'make', '自制'
        BUY = 'buy', '采购'
        SUBCONTRACT = 'subcontract', '委外'
        PHANTOM = 'phantom', '虚拟件'

    number = models.CharField(max_length=32, verbose_name='编号')
    name = models.CharField(max_length=64, verbose_name='名称')
    barcode = models.CharField(max_length=32, null=True, blank=True, verbose_name='条码')
    category = models.ForeignKey('core.GoodsCategory', on_delete=models.SET_NULL, null=True,
                          related_name='goods_set', verbose_name='产品分类')
    brand = models.ForeignKey(
        'core.GoodsBrand',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='goods_set',
        verbose_name='产品品牌',
    )
    unit = models.ForeignKey('core.GoodsUnit', on_delete=models.SET_NULL, null=True,
                      related_name='goods_set', verbose_name='产品单位')
    goods_type = models.CharField(
        max_length=16,
        choices=GoodsType.choices,
        default=GoodsType.PHYSICAL,
        db_index=True,
        verbose_name='商品类型',
    )
    spec = models.CharField(max_length=64, null=True, blank=True, verbose_name='规格')
    enable_batch_control = models.BooleanField(default=False, verbose_name='启用批次控制')
    shelf_life_days = models.IntegerField(null=True, verbose_name='保质期天数')
    shelf_life_warning_days = models.IntegerField(default=0, verbose_name='保质期预警天数')
    enable_inventory_warning = models.BooleanField(default=False, verbose_name='启用库存警告')
    inventory_upper_limit = models.DecimalField(null=True, blank=True, max_digits=14, decimal_places=4, verbose_name='库存上限预警值')
    inventory_lower_limit = models.DecimalField(null=True, blank=True, max_digits=14, decimal_places=4, verbose_name='库存下限预警值')
    # 轻量 ROP：0 表示用系统默认提前期/安全天数
    lead_time_days = models.PositiveIntegerField(
        default=0,
        verbose_name='采购提前期(天)',
        help_text='0=使用系统默认；再订货点 = 日均 × (提前期+安全天数)',
    )
    safety_days = models.PositiveIntegerField(
        default=0,
        verbose_name='安全天数',
        help_text='0=使用系统默认；安全库存≈日均×安全天数',
    )
    default_supplier = models.ForeignKey(
        'core.Supplier',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='default_goods_set',
        verbose_name='默认供应商',
        help_text='补货转采购优先使用；无历史 PO 时尤重要',
    )
    input_tax = models.ForeignKey(
        'core.TaxRate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='input_goods',
        verbose_name='进项税',
    )
    output_tax = models.ForeignKey(
        'core.TaxRate',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='output_goods',
        verbose_name='销项税',
    )
    purchase_price = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='采购价')
    retail_price = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='零售价')
    level_price1 = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='等级价一')
    level_price2 = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='等级价二')
    level_price3 = models.DecimalField(default=0, max_digits=12, decimal_places=2, verbose_name='等级价三')

    can_sale = models.BooleanField(default=True, db_index=True, verbose_name='可销售')
    can_purchase = models.BooleanField(default=True, db_index=True, verbose_name='可采购')
    can_produce = models.BooleanField(default=False, db_index=True, verbose_name='可生产')
    supply_type = models.CharField(
        max_length=16,
        choices=SupplyType.choices,
        default=SupplyType.BUY,
        db_index=True,
        verbose_name='供给类型',
        help_text='自制/采购/委外/虚拟件；计划展开据此决定做买委外或穿透',
    )

    remark = models.CharField(max_length=256, null=True, blank=True, verbose_name='备注')
    is_active = models.BooleanField(default=True, verbose_name='激活状态')

    class Meta:
        db_table = "goods"
        ordering = ("-number", "-sys_update_datetime")
        verbose_name = "产品"
        verbose_name_plural = verbose_name
        indexes = [
            models.Index(fields=['number', 'category']),
            models.Index(fields=['barcode', 'is_active']),
            models.Index(fields=['goods_type', 'is_active'], name='goods_goods_t_is_act_idx'),
            models.Index(fields=['supply_type', 'is_active'], name='goods_supply_type_idx'),
        ]

    def resolve_supply_type(self) -> str:
        """优先 supply_type；空值时回退 can_produce / can_purchase。"""
        st = (self.supply_type or '').strip()
        if st in {c.value for c in self.SupplyType}:
            return st
        if self.can_produce:
            return self.SupplyType.MAKE
        if self.can_purchase:
            return self.SupplyType.BUY
        return self.SupplyType.BUY

    def sync_flags_from_supply_type(self) -> None:
        """用供给类型回写 can_produce / can_purchase，保持旧逻辑兼容。"""
        st = self.resolve_supply_type()
        self.supply_type = st
        if st == self.SupplyType.MAKE:
            self.can_produce = True
            self.can_purchase = False
        elif st == self.SupplyType.BUY:
            self.can_produce = False
            self.can_purchase = True
        elif st == self.SupplyType.SUBCONTRACT:
            self.can_produce = False
            self.can_purchase = True
        elif st == self.SupplyType.PHANTOM:
            self.can_produce = False
            self.can_purchase = False

    @classmethod
    def get_number(cls, team):
        default_number = 'G000000000001'
        if instance := cls.objects.filter(team=team).last():
            if result := re.findall('[0-9]+', instance.number):
                current_number = result[-1]
                next_number = str(int(current_number) + 1)

                if len(current_number) > len(next_number):
                    next_number = next_number.zfill(len(current_number))
            else:
                return default_number
        else:
            return default_number

        result = re.match(f'^(.*){current_number}(.*?)$', instance.number)
        prefix, suffix = result.group(1), result.group(2)

        return prefix + next_number + suffix


class GoodsImage(RootModel):
    """产品图片"""

    goods = models.ForeignKey('core.Goods', on_delete=models.SET_NULL, null=True,
                       related_name='goods_images', verbose_name='产品')
    file = models.CharField(max_length=36, verbose_name='文件ID', help_text="关联到文件存储系统的文件ID")
    name = models.CharField(max_length=256, verbose_name='文件名称')
    is_main = models.BooleanField(default=False, verbose_name='是否为主图')

    class Meta:
        db_table = "goods_image"
        verbose_name = "产品图片"
        verbose_name_plural = verbose_name
        ordering = ["-is_main", "-sys_create_datetime"]

class Batch(RootModel):
    """批次"""

    number = models.CharField(max_length=32, verbose_name='编号')
    supplier_batch_no = models.CharField(max_length=64, null=True, blank=True, verbose_name='供应商批次号')
    inventory = models.ForeignKey(to='core.Inventory', on_delete=models.CASCADE, related_name='batchs', verbose_name='库存')
    warehouse = models.ForeignKey(to='core.Warehouse', on_delete=models.CASCADE, related_name='batchs', verbose_name='仓库')
    goods = models.ForeignKey(to='core.Goods', on_delete=models.CASCADE, related_name='batchs', verbose_name='产品')
    initial_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='初始库存')
    total_quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='批次数量')
    remain_quantity = models.DecimalField(max_digits=14, decimal_places=4, verbose_name='批次剩余数量')
    quantity_out = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='已出库数量')
    unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单位成本')
    production_date = models.DateField(null=True, blank=True, verbose_name='生产日期')
    shelf_life_days = models.IntegerField(null=True, blank=True, verbose_name='保质期天数')
    warning_days = models.IntegerField(default=30, verbose_name='提前预警天数')
    expiration_date = models.DateField(null=True, blank=True, verbose_name='到期日期')
    has_stock = models.BooleanField(default=True, verbose_name='库存状态')
    create_time = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')

    class Meta:
        db_table = "batch"
        unique_together = [('number', 'warehouse', 'goods')]

    def save(self, *args, **kwargs):
        # 自动计算到期日期
        if self.production_date and self.shelf_life_days is not None:
            from datetime import timedelta
            self.expiration_date = self.production_date + timedelta(days=self.shelf_life_days)
        # 自动计算剩余数量
        self.remain_quantity = self.total_quantity - self.quantity_out
        # 自动更新库存状态
        self.has_stock = self.remain_quantity > 0
        super().save(*args, **kwargs)
        
    def is_expired(self):
        """判断是否过期"""
        from datetime import date
        if not self.expiration_date:
            return False
        return self.expiration_date < date.today()
        
    def is_warning(self):
        """判断是否临近过期"""
        from datetime import date, timedelta
        if not self.expiration_date:
            return False
        today = date.today()
        warning_date = self.expiration_date - timedelta(days=self.warning_days)
        return today >= warning_date and not self.is_expired()
        
    def is_stale_inventory(self, stale_days=90):
        """判断是否为呆滞库存（超过指定天数未流转）"""
        from datetime import date

        last_flow = self.stock_flows.order_by('-flow_date').values_list('flow_date', flat=True).first()
        reference_date = last_flow.date() if last_flow else (self.create_time.date() if self.create_time else date.today())
        days_since_last_flow = (date.today() - reference_date).days
        return days_since_last_flow >= stale_days and self.remain_quantity > 0


class Inventory(RootModel):
    """库存"""

    warehouse = models.ForeignKey(to='core.Warehouse', on_delete=models.CASCADE, related_name='inventories', verbose_name='仓库')
    goods = models.ForeignKey(to='core.Goods', on_delete=models.CASCADE, related_name='inventories', verbose_name='产品')
    initial_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='初始库存')
    total_quantity = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='库存总数')
    unit_cost = models.DecimalField(default=0, max_digits=14, decimal_places=4, verbose_name='单位成本')
    has_stock = models.BooleanField(default=False, verbose_name='库存状态')

    class Meta:
        db_table = "inventory"
        unique_together = [('warehouse', 'goods')]
