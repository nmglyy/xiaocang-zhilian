# -*- coding: utf-8 -*-
"""
@Desc: S30 BOM 版本生命周期 — 发布 / 停用 / 按生效期解析
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S30、§9.2（严格模式开关可关）

设计要点：
1. 存量等价：`approval_status` 默认 `released`，日期为空表示不限，
   因此迁移后所有 is_active=True 的 BOM 行为与旧版完全一致。
2. 开关回退：settings.BOM_LIFECYCLE_STRICT（默认 True）。关闭时解析退回
   「只看 is_active」，用于灰度期新旧并行 diff 或紧急回滚。
3. 版本互斥：发布新版本时，同产品其他已发布版本置 obsolete + is_active=False，
   并把其 expiry_date 记为「新版本生效日 - 1 天」（若新版本有生效日），保留可追溯。
"""
from datetime import date, datetime, timedelta
from typing import Optional

from django.conf import settings
from django.db.models import Q

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.manufacture_model import Bom

_DATE_FMT = '%Y-%m-%d'


def strict_enabled() -> bool:
    return bool(getattr(settings, 'BOM_LIFECYCLE_STRICT', True))


def in_effect_q(on_date: Optional[date] = None) -> Q:
    """已发布且在生效期内（日期为空视为不限）。"""
    day = on_date or date.today()
    return (
        Q(approval_status='released')
        & (Q(effective_date__isnull=True) | Q(effective_date__lte=day))
        & (Q(expiry_date__isnull=True) | Q(expiry_date__gte=day))
    )


def resolve_bom_for_product(product_id, on_date: Optional[date] = None) -> Optional[Bom]:
    """取用版本的唯一入口：严格模式下按发布状态 + 生效期过滤。

    严格模式关闭时退回旧行为（is_active=True 中最新的），用于回滚。
    """
    qs = (
        Bom.objects.filter(product_id=product_id, is_deleted=False, is_active=True)
        .prefetch_related(
            'items__material',
            'items__unit',
            'items__substitutes__material',
            'items__substitutes__unit',
        )
    )
    if strict_enabled():
        qs = qs.filter(in_effect_q(on_date))
    return qs.order_by('-effective_date', '-sys_create_datetime').first()


def _validate_range(effective_date: Optional[date], expiry_date: Optional[date]):
    if effective_date and expiry_date and expiry_date < effective_date:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '失效日期不能早于生效日期',
        )


def _load(bom_id) -> Bom:
    bom = Bom.objects.filter(id=bom_id, is_deleted=False).first()
    if not bom:
        raise_business_error(ErrorCode.ERP_DOCUMENT_NOT_FOUND, 'BOM 不存在', status_code=404)
    return bom


def release_bom(
    bom_id,
    *,
    effective_date: Optional[date] = None,
    expiry_date: Optional[date] = None,
    operator=None,
    supersede_others: bool = True,
) -> Bom:
    """发布 BOM：置 released + 生效期；同产品其他已发布版本默认被取代。"""
    bom = _load(bom_id)
    new_effective = effective_date if effective_date is not None else bom.effective_date
    new_expiry = expiry_date if expiry_date is not None else bom.expiry_date
    _validate_range(new_effective, new_expiry)

    if supersede_others:
        others = Bom.objects.filter(
            product_id=bom.product_id, is_deleted=False, approval_status='released'
        ).exclude(id=bom.id)
        for other in others:
            other.approval_status = 'obsolete'
            other.is_active = False
            # 新版本有明确生效日时，旧版本保留到其前一天，便于历史工单追溯
            if new_effective and (not other.expiry_date or other.expiry_date >= new_effective):
                other.expiry_date = new_effective - timedelta(days=1)
            other.sys_modifier = operator
            other.save(
                update_fields=[
                    'approval_status',
                    'is_active',
                    'expiry_date',
                    'sys_modifier',
                    'sys_update_datetime',
                ]
            )

    bom.approval_status = 'released'
    bom.is_active = True
    bom.effective_date = new_effective
    bom.expiry_date = new_expiry
    bom.released_at = datetime.now()
    bom.sys_modifier = operator
    bom.save(
        update_fields=[
            'approval_status',
            'is_active',
            'effective_date',
            'expiry_date',
            'released_at',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    return bom


def obsolete_bom(bom_id, *, operator=None, reason: Optional[str] = None) -> Bom:
    """停用 BOM：置 obsolete + 不再参与解析（不删数据，历史工单仍可追溯）。"""
    bom = _load(bom_id)
    if bom.approval_status == 'obsolete' and not bom.is_active:
        return bom
    bom.approval_status = 'obsolete'
    bom.is_active = False
    if reason:
        bom.remark = (f'{bom.remark}｜停用：{reason}' if bom.remark else f'停用：{reason}')[:256]
    bom.sys_modifier = operator
    bom.save(
        update_fields=[
            'approval_status',
            'is_active',
            'remark',
            'sys_modifier',
            'sys_update_datetime',
        ]
    )
    return bom


def bom_lifecycle_snapshot(bom: Bom) -> dict:
    """给详情页/列表用的生命周期摘要（含当日是否可用）。"""
    today = date.today()
    return {
        'approval_status': bom.approval_status,
        'approval_status_display': bom.get_approval_status_display(),
        'effective_date': bom.effective_date.isoformat() if bom.effective_date else None,
        'expiry_date': bom.expiry_date.isoformat() if bom.expiry_date else None,
        'released_at': bom.released_at.strftime('%Y-%m-%d %H:%M') if bom.released_at else None,
        'usable_today': bool(
            bom.is_active
            and bom.approval_status == 'released'
            and (not bom.effective_date or bom.effective_date <= today)
            and (not bom.expiry_date or bom.expiry_date >= today)
        ),
        'strict_mode': strict_enabled(),
    }


def parse_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return datetime.strptime(value, _DATE_FMT).date()
    except ValueError:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '日期格式应为 YYYY-MM-DD')
