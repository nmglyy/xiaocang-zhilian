# -*- coding: utf-8 -*-
"""
期初导入与锁定服务
"""
from __future__ import annotations

import io
import uuid
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from openpyxl import Workbook, load_workbook

from common.business_exceptions import BusinessException, raise_business_error
from common.error_codes import ErrorCode
from core.erp.base_model import Account, Client, Supplier, Warehouse
from core.erp.cost_service import apply_inbound_cost
from core.erp.goods_model import Goods, Inventory
from core.erp.opening_model import OpeningLock
from core.erp.stock_flow_service import StockFlowService

INVENTORY_HEADERS = ['仓库编号', '商品编号', '数量', '单位成本', '批次号', '生产日期', '到期日期', '备注']
PARTNER_HEADERS = ['类型', '编号', '期初欠款', '备注']
ACCOUNT_HEADERS = ['账户编号', '期初余额', '备注']


def _ensure_lock_rows():
    for scope, _ in OpeningLock.SCOPE_CHOICES:
        OpeningLock.objects.get_or_create(scope=scope, defaults={'is_locked': False})


def get_opening_status() -> list[dict]:
    _ensure_lock_rows()
    rows = []
    for lock in OpeningLock.objects.order_by('scope'):
        rows.append({
            'scope': lock.scope,
            'scope_display': lock.get_scope_display(),
            'is_locked': lock.is_locked,
            'locked_at': lock.locked_at,
            'locked_by': lock.locked_by,
            'remark': lock.remark,
        })
    return rows


def assert_opening_unlocked(scope: str, action: str = '修改期初'):
    _ensure_lock_rows()
    lock = OpeningLock.objects.filter(scope=scope).first()
    if lock and lock.is_locked:
        raise_business_error(
            ErrorCode.ERP_OPENING_LOCKED,
            f'{lock.get_scope_display()}已锁定，无法{action}',
            data={'scope': scope, 'locked_at': str(lock.locked_at), 'locked_by': lock.locked_by},
        )


def assert_partner_opening_unchanged_after_settlement(
    *, direction: str, partner_id: str, current_amount, new_amount
) -> None:
    """Once an opening balance has settlements, preserve its source amount.

    Changing it would rewrite historical residual AR/AP without an adjustment
    document or journal entry. A dedicated adjustment workflow is required.
    """
    if Decimal(str(current_amount or 0)) == Decimal(str(new_amount or 0)):
        return
    from django.db.models import Sum
    from core.erp.writeoff_model import WriteOff

    settled = WriteOff.objects.filter(
        is_deleted=False,
        status='confirmed',
        target_type='opening',
        target_id=str(partner_id),
        direction=direction,
    ).aggregate(total=Sum('amount'))['total']
    if settled and Decimal(str(settled)) > 0:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '该往来单位已有期初核销记录，不能直接修改期初欠款；请先通过期初调整流程处理',
        )


def set_opening_lock(scope: str, locked: bool, *, username: str = '', remark: str = '') -> OpeningLock:
    if scope == 'all':
        raise ValueError('use set_opening_lock_all')
    valid = {c[0] for c in OpeningLock.SCOPE_CHOICES}
    if scope not in valid:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效锁定范围: {scope}')
    _ensure_lock_rows()
    lock = OpeningLock.objects.get(scope=scope)
    if locked:
        lock.lock(username=username, remark=remark or '期初锁定')
    else:
        lock.unlock(remark=remark or '解除期初锁定')
    return lock


def set_opening_lock_all(locked: bool, *, username: str = '', remark: str = '') -> list[OpeningLock]:
    _ensure_lock_rows()
    result = []
    for scope, _ in OpeningLock.SCOPE_CHOICES:
        result.append(set_opening_lock(scope, locked, username=username, remark=remark))
    return result


def _parse_decimal(value, default='0') -> Decimal:
    if value is None or value == '':
        return Decimal(default)
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效数值: {value}')


def _parse_float(value, default=0.0) -> float:
    if value is None or value == '':
        return float(default)
    try:
        return float(value)
    except (TypeError, ValueError):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效数量: {value}')


def _parse_date(value) -> date | None:
    if value is None or value == '':
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%Y.%m.%d'):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效日期: {value}')


def _read_sheet_rows(file_bytes: bytes, expected_headers: list[str]) -> list[dict]:
    wb = load_workbook(filename=io.BytesIO(file_bytes), data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, 'Excel 为空')
    headers = [str(c).strip() if c is not None else '' for c in rows[0]]
    for h in expected_headers:
        if h not in headers:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                f'缺少列「{h}」，请先下载模板',
                data={'expected': expected_headers, 'actual': headers},
            )
    col_index = {h: headers.index(h) for h in expected_headers}
    result = []
    for row in rows[1:]:
        if not row or all(c is None or str(c).strip() == '' for c in row):
            continue
        item = {h: row[col_index[h]] if col_index[h] < len(row) else None for h in expected_headers}
        result.append(item)
    return result


def build_template_workbook(kind: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    if kind == 'inventory':
        ws.title = '库存期初'
        ws.append(INVENTORY_HEADERS)
        ws.append(['W001', 'G001', 100, 12.5, '', '2026-01-01', '', '示例行可删'])
    elif kind == 'partner':
        ws.title = '往来期初'
        ws.append(PARTNER_HEADERS)
        ws.append(['客户', 'C001', 1000, '示例行可删'])
        ws.append(['供应商', 'S001', 500, ''])
    elif kind == 'account':
        ws.title = '账户期初'
        ws.append(ACCOUNT_HEADERS)
        ws.append(['A001', 10000, '示例行可删'])
    else:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'未知模板类型: {kind}')
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


@transaction.atomic
def apply_opening_inventory_row(
    *,
    warehouse: Warehouse,
    goods: Goods,
    quantity: float,
    unit_cost: Decimal | None = None,
    batch_number: str | None = None,
    production_date: date | None = None,
    expiration_date: date | None = None,
    remark: str = '',
) -> dict:
    assert_opening_unlocked(OpeningLock.SCOPE_INVENTORY, '导入库存期初')
    if quantity <= 0:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '期初数量必须大于 0')

    inventory, _ = Inventory.objects.select_for_update().get_or_create(
        warehouse_id=warehouse.id,
        goods_id=goods.id,
        defaults={'total_quantity': 0, 'initial_quantity': 0, 'has_stock': False},
    )
    before_qty = float(inventory.total_quantity or 0)
    new_quantity = before_qty + quantity

    order_id = str(uuid.uuid4())
    order_number = f"OPEN{datetime.now().strftime('%Y%m%d%H%M%S%f')}"
    remark = remark or '期初导入'

    batch = None
    batch_qty_before = None
    if goods.enable_batch_control:
        batch = StockFlowService.ensure_in_batch(
            warehouse_id=str(warehouse.id),
            goods=goods,
            inventory=inventory,
            quantity=quantity,
            order_number=order_number,
            production_date=production_date or date.today(),
            batch_number=batch_number,
            expiration_date=expiration_date,
        )

    price = unit_cost if unit_cost is not None else Decimal(str(getattr(goods, 'purchase_price', 0) or 0))
    if batch:
        batch_qty_before = max(float(batch.remain_quantity or 0) - quantity, 0.0)
    apply_inbound_cost(
        inventory=inventory,
        inbound_qty=quantity,
        unit_price=price,
        qty_before=before_qty,
        batch=batch,
        batch_qty_before=batch_qty_before,
    )
    StockFlowService.create_flow(
        warehouse_id=str(warehouse.id),
        goods_id=str(goods.id),
        business_type='opening_in',
        order_type='opening',
        order_id=order_id,
        order_number=order_number,
        change_quantity=quantity,
        price=price,
        batch_id=str(batch.id) if batch else None,
        remark=remark,
    )

    inventory.total_quantity = new_quantity
    inventory.has_stock = new_quantity > 0
    inventory.initial_quantity = float(inventory.initial_quantity or 0) + quantity
    inventory.save(update_fields=['total_quantity', 'has_stock', 'initial_quantity', 'unit_cost', 'sys_update_datetime'])

    return {
        'warehouse_number': warehouse.number,
        'goods_number': goods.number,
        'quantity': quantity,
        'after_quantity': new_quantity,
        'order_number': order_number,
    }


def import_inventory_opening(file_bytes: bytes) -> dict:
    assert_opening_unlocked(OpeningLock.SCOPE_INVENTORY, '导入库存期初')
    rows = _read_sheet_rows(file_bytes, INVENTORY_HEADERS)
    success, errors = [], []
    for idx, row in enumerate(rows, start=2):
        try:
            wh_no = str(row['仓库编号'] or '').strip()
            goods_no = str(row['商品编号'] or '').strip()
            if not wh_no or not goods_no:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仓库编号/商品编号不能为空')
            warehouse = Warehouse.objects.filter(number=wh_no, is_deleted=False).first()
            if not warehouse:
                raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f'仓库不存在: {wh_no}', status_code=404)
            goods = Goods.objects.filter(number=goods_no, is_deleted=False).first()
            if not goods:
                raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f'商品不存在: {goods_no}', status_code=404)
            qty = _parse_float(row['数量'])
            cost_raw = row.get('单位成本')
            unit_cost = None if cost_raw in (None, '') else _parse_decimal(cost_raw)
            batch_number = str(row['批次号']).strip() if row.get('批次号') not in (None, '') else None
            result = apply_opening_inventory_row(
                warehouse=warehouse,
                goods=goods,
                quantity=qty,
                unit_cost=unit_cost,
                batch_number=batch_number,
                production_date=_parse_date(row.get('生产日期')),
                expiration_date=_parse_date(row.get('到期日期')),
                remark=str(row.get('备注') or '').strip(),
            )
            success.append({'row': idx, **result})
        except BusinessException as e:
            errors.append({'row': idx, 'message': e.message})
        except Exception as e:
            errors.append({'row': idx, 'message': str(e)})
    return {'success_count': len(success), 'error_count': len(errors), 'success': success, 'errors': errors}


def import_partner_opening(file_bytes: bytes) -> dict:
    assert_opening_unlocked(OpeningLock.SCOPE_PARTNER, '导入往来期初')
    rows = _read_sheet_rows(file_bytes, PARTNER_HEADERS)
    success, errors = [], []
    for idx, row in enumerate(rows, start=2):
        try:
            kind = str(row['类型'] or '').strip()
            number = str(row['编号'] or '').strip()
            amount = _parse_decimal(row['期初欠款'])
            if amount < 0:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '期初欠款不能为负数')
            if kind in ('客户', 'client', 'Customer'):
                obj = Client.objects.filter(number=number, is_deleted=False).first()
                if not obj:
                    raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f'客户不存在: {number}', status_code=404)
                assert_partner_opening_unchanged_after_settlement(
                    direction='receivable', partner_id=obj.id,
                    current_amount=obj.initial_arrears_amount, new_amount=amount,
                )
                obj.initial_arrears_amount = amount
                obj.has_arrears = amount > 0 or Decimal(obj.arrears_amount or 0) > 0
                obj.save(update_fields=['initial_arrears_amount', 'has_arrears', 'sys_update_datetime'])
                success.append({'row': idx, 'type': '客户', 'number': number, 'amount': float(amount)})
            elif kind in ('供应商', 'supplier', 'Supplier'):
                obj = Supplier.objects.filter(number=number, is_deleted=False).first()
                if not obj:
                    raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f'供应商不存在: {number}', status_code=404)
                assert_partner_opening_unchanged_after_settlement(
                    direction='payable', partner_id=obj.id,
                    current_amount=obj.initial_arrears_amount, new_amount=amount,
                )
                obj.initial_arrears_amount = amount
                obj.has_arrears = amount > 0 or Decimal(obj.arrears_amount or 0) > 0
                obj.save(update_fields=['initial_arrears_amount', 'has_arrears', 'sys_update_datetime'])
                success.append({'row': idx, 'type': '供应商', 'number': number, 'amount': float(amount)})
            else:
                raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'类型须为「客户」或「供应商」: {kind}')
        except BusinessException as e:
            errors.append({'row': idx, 'message': e.message})
        except Exception as e:
            errors.append({'row': idx, 'message': str(e)})
    return {'success_count': len(success), 'error_count': len(errors), 'success': success, 'errors': errors}


def import_account_opening(file_bytes: bytes) -> dict:
    assert_opening_unlocked(OpeningLock.SCOPE_ACCOUNT, '导入账户期初')
    rows = _read_sheet_rows(file_bytes, ACCOUNT_HEADERS)
    success, errors = [], []
    for idx, row in enumerate(rows, start=2):
        try:
            number = str(row['账户编号'] or '').strip()
            amount = _parse_decimal(row['期初余额'])
            account = Account.objects.filter(number=number, is_deleted=False).first()
            if not account:
                raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, f'账户不存在: {number}', status_code=404)
            old_initial = Decimal(account.initial_balance_amount or 0)
            balance = Decimal(account.balance_amount or 0)
            account.initial_balance_amount = amount
            account.balance_amount = balance - old_initial + amount
            account.has_balance = account.balance_amount > 0
            account.save(update_fields=[
                'initial_balance_amount', 'balance_amount', 'has_balance', 'sys_update_datetime',
            ])
            success.append({
                'row': idx,
                'number': number,
                'initial_balance_amount': float(amount),
                'balance_amount': float(account.balance_amount),
            })
        except BusinessException as e:
            errors.append({'row': idx, 'message': e.message})
        except Exception as e:
            errors.append({'row': idx, 'message': str(e)})
    return {'success_count': len(success), 'error_count': len(errors), 'success': success, 'errors': errors}
