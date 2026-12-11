#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: goods_api.py
@Desc: ERP商品模块 API - 商品、分类、单位、库存、批次等接口
"""
"""
ERP商品模块 API
"""
import logging
from typing import List
from datetime import datetime, date, timedelta
from decimal import Decimal

from ninja import Router, Query, Form, File
from ninja.files import UploadedFile
from ninja.errors import HttpError
from ninja.pagination import paginate
from django.shortcuts import get_object_or_404
from django.db.models import Sum, F, Q, Count, Value, DecimalField
from django.db.models.functions import Coalesce
from django.db import transaction

from common.fu_crud import create, retrieve, delete, update
from common.fu_pagination import MyPagination
from common.fu_schema import response_success
from core.erp.goods_model import (
    GoodsCategory, GoodsUnit, GoodsBrand, Goods, GoodsImage, Batch, Inventory
)
from core.erp.base_model import Warehouse
from core.erp.goods_schema import (
    GoodsCategorySchemaOut, GoodsCategorySchemaIn, GoodsCategoryFilters,
    GoodsUnitSchemaOut, GoodsUnitSchemaIn, GoodsUnitFilters,
    GoodsBrandSchemaOut, GoodsBrandSchemaIn, GoodsBrandFilters,
    GoodsSchemaOut, GoodsSchemaIn, GoodsFilters, GoodsSchemaDetail,
    GoodsImageSchemaOut, GoodsImageSchemaIn, GoodsImageFilters,
    BatchSchemaOut, BatchSchemaIn, BatchFilters,
    InventorySchemaOut, InventorySchemaIn, InventoryFilters,
    InventorySummarySchema, GoodsInventorySchema, InventoryAdjustSchema,
)
from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.stock_flow_service import StockFlowService
from core.erp.cost_service import apply_inbound_cost, get_outbound_unit_cost
import uuid

logger = logging.getLogger(__name__)
router = Router()


# ==================== 商品分类 API ====================

@router.post("/goods-category", response=GoodsCategorySchemaOut, summary="创建商品分类")
def create_goods_category(request, data: GoodsCategorySchemaIn):
    """
    创建商品分类
    请求体:
    - name: 名称 (必填)
    - remark: 备注 (可选)
    - parent_id: 上级分类 (可选)
    """
    payload = data.dict()
    parent_id = payload.pop("parent_id", None)
    if parent_id:
        parent = get_object_or_404(GoodsCategory, id=parent_id, is_deleted=False)
        payload["parent"] = parent
    else:
        payload["parent"] = None
    query_set = create(request, payload, GoodsCategory)
    return query_set


@router.delete("/goods-category/{category_id}", response=GoodsCategorySchemaOut, summary="删除商品分类")
def delete_goods_category(request, category_id: str):
    """删除商品分类"""
    category = get_object_or_404(GoodsCategory, id=category_id)
    if category.children.filter(is_deleted=False).exists():
        raise HttpError(400, "该分类下还有子分类，无法删除")
    if category.goods_set.filter(is_deleted=False).exists():
        raise HttpError(400, "该分类下还有商品，无法删除")
    instance = delete(category_id, GoodsCategory)
    return instance


@router.put("/goods-category/{category_id}", response=GoodsCategorySchemaOut, summary="更新商品分类")
def update_goods_category(request, category_id: str, data: GoodsCategorySchemaIn):
    """更新商品分类信息"""
    payload = data.dict()
    parent_id = payload.pop("parent_id", None)
    if parent_id:
        if str(parent_id) == str(category_id):
            raise HttpError(400, "上级分类不能是自己")
        parent = get_object_or_404(GoodsCategory, id=parent_id, is_deleted=False)
        # prevent cycles: parent cannot be a descendant of current
        cursor = parent
        while cursor is not None:
            if str(cursor.id) == str(category_id):
                raise HttpError(400, "上级分类不能是当前分类的子分类")
            cursor = cursor.parent
        payload["parent"] = parent
    else:
        payload["parent"] = None
    instance = update(request, category_id, payload, GoodsCategory)
    return instance


@router.get("/goods-category", response=List[GoodsCategorySchemaOut], summary="获取商品分类列表")
@paginate(MyPagination)
def list_goods_category(request, filters: GoodsCategoryFilters = Query(...)):
    """
    获取商品分类列表 (分页)
    查询参数:
    - name: 名称 (可选，模糊查询)
    - parent_id: 上级分类 (可选)
    """
    query_set = retrieve(request, GoodsCategory, filters).select_related("parent").annotate(
        goods_count=Count("goods_set", distinct=True)
    )
    return query_set


@router.get("/goods-category/all", response=List[GoodsCategorySchemaOut], summary="获取所有商品分类")
def list_all_goods_category(request):
    """获取所有商品分类（不分页，用于选择器）"""
    return GoodsCategory.objects.filter(is_deleted=False).select_related("parent").order_by("-sort", "name")


@router.get("/goods-category-options", response=List[GoodsCategorySchemaOut], summary="获取商品分类选项")
def list_goods_category_options(request):
    """获取商品分类选项（稳定路由，避免与详情路由冲突）"""
    return GoodsCategory.objects.filter(is_deleted=False).select_related("parent").order_by("-sort", "name")


@router.get("/goods-category-tree", response=List[dict], summary="获取商品分类树")
def list_goods_category_tree(request):
    """获取商品分类树结构（多级；独立路由，避免被 /goods-category/{id} 吞掉）"""
    categories = (
        GoodsCategory.objects.filter(is_deleted=False)
        .select_related("parent")
        .annotate(goods_count=Count("goods_set", distinct=True))
        .order_by("-sort", "name")
    )
    nodes = [
        {
            "id": str(item.id),
            "name": item.name,
            "remark": item.remark or "",
            "parent_id": str(item.parent_id) if item.parent_id else None,
            "sort": item.sort,
            "goods_count": item.goods_count,
            "children": [],
        }
        for item in categories
    ]
    node_map = {node["id"]: node for node in nodes}
    roots = []
    for node in nodes:
        parent_id = node["parent_id"]
        if parent_id and parent_id in node_map:
            node_map[parent_id]["children"].append(node)
        else:
            roots.append(node)
    return roots


@router.get("/goods-category/{category_id}", response=GoodsCategorySchemaOut, summary="获取商品分类详情")
def get_goods_category(request, category_id: str):
    """获取单个商品分类的详细信息"""
    category = get_object_or_404(GoodsCategory.objects.select_related("parent"), id=category_id)
    return category


# ==================== 商品单位 API ====================

@router.post("/goods-unit", response=GoodsUnitSchemaOut, summary="创建商品单位")
def create_goods_unit(request, data: GoodsUnitSchemaIn):
    """
    创建商品单位
    请求体:
    - name: 名称 (必填)
    - remark: 备注 (可选)
    """
    query_set = create(request, data, GoodsUnit)
    return query_set


@router.delete("/goods-unit/{unit_id}", response=GoodsUnitSchemaOut, summary="删除商品单位")
def delete_goods_unit(request, unit_id: str):
    """删除商品单位"""
    unit = get_object_or_404(GoodsUnit, id=unit_id)
    if unit.goods_set.exists():
        raise HttpError(400, "该单位下还有商品在使用，无法删除")
    instance = delete(unit_id, GoodsUnit)
    return instance


@router.put("/goods-unit/{unit_id}", response=GoodsUnitSchemaOut, summary="更新商品单位")
def update_goods_unit(request, unit_id: str, data: GoodsUnitSchemaIn):
    """更新商品单位信息"""
    instance = update(request, unit_id, data, GoodsUnit)
    return instance


@router.get("/goods-unit", response=List[GoodsUnitSchemaOut], summary="获取商品单位列表")
@paginate(MyPagination)
def list_goods_unit(request, filters: GoodsUnitFilters = Query(...)):
    """
    获取商品单位列表 (分页)
    查询参数:
    - name: 名称 (可选，模糊查询)
    """
    query_set = retrieve(request, GoodsUnit, filters).annotate(
        goods_count=Count("goods_set", distinct=True)
    )
    return query_set


@router.get("/goods-unit/all", response=List[GoodsUnitSchemaOut], summary="获取所有商品单位")
def list_all_goods_unit(request):
    """获取所有商品单位（不分页，用于选择器）"""
    return GoodsUnit.objects.all()


@router.get("/goods-unit-options", response=List[GoodsUnitSchemaOut], summary="获取商品单位选项")
def list_goods_unit_options(request):
    """获取商品单位选项（稳定路由，避免与详情路由冲突）"""
    return GoodsUnit.objects.all()


@router.get("/goods-unit/{unit_id}", response=GoodsUnitSchemaOut, summary="获取商品单位详情")
def get_goods_unit(request, unit_id: str):
    """获取单个商品单位的详细信息"""
    unit = get_object_or_404(GoodsUnit, id=unit_id)
    return unit


# ==================== 商品品牌 API ====================

@router.post("/goods-brand", response=GoodsBrandSchemaOut, summary="创建商品品牌")
def create_goods_brand(request, data: GoodsBrandSchemaIn):
    """创建商品品牌"""
    return create(request, data, GoodsBrand)


@router.delete("/goods-brand/{brand_id}", response=GoodsBrandSchemaOut, summary="删除商品品牌")
def delete_goods_brand(request, brand_id: str):
    """删除商品品牌"""
    brand = get_object_or_404(GoodsBrand, id=brand_id)
    if brand.goods_set.exists():
        raise HttpError(400, "该品牌下还有商品在使用，无法删除")
    return delete(brand_id, GoodsBrand)


@router.put("/goods-brand/{brand_id}", response=GoodsBrandSchemaOut, summary="更新商品品牌")
def update_goods_brand(request, brand_id: str, data: GoodsBrandSchemaIn):
    """更新商品品牌信息"""
    return update(request, brand_id, data, GoodsBrand)


@router.get("/goods-brand", response=List[GoodsBrandSchemaOut], summary="获取商品品牌列表")
@paginate(MyPagination)
def list_goods_brand(request, filters: GoodsBrandFilters = Query(...)):
    """获取商品品牌列表 (分页)"""
    return retrieve(request, GoodsBrand, filters).annotate(
        goods_count=Count("goods_set", distinct=True)
    )


@router.get("/goods-brand/all", response=List[GoodsBrandSchemaOut], summary="获取所有商品品牌")
def list_all_goods_brand(request):
    """获取所有商品品牌（不分页，用于选择器）"""
    return GoodsBrand.objects.all()


@router.get("/goods-brand-options", response=List[GoodsBrandSchemaOut], summary="获取商品品牌选项")
def list_goods_brand_options(request):
    """获取商品品牌选项（稳定路由，避免与详情路由冲突）"""
    return GoodsBrand.objects.all()


@router.get("/goods-brand/{brand_id}", response=GoodsBrandSchemaOut, summary="获取商品品牌详情")
def get_goods_brand(request, brand_id: str):
    """获取单个商品品牌的详细信息"""
    return get_object_or_404(GoodsBrand, id=brand_id)


# ==================== 商品 API ====================

@router.post("/goods", response=GoodsSchemaOut, summary="创建商品")
@transaction.atomic
def create_goods(request, data: GoodsSchemaIn):
    """
    创建商品
    请求体:
    - number: 编号 (必填)
    - name: 名称 (必填)
    - barcode: 条码 (可选)
    - category_id: 商品分类ID (可选)
    - unit_id: 商品单位ID (可选)
    - spec: 规格 (可选)
    - enable_batch_control: 启用批次控制 (可选，默认为 False)
    - shelf_life_days: 保质期天数 (可选)
    - shelf_life_warning_days: 保质期预警天数 (可选，默认为 0)
    - enable_inventory_warning: 启用库存警告 (可选，默认为 False)
    - inventory_upper: 库存上限 (可选)
    - inventory_lower: 库存下限 (可选)
    - purchase_price: 采购价 (可选，默认为 0)
    - retail_price: 零售价 (可选，默认为 0)
    - level_price1: 等级价一 (可选，默认为 0)
    - level_price2: 等级价二 (可选，默认为 0)
    - level_price3: 等级价三 (可选，默认为 0)
    - remark: 备注 (可选)
    - is_active: 激活状态 (可选，默认为 True)
    """
    # 1. 创建商品
    goods = create(request, data, Goods)
    # 供给类型 → 回写可生产/可采购（兼容旧逻辑）
    # 不能用「实例默认值非空」判断是否显式传参：模型默认 buy 会让 can_produce=True 的产成品被判成采购件
    raw_in = data.dict(exclude_unset=True)
    explicit_supply_type = raw_in.get('supply_type')
    if explicit_supply_type:
        goods.supply_type = explicit_supply_type
    elif goods.can_produce:
        goods.supply_type = Goods.SupplyType.MAKE
    elif goods.can_purchase:
        goods.supply_type = Goods.SupplyType.BUY
    goods.sync_flags_from_supply_type()
    goods.save(
        update_fields=[
            'supply_type',
            'can_produce',
            'can_purchase',
            'sys_update_datetime',
        ]
    )

    # 2. 初始化库存 (为所有激活的仓库创建库存记录)
    warehouses = Warehouse.objects.filter(is_active=True)
    inventory_list = []
    
    for warehouse in warehouses:
        # 检查是否已存在 (理论上新建商品不会存在，但为了安全)
        if not Inventory.objects.filter(warehouse=warehouse, goods=goods).exists():
            inventory_list.append(Inventory(
                warehouse=warehouse,
                goods=goods,
                initial_quantity=0,
                total_quantity=0,
                has_stock=False
            ))
    
    if inventory_list:
        Inventory.objects.bulk_create(inventory_list)

    return goods


@router.delete("/goods/{goods_id}", response=GoodsSchemaOut, summary="删除商品")
def delete_goods(request, goods_id: str):
    """删除商品"""
    instance = delete(goods_id, Goods)
    return instance


@router.put("/goods/{goods_id}", response=GoodsSchemaOut, summary="更新商品")
@transaction.atomic
def update_goods(request, goods_id: str, data: GoodsSchemaIn):
    """更新商品信息"""
    # 获取更新前的商品信息，用于对比
    old_goods = get_object_or_404(Goods, id=goods_id)
    old_enable_batch_control = old_goods.enable_batch_control

    # 更新商品
    goods = update(request, goods_id, data, Goods)
    # 允许清空默认供应商（通用 update 会丢掉 None）
    raw = data.dict(exclude_unset=True)
    clear_fields = []
    for key in ("default_supplier_id", "input_tax_id", "output_tax_id"):
        if key in raw:
            setattr(goods, key, raw.get(key) or None)
            clear_fields.append(key)
    if clear_fields:
        goods.save(update_fields=[*clear_fields, "sys_update_datetime"])
    # 供给类型变更时同步标志；仅改 can_* 时反推 supply_type
    if 'supply_type' in raw and raw.get('supply_type'):
        goods.supply_type = raw['supply_type']
        goods.sync_flags_from_supply_type()
        goods.save(
            update_fields=[
                'supply_type',
                'can_produce',
                'can_purchase',
                'sys_update_datetime',
            ]
        )
    elif 'can_produce' in raw or 'can_purchase' in raw:
        if goods.can_produce:
            goods.supply_type = Goods.SupplyType.MAKE
        elif goods.can_purchase:
            goods.supply_type = Goods.SupplyType.BUY
        else:
            goods.supply_type = Goods.SupplyType.PHANTOM
        goods.save(update_fields=['supply_type', 'sys_update_datetime'])

    # 检查批次控制状态是否改变
    if data.enable_batch_control is not None:
        new_enable_batch_control = data.enable_batch_control
        
        if new_enable_batch_control != old_enable_batch_control:
            if new_enable_batch_control:
                # 开启批次控制：为现有有库存的记录创建默认批次
                batch_number = 'B' + date.today().strftime('%Y%m%d')
                batch_list = []
                
                # 查找所有有库存的记录
                inventories = Inventory.objects.filter(goods=goods, has_stock=True)
                
                for inventory in inventories:
                    # 计算过期时间
                    expiration_date = None
                    if goods.shelf_life_days:
                        today = date.today()
                        expiration_date = today + timedelta(days=goods.shelf_life_days)

                    batch_list.append(Batch(
                        number=batch_number,
                        inventory=inventory,
                        warehouse=inventory.warehouse,
                        goods=goods,
                        initial_quantity=inventory.total_quantity, # 假设当前库存就是初始库存
                        total_quantity=inventory.total_quantity,
                        remain_quantity=inventory.total_quantity,
                        shelf_life_days=goods.shelf_life_days,
                        warning_days=goods.shelf_life_warning_days or 0,
                        expiration_date=expiration_date,
                        has_stock=True,
                        production_date=date.today() # 默认为今天
                    ))
                
                if batch_list:
                    Batch.objects.bulk_create(batch_list)
            else:
                # 关闭批次控制：删除该商品的所有批次
                Batch.objects.filter(goods=goods).delete()

    return goods


@router.get("/goods", response=List[GoodsSchemaOut], summary="获取商品列表")
@paginate(MyPagination)
def list_goods(request, filters: GoodsFilters = Query(...)):
    """
    获取商品列表 (分页)
    查询参数:
    - number: 编号 (可选，模糊查询)
    - name: 名称 (可选，模糊查询)
    - barcode: 条码 (可选，模糊查询)
    - category_id: 商品分类ID (可选)
    - unit_id: 商品单位ID (可选)
    - is_active: 激活状态 (可选)
    """
    query_set = Goods.objects.all().select_related(
        'category', 'brand', 'unit', 'input_tax', 'output_tax',
    ).prefetch_related(
        "inventories",
        "goods_images",
    )

    if filters.category_id:
        query_set = query_set.filter(category_id=filters.category_id)
    if filters.unit_id:
        query_set = query_set.filter(unit_id=filters.unit_id)
    if filters.is_active is not None:
        query_set = query_set.filter(is_active=filters.is_active)
    if filters.can_sale is not None:
        query_set = query_set.filter(can_sale=filters.can_sale)
    if filters.can_purchase is not None:
        query_set = query_set.filter(can_purchase=filters.can_purchase)
    if filters.can_produce is not None:
        query_set = query_set.filter(can_produce=filters.can_produce)
    if filters.barcode:
        query_set = query_set.filter(barcode__contains=filters.barcode)

    number = (filters.number or '').strip()
    name = (filters.name or '').strip()
    if number and name:
        if number == name:
            query_set = query_set.filter(
                Q(number__contains=number) | Q(name__contains=name)
            )
        else:
            query_set = query_set.filter(
                number__contains=number,
                name__contains=name,
            )
    elif number:
        query_set = query_set.filter(number__contains=number)
    elif name:
        query_set = query_set.filter(name__contains=name)

    return query_set


@router.get("/goods/{goods_id}", response=GoodsSchemaDetail, summary="获取商品详情")
def get_goods(request, goods_id: str):
    """获取单个商品的详细信息（包含库存信息）"""
    goods = get_object_or_404(
        Goods.objects.select_related(
            'category', 'brand', 'unit', 'input_tax', 'output_tax',
        ).prefetch_related('inventories__warehouse'),
        id=goods_id
    )
    return goods


@router.get("/goods-all", response=List[GoodsSchemaOut], summary="获取所有商品")
def list_all_goods(
    request,
    can_sale: bool = None,
    can_purchase: bool = None,
    can_produce: bool = None,
    goods_type: str = None,
):
    """获取所有激活的商品（不分页，用于选择器；可按可销售/可采购/可生产/类型过滤）"""
    qs = Goods.objects.filter(is_active=True).select_related(
        'category', 'brand', 'unit', 'input_tax', 'output_tax',
    )
    if can_sale is not None:
        qs = qs.filter(can_sale=can_sale)
    if can_purchase is not None:
        qs = qs.filter(can_purchase=can_purchase)
    if can_produce is not None:
        qs = qs.filter(can_produce=can_produce)
    if goods_type:
        qs = qs.filter(goods_type=goods_type)
    return qs


@router.get("/goods/inventory-summary", response=List[GoodsInventorySchema], summary="获取商品库存汇总")
def get_goods_inventory_summary(request):
    """
    获取所有商品的库存汇总
    返回每个商品在各仓库的库存情况
    """
    goods_list = Goods.objects.filter(is_active=True).prefetch_related(
        'inventories__warehouse'
    )

    result = []
    for goods in goods_list:
        warehouses = []
        total_quantity = 0
        for inv in goods.inventories.all():
            warehouses.append({
                'warehouse_id': str(inv.warehouse_id),
                'warehouse_name': inv.warehouse.name,
                'quantity': inv.total_quantity,
            })
            total_quantity += inv.total_quantity

        result.append(GoodsInventorySchema(
            goods_id=str(goods.id),
            goods_number=goods.number,
            goods_name=goods.name,
            total_quantity=total_quantity,
            warehouses=warehouses,
        ))

    return result


# ==================== 商品图片 API ====================

@router.post("/goods-image", response=GoodsImageSchemaOut, summary="上传商品图片")
def create_goods_image(
    request, 
    goods_id: str = Form(...), 
    name: str = Form(None),
    file: UploadedFile = File(...)
):
    """
    上传商品图片并关联到文件存储系统
    """
    import mimetypes
    import os
    from core.file_manager.file_manager_model import FileManager
    from core.file_manager.storage_backends import get_storage_backend

    if not name:
        name = file.name
        
    # 获取存储后端
    storage = get_storage_backend()

    # 计算文件信息
    file_ext = os.path.splitext(file.name)[1].lower()
    mime_type = mimetypes.guess_type(file.name)[0] or 'application/octet-stream'

    # 保存文件到存储后端
    storage_path, url = storage.save(file, file.name, 'goods_images/')

    # 计算MD5
    md5 = storage.calculate_md5(file)

    # 创建文件管理记录
    file_obj = FileManager.objects.create(
        name=name,
        type='file',
        path=f'goods_images/{name}',
        size=file.size,
        file_ext=file_ext,
        mime_type=mime_type,
        storage_type=storage.__class__.__name__.replace('StorageBackend', '').lower(),
        storage_path=storage_path,
        url=url,
        md5=md5,
        is_public=True,
        sys_creator=request.auth
    )

    # 创建商品图片记录并关联文件ID；首张自动设为主图
    has_main = GoodsImage.objects.filter(goods_id=goods_id, is_main=True).exists()
    instance = GoodsImage.objects.create(
        goods_id=goods_id,
        name=name,
        file=str(file_obj.id),
        is_main=not has_main,
        sys_creator=request.auth
    )
    return instance


@router.post("/goods-image/{image_id}/set-main", response=GoodsImageSchemaOut, summary="设为封面图片")
def set_main_image(request, image_id: str):
    """将指定图片设为该商品的主图"""
    instance = get_object_or_404(GoodsImage, id=image_id)
    # 将该商品的其他图片设为非主图
    GoodsImage.objects.filter(goods_id=instance.goods_id).update(is_main=False)
    # 将当前图片设为主图
    instance.is_main = True
    instance.save()
    return instance


@router.delete("/goods-image/{image_id}", response=GoodsImageSchemaOut, summary="删除商品图片")
def delete_goods_image(request, image_id: str):
    """删除商品图片"""
    instance = delete(image_id, GoodsImage)
    return instance


@router.get("/goods-image", response=List[GoodsImageSchemaOut], summary="获取商品图片列表")
@paginate(MyPagination)
def list_goods_image(request, filters: GoodsImageFilters = Query(...)):
    """
    获取商品图片列表 (分页)
    查询参数:
    - goods_id: 商品ID (可选)
    - name: 文件名称 (可选，模糊查询)
    """
    query_set = retrieve(request, GoodsImage, filters)
    query_set = query_set.select_related('goods')
    return query_set


@router.get("/goods-image/by-goods/{goods_id}", response=List[GoodsImageSchemaOut], summary="获取商品的所有图片")
def list_goods_images_by_goods(request, goods_id: str):
    """获取指定商品的所有图片"""
    return GoodsImage.objects.filter(goods_id=goods_id)


# ==================== 批次 API ====================

@router.post("/batch", response=BatchSchemaOut, summary="创建批次")
def create_batch(request, data: BatchSchemaIn):
    """
    创建批次
    请求体:
    - number: 编号 (必填)
    - inventory_id: 库存ID (必填)
    - warehouse_id: 仓库ID (必填)
    - goods_id: 商品ID (必填)
    - initial_quantity: 初始库存 (可选，默认为 0)
    - total_quantity: 批次数量 (必填)
    - remain_quantity: 批次剩余数量 (必填)
    - production_date: 生产日期 (可选)
    - shelf_life_days: 保质期天数 (可选)
    - warning_days: 提前预警天数 (可选)
    - expiration_date: 过期日期 (可选)
    """
    query_set = create(request, data, Batch)
    return query_set


@router.delete("/batch/{batch_id}", response=BatchSchemaOut, summary="删除批次")
def delete_batch(request, batch_id: str):
    """删除批次"""
    instance = delete(batch_id, Batch)
    return instance


@router.put("/batch/{batch_id}", response=BatchSchemaOut, summary="更新批次")
def update_batch(request, batch_id: str, data: BatchSchemaIn):
    """更新批次信息"""
    instance = update(request, batch_id, data, Batch)
    return instance


@router.get("/batch", response=List[BatchSchemaOut], summary="获取批次列表")
@paginate(MyPagination)
def list_batch(request, filters: BatchFilters = Query(...)):
    """
    获取批次列表 (分页)
    查询参数:
    - number: 编号 (可选，模糊查询)
    - warehouse_id: 仓库ID (可选)
    - goods_id: 商品ID (可选)
    - is_expired: 是否已过期 (可选)
    - is_warning: 是否即将过期 (可选)
    """
    query_set = retrieve(request, Batch, filters)
    query_set = query_set.select_related('warehouse', 'goods', 'inventory')

    # 动态过滤过期和预警状态
    if filters.is_expired is not None:
        if filters.is_expired:
            query_set = query_set.filter(expiration_date__lt=date.today())
        else:
            query_set = query_set.filter(Q(expiration_date__gte=date.today()) | Q(expiration_date__isnull=True))

    if filters.is_warning is not None:
        warning_ids = [batch.id for batch in query_set if batch.is_warning()]
        if filters.is_warning:
            query_set = query_set.filter(id__in=warning_ids)
        else:
            query_set = query_set.exclude(id__in=warning_ids)

    return query_set


@router.get("/batch/{batch_id}", response=BatchSchemaOut, summary="获取批次详情")
def get_batch(request, batch_id: str):
    """获取单个批次的详细信息"""
    batch = get_object_or_404(
        Batch.objects.select_related('warehouse', 'goods', 'inventory'),
        id=batch_id
    )
    return batch


@router.get("/batch/list", response=List[BatchSchemaOut], summary="获取批次列表")
def list_batch_simple(request, number: str = None, goods_id: str = None, warehouse_id: str = None, is_expired: bool = None, is_warning: bool = None):
    """
    获取批次列表（简化版）
    查询参数:
    - number: 批次号 (可选，模糊查询)
    - goods_id: 商品ID (可选)
    - warehouse_id: 仓库ID (可选)
    - is_expired: 是否已过期 (可选)
    - is_warning: 是否即将过期 (可选)
    """
    query_set = Batch.objects.select_related('warehouse', 'goods', 'inventory')
    
    if number:
        query_set = query_set.filter(number__icontains=number)
    if goods_id:
        query_set = query_set.filter(goods_id=goods_id)
    if warehouse_id:
        query_set = query_set.filter(warehouse_id=warehouse_id)
    if is_expired is not None:
        if is_expired:
            query_set = query_set.filter(expiration_date__lt=date.today())
        else:
            query_set = query_set.filter(Q(expiration_date__gte=date.today()) | Q(expiration_date__isnull=True))
    if is_warning is not None:
        warning_ids = [batch.id for batch in query_set if batch.is_warning()]
        if is_warning:
            query_set = query_set.filter(id__in=warning_ids)
        else:
            query_set = query_set.exclude(id__in=warning_ids)
    
    return list(query_set)


@router.get("/batch/expiring", response=List[BatchSchemaOut], summary="获取即将过期的批次")
def list_expiring_batches(request, days: int = Query(30, description="预警天数")):
    """
    获取即将过期的批次列表
    查询参数:
    - days: 预警天数 (可选，默认为30天)
    """
    today = date.today()
    warning_date = today + datetime.timedelta(days=days)

    batches = Batch.objects.filter(
        expiration_date__gt=today,
        expiration_date__lte=warning_date
    ).select_related('warehouse', 'goods', 'inventory')

    return batches


@router.get("/batch/expired", response=List[BatchSchemaOut], summary="获取已过期的批次")
def list_expired_batches(request):
    """获取已过期的批次列表"""
    batches = Batch.objects.filter(
        expiration_date__lt=date.today()
    ).select_related('warehouse', 'goods', 'inventory')

    return batches


# ==================== 库存 API ====================

@router.post("/inventory", response=InventorySchemaOut, summary="创建库存记录")
def create_inventory(request, data: InventorySchemaIn):
    """
    创建库存记录（含期初数量时写入期初流水）
    请求体:
    - warehouse_id: 仓库ID (必填)
    - goods_id: 商品ID (必填)
    - initial_quantity: 初始库存 (可选，默认为 0)
    - total_quantity: 库存总数 (必填)
    """
    existing = Inventory.objects.filter(
        warehouse_id=data.warehouse_id,
        goods_id=data.goods_id
    ).first()

    if existing:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "该仓库中该商品的库存记录已存在")

    opening_qty = float(data.total_quantity or 0)
    if opening_qty > 0:
        from core.erp.opening_service import assert_opening_unlocked
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_INVENTORY, '创建期初库存')

    with transaction.atomic():
        opening_qty = float(data.total_quantity or 0)
        initial_qty = float(data.initial_quantity if data.initial_quantity is not None else opening_qty)

        inventory = Inventory(
            warehouse_id=data.warehouse_id,
            goods_id=data.goods_id,
            initial_quantity=initial_qty if initial_qty > 0 else opening_qty,
            total_quantity=0,
            has_stock=False,
        )
        inventory.sys_creator = request.auth
        inventory.save()

        if opening_qty > 0:
            goods = get_object_or_404(Goods, id=data.goods_id)
            batch = None
            if goods.enable_batch_control:
                batch = StockFlowService.ensure_in_batch(
                    warehouse_id=str(data.warehouse_id),
                    goods=goods,
                    inventory=inventory,
                    quantity=opening_qty,
                    order_number=f"OPEN{datetime.now().strftime('%Y%m%d%H%M%S')}",
                    production_date=date.today(),
                    batch_number=None,
                )

            unit_price = Decimal(str(getattr(goods, 'purchase_price', 0) or 0))
            apply_inbound_cost(
                inventory=inventory,
                inbound_qty=opening_qty,
                unit_price=unit_price,
                qty_before=0,
                batch=batch,
                batch_qty_before=0,
            )

            # 先写流水（当前库存为 0），再回写库存数量
            StockFlowService.create_flow(
                warehouse_id=str(data.warehouse_id),
                goods_id=str(data.goods_id),
                business_type='opening_in',
                order_type='opening',
                order_id=str(inventory.id),
                order_number=f"OPEN{datetime.now().strftime('%Y%m%d%H%M%S')}",
                change_quantity=opening_qty,
                price=unit_price,
                batch_id=str(batch.id) if batch else None,
                remark='期初建账',
            )
            inventory.total_quantity = opening_qty
            inventory.has_stock = opening_qty > 0
            if not inventory.initial_quantity:
                inventory.initial_quantity = opening_qty
            inventory.save(update_fields=['total_quantity', 'has_stock', 'initial_quantity', 'unit_cost', 'sys_update_datetime'])

    return inventory


@router.get("/inventory", response=List[InventorySchemaOut], summary="获取库存列表")
@paginate(MyPagination)
def list_inventory(request, filters: InventoryFilters = Query(...)):
    """
    获取库存列表 (分页)
    查询参数:
    - warehouse_id: 仓库ID (可选)
    - goods_id: 商品ID (可选)
    - has_stock: 库存状态 (可选)
    """
    query_set = (
        retrieve(request, Inventory, filters)
        .select_related("warehouse", "goods", "goods__category")
        .annotate(batch_count=Count("batchs", distinct=True))
    )
    return query_set


@router.get("/inventory/summary", response=List[InventorySummarySchema], summary="获取库存汇总")
def get_inventory_summary(request):
    """
    获取各仓库的库存汇总统计
    返回每个仓库的商品总数、库存总量等
    """
    from core.erp.base_model import Warehouse

    warehouses = list(Warehouse.objects.filter(is_active=True).values("id", "name"))
    if not warehouses:
        return []

    warehouse_name_map = {str(w["id"]): w["name"] for w in warehouses}
    inventories = Inventory.objects.filter(
        warehouse_id__in=[w["id"] for w in warehouses]
    ).values("warehouse_id", "total_quantity", "unit_cost")

    stats: dict[str, dict] = {
        str(w["id"]): {"total_goods": 0, "total_quantity": 0.0, "total_value": Decimal("0.00")}
        for w in warehouses
    }
    for row in inventories:
        wid = str(row["warehouse_id"])
        bucket = stats.get(wid)
        if not bucket:
            continue
        qty = float(row["total_quantity"] or 0)
        cost = Decimal(str(row["unit_cost"] or 0))
        bucket["total_goods"] += 1
        bucket["total_quantity"] += qty
        bucket["total_value"] += Decimal(str(qty)) * cost

    summary: List[InventorySummarySchema] = []
    for wid, wname in warehouse_name_map.items():
        row = stats.get(wid) or {"total_goods": 0, "total_quantity": 0.0, "total_value": Decimal("0.00")}
        summary.append(
            InventorySummarySchema(
                warehouse_id=wid,
                warehouse_name=wname,
                total_goods=int(row["total_goods"]),
                total_quantity=float(row["total_quantity"]),
                total_value=Decimal(str(row["total_value"])).quantize(Decimal("0.01")),
            )
        )

    return summary


@router.get("/inventory/warning", response=List[InventorySchemaOut], summary="获取库存预警")
def list_inventory_warning(request):
    """
    获取库存预警列表
    包括库存下限预警和库存上限预警
    """
    inventories = Inventory.objects.select_related('warehouse', 'goods', 'goods__category').filter(
        goods__enable_inventory_warning=True
    ).filter(
        Q(total_quantity__lt=F('goods__inventory_lower_limit')) |
        Q(total_quantity__gt=F('goods__inventory_upper_limit'))
    )

    return inventories


@router.get("/inventory/warehouse/{warehouse_id}", response=List[InventorySchemaOut], summary="获取仓库库存")
def list_warehouse_inventory(request, warehouse_id: str):
    """获取指定仓库的所有库存"""
    inventories = Inventory.objects.filter(
        warehouse_id=warehouse_id
    ).select_related('warehouse', 'goods', 'goods__category')
    return inventories


@router.get("/inventory/goods/{goods_id}", response=List[InventorySchemaOut], summary="获取商品在各仓库的库存")
def list_goods_inventory_in_warehouses(request, goods_id: str):
    """获取指定商品在各仓库的库存情况"""
    inventories = Inventory.objects.filter(
        goods_id=goods_id
    ).select_related('warehouse', 'goods', 'goods__category')
    return inventories


@router.post("/inventory/adjust", summary="库存调整")
def adjust_inventory(request, data: InventoryAdjustSchema):
    """
    手动调整库存并记录流水。
    quantity > 0 为入库，< 0 为出库；is_opening=true 时记为期初入库（仅允许正数）。
    """
    quantity = float(data.quantity)
    if data.is_opening and quantity <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "期初调整数量必须大于 0")
    if data.is_opening:
        from core.erp.opening_service import assert_opening_unlocked
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_INVENTORY, '期初库存调整')

    with transaction.atomic():
        goods = get_object_or_404(Goods, id=data.goods_id)
        inventory, _ = Inventory.objects.select_for_update().get_or_create(
            warehouse_id=data.warehouse_id,
            goods_id=data.goods_id,
            defaults={'total_quantity': 0, 'initial_quantity': 0, 'has_stock': False},
        )

        before_qty = float(inventory.total_quantity or 0)
        new_quantity = before_qty + quantity
        if new_quantity < 0:
            raise_business_error(ErrorCode.ERP_STOCK_INSUFFICIENT, "库存不足，调整后不能为负数")

        order_id = str(uuid.uuid4())
        order_number = f"{'OPEN' if data.is_opening else 'ADJ'}{datetime.now().strftime('%Y%m%d%H%M%S')}"
        remark = data.remark or ('期初调整' if data.is_opening else '手工库存调整')

        if quantity > 0:
            batch = None
            if goods.enable_batch_control:
                batch = StockFlowService.ensure_in_batch(
                    warehouse_id=str(data.warehouse_id),
                    goods=goods,
                    inventory=inventory,
                    quantity=quantity,
                    order_number=order_number,
                    production_date=data.production_date or date.today(),
                    batch_number=data.batch_number,
                    supplier_batch_no=data.supplier_batch_no,
                    expiration_date=data.expiration_date,
                    batch_id=data.batch_id,
                )
                # ensure_in_batch 在传入 batch_id 时不会累加数量，需手工补齐
                if batch and data.batch_id:
                    batch.total_quantity = float(batch.total_quantity or 0) + quantity
                    batch.initial_quantity = float(batch.initial_quantity or 0) + quantity
                    batch.save()

            unit_price = (
                Decimal(str(data.unit_cost))
                if data.unit_cost is not None
                else Decimal(str(getattr(goods, 'purchase_price', 0) or 0))
            )
            batch_qty_before = None
            if batch:
                batch_qty_before = max(float(batch.remain_quantity or 0) - quantity, 0.0)
            apply_inbound_cost(
                inventory=inventory,
                inbound_qty=quantity,
                unit_price=unit_price,
                qty_before=before_qty,
                batch=batch,
                batch_qty_before=batch_qty_before,
            )

            StockFlowService.create_flow(
                warehouse_id=str(data.warehouse_id),
                goods_id=str(data.goods_id),
                business_type='opening_in' if data.is_opening else 'adjust_in',
                order_type='opening' if data.is_opening else 'inventory_adjust',
                order_id=order_id,
                order_number=order_number,
                change_quantity=quantity,
                price=unit_price,
                batch_id=str(batch.id) if batch else None,
                remark=remark,
            )
        else:
            out_qty = abs(quantity)
            if goods.enable_batch_control:
                try:
                    allocations = StockFlowService.ensure_out_batches(
                        warehouse_id=str(data.warehouse_id),
                        goods=goods,
                        quantity=out_qty,
                        batch_id=data.batch_id,
                    )
                except ValueError as exc:
                    if str(exc) == "NO_BATCH_WITH_ENOUGH_STOCK":
                        raise_business_error(
                            ErrorCode.ERP_BATCH_NOT_ENOUGH,
                            f"商品 {goods.name} 未找到库存足够的批次，请指定批次或拆分调整数量",
                        )
                    raise

                for batch, allocated_quantity in allocations:
                    allocated = float(allocated_quantity)
                    batch.quantity_out += allocated
                    if batch.total_quantity - batch.quantity_out < 0:
                        raise_business_error(
                            ErrorCode.ERP_BATCH_STOCK_INSUFFICIENT,
                            f"批次 {batch.number} 库存不足",
                        )
                    batch.save()
                    unit_cost = get_outbound_unit_cost(inventory, batch)
                    StockFlowService.create_flow(
                        warehouse_id=str(data.warehouse_id),
                        goods_id=str(data.goods_id),
                        business_type='adjust_out',
                        order_type='inventory_adjust',
                        order_id=order_id,
                        order_number=order_number,
                        change_quantity=-allocated,
                        price=unit_cost,
                        batch_id=str(batch.id),
                        remark=remark,
                    )
            else:
                unit_cost = get_outbound_unit_cost(inventory)
                StockFlowService.create_flow(
                    warehouse_id=str(data.warehouse_id),
                    goods_id=str(data.goods_id),
                    business_type='adjust_out',
                    order_type='inventory_adjust',
                    order_id=order_id,
                    order_number=order_number,
                    change_quantity=-out_qty,
                    price=unit_cost,
                    batch_id=None,
                    remark=remark,
                )

        inventory.total_quantity = new_quantity
        if data.is_opening:
            inventory.initial_quantity = float(inventory.initial_quantity or 0) + quantity
        inventory.has_stock = new_quantity > 0
        inventory.save(update_fields=['total_quantity', 'has_stock', 'initial_quantity', 'unit_cost', 'sys_update_datetime'])

    return response_success("库存调整成功", data={
        "inventory_id": str(inventory.id),
        "before_quantity": before_qty,
        "change_quantity": quantity,
        "after_quantity": new_quantity,
    })


@router.get("/inventory/{inventory_id}", response=InventorySchemaOut, summary="获取库存详情")
def get_inventory(request, inventory_id: str):
    """获取单个库存记录的详细信息"""
    inventory = get_object_or_404(
        Inventory.objects.select_related('warehouse', 'goods', 'goods__category'),
        id=inventory_id
    )
    return inventory


@router.put("/inventory/{inventory_id}", response=InventorySchemaOut, summary="更新库存记录")
def update_inventory(request, inventory_id: str, data: InventorySchemaIn):
    """更新库存记录信息（数量变更请使用库存调整接口）"""
    inventory = get_object_or_404(Inventory, id=inventory_id)
    if data.total_quantity is not None and float(data.total_quantity) != float(inventory.total_quantity or 0):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            "库存数量不可直接修改，请使用库存调整或期初调整",
        )
    instance = update(request, inventory_id, data, Inventory)
    return instance


@router.delete("/inventory/{inventory_id}", response=InventorySchemaOut, summary="删除库存记录")
def delete_inventory(request, inventory_id: str):
    """删除库存记录"""
    instance = delete(inventory_id, Inventory)
    return instance


# ==================== 预警检查 API ====================

@router.get("/warnings/check", response=dict, summary="检查所有预警")
def check_warnings(request):
    """
    检查所有类型的预警
    返回库存上下限预警、临期预警、呆滞库存预警等
    """
    from datetime import date, timedelta
    from django.db.models import F, Q
    
    # 1. 库存预警 (下限 OR 上限)
    inventory_warnings = []
    inventory_qs = Inventory.objects.select_related('warehouse', 'goods', 'goods__category').filter(
        goods__enable_inventory_warning=True
    ).filter(
        Q(total_quantity__lt=F('goods__inventory_lower_limit')) | 
        Q(total_quantity__gt=F('goods__inventory_upper_limit'))
    )
    for inv in inventory_qs:
        if inv.goods.inventory_lower_limit and inv.total_quantity < inv.goods.inventory_lower_limit:
            inventory_warnings.append({
                'type': 'inventory_lower',
                'goods': {
                    'id': str(inv.goods.id),
                    'name': inv.goods.name,
                    'number': inv.goods.number,
                },
                'current_value': inv.total_quantity,
                'threshold': inv.goods.inventory_lower_limit,
                'message': f"{inv.goods.name} 库存低于下限 ({inv.total_quantity} < {inv.goods.inventory_lower_limit})",
            })
        elif inv.goods.inventory_upper_limit and inv.total_quantity > inv.goods.inventory_upper_limit:
            inventory_warnings.append({
                'type': 'inventory_upper',
                'goods': {
                    'id': str(inv.goods.id),
                    'name': inv.goods.name,
                    'number': inv.goods.number,
                },
                'current_value': inv.total_quantity,
                'threshold': inv.goods.inventory_upper_limit,
                'message': f"{inv.goods.name} 库存超出上限 ({inv.total_quantity} > {inv.goods.inventory_upper_limit})",
            })
    
    # 2. 临期预警
    expiration_warnings = []
    today = date.today()
    expiring_qs = Batch.objects.select_related('warehouse', 'goods', 'inventory').filter(
        expiration_date__gt=today,
        expiration_date__lte=today + timedelta(days=30)  # 30天内到期
    )
    for batch in expiring_qs:
        days_left = (batch.expiration_date - today).days
        expiration_warnings.append({
            'type': 'expiration',
            'batch': {
                'id': str(batch.id),
                'number': batch.number,
                'supplier_batch_no': batch.supplier_batch_no,
            },
            'goods_name': batch.goods.name,
            'days_until_expire': days_left,
            'remain_quantity': batch.remain_quantity,
            'message': f"{batch.goods.name} 批次 {batch.number} 将于 {days_left} 天后过期，剩余数量: {batch.remain_quantity}",
        })
    
    # 3. 呆滞库存预警
    stale_inventory_warnings = []
    stale_qs = Batch.objects.select_related('warehouse', 'goods', 'inventory').filter(
        remain_quantity__gt=0
    )
    for batch in stale_qs:
        if batch.is_stale_inventory(stale_days=90):  # 90天以上未流转
            days_since_creation = (date.today() - batch.create_time.date()).days
            stale_inventory_warnings.append({
                'type': 'stale_inventory',
                'batch': {
                    'id': str(batch.id),
                    'number': batch.number,
                    'supplier_batch_no': batch.supplier_batch_no,
                },
                'goods_name': batch.goods.name,
                'days_in_stock': days_since_creation,
                'remain_quantity': batch.remain_quantity,
                'message': f"{batch.goods.name} 批次 {batch.number} 已呆滞 {days_since_creation} 天，剩余数量: {batch.remain_quantity}",
            })
    
    # 4. 总预警数
    total_warnings = len(inventory_warnings) + len(expiration_warnings) + len(stale_inventory_warnings)
    
    return {
        'inventory_warnings': inventory_warnings,
        'expiration_warnings': expiration_warnings,
        'stale_inventory_warnings': stale_inventory_warnings,
        'total_warnings': total_warnings
    }
