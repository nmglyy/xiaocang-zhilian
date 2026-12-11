# -*- coding: utf-8 -*-
"""
@Desc: S27 SRM 供应商协同服务 — 分级、冻结/拉黑、下单前准入校验
@Ref:  docs/erp-domain-roadmap-2026-11.md §4.3 S27
"""
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.base_model import Supplier

# 允许创建采购订单的合作状态：仅「正常」；冻结/黑名单一律拦截
PURCHASABLE_COOP_STATUSES = ('normal',)

COOP_STATUS_BLOCKED_REASON = {
    'frozen': '已冻结，暂停合作',
    'blacklist': '已列入黑名单，禁止交易',
}


def set_supplier_grade(supplier_id, grade: str, operator=None) -> Supplier:
    """设置供应商等级（A/B/C/D），记录变更时间与操作人。"""
    if grade not in dict(Supplier.GRADE_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效的供应商等级：{grade}')
    supplier = Supplier.objects.filter(id=supplier_id, is_deleted=False).first()
    if not supplier:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '供应商不存在', status_code=404)
    supplier.grade = grade
    supplier.grade_updated_at = timezone.now()
    if operator is not None:
        supplier.sys_modifier = operator
    supplier.save(
        update_fields=['grade', 'grade_updated_at', 'sys_modifier', 'sys_update_datetime']
    )
    return supplier


def set_coop_status(supplier_id, coop_status: str, operator=None) -> Supplier:
    """设置合作状态（normal/frozen/blacklist）。不动 is_active：档案启用与合作关系是两回事。"""
    if coop_status not in dict(Supplier.COOP_STATUS_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效的合作状态：{coop_status}')
    supplier = Supplier.objects.filter(id=supplier_id, is_deleted=False).first()
    if not supplier:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '供应商不存在', status_code=404)
    supplier.coop_status = coop_status
    supplier.coop_status_updated_at = timezone.now()
    if operator is not None:
        supplier.sys_modifier = operator
    supplier.save(
        update_fields=['coop_status', 'coop_status_updated_at', 'sys_modifier', 'sys_update_datetime']
    )
    return supplier


def assert_supplier_purchasable(supplier_id) -> Supplier:
    """采购下单前准入校验：必须存在、激活且合作状态为 normal。

    挂点：create_purchase_order / update_purchase_order（供应商变更时）。
    """
    supplier = Supplier.objects.filter(id=supplier_id).first()
    if not supplier:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, '供应商不存在', status_code=404)
    if not supplier.is_active:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'供应商[{supplier.name}]未激活，不可下单',
            data={'supplier_id': str(supplier.id), 'supplier_name': supplier.name},
        )
    if supplier.coop_status not in PURCHASABLE_COOP_STATUSES:
        reason = COOP_STATUS_BLOCKED_REASON.get(supplier.coop_status, supplier.coop_status)
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'供应商[{supplier.name}]{reason}，不可下单',
            data={
                'supplier_id': str(supplier.id),
                'supplier_name': supplier.name,
                'coop_status': supplier.coop_status,
            },
        )
    return supplier
