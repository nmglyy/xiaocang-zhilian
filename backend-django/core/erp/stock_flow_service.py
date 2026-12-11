#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: stock_flow_service.py
@Desc: ERP库存流水跟踪服务
"""
"""
ERP库存流水跟踪服务
"""
import logging
from datetime import datetime, date, timedelta
from decimal import Decimal
from typing import Optional, List, Tuple

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.db.models import F

from core.erp.stock_flow_model import StockFlow, StockFlowSummary
from core.erp.goods_model import Inventory, Batch, Goods

logger = logging.getLogger(__name__)


def _allow_negative_location() -> bool:
    """S122/审计#01：库位负数豁免开关（erp_stock.allow_negative_location，默认关）。"""
    from core.system_config.system_config_service import SystemConfigService

    return (SystemConfigService.get_value('erp_stock', 'allow_negative_location', 'false')
            .lower() in ('1', 'true', 'yes', 'on'))


def _upsert_location_qty(warehouse_id, goods_id, location_id, change_qty: Decimal):
    """S122/审计#01：库位账升级准权威——出库致库位负数默认拦截。

    按 仓库+商品+库位 聚合库位存量；负数仅在豁免开关开启时放行
    （erp_stock.allow_negative_location，后台可开）。
    """
    from core.erp.wms_model import StockLocationQty
    from common.business_exceptions import raise_business_error
    from common.error_codes import ErrorCode

    with transaction.atomic():
        row, created = StockLocationQty.objects.select_for_update().get_or_create(
            warehouse_id=warehouse_id,
            goods_id=goods_id,
            location_id=location_id,
            defaults={'quantity': change_qty},
        )
        if created:
            new_qty = change_qty
        else:
            new_qty = (row.quantity or Decimal('0')) + change_qty
            StockLocationQty.objects.filter(pk=row.pk).update(quantity=new_qty)
        if new_qty < 0 and not _allow_negative_location():
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '库位库存不足：该库位出库后将为负数，请检查拣货库位或先做调拨/盘点补足',
                data={
                    'warehouse_id': str(warehouse_id),
                    'goods_id': str(goods_id),
                    'location_id': str(location_id),
                    'location_quantity': str(row.quantity if not created else change_qty),
                    'change_quantity': str(change_qty),
                    'after_quantity': str(new_qty),
                },
            )


class BatchAllocationService:
    """批次分配服务：出库默认 FEFO（EXP），亦可 FIFO/LIFO。"""
    
    @staticmethod
    def fifo_allocate_batch(goods_id, quantity, warehouse_id=None):
        """
        FIFO先进先出分配批次
        返回：[(batch_id, allocate_quantity), ...]
        """
        from core.erp.goods_model import Batch
        
        # 获取符合条件的批次，按生产日期升序排列
        queryset = Batch.objects.filter(
            goods_id=goods_id,
            remain_quantity__gt=0
        ).order_by('production_date', 'sys_create_datetime')
        
        if warehouse_id:
            queryset = queryset.filter(warehouse_id=warehouse_id)
            
        result = []
        from decimal import Decimal
        remaining = Decimal(str(quantity))
        
        for batch in queryset:
            available = Decimal(str(batch.remain_quantity))
            allocate = min(remaining, available)
            if allocate > 0:
                result.append((batch.id, allocate))
                remaining -= allocate
            
            if remaining <= 0:
                break
                
        return result

    @staticmethod
    def allocate_batch_for_outbound(goods_id, quantity, allocation_method='EXP', warehouse_id=None):
        """
        根据分配方法分配批次。
        allocation_method: 'EXP'(FEFO，默认), 'FIFO', 'LIFO'
        """
        if allocation_method == 'FIFO':
            return BatchAllocationService.fifo_allocate_batch(goods_id, quantity, warehouse_id)
        elif allocation_method == 'LIFO':
            return BatchAllocationService.lifo_allocate_batch(goods_id, quantity, warehouse_id)
        elif allocation_method == 'EXP':
            return BatchAllocationService.exp_first_allocate_batch(goods_id, quantity, warehouse_id)
        else:
            return BatchAllocationService.exp_first_allocate_batch(goods_id, quantity, warehouse_id)

    @staticmethod
    def lifo_allocate_batch(goods_id, quantity, warehouse_id=None):
        """LIFO后进先出分配批次"""
        from core.erp.goods_model import Batch
        from decimal import Decimal
        
        queryset = Batch.objects.filter(
            goods_id=goods_id,
            remain_quantity__gt=0
        ).order_by('-production_date', '-sys_create_datetime')
        
        if warehouse_id:
            queryset = queryset.filter(warehouse_id=warehouse_id)
            
        result = []
        remaining = Decimal(str(quantity))
        
        for batch in queryset:
            available = Decimal(str(batch.remain_quantity))
            allocate = min(remaining, available)
            if allocate > 0:
                result.append((batch.id, allocate))
                remaining -= allocate
            
            if remaining <= 0:
                break
                
        return result

    @staticmethod
    def exp_first_allocate_batch(goods_id, quantity, warehouse_id=None):
        """FEFO：最早到期优先；无有效期批次排最后，仍可参与分配。"""
        from core.erp.goods_model import Batch
        from decimal import Decimal

        queryset = Batch.objects.filter(
            goods_id=goods_id,
            remain_quantity__gt=0,
            has_stock=True,
        ).order_by(
            F("expiration_date").asc(nulls_last=True),
            F("production_date").asc(nulls_last=True),
            "sys_create_datetime",
        )

        if warehouse_id:
            queryset = queryset.filter(warehouse_id=warehouse_id)

        result = []
        remaining = Decimal(str(quantity))

        for batch in queryset:
            available = Decimal(str(batch.remain_quantity))
            allocate = min(remaining, available)
            if allocate > 0:
                result.append((batch.id, allocate))
                remaining -= allocate

            if remaining <= 0:
                break

        return result

    @staticmethod
    def check_inventory_warnings():
        """检查库存预警"""
        from core.erp.goods_model import Goods
        from core.erp.goods_model import Batch
        from core.erp.base_model import Warehouse
        
        warnings = []
        
        # 检查库存上下限预警
        goods_with_limits = Goods.objects.filter(
            Q(inventory_upper_limit__isnull=False) | Q(inventory_lower_limit__isnull=False)
        )
        
        for good in goods_with_limits:
            # 计算当前库存总量
            total_stock = Batch.objects.filter(
                goods_id=good.id,
                remain_quantity__gt=0
            ).aggregate(total=Sum('remain_quantity'))['total'] or Decimal('0')
            
            # 检查上限预警
            if (good.inventory_upper_limit and 
                total_stock > good.inventory_upper_limit):
                warnings.append({
                    'type': 'inventory_upper',
                    'goods': good,
                    'current_value': total_stock,
                    'threshold': good.inventory_upper_limit,
                    'message': f'商品 {good.name} 库存 {total_stock} 超过上限 {good.inventory_upper_limit}'
                })
            
            # 检查下限预警
            if (good.inventory_lower_limit and 
                total_stock < good.inventory_lower_limit):
                warnings.append({
                    'type': 'inventory_lower',
                    'goods': good,
                    'current_value': total_stock,
                    'threshold': good.inventory_lower_limit,
                    'message': f'商品 {good.name} 库存 {total_stock} 低于下限 {good.inventory_lower_limit}'
                })
        
        return warnings

    @staticmethod
    def check_expiration_warnings():
        """检查临期预警"""
        from core.erp.goods_model import Batch
        from datetime import date
        
        today = date.today()
        warnings = []
        
        # 获取所有即将过期的批次
        expiring_batches = Batch.objects.filter(
            expiration_date__gte=today,
            remain_quantity__gt=0
        )
        
        for batch in expiring_batches:
            if batch.is_warning():  # 使用模型中的is_warning方法
                warnings.append({
                    'type': 'expiring',
                    'batch': batch,
                    'goods_name': batch.goods.name,
                    'days_until_expire': (batch.expiration_date - today).days,
                    'remain_quantity': batch.remain_quantity,
                    'message': f'批次 {batch.number} ({batch.goods.name}) 还有 {(batch.expiration_date - today).days} 天到期，剩余数量 {batch.remain_quantity}'
                })
        
        return warnings

    @staticmethod
    def check_stale_inventory():
        """检查呆滞库存"""
        from core.erp.goods_model import Batch
        from django.db.models import Max
        from django.db.models.functions import Coalesce
        from datetime import date
        
        warnings = []
        
        # 获取所有呆滞库存批次
        stale_batches = Batch.objects.filter(remain_quantity__gt=0).annotate(
            last_flow_at=Coalesce(Max('stock_flows__flow_date'), F('create_time'))
        )
        
        for batch in stale_batches:
            last_flow_at = getattr(batch, 'last_flow_at', None)
            reference_date = last_flow_at.date() if last_flow_at else (batch.create_time.date() if batch.create_time else date.today())
            days_since_last_flow = (date.today() - reference_date).days
            if days_since_last_flow >= 90 and batch.remain_quantity > 0:
                
                warnings.append({
                    'type': 'stale_inventory',
                    'batch': batch,
                    'goods_name': batch.goods.name,
                    'days_in_stock': days_since_last_flow,
                    'remain_quantity': batch.remain_quantity,
                    'message': f'批次 {batch.number} ({batch.goods.name}) 已呆滞 {days_since_last_flow} 天，剩余数量 {batch.remain_quantity}'
                })
        
        return warnings


from django.db.models import Q, Sum

class StockFlowService:
    """库存流水服务"""

    @staticmethod
    def _calc_expiration_dates(goods: Goods, production_date: Optional[date]) -> tuple[Optional[date], Optional[date]]:
        if not production_date or not goods.shelf_life_days:
            return None, None
        expiration_date = production_date + timedelta(days=int(goods.shelf_life_days))
        warning_anchor = None
        if goods.shelf_life_warning_days:
            warning_anchor = expiration_date - timedelta(days=int(goods.shelf_life_warning_days))
        return warning_anchor, expiration_date

    @staticmethod
    def ensure_in_batch(
        *,
        warehouse_id: str,
        goods: Goods,
        inventory: Inventory,
        quantity: float,
        order_number: str,
        production_date: Optional[date],
        batch_number: Optional[str] = None,
        supplier_batch_no: Optional[str] = None,
        expiration_date: Optional[date] = None,
        batch_id: Optional[str] = None,
    ) -> Optional[Batch]:
        """
        入库侧：若商品启用批次管理且未传 batch_id，则自动创建/复用批次。
        默认批次号使用单据号（同一单据+同一商品在同仓库下唯一）。
        """
        if not goods.enable_batch_control:
            return None
        if batch_id:
            return get_object_or_404(Batch, id=batch_id)

        warning_anchor, auto_expiration_date = StockFlowService._calc_expiration_dates(goods, production_date)
        resolved_expiration_date = expiration_date or auto_expiration_date
        resolved_warning_days = goods.shelf_life_warning_days or 0
        if resolved_expiration_date and goods.shelf_life_warning_days and warning_anchor is None:
            warning_anchor = resolved_expiration_date - timedelta(days=int(goods.shelf_life_warning_days))

        batch, _ = Batch.objects.get_or_create(
            number=batch_number or order_number,
            warehouse_id=warehouse_id,
            goods_id=goods.id,
            defaults={
                "inventory": inventory,
                "initial_quantity": 0,
                "total_quantity": 0,
                "remain_quantity": 0,
                "has_stock": False,
                "production_date": production_date,
                "supplier_batch_no": supplier_batch_no,
                "shelf_life_days": goods.shelf_life_days,
                "warning_days": resolved_warning_days,
                "expiration_date": resolved_expiration_date,
            },
        )

        # 若批次此前没有写生产日期（旧数据），补齐一次
        if production_date and not batch.production_date:
            batch.production_date = production_date
        if supplier_batch_no and not batch.supplier_batch_no:
            batch.supplier_batch_no = supplier_batch_no
        if resolved_expiration_date and not batch.expiration_date:
            batch.expiration_date = resolved_expiration_date
        if goods.shelf_life_days and not batch.shelf_life_days:
            batch.shelf_life_days = goods.shelf_life_days
        if resolved_warning_days and not batch.warning_days:
            batch.warning_days = resolved_warning_days

        batch.initial_quantity += quantity
        batch.total_quantity += quantity
        batch.remain_quantity += quantity
        batch.has_stock = batch.remain_quantity > 0
        batch.inventory_id = inventory.id
        batch.save()
        return batch

    @staticmethod
    def ensure_out_batch(
        *,
        warehouse_id: str,
        goods: Goods,
        quantity: float,
        batch_id: Optional[str] = None,
    ) -> Optional[Batch]:
        """
        出库侧：若商品启用批次管理且未传 batch_id，则自动选择一个“库存足够”的批次。
        优先级：最早到期（FEFO）→ 最早生产（FIFO）→ 最早创建。
        """
        if not goods.enable_batch_control:
            return None
        if batch_id:
            return get_object_or_404(Batch, id=batch_id)

        qs = (
            Batch.objects.filter(
                warehouse_id=warehouse_id,
                goods_id=goods.id,
                has_stock=True,
                remain_quantity__gt=0,
            )
            .order_by(
                F("expiration_date").asc(nulls_last=True),
                F("production_date").asc(nulls_last=True),
                "sys_create_datetime",
            )
        )

        batch = qs.filter(remain_quantity__gte=quantity).first()
        if not batch:
            raise ValueError("NO_BATCH_WITH_ENOUGH_STOCK")
        return batch

    @staticmethod
    def ensure_out_batches(
        *,
        warehouse_id: str,
        goods: Goods,
        quantity: float,
        batch_id: Optional[str] = None,
    ) -> list[tuple[Batch, Decimal]]:
        """
        出库侧：返回按 FEFO（最早到期优先）自动拆分后的批次列表。
        若手工指定 batch_id，则只返回该批次。
        """
        if not goods.enable_batch_control:
            return []

        required_quantity = Decimal(str(quantity or 0))
        if required_quantity <= 0:
            return []

        if batch_id:
            batch = get_object_or_404(Batch, id=batch_id)
            if Decimal(str(batch.remain_quantity or 0)) < required_quantity:
                raise ValueError("NO_BATCH_WITH_ENOUGH_STOCK")
            return [(batch, required_quantity)]

        allocations = BatchAllocationService.allocate_batch_for_outbound(
            goods.id,
            float(required_quantity),
            'EXP',
            warehouse_id,
        )
        allocated_total = sum((Decimal(str(item[1])) for item in allocations), Decimal('0'))
        if allocated_total < required_quantity:
            raise ValueError("NO_BATCH_WITH_ENOUGH_STOCK")

        batch_map = Batch.objects.in_bulk([batch_id for batch_id, _ in allocations])
        result: list[tuple[Batch, Decimal]] = []
        for allocated_batch_id, allocated_quantity in allocations:
            batch = batch_map.get(allocated_batch_id)
            if batch is None:
                continue
            result.append((batch, Decimal(str(allocated_quantity))))
        return result

    @staticmethod
    @transaction.atomic
    def create_flow(
        warehouse_id: str,
        goods_id: str,
        business_type: str,
        order_type: str,
        order_id: str,
        order_number: str,
        change_quantity: float,
        price: Optional[Decimal] = None,
        batch_id: Optional[str] = None,
        remark: Optional[str] = None,
        flow_date: Optional[datetime] = None,
        location_id: Optional[str] = None,
        flow_key: Optional[str] = None
    ) -> StockFlow:
        """
        创建库存流水记录

        参数:
            warehouse_id: 仓库ID
            goods_id: 商品ID
            business_type: 业务类型 (purchase_in/purchase_return/sales_out/sales_return/other_in/other_out/transfer_out/transfer_in/check_profit/check_loss)
            order_type: 单据类型
            order_id: 单据ID
            order_number: 单据编号
            change_quantity: 变动数量（正数入库，负数出库）
            price: 单价
            batch_id: 批次ID（可选）
            remark: 备注
            flow_date: 流水日期（默认当前时间）
            flow_key: 跨系统幂等键（可选；重试时命中已有流水直接回放）

        返回:
            StockFlow: 创建的流水记录
        """
        # S118：幂等回放——同一 flow_key 的重试请求直接返回已有流水，
        # 不再产生第二条（并发双插由 uniq_stock_flow_key 兜底）
        if flow_key:
            existing = StockFlow.objects.filter(flow_key=flow_key, is_deleted=False).first()
            if existing:
                logger.info(f"幂等回放库存流水: flow_key={flow_key} -> {existing.order_number}")
                return existing

        # 获取当前库存
        try:
            inventory = Inventory.objects.get(warehouse_id=warehouse_id, goods_id=goods_id)
            before_quantity = Decimal(str(inventory.total_quantity or 0))
        except Inventory.DoesNotExist:
            before_quantity = Decimal("0")

        change_qty = Decimal(str(change_quantity or 0))
        # 计算变动后数量
        after_quantity = before_quantity + change_qty

        # 计算金额
        amount = Decimal(str(price or 0)) * abs(change_qty)

        # 创建流水记录
        flow = StockFlow.objects.create(
            flow_date=flow_date or datetime.now(),
            warehouse_id=warehouse_id,
            goods_id=goods_id,
            batch_id=batch_id,
            location_id=location_id,
            business_type=business_type,
            order_type=order_type,
            order_id=order_id,
            order_number=order_number,
            before_quantity=before_quantity,
            change_quantity=change_qty,
            after_quantity=after_quantity,
            price=price,
            amount=amount,
            remark=remark,
            flow_key=flow_key
        )
        # CharField 主键 default=uuid4 时内存态可能是 UUID，统一成 str
        flow.id = str(flow.id)

        # S34：指定库位时同步库位存量（辅助维度，不阻断主流程）
        if location_id:
            _upsert_location_qty(warehouse_id, goods_id, location_id, change_qty)

        logger.info(f"创建库存流水: {order_number} - {business_type} - {change_qty}")
        return flow

    @staticmethod
    @transaction.atomic
    def reverse_flow(flow_id: str, remark: Optional[str] = None) -> StockFlow:
        """
        红冲流水记录

        参数:
            flow_id: 要红冲的流水ID
            remark: 红冲备注

        返回:
            StockFlow: 创建的红冲流水记录
        """
        # 获取原流水
        original_flow = get_object_or_404(StockFlow, id=flow_id)

        if original_flow.is_reversed:
            raise ValueError("该流水已被红冲，无法再次红冲")

        # 创建红冲流水（数量取反）
        reverse_flow = StockFlow.objects.create(
            flow_date=datetime.now(),
            warehouse_id=original_flow.warehouse_id,
            goods_id=original_flow.goods_id,
            batch_id=original_flow.batch_id,
            business_type=original_flow.business_type,
            order_type=original_flow.order_type,
            order_id=original_flow.order_id,
            order_number=f"{original_flow.order_number}-红冲",
            before_quantity=original_flow.after_quantity,
            change_quantity=-original_flow.change_quantity,  # 取反
            after_quantity=original_flow.before_quantity,   # 恢复到变动前
            price=original_flow.price,
            amount=-original_flow.amount if original_flow.amount else Decimal('0'),  # 金额取反
            reverse_flow=original_flow,
            remark=remark or f"红冲原流水: {original_flow.order_number}"
        )

        # 标记原流水为已红冲
        original_flow.is_reversed = True
        original_flow.save()

        logger.info(f"红冲库存流水: {original_flow.order_number} -> {reverse_flow.order_number}")
        return reverse_flow

    @staticmethod
    def get_stock_ledger(
        warehouse_id: str,
        goods_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> dict:
        """
        获取库存台账

        参数:
            warehouse_id: 仓库ID
            goods_id: 商品ID
            start_date: 统计开始日期
            end_date: 统计结束日期

        返回:
            dict: 库存台账数据
        """
        # 获取仓库和商品信息
        from core.erp.base_model import Warehouse
        warehouse = get_object_or_404(Warehouse, id=warehouse_id)
        goods = get_object_or_404(Goods, id=goods_id)

        # 计算期初（统计开始日期之前的累计）
        opening_flows = StockFlow.objects.filter(
            warehouse_id=warehouse_id,
            goods_id=goods_id,
            flow_date__lt=start_date,
            is_reversed=False
        )

        opening_quantity = 0
        opening_amount = Decimal('0')
        for flow in opening_flows:
            opening_quantity += flow.change_quantity
            opening_amount += flow.amount

        # 获取本期流水
        period_flows = StockFlow.objects.filter(
            warehouse_id=warehouse_id,
            goods_id=goods_id,
            flow_date__gte=start_date,
            flow_date__lte=end_date,
            is_reversed=False
        ).order_by('flow_date')

        # 统计本期入库和出库
        period_in_quantity = 0
        period_in_amount = Decimal('0')
        period_out_quantity = 0
        period_out_amount = Decimal('0')

        flow_details = []
        for flow in period_flows:
            if flow.change_quantity > 0:
                period_in_quantity += flow.change_quantity
                period_in_amount += flow.amount
            else:
                period_out_quantity += abs(flow.change_quantity)
                period_out_amount += flow.amount

            flow_details.append({
                'flow_date': flow.flow_date,
                'business_type_display': flow.get_business_type_display(),
                'order_type_display': flow.get_order_type_display(),
                'order_number': flow.order_number,
                'before_quantity': flow.before_quantity,
                'change_quantity': flow.change_quantity,
                'after_quantity': flow.after_quantity,
                'price': flow.price,
                'amount': flow.amount,
                'is_reversed': flow.is_reversed,
                'remark': flow.remark
            })

        # 计算期末
        closing_quantity = opening_quantity + period_in_quantity - period_out_quantity
        closing_amount = opening_amount + period_in_amount - period_out_amount

        # 获取商品单位
        goods_unit = None
        if goods.unit:
            goods_unit = goods.unit.name

        return {
            'warehouse_id': str(warehouse.id),
            'warehouse_name': warehouse.name,
            'goods_id': str(goods.id),
            'goods_number': goods.number,
            'goods_name': goods.name,
            'goods_barcode': goods.barcode,
            'goods_unit': goods_unit,
            'opening_quantity': opening_quantity,
            'opening_amount': opening_amount,
            'period_in_quantity': period_in_quantity,
            'period_in_amount': period_in_amount,
            'period_out_quantity': period_out_quantity,
            'period_out_amount': period_out_amount,
            'closing_quantity': closing_quantity,
            'closing_amount': closing_amount,
            'flows': flow_details
        }

    @staticmethod
    def get_goods_flow_summary(
        goods_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> dict:
        """
        获取商品库存流水汇总

        参数:
            goods_id: 商品ID
            start_date: 统计开始日期
            end_date: 统计结束日期

        返回:
            dict: 商品库存流水汇总
        """
        goods = get_object_or_404(Goods, id=goods_id)

        # 计算期初
        opening_flows = StockFlow.objects.filter(
            goods_id=goods_id,
            flow_date__lt=start_date,
            is_reversed=False
        )

        opening_quantity = sum(f.change_quantity for f in opening_flows)
        opening_amount = sum(f.amount for f in opening_flows)

        # 获取本期流水
        period_flows = StockFlow.objects.filter(
            goods_id=goods_id,
            flow_date__gte=start_date,
            flow_date__lte=end_date,
            is_reversed=False
        )

        period_in_quantity = 0
        period_in_count = 0
        period_out_quantity = 0
        period_out_count = 0

        for flow in period_flows:
            if flow.change_quantity > 0:
                period_in_quantity += flow.change_quantity
                period_in_count += 1
            else:
                period_out_quantity += abs(flow.change_quantity)
                period_out_count += 1

        # 计算期末
        closing_quantity = opening_quantity + period_in_quantity - period_out_quantity
        closing_amount = opening_amount + sum(f.amount for f in period_flows)

        return {
            'goods_id': str(goods.id),
            'goods_number': goods.number,
            'goods_name': goods.name,
            'goods_barcode': goods.barcode,
            'opening_quantity': opening_quantity,
            'opening_amount': opening_amount,
            'period_in_quantity': period_in_quantity,
            'period_in_count': period_in_count,
            'period_out_quantity': period_out_quantity,
            'period_out_count': period_out_count,
            'closing_quantity': closing_quantity,
            'closing_amount': closing_amount
        }

    @staticmethod
    def get_warehouse_flow_summary(
        warehouse_id: str,
        start_date: datetime,
        end_date: datetime
    ) -> dict:
        """
        获取仓库库存流水汇总

        参数:
            warehouse_id: 仓库ID
            start_date: 统计开始日期
            end_date: 统计结束日期

        返回:
            dict: 仓库库存流水汇总
        """
        from core.erp.base_model import Warehouse
        warehouse = get_object_or_404(Warehouse, id=warehouse_id)

        # 获取该仓库下所有有流水的商品
        goods_ids = StockFlow.objects.filter(
            warehouse_id=warehouse_id,
            flow_date__gte=start_date,
            flow_date__lte=end_date,
            is_reversed=False
        ).values_list('goods_id', flat=True).distinct()

        # 统计商品数量
        goods_count = len(goods_ids)

        # 计算期初
        opening_flows = StockFlow.objects.filter(
            warehouse_id=warehouse_id,
            flow_date__lt=start_date,
            is_reversed=False
        )

        opening_quantity = sum(f.change_quantity for f in opening_flows)
        opening_amount = sum(f.amount for f in opening_flows)

        # 获取本期流水
        period_flows = StockFlow.objects.filter(
            warehouse_id=warehouse_id,
            flow_date__gte=start_date,
            flow_date__lte=end_date,
            is_reversed=False
        )

        period_in_quantity = 0
        period_in_amount = Decimal('0')
        period_out_quantity = 0
        period_out_amount = Decimal('0')

        for flow in period_flows:
            if flow.change_quantity > 0:
                period_in_quantity += flow.change_quantity
                period_in_amount += flow.amount
            else:
                period_out_quantity += abs(flow.change_quantity)
                period_out_amount += flow.amount

        # 计算期末
        closing_quantity = opening_quantity + period_in_quantity - period_out_quantity
        closing_amount = opening_amount + period_in_amount - period_out_amount

        return {
            'warehouse_id': str(warehouse.id),
            'warehouse_name': warehouse.name,
            'goods_count': goods_count,
            'opening_quantity': opening_quantity,
            'opening_amount': opening_amount,
            'period_in_quantity': period_in_quantity,
            'period_in_amount': period_in_amount,
            'period_out_quantity': period_out_quantity,
            'period_out_amount': period_out_amount,
            'closing_quantity': closing_quantity,
            'closing_amount': closing_amount
        }


def reconcile_location_qty(warehouse_id: Optional[str] = None, *, limit: int = 200) -> dict:
    """S122/审计#01：库位账对账自检。

    库位账（StockLocationQty） vs 流水聚合（StockFlow.location_id 非空），
    逐 仓库+商品+库位 比对差额；drifted>0 即库位账与权威流水漂移。
    """
    from django.db.models import Sum, Value, DecimalField
    from django.db.models.functions import Coalesce

    from core.erp.wms_model import StockLocationQty

    book_qs = StockLocationQty.objects.filter(is_deleted=False)
    if warehouse_id:
        book_qs = book_qs.filter(warehouse_id=warehouse_id)
    book_map = {
        (str(r['warehouse_id']), str(r['goods_id']), str(r['location_id'])): r['quantity']
        for r in book_qs.values('warehouse_id', 'goods_id', 'location_id', 'quantity')
    }

    flow_qs = StockFlow.objects.filter(is_deleted=False).exclude(location_id=None)
    if warehouse_id:
        flow_qs = flow_qs.filter(warehouse_id=warehouse_id)
    flow_map = {
        (str(r['warehouse_id']), str(r['goods_id']), str(r['location_id'])): r['qty']
        for r in flow_qs.values('warehouse_id', 'goods_id', 'location_id').annotate(
            qty=Coalesce(Sum('change_quantity'), Value(Decimal('0')),
                         output_field=DecimalField(max_digits=14, decimal_places=4))
        )
    }

    rows = []
    for key in set(book_map) | set(flow_map):
        book_qty = Decimal(str(book_map.get(key) or 0))
        flow_qty = Decimal(str(flow_map.get(key) or 0))
        diff = book_qty - flow_qty
        if diff != 0:
            w, g, l = key
            rows.append({
                'warehouse_id': w, 'goods_id': g, 'location_id': l,
                'book_quantity': str(book_qty),
                'flow_quantity': str(flow_qty),
                'diff': str(diff),
            })
    rows.sort(key=lambda r: abs(Decimal(r['diff'])), reverse=True)
    return {'drifted_count': len(rows), 'rows': rows[:limit]}
