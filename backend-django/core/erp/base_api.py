# -*- coding: utf-8 -*-
"""ERP base APIs."""

import logging
from decimal import Decimal
from typing import List

from django.shortcuts import get_object_or_404
from ninja import Query, Router
from ninja.pagination import paginate

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from common.fu_crud import create, delete, retrieve, update
from common.fu_pagination import MyPagination
from core.erp.base_model import Warehouse, Client, Supplier, BankAccount, Account, ChargeItem, TaxRate
from core.erp.base_schema import (
    AccountFilters,
    AccountSchemaIn,
    AccountSchemaOut,
    BankAccountFilters,
    BankAccountSchemaIn,
    BankAccountSchemaOut,
    ChargeItemFilters,
    ChargeItemSchemaIn,
    ChargeItemSchemaOut,
    TaxRateFilters,
    TaxRateSchemaIn,
    TaxRateSchemaOut,
    ClientFilters,
    ClientSchemaIn,
    ClientSchemaOut,
    NumberSchemaOut,
    SupplierFilters,
    SupplierSchemaIn,
    SupplierSchemaOut,
    WarehouseFilters,
    WarehouseSchemaIn,
    WarehouseSchemaOut,
)
from core.erp.finance_model import AccountTransfer, Charge, Payment, Receipt
from core.erp.purchase_model import PurchaseIn, PurchaseOrder, PurchaseReturn
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn
from core.erp.stock_operation_model import OtherIn, OtherOut, StockCheckOrder, TransferOrder
from core.pos.pos_model import PosCustomer, PosSystemConfig

logger = logging.getLogger(__name__)
router = Router()


def _normalize_client_level(level):
    config = PosSystemConfig.get_solo()
    rules = config.level_points_rules if isinstance(config.level_points_rules, list) else []
    valid_levels = [str(item.get('level') or '').strip() for item in rules if isinstance(item, dict) and str(item.get('level') or '').strip()]
    if level in (None, ''):
        return valid_levels[0] if valid_levels else 'normal'
    level = str(level).strip()
    return level if (not valid_levels or level in valid_levels) else (valid_levels[0] if valid_levels else 'normal')


def _sync_pos_customer_level(client):
    pos_customer, _ = PosCustomer.objects.get_or_create(client=client, defaults={'level': _normalize_client_level(client.level)})
    normalized_level = _normalize_client_level(client.level)
    if pos_customer.level != normalized_level:
        pos_customer.level = normalized_level
        pos_customer.save(update_fields=['level', 'sys_update_datetime'])
    if client.level != normalized_level:
        client.level = normalized_level
        client.save(update_fields=['level', 'sys_update_datetime'])


@router.post('/warehouse', response=WarehouseSchemaOut, summary='创建仓库')
def create_warehouse(request, data: WarehouseSchemaIn):
    return create(request, data, Warehouse)


@router.delete('/warehouse/{warehouse_id}', response=WarehouseSchemaOut, summary='删除仓库')
def delete_warehouse(request, warehouse_id: str):
    return delete(warehouse_id, Warehouse)


@router.put('/warehouse/{warehouse_id}', response=WarehouseSchemaOut, summary='更新仓库')
def update_warehouse(request, warehouse_id: str, data: WarehouseSchemaIn):
    return update(request, warehouse_id, data, Warehouse)


@router.get('/warehouseall', response=List[WarehouseSchemaOut], summary='获取全部仓库')
def list_all_warehouse(request):
    return Warehouse.objects.filter(is_active=True)


@router.get('/warehouse/{warehouse_id}', response=WarehouseSchemaOut, summary='获取仓库详情')
def get_warehouse(request, warehouse_id: str):
    return get_object_or_404(Warehouse.objects.select_related('manager'), id=warehouse_id)


@router.get('/warehouse', response=List[WarehouseSchemaOut], summary='获取仓库列表')
@paginate(MyPagination)
def list_warehouse(request, filters: WarehouseFilters = Query(...)):
    return retrieve(request, Warehouse, filters)


@router.post('/client', response=ClientSchemaOut, summary='创建客户')
def create_client(request, data: ClientSchemaIn):
    payload = data.model_dump()
    if payload.get('initial_arrears_amount') is not None and Decimal(str(payload.get('initial_arrears_amount') or 0)) != 0:
        from core.erp.opening_service import assert_opening_unlocked
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_PARTNER, '设置客户期初欠款')
    payload['level'] = _normalize_client_level(payload.get('level'))
    instance = create(request, ClientSchemaIn(**payload), Client)
    _sync_pos_customer_level(instance)
    return instance


@router.delete('/client/{client_id}', response=ClientSchemaOut, summary='删除客户')
def delete_client(request, client_id: str):
    return delete(client_id, Client)


@router.put('/client/{client_id}', response=ClientSchemaOut, summary='更新客户')
def update_client(request, client_id: str, data: ClientSchemaIn):
    payload = data.model_dump()
    existing = get_object_or_404(Client, id=client_id)
    new_initial = payload.get('initial_arrears_amount')
    if new_initial is not None and Decimal(str(new_initial or 0)) != Decimal(str(existing.initial_arrears_amount or 0)):
        from core.erp.opening_service import (
            assert_opening_unlocked,
            assert_partner_opening_unchanged_after_settlement,
        )
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_PARTNER, '修改客户期初欠款')
        assert_partner_opening_unchanged_after_settlement(
            direction='receivable', partner_id=existing.id,
            current_amount=existing.initial_arrears_amount, new_amount=new_initial,
        )
    payload['level'] = _normalize_client_level(payload.get('level'))
    instance = update(request, client_id, ClientSchemaIn(**payload), Client)
    _sync_pos_customer_level(instance)
    return instance


@router.get('/client', response=List[ClientSchemaOut], summary='获取客户列表')
@paginate(MyPagination)
def list_client(request, filters: ClientFilters = Query(...)):
    return retrieve(request, Client, filters).prefetch_related('pos_customer', 'pos_coupons')


@router.get('/client/all', response=List[ClientSchemaOut], summary='获取全部客户')
def list_all_client(request):
    return Client.objects.filter(is_active=True).prefetch_related('pos_customer', 'pos_coupons')


@router.get('/client-options', response=List[ClientSchemaOut], summary='客户选项')
def list_client_options(request):
    return Client.objects.filter(is_active=True).prefetch_related('pos_customer', 'pos_coupons')


@router.get('/client/{client_id}', response=ClientSchemaOut, summary='获取客户详情')
def get_client(request, client_id: str):
    return get_object_or_404(Client.objects.prefetch_related('pos_customer', 'pos_coupons'), id=client_id)


@router.post('/supplier', response=SupplierSchemaOut, summary='创建供应商')
def create_supplier(request, data: SupplierSchemaIn):
    payload = data.model_dump() if hasattr(data, 'model_dump') else data.dict()
    if payload.get('initial_arrears_amount') is not None and Decimal(str(payload.get('initial_arrears_amount') or 0)) != 0:
        from core.erp.opening_service import assert_opening_unlocked
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_PARTNER, '设置供应商期初欠款')
    return create(request, data, Supplier)


@router.delete('/supplier/{supplier_id}', response=SupplierSchemaOut, summary='删除供应商')
def delete_supplier(request, supplier_id: str):
    return delete(supplier_id, Supplier)


@router.put('/supplier/{supplier_id}', response=SupplierSchemaOut, summary='更新供应商')
def update_supplier(request, supplier_id: str, data: SupplierSchemaIn):
    payload = data.model_dump() if hasattr(data, 'model_dump') else data.dict()
    existing = get_object_or_404(Supplier, id=supplier_id)
    new_initial = payload.get('initial_arrears_amount')
    if new_initial is not None and Decimal(str(new_initial or 0)) != Decimal(str(existing.initial_arrears_amount or 0)):
        from core.erp.opening_service import (
            assert_opening_unlocked,
            assert_partner_opening_unchanged_after_settlement,
        )
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_PARTNER, '修改供应商期初欠款')
        assert_partner_opening_unchanged_after_settlement(
            direction='payable', partner_id=existing.id,
            current_amount=existing.initial_arrears_amount, new_amount=new_initial,
        )
    return update(request, supplier_id, data, Supplier)


@router.get('/supplier', response=List[SupplierSchemaOut], summary='获取供应商列表')
@paginate(MyPagination)
def list_supplier(request, filters: SupplierFilters = Query(...)):
    return retrieve(request, Supplier, filters)


@router.get('/supplier/all', response=List[SupplierSchemaOut], summary='获取全部供应商')
def list_all_supplier(request):
    return Supplier.objects.filter(is_active=True)


@router.get('/supplier-options', response=List[SupplierSchemaOut], summary='供应商选项')
def list_supplier_options(request):
    return Supplier.objects.filter(is_active=True)


@router.get('/supplier/{supplier_id}', response=SupplierSchemaOut, summary='获取供应商详情')
def get_supplier(request, supplier_id: str):
    return get_object_or_404(Supplier, id=supplier_id)


@router.post('/bank-account', response=BankAccountSchemaOut, summary='创建银行账户')
def create_bank_account(request, data: BankAccountSchemaIn):
    return create(request, data, BankAccount)


@router.delete('/bank-account/{bank_account_id}', response=BankAccountSchemaOut, summary='删除银行账户')
def delete_bank_account(request, bank_account_id: str):
    return delete(bank_account_id, BankAccount)


@router.put('/bank-account/{bank_account_id}', response=BankAccountSchemaOut, summary='更新银行账户')
def update_bank_account(request, bank_account_id: str, data: BankAccountSchemaIn):
    return update(request, bank_account_id, data, BankAccount)


@router.get('/bank-account', response=List[BankAccountSchemaOut], summary='获取银行账户列表')
@paginate(MyPagination)
def list_bank_account(request, filters: BankAccountFilters = Query(...)):
    return retrieve(request, BankAccount, filters)


@router.get('/bank-account/{bank_account_id}', response=BankAccountSchemaOut, summary='获取银行账户详情')
def get_bank_account(request, bank_account_id: str):
    return get_object_or_404(BankAccount.objects.select_related('partner'), id=bank_account_id)


@router.post('/account', response=AccountSchemaOut, summary='创建结算账户')
def create_account(request, data: AccountSchemaIn):
    payload = data.model_dump() if hasattr(data, 'model_dump') else data.dict()
    if payload.get('initial_balance_amount') is not None and Decimal(str(payload.get('initial_balance_amount') or 0)) != 0:
        from core.erp.opening_service import assert_opening_unlocked
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_ACCOUNT, '设置账户期初余额')
    return create(request, data, Account)


@router.delete('/account/{account_id}', response=AccountSchemaOut, summary='删除结算账户')
def delete_account(request, account_id: str):
    return delete(account_id, Account)


@router.put('/account/{account_id}', response=AccountSchemaOut, summary='更新结算账户')
def update_account(request, account_id: str, data: AccountSchemaIn):
    payload = data.model_dump() if hasattr(data, 'model_dump') else data.dict()
    existing = get_object_or_404(Account, id=account_id)
    new_initial = payload.get('initial_balance_amount')
    if new_initial is not None and Decimal(str(new_initial or 0)) != Decimal(str(existing.initial_balance_amount or 0)):
        from core.erp.opening_service import assert_opening_unlocked
        from core.erp.opening_model import OpeningLock
        assert_opening_unlocked(OpeningLock.SCOPE_ACCOUNT, '修改账户期初余额')
    return update(request, account_id, data, Account)


@router.get('/account', response=List[AccountSchemaOut], summary='获取结算账户列表')
@paginate(MyPagination)
def list_account(request, filters: AccountFilters = Query(...)):
    return retrieve(request, Account, filters)


@router.get('/account/{account_id}', response=AccountSchemaOut, summary='获取结算账户详情')
def get_account(request, account_id: str):
    return get_object_or_404(Account, id=account_id)


@router.get('/account/all', response=List[AccountSchemaOut], summary='获取全部结算账户')
def list_all_account(request):
    return Account.objects.filter(is_active=True)


@router.get('/account-options', response=List[AccountSchemaOut], summary='结算账户选项')
def list_account_options(request):
    return Account.objects.filter(is_active=True)


@router.post('/charge-item', response=ChargeItemSchemaOut, summary='创建收支项目')
def create_charge_item(request, data: ChargeItemSchemaIn):
    return create(request, data, ChargeItem)


@router.delete('/charge-item/{charge_item_id}', response=ChargeItemSchemaOut, summary='删除收支项目')
def delete_charge_item(request, charge_item_id: str):
    return delete(charge_item_id, ChargeItem)


@router.put('/charge-item/{charge_item_id}', response=ChargeItemSchemaOut, summary='更新收支项目')
def update_charge_item(request, charge_item_id: str, data: ChargeItemSchemaIn):
    return update(request, charge_item_id, data, ChargeItem)


@router.get('/charge-item', response=List[ChargeItemSchemaOut], summary='获取收支项目列表')
@paginate(MyPagination)
def list_charge_item(request, filters: ChargeItemFilters = Query(...)):
    return retrieve(request, ChargeItem, filters)


@router.get('/charge-item/{charge_item_id}', response=ChargeItemSchemaOut, summary='获取收支项目详情')
def get_charge_item(request, charge_item_id: str):
    return get_object_or_404(ChargeItem, id=charge_item_id)


@router.get('/charge-item/all', response=List[ChargeItemSchemaOut], summary='获取全部收支项目')
def list_all_charge_item(request):
    return ChargeItem.objects.all()


@router.get('/charge-item-options', response=List[ChargeItemSchemaOut], summary='收支项目选项')
def list_charge_item_options(request):
    return ChargeItem.objects.all()


@router.post('/tax-rate', response=TaxRateSchemaOut, summary='创建税率')
def create_tax_rate(request, data: TaxRateSchemaIn):
    return create(request, data, TaxRate)


@router.delete('/tax-rate/{tax_rate_id}', response=TaxRateSchemaOut, summary='删除税率')
def delete_tax_rate(request, tax_rate_id: str):
    return delete(tax_rate_id, TaxRate)


@router.put('/tax-rate/{tax_rate_id}', response=TaxRateSchemaOut, summary='更新税率')
def update_tax_rate(request, tax_rate_id: str, data: TaxRateSchemaIn):
    return update(request, tax_rate_id, data, TaxRate)


@router.get('/tax-rate', response=List[TaxRateSchemaOut], summary='获取税率列表')
@paginate(MyPagination)
def list_tax_rate(request, filters: TaxRateFilters = Query(...)):
    return retrieve(request, TaxRate, filters)


@router.get('/tax-rate-options', response=List[TaxRateSchemaOut], summary='税率选项')
def list_tax_rate_options(request):
    return TaxRate.objects.filter(is_active=True)


@router.get('/tax-rate/{tax_rate_id}', response=TaxRateSchemaOut, summary='获取税率详情')
def get_tax_rate(request, tax_rate_id: str):
    return get_object_or_404(TaxRate, id=tax_rate_id)


@router.get('/{model_name}/number', response=NumberSchemaOut, summary='生成单据编号')
def get_purchase_order_number(request, model_name: str):
    if model_name == 'purchase-order':
        number = PurchaseOrder.get_number()
    elif model_name == 'purchase-in':
        number = PurchaseIn.get_number()
    elif model_name == 'purchase-return':
        number = PurchaseReturn.get_number()
    elif model_name == 'sales-order':
        number = SalesOrder.get_number()
    elif model_name == 'sales-out':
        number = SalesOut.get_number()
    elif model_name == 'sales-return':
        number = SalesReturn.get_number()
    elif model_name == 'warehouse':
        number = Warehouse.get_number()
    elif model_name == 'client':
        number = Client.get_number()
    elif model_name == 'supplier':
        number = Supplier.get_number()
    elif model_name == 'account':
        number = Account.get_number()
    elif model_name == 'payment':
        number = Payment.get_number()
    elif model_name == 'receipt':
        number = Receipt.get_number()
    elif model_name == 'charge':
        number = Charge.get_number()
    elif model_name == 'account-transfer':
        number = AccountTransfer.get_number()
    elif model_name == 'stock-in':
        number = OtherIn.get_number()
    elif model_name == 'stock-out':
        number = OtherOut.get_number()
    elif model_name == 'stock-transfer':
        number = TransferOrder.get_number()
    elif model_name == 'stock-check':
        number = StockCheckOrder.get_number()
    else:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, 'unsupported model for number generation')
    return NumberSchemaOut(number=number)
