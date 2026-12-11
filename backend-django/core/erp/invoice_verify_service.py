# -*- coding: utf-8 -*-
"""
税局发票查验（FIN-P0-08）。

替换原先「开关打开后无条件报错」的死桩：
- 未开启开关 / 未配置网关  → 明确提示原因，不再伪装成查验失败
- 已配置网关              → 调用网关、映射结果、回写发票并留存查验说明

系统配置（分组 erp_invoice）：
  tax_bureau_verify_enabled      是否开启查验（true/false，默认 false）
  tax_bureau_verify_endpoint     查验网关地址（POST JSON）
  tax_bureau_verify_app_key      网关 app_key（可选，放 X-App-Key）
  tax_bureau_verify_app_secret   网关 app_secret（可选，放 X-App-Secret）
  tax_bureau_verify_timeout      超时秒数，默认 10

网关约定：
  请求 {"invoice_code","invoice_no","invoice_date","total_amount","amount","tax_amount",
        "seller_name","buyer_name"}
  响应 {"verified": true|false, "status": "正常|作废|红冲|查无此票|...", "message": "...", "raw": {...}}
"""
from __future__ import annotations

import logging
from decimal import Decimal
from typing import Any

import httpx
from django.utils import timezone

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.invoice_ocr_service import is_tax_bureau_verify_enabled
from core.system_config.system_config_service import SystemConfigService

logger = logging.getLogger(__name__)

CONFIG_GROUP = 'erp_invoice'

# 网关返回 status 关键字 → 本地查验状态
_STATUS_KEYWORDS = [
    ('作废', 'void'),
    ('红冲', 'red'),
    ('查无', 'not_found'),
    ('不存在', 'not_found'),
]


def _cfg(key: str, default: str = '') -> str:
    return str(SystemConfigService.get_value(CONFIG_GROUP, key, default) or '').strip()


def is_verify_gateway_configured() -> bool:
    """是否已接入查验网关。"""
    return bool(_cfg('tax_bureau_verify_endpoint'))


def _build_payload(invoice: Any) -> dict:
    return {
        'invoice_code': invoice.invoice_code or '',
        'invoice_no': invoice.invoice_no or '',
        'invoice_date': invoice.invoice_date.isoformat() if invoice.invoice_date else '',
        'total_amount': str(invoice.total_amount or Decimal('0')),
        'amount': str(invoice.amount or Decimal('0')),
        'tax_amount': str(invoice.tax_amount or Decimal('0')),
        'seller_name': invoice.seller_name or '',
        'buyer_name': invoice.buyer_name or '',
    }


def _map_status(verified: bool, raw_status: str) -> str:
    text = str(raw_status or '')
    for keyword, code in _STATUS_KEYWORDS:
        if keyword in text:
            return code
    return 'verified' if verified else 'mismatch'


def _headers() -> dict:
    headers = {'Content-Type': 'application/json'}
    app_key = _cfg('tax_bureau_verify_app_key')
    if app_key:
        headers['X-App-Key'] = app_key
    app_secret = _cfg('tax_bureau_verify_app_secret')
    if app_secret:
        headers['X-App-Secret'] = app_secret
    return headers


def verify_invoice_with_bureau(invoice: Any) -> dict:
    """调用税局查验网关，映射结果并回写发票。"""
    if not is_tax_bureau_verify_enabled():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '未开启税局查验（系统配置 erp_invoice.tax_bureau_verify_enabled）',
        )

    endpoint = _cfg('tax_bureau_verify_endpoint')
    if not endpoint:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            '已开启查验开关但未配置查验网关地址（erp_invoice.tax_bureau_verify_endpoint）；'
            '请在系统配置中接入网关，或关闭该开关',
        )

    try:
        timeout = float(_cfg('tax_bureau_verify_timeout', '10') or '10')
    except ValueError:
        timeout = 10.0

    try:
        resp = httpx.post(endpoint, json=_build_payload(invoice), headers=_headers(), timeout=timeout)
        resp.raise_for_status()
        data = resp.json()
    except httpx.HTTPError as exc:
        logger.exception('tax bureau verify failed invoice=%s', getattr(invoice, 'id', None))
        raise_business_error(
            ErrorCode.COMMON_SERVER_ERROR,
            f'税局查验网关调用失败：{exc}',
        )
    except ValueError as exc:
        raise_business_error(
            ErrorCode.COMMON_SERVER_ERROR,
            f'税局查验网关返回内容无法解析为 JSON：{exc}',
        )

    verified = bool(data.get('verified'))
    raw_status = str(data.get('status') or '')
    message = str(data.get('message') or '')
    verify_status = _map_status(verified, raw_status)

    invoice.verify_status = verify_status
    invoice.verify_message = (message or raw_status or ('查验通过' if verified else '查验不符'))[:512]
    invoice.verified_at = timezone.now()
    update_fields = ['verify_status', 'verify_message', 'verified_at', 'sys_update_datetime']
    # S117/审计#21：税局事实「已红冲」必须回写业务状态——否则该票业务侧
    # 仍可走 matched/certified 流转，申报侧虽按 verify_status 剔除，
    # 但业务与税局两张皮（已认证票被红冲后无任何处置痕迹）
    if verify_status == 'red' and invoice.status not in {'void', 'red'}:
        invoice.status = 'red'
        invoice.is_red = True
        update_fields += ['status', 'is_red']
    invoice.save(update_fields=update_fields)

    return {
        'invoice_id': str(invoice.id),
        'invoice_no': invoice.invoice_no,
        'verified': verify_status == 'verified',
        'verify_status': verify_status,
        'status': raw_status or verify_status,
        'message': invoice.verify_message,
        'verified_at': invoice.verified_at,
        'raw': data.get('raw') or {},
    }
