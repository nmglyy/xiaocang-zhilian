#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: goods_schema.py
@Desc: ERP商品模块 Schema 定义 - 商品、分类、单位等数据验证模式
"""
"""
ERP商品模块 Schema 定义
"""
from typing import Optional, List
from datetime import datetime, timedelta, date
from decimal import Decimal

from ninja import ModelSchema, Field, Schema
from pydantic import field_validator

from common.fu_model import exclude_fields
from common.fu_schema import FuFilters
from core.erp.goods_model import (
    GoodsCategory, GoodsUnit, GoodsBrand, Goods, GoodsImage, Batch, Inventory
)


# ==================== 商品分类 Schema ====================

class GoodsCategoryFilters(FuFilters):
    """商品分类过滤器"""
    name: Optional[str] = Field(None, q="name__contains", alias="name")
    parent_id: Optional[str] = Field(None, q="parent_id", alias="parent_id")


class GoodsCategorySchemaIn(ModelSchema):
    """商品分类输入模式"""
    parent_id: Optional[str] = Field(None, alias="parent_id")

    class Meta:
        model = GoodsCategory
        exclude = (*exclude_fields, "parent")


class GoodsCategorySchemaOut(ModelSchema):
    """商品分类输出模式"""
    goods_count: Optional[int] = Field(None, description="该分类下的商品数量")
    parent_id: Optional[str] = None
    parent_name: Optional[str] = None

    class Meta:
        model = GoodsCategory
        exclude = ("parent",)

    @staticmethod
    def resolve_goods_count(obj):
        """获取该分类下的商品数量"""
        if (v := getattr(obj, "goods_count", None)) is not None:
            return v
        return obj.goods_set.count()

    @staticmethod
    def resolve_parent_id(obj):
        return str(obj.parent_id) if obj.parent_id else None

    @staticmethod
    def resolve_parent_name(obj):
        if getattr(obj, "parent", None) is None:
            return None
        return obj.parent.name


# ==================== 商品单位 Schema ====================

class GoodsUnitFilters(FuFilters):
    """商品单位过滤器"""
    name: Optional[str] = Field(None, q="name__contains", alias="name")


class GoodsUnitSchemaIn(ModelSchema):
    """商品单位输入模式"""

    class Meta:
        model = GoodsUnit
        exclude = exclude_fields


class GoodsUnitSchemaOut(ModelSchema):
    """商品单位输出模式"""
    goods_count: Optional[int] = Field(None, description="使用该单位的商品数量")

    class Meta:
        model = GoodsUnit
        fields = "__all__"

    @staticmethod
    def resolve_goods_count(obj):
        """获取使用该单位的商品数量"""
        if (v := getattr(obj, "goods_count", None)) is not None:
            return v
        return obj.goods_set.count()


# ==================== 商品品牌 Schema ====================

class GoodsBrandFilters(FuFilters):
    """商品品牌过滤器"""
    name: Optional[str] = Field(None, q="name__contains", alias="name")


class GoodsBrandSchemaIn(ModelSchema):
    """商品品牌输入模式"""

    class Meta:
        model = GoodsBrand
        exclude = exclude_fields


class GoodsBrandSchemaOut(ModelSchema):
    """商品品牌输出模式"""
    goods_count: Optional[int] = Field(None, description="使用该品牌的商品数量")

    class Meta:
        model = GoodsBrand
        fields = "__all__"

    @staticmethod
    def resolve_goods_count(obj):
        if (v := getattr(obj, "goods_count", None)) is not None:
            return v
        return obj.goods_set.count()


# ==================== 商品 Schema ====================

class GoodsFilters(FuFilters):
    """商品过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    name: Optional[str] = Field(None, q="name__contains", alias="name")
    barcode: Optional[str] = Field(None, q="barcode__contains", alias="barcode")
    category_id: Optional[str] = Field(None, q="category_id", alias="category_id")
    brand_id: Optional[str] = Field(None, q="brand_id", alias="brand_id")
    unit_id: Optional[str] = Field(None, q="unit_id", alias="unit_id")
    goods_type: Optional[str] = Field(None, q="goods_type", alias="goods_type")
    is_active: Optional[bool] = Field(None, q="is_active", alias="is_active")
    can_sale: Optional[bool] = Field(None, q="can_sale", alias="can_sale")
    can_purchase: Optional[bool] = Field(None, q="can_purchase", alias="can_purchase")
    can_produce: Optional[bool] = Field(None, q="can_produce", alias="can_produce")


class GoodsSchemaIn(ModelSchema):
    """商品输入模式"""
    category_id: Optional[str] = Field(None, alias="category_id")
    brand_id: Optional[str] = Field(None, alias="brand_id")
    unit_id: Optional[str] = Field(None, alias="unit_id")
    default_supplier_id: Optional[str] = Field(None, alias="default_supplier_id")
    input_tax_id: Optional[str] = Field(None, alias="input_tax_id")
    output_tax_id: Optional[str] = Field(None, alias="output_tax_id")
    goods_type: Optional[str] = Field("physical", alias="goods_type", description="商品类型: physical/service/package")

    class Meta:
        model = Goods
        exclude = (*exclude_fields, "category", "brand", "unit", "default_supplier", "input_tax", "output_tax")

    @field_validator('goods_type', check_fields=False)
    @classmethod
    def validate_goods_type(cls, v):
        allowed = {c.value for c in Goods.GoodsType}
        if v is None or v == '':
            return Goods.GoodsType.PHYSICAL
        if v not in allowed:
            raise ValueError(f'商品类型无效，可选: {", ".join(sorted(allowed))}')
        return v

    @field_validator('purchase_price', 'retail_price', 'level_price1', 'level_price2', 'level_price3', check_fields=False)
    @classmethod
    def validate_price(cls, v):
        """验证价格非负"""
        if v is not None and v < 0:
            raise ValueError('价格不能为负数')
        return v

    @field_validator('shelf_life_days', 'shelf_life_warning_days', check_fields=False)
    @classmethod
    def validate_shelf_life(cls, v):
        """验证保质期天数非负"""
        if v is not None and v < 0:
            raise ValueError('保质期天数不能为负数')
        return v

    @field_validator('lead_time_days', 'safety_days', check_fields=False)
    @classmethod
    def validate_rop_days(cls, v):
        if v is not None and v < 0:
            raise ValueError('提前期/安全天数不能为负数')
        return v

    @field_validator(
        'default_supplier_id', 'brand_id', 'category_id', 'unit_id', 'input_tax_id', 'output_tax_id',
        mode='before', check_fields=False,
    )
    @classmethod
    def empty_fk_to_none(cls, v):
        if v == '' or v is None:
            return None
        return v


class GoodsSchemaOut(ModelSchema):
    """商品输出模式"""
    category_id: Optional[str] = None
    category_name: Optional[str] = Field(None, alias="category.name")
    brand_id: Optional[str] = None
    brand_name: Optional[str] = Field(None, alias="brand.name")
    unit_id: Optional[str] = None
    unit_name: Optional[str] = Field(None, alias="unit.name")
    default_supplier_id: Optional[str] = None
    default_supplier_name: Optional[str] = Field(None, alias="default_supplier.name")
    input_tax_id: Optional[str] = None
    input_tax_name: Optional[str] = None
    input_tax_rate: Optional[float] = None
    input_price_includes_tax: Optional[bool] = None
    output_tax_id: Optional[str] = None
    output_tax_name: Optional[str] = None
    output_tax_rate: Optional[float] = None
    output_price_includes_tax: Optional[bool] = None
    is_inventory_warning: Optional[bool] = Field(None, description="是否库存预警")
    main_image_url: Optional[str] = Field(None, description="主图URL")
    main_image_id: Optional[str] = Field(None, description="主图文件ID")

    class Meta:
        model = Goods
        fields = "__all__"

    @staticmethod
    def resolve_main_image_id(obj):
        """获取主图文件ID（无主图时回退第一张）"""
        images = getattr(obj, "_prefetched_objects_cache", {}).get("goods_images")
        if images is None:
            images = list(obj.goods_images.all())
        main_image = next((img for img in images if img.is_main), None) or (images[0] if images else None)
        return str(main_image.file) if main_image and main_image.file else None

    @staticmethod
    def resolve_main_image_url(obj):
        """
        主图可访问 URL。
        本地存储的 file.url 只是相对路径，不能直接给 <img> 用，统一返回 stream 接口路径。
        """
        file_id = GoodsSchemaOut.resolve_main_image_id(obj)
        if not file_id:
            return None
        return f"/api/core/file_manager/stream/{file_id}"

    @staticmethod
    def resolve_category_id(obj):
        return str(obj.category_id) if obj.category_id else None

    @staticmethod
    def resolve_brand_id(obj):
        return str(obj.brand_id) if obj.brand_id else None

    @staticmethod
    def resolve_unit_id(obj):
        return str(obj.unit_id) if obj.unit_id else None

    @staticmethod
    def resolve_default_supplier_id(obj):
        return str(obj.default_supplier_id) if obj.default_supplier_id else None

    @staticmethod
    def _tax_payload(tax):
        if not tax:
            return None, None, False
        return tax.name, float(tax.rate or 0), bool(tax.price_includes_tax)

    @staticmethod
    def resolve_input_tax_id(obj):
        return str(obj.input_tax_id) if obj.input_tax_id else None

    @staticmethod
    def resolve_input_tax_name(obj):
        name, _, _ = GoodsSchemaOut._tax_payload(getattr(obj, 'input_tax', None))
        return name

    @staticmethod
    def resolve_input_tax_rate(obj):
        _, rate, _ = GoodsSchemaOut._tax_payload(getattr(obj, 'input_tax', None))
        return rate

    @staticmethod
    def resolve_input_price_includes_tax(obj):
        _, _, inclusive = GoodsSchemaOut._tax_payload(getattr(obj, 'input_tax', None))
        return inclusive

    @staticmethod
    def resolve_output_tax_id(obj):
        return str(obj.output_tax_id) if obj.output_tax_id else None

    @staticmethod
    def resolve_output_tax_name(obj):
        name, _, _ = GoodsSchemaOut._tax_payload(getattr(obj, 'output_tax', None))
        return name

    @staticmethod
    def resolve_output_tax_rate(obj):
        _, rate, _ = GoodsSchemaOut._tax_payload(getattr(obj, 'output_tax', None))
        return rate

    @staticmethod
    def resolve_output_price_includes_tax(obj):
        _, _, inclusive = GoodsSchemaOut._tax_payload(getattr(obj, 'output_tax', None))
        return inclusive

    @staticmethod
    def resolve_is_inventory_warning(obj):
        """判断是否库存预警"""
        if obj.enable_inventory_warning and obj.inventory_lower_limit is not None:
            # 获取当前库存总量（若已预取 inventories，可避免 N+1）
            inventories = getattr(obj, "_prefetched_objects_cache", {}).get("inventories")
            if inventories is None:
                inventories = obj.inventories.all()
            total_quantity = sum(inv.total_quantity for inv in inventories)
            return total_quantity < obj.inventory_lower_limit
        return False


class GoodsSchemaDetail(GoodsSchemaOut):
    """商品详细信息（包含库存信息）"""
    inventory_total: Optional[float] = Field(None, description="总库存")
    warehouses_inventory: Optional[List[dict]] = Field(None, description="各仓库库存")

    @staticmethod
    def resolve_inventory_total(obj):
        """获取总库存"""
        return sum(inv.total_quantity for inv in obj.inventories.all())

    @staticmethod
    def resolve_warehouses_inventory(obj):
        """获取各仓库库存"""
        return [
            {
                'warehouse_id': str(inv.warehouse_id),
                'warehouse_name': inv.warehouse.name,
                'quantity': inv.total_quantity,
            }
            for inv in obj.inventories.select_related('warehouse').all()
        ]


# ==================== 商品图片 Schema ====================

class GoodsImageFilters(FuFilters):
    """商品图片过滤器"""
    goods_id: Optional[str] = Field(None, q="goods_id", alias="goods_id")
    name: Optional[str] = Field(None, q="name__contains", alias="name")


class GoodsImageSchemaIn(ModelSchema):
    """商品图片输入模式"""
    goods_id: Optional[str] = Field(None, alias="goods_id")

    class Meta:
        model = GoodsImage
        exclude = (*exclude_fields, "goods", "file")


class GoodsImageSchemaOut(ModelSchema):
    """商品图片输出模式"""
    id: str
    goods_id: str
    file: str
    file_url: Optional[str] = Field(None, description="图片URL")
    is_main: bool = False

    class Meta:
        model = GoodsImage
        fields = "__all__"

    @staticmethod
    def resolve_id(obj):
        return str(obj.id)

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_file(obj):
        return str(obj.file)

    @staticmethod
    def resolve_file_url(obj):
        """获取图片可访问 URL（本地相对路径不能直接给 <img>，统一走 stream）"""
        if obj.file:
            return f"/api/core/file_manager/stream/{obj.file}"
        return None


# ==================== 批次 Schema ====================

class BatchFilters(FuFilters):
    """批次过滤器"""
    number: Optional[str] = Field(None, q="number__contains", alias="number")
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    goods_id: Optional[str] = Field(None, q="goods_id", alias="goods_id")
    is_expired: Optional[bool] = Field(None, description="是否已过期")
    is_warning: Optional[bool] = Field(None, description="是否即将过期")


class BatchSchemaIn(ModelSchema):
    """批次输入模式"""
    inventory_id: Optional[str] = Field(None, alias="inventory_id")
    warehouse_id: Optional[str] = Field(None, alias="warehouse_id")
    goods_id: Optional[str] = Field(None, alias="goods_id")

    class Meta:
        model = Batch
        exclude = (*exclude_fields, "inventory", "warehouse", "goods")

    @field_validator('total_quantity', 'remain_quantity', 'initial_quantity', check_fields=False)
    @classmethod
    def validate_quantity(cls, v):
        """验证数量非负"""
        if v is not None and v < 0:
            raise ValueError('数量不能为负数')
        return v


class BatchSchemaOut(ModelSchema):
    """批次输出模式"""
    inventory_id: Optional[str] = None
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    is_expired: Optional[bool] = Field(None, description="是否已过期")
    is_warning: Optional[bool] = Field(None, description="是否即将过期")
    days_until_expiration: Optional[int] = Field(None, description="距离过期天数")

    class Meta:
        model = Batch
        fields = "__all__"

    @staticmethod
    def resolve_inventory_id(obj):
        return str(obj.inventory_id) if obj.inventory_id else None

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_is_expired(obj):
        """判断是否已过期"""
        if obj.expiration_date:
            return obj.expiration_date < datetime.now().date()
        return False

    @staticmethod
    def resolve_is_warning(obj):
        """判断是否即将过期"""
        if obj.expiration_date:
            warning_days = obj.warning_days or 0
            warning_date = obj.expiration_date - timedelta(days=warning_days)
            return warning_date <= datetime.now().date() < obj.expiration_date
        return False

    @staticmethod
    def resolve_days_until_expiration(obj):
        """计算距离过期天数"""
        if obj.expiration_date:
            delta = obj.expiration_date - datetime.now().date()
            return delta.days
        return None


# ==================== 库存 Schema ====================

class InventoryFilters(FuFilters):
    """库存过滤器"""
    warehouse_id: Optional[str] = Field(None, q="warehouse_id", alias="warehouse_id")
    goods_id: Optional[str] = Field(None, q="goods_id", alias="goods_id")
    has_stock: Optional[bool] = Field(None, q="has_stock", alias="has_stock")


class InventorySchemaIn(ModelSchema):
    """库存输入模式"""
    warehouse_id: Optional[str] = Field(None, alias="warehouse_id")
    goods_id: Optional[str] = Field(None, alias="goods_id")

    class Meta:
        model = Inventory
        exclude = (*exclude_fields, "warehouse", "goods")

    @field_validator('total_quantity', 'initial_quantity', check_fields=False)
    @classmethod
    def validate_quantity(cls, v):
        """验证数量非负"""
        if v is not None and v < 0:
            raise ValueError('数量不能为负数')
        return v


class InventoryAdjustSchema(Schema):
    """库存调整输入"""
    warehouse_id: str
    goods_id: str
    quantity: float
    remark: Optional[str] = None
    is_opening: bool = False
    unit_cost: Optional[Decimal] = None
    batch_id: Optional[str] = None
    batch_number: Optional[str] = None
    supplier_batch_no: Optional[str] = None
    production_date: Optional[date] = None
    expiration_date: Optional[date] = None

    @field_validator('quantity')
    @classmethod
    def validate_adjust_quantity(cls, v):
        if v == 0:
            raise ValueError('调整数量不能为 0')
        return v


class InventorySchemaOut(ModelSchema):
    """库存输出模式"""
    warehouse_id: Optional[str] = None
    warehouse_name: Optional[str] = Field(None, alias="warehouse.name")
    goods_id: Optional[str] = None
    goods_name: Optional[str] = Field(None, alias="goods.name")
    goods_number: Optional[str] = Field(None, alias="goods.number")
    goods_barcode: Optional[str] = Field(None, alias="goods.barcode")
    goods_category_name: Optional[str] = Field(None, alias="goods.category.name")
    batch_count: Optional[int] = Field(None, description="批次数")

    class Meta:
        model = Inventory
        fields = "__all__"

    @staticmethod
    def resolve_warehouse_id(obj):
        return str(obj.warehouse_id) if obj.warehouse_id else None

    @staticmethod
    def resolve_goods_id(obj):
        return str(obj.goods_id) if obj.goods_id else None

    @staticmethod
    def resolve_batch_count(obj):
        """获取批次数"""
        if (v := getattr(obj, "batch_count", None)) is not None:
            return v
        return obj.batchs.count()


class InventorySummarySchema(Schema):
    """库存汇总"""
    warehouse_id: str
    warehouse_name: str
    total_goods: int
    total_quantity: float
    total_value: Decimal


class GoodsInventorySchema(Schema):
    """商品库存汇总"""
    goods_id: str
    goods_number: str
    goods_name: str
    total_quantity: float
    warehouses: List[dict]
