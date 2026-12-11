# -*- coding: utf-8 -*-
"""
支付通道适配：
- sandbox：本地模拟（默认）
- alipay：当面付（顾客扫码 Native + 收银扫付款码 barcode）
- wechat：微信支付 APIv3（Native + 付款码 codepay）

收银主流场景：被扫（付款码）。未配置完整凭证时自动回退沙箱。
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import uuid
from abc import ABC, abstractmethod
from typing import Optional

from django.conf import settings

logger = logging.getLogger(__name__)


def payment_sandbox_enabled(channel: str = '') -> bool:
    """优先读系统配置分组的 sandbox，其次全局 PAYMENT_SANDBOX。"""
    try:
        from core.system_config.system_config_service import SystemConfigService

        group = 'pay_wechat' if channel == 'wechat_pay' else ('pay_alipay' if channel == 'alipay' else '')
        if group:
            raw = SystemConfigService.get_group_raw(group)
            if raw.get('sandbox') not in (None, ''):
                return str(raw.get('sandbox')).lower() in ('1', 'true', 'yes', 'on')
            if str(raw.get('enabled', '')).lower() in ('1', 'true', 'yes', 'on'):
                return False
    except Exception:
        pass
    return bool(getattr(settings, 'PAYMENT_SANDBOX', True))


def _cfg(name: str, default: str = '') -> str:
    pay_map = {
        'ALIPAY_APP_ID': ('pay_alipay', 'app_id'),
        'ALIPAY_APP_PRIVATE_KEY': ('pay_alipay', 'app_private_key'),
        'ALIPAY_PUBLIC_KEY': ('pay_alipay', 'public_key'),
        'ALIPAY_NOTIFY_URL': ('pay_alipay', 'notify_url'),
        'ALIPAY_SIGN_TYPE': ('pay_alipay', 'sign_type'),
        'ALIPAY_DEBUG': ('pay_alipay', 'debug'),
        'WECHAT_PAY_MCHID': ('pay_wechat', 'mchid'),
        'WECHAT_PAY_APPID': ('pay_wechat', 'appid'),
        'WECHAT_PAY_API_V3_KEY': ('pay_wechat', 'api_v3_key'),
        'WECHAT_PAY_SERIAL_NO': ('pay_wechat', 'serial_no'),
        'WECHAT_PAY_PRIVATE_KEY': ('pay_wechat', 'private_key'),
        'WECHAT_PAY_NOTIFY_URL': ('pay_wechat', 'notify_url'),
        'WECHAT_APP_ID': ('pay_wechat', 'appid'),
    }
    mapped = pay_map.get(name)
    if mapped:
        group, key = mapped
        try:
            from core.system_config.system_config_service import SystemConfigService

            val = str(SystemConfigService.get_group_raw(group).get(key) or '').strip()
            if val:
                return val
        except Exception:
            pass
    return str(getattr(settings, name, default) or default).strip()


def detect_channel_from_auth_code(auth_code: str) -> str:
    """
    根据付款码规则识别渠道（市场通用前缀）：
    - 微信：10–15 开头
    - 支付宝：25–30 开头
    """
    code = re.sub(r'\s+', '', str(auth_code or ''))
    if not code.isdigit() or len(code) < 16:
        raise ValueError('付款码无效，请重新扫码')
    prefix = int(code[:2])
    if 10 <= prefix <= 15:
        return 'wechat_pay'
    if 25 <= prefix <= 30:
        return 'alipay'
    raise ValueError('无法识别付款码类型（仅支持微信/支付宝）')


class ChannelResult(dict):
    """统一通道返回：status / pay_url / qr_code / pay_params / transaction_id / raw"""


class BaseChannel(ABC):
    channel: str

    @abstractmethod
    def create(self, *, payment_no: str, amount, subject: str, notify_url: str = '', **kwargs) -> ChannelResult:
        raise NotImplementedError

    def pay_barcode(
        self,
        *,
        payment_no: str,
        amount,
        subject: str,
        auth_code: str,
        notify_url: str = '',
        **kwargs,
    ) -> ChannelResult:
        return self.create(
            payment_no=payment_no,
            amount=amount,
            subject=subject,
            notify_url=notify_url,
            auth_code=auth_code,
            **kwargs,
        )

    def query(self, *, payment_no: str, transaction_id: str = '') -> ChannelResult:
        return ChannelResult(status='pending', raw={})

    def refund(self, *, payment_no: str, refund_no: str, refund_amount, total_amount, reason: str = '') -> ChannelResult:
        return ChannelResult(status='success', raw={'sandbox': True})


class SandboxChannel(BaseChannel):
    def __init__(self, channel: str):
        self.channel = channel

    def create(self, *, payment_no: str, amount, subject: str, notify_url: str = '', **kwargs) -> ChannelResult:
        if self.channel == 'wechat_pay':
            return ChannelResult(
                status='pending',
                pay_url=f'https://api.example.com/wechat/pay?order={payment_no}',
                qr_code=f'wechat://pay?order={payment_no}',
                pay_params={
                    'appId': 'wx_sandbox',
                    'timeStamp': str(int(time.time())),
                    'nonceStr': hashlib.md5(str(time.time()).encode()).hexdigest()[:16],
                    'package': f'prepay_id={payment_no}',
                    'signType': 'RSA',
                    'paySign': 'mock_sign',
                },
                raw={'sandbox': True},
            )
        if self.channel == 'alipay':
            return ChannelResult(
                status='pending',
                pay_url=f'https://api.example.com/alipay/pay?order={payment_no}',
                qr_code=f'https://qr.alipay.com/{payment_no}',
                pay_params={
                    'tradeNO': payment_no,
                    'orderStr': f"app_id=sandbox&biz_content={json.dumps({'out_trade_no': payment_no})}",
                },
                raw={'sandbox': True},
            )
        if self.channel == 'union_pay':
            return ChannelResult(
                status='pending',
                pay_url=f'https://api.example.com/union/pay?order={payment_no}',
                qr_code=None,
                pay_params={'tn': payment_no, 'merchantId': 'sandbox'},
                raw={'sandbox': True},
            )
        return ChannelResult(
            status='success',
            pay_url=None,
            qr_code=None,
            pay_params={},
            transaction_id=f'TXN{int(time.time() * 1000)}',
            raw={'sandbox': True},
        )

    def pay_barcode(
        self,
        *,
        payment_no: str,
        amount,
        subject: str,
        auth_code: str,
        notify_url: str = '',
        **kwargs,
    ) -> ChannelResult:
        return ChannelResult(
            status='success',
            transaction_id=f'SBX{int(time.time() * 1000)}',
            pay_params={'auth_code_tail': str(auth_code)[-4:]},
            raw={'sandbox': True, 'auth_code_prefix': str(auth_code)[:2]},
        )

    def query(self, *, payment_no: str, transaction_id: str = '') -> ChannelResult:
        return ChannelResult(status='success', transaction_id=transaction_id or f'TXN{int(time.time() * 1000)}')


class AlipayChannel(BaseChannel):
    channel = 'alipay'

    def __init__(self):
        from alipay import AliPay

        app_id = _cfg('ALIPAY_APP_ID')
        app_private = _cfg('ALIPAY_APP_PRIVATE_KEY')
        alipay_public = _cfg('ALIPAY_PUBLIC_KEY')
        if not (app_id and app_private and alipay_public):
            raise RuntimeError('支付宝未配置 ALIPAY_APP_ID / ALIPAY_APP_PRIVATE_KEY / ALIPAY_PUBLIC_KEY')

        self.client = AliPay(
            appid=app_id,
            app_notify_url=_cfg('ALIPAY_NOTIFY_URL') or None,
            app_private_key_string=app_private,
            alipay_public_key_string=alipay_public,
            sign_type=_cfg('ALIPAY_SIGN_TYPE', 'RSA2') or 'RSA2',
            debug=str(_cfg('ALIPAY_DEBUG', 'false')).lower() in ('1', 'true', 'yes', 'on'),
        )

    def create(self, *, payment_no: str, amount, subject: str, notify_url: str = '', **kwargs) -> ChannelResult:
        result = self.client.api_alipay_trade_precreate(
            subject=subject or f'订单{payment_no}',
            out_trade_no=payment_no,
            total_amount=f'{float(amount):.2f}',
            notify_url=notify_url or _cfg('ALIPAY_NOTIFY_URL') or None,
        )
        qr = None
        if isinstance(result, dict):
            qr = result.get('qr_code')
            code = str(result.get('code') or result.get('alipay_trade_precreate_response', {}).get('code') or '')
            if code and code not in ('10000', 'Success', 'success', ''):
                raise RuntimeError(f'支付宝下单失败: {result}')
            resp = result.get('alipay_trade_precreate_response') or result
            qr = qr or resp.get('qr_code')
        return ChannelResult(
            status='pending',
            pay_url=qr,
            qr_code=qr,
            pay_params={'out_trade_no': payment_no},
            raw=result if isinstance(result, dict) else {'result': str(result)},
        )

    def pay_barcode(
        self,
        *,
        payment_no: str,
        amount,
        subject: str,
        auth_code: str,
        notify_url: str = '',
        **kwargs,
    ) -> ChannelResult:
        result = self.client.api_alipay_trade_pay(
            out_trade_no=payment_no,
            scene='bar_code',
            auth_code=str(auth_code).strip(),
            total_amount=f'{float(amount):.2f}',
            subject=subject or f'订单{payment_no}',
            notify_url=notify_url or _cfg('ALIPAY_NOTIFY_URL') or None,
        )
        resp = result.get('alipay_trade_pay_response', result) if isinstance(result, dict) else {}
        code = str(resp.get('code') or '')
        trade_status = str(resp.get('trade_status') or '')
        if code == '10000' and trade_status in ('TRADE_SUCCESS', 'TRADE_FINISHED', ''):
            return ChannelResult(
                status='success',
                transaction_id=resp.get('trade_no') or '',
                raw=result if isinstance(result, dict) else {},
            )
        if code in ('10003', '20000') or trade_status == 'WAIT_BUYER_PAY':
            return ChannelResult(
                status='processing',
                transaction_id=resp.get('trade_no') or '',
                raw=result if isinstance(result, dict) else {},
            )
        raise RuntimeError(f"支付宝付款码支付失败: {resp.get('sub_msg') or resp.get('msg') or result}")

    def query(self, *, payment_no: str, transaction_id: str = '') -> ChannelResult:
        result = self.client.api_alipay_trade_query(out_trade_no=payment_no, trade_no=transaction_id or None)
        resp = result.get('alipay_trade_query_response', result) if isinstance(result, dict) else {}
        trade_status = resp.get('trade_status') or ''
        status = 'pending'
        if trade_status in ('TRADE_SUCCESS', 'TRADE_FINISHED'):
            status = 'success'
        elif trade_status in ('TRADE_CLOSED',):
            status = 'cancelled'
        elif trade_status == 'WAIT_BUYER_PAY':
            status = 'processing'
        return ChannelResult(
            status=status,
            transaction_id=resp.get('trade_no') or transaction_id,
            raw=result if isinstance(result, dict) else {},
        )

    def refund(self, *, payment_no: str, refund_no: str, refund_amount, total_amount, reason: str = '') -> ChannelResult:
        result = self.client.api_alipay_trade_refund(
            out_trade_no=payment_no,
            refund_amount=f'{float(refund_amount):.2f}',
            out_request_no=refund_no,
            refund_reason=reason or '退款',
        )
        resp = result.get('alipay_trade_refund_response', result) if isinstance(result, dict) else {}
        ok = str(resp.get('code', '')) in ('10000', '')
        return ChannelResult(status='success' if ok else 'failed', raw=result if isinstance(result, dict) else {})


class WechatPayChannel(BaseChannel):
    """微信支付 APIv3：Native + 付款码。"""

    channel = 'wechat_pay'

    def __init__(self):
        self.mchid = _cfg('WECHAT_PAY_MCHID')
        self.appid = _cfg('WECHAT_PAY_APPID') or _cfg('WECHAT_APP_ID')
        self.api_v3_key = _cfg('WECHAT_PAY_API_V3_KEY')
        self.serial_no = _cfg('WECHAT_PAY_SERIAL_NO')
        self.private_key = _cfg('WECHAT_PAY_PRIVATE_KEY')
        self.notify_url = _cfg('WECHAT_PAY_NOTIFY_URL')
        if not all([self.mchid, self.appid, self.api_v3_key, self.serial_no, self.private_key]):
            raise RuntimeError(
                '微信商户未配置 WECHAT_PAY_MCHID/APPID/API_V3_KEY/SERIAL_NO/PRIVATE_KEY'
            )

    def _sign(self, message: str) -> str:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding
        import base64

        key = serialization.load_pem_private_key(self.private_key.encode('utf-8'), password=None)
        signature = key.sign(message.encode('utf-8'), padding.PKCS1v15(), hashes.SHA256())
        return base64.b64encode(signature).decode('utf-8')

    def _authorization(self, method: str, path: str, body: str = '') -> str:
        timestamp = str(int(time.time()))
        nonce = uuid.uuid4().hex
        message = f'{method}\n{path}\n{timestamp}\n{nonce}\n{body}\n'
        signature = self._sign(message)
        return (
            f'WECHATPAY2-SHA256-RSA2048 mchid="{self.mchid}",'
            f'nonce_str="{nonce}",signature="{signature}",'
            f'timestamp="{timestamp}",serial_no="{self.serial_no}"'
        )

    def _request(self, method: str, path: str, payload: Optional[dict] = None) -> dict:
        import requests

        body = ''
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
        url = f'https://api.mch.weixin.qq.com{path}'
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
            'Authorization': self._authorization(method, path, body),
        }
        if method == 'POST':
            resp = requests.post(url, data=body.encode('utf-8'), headers=headers, timeout=20)
        else:
            resp = requests.get(url, headers=headers, timeout=20)
        data = resp.json() if resp.content else {}
        if resp.status_code >= 300:
            raise RuntimeError(f'微信接口失败({resp.status_code}): {data}')
        return data

    def create(self, *, payment_no: str, amount, subject: str, notify_url: str = '', **kwargs) -> ChannelResult:
        path = '/v3/pay/transactions/native'
        payload = {
            'appid': self.appid,
            'mchid': self.mchid,
            'description': (subject or f'订单{payment_no}')[:127],
            'out_trade_no': payment_no,
            'notify_url': notify_url or self.notify_url,
            'amount': {'total': int(round(float(amount) * 100)), 'currency': 'CNY'},
        }
        data = self._request('POST', path, payload)
        code_url = data.get('code_url')
        return ChannelResult(
            status='pending',
            pay_url=code_url,
            qr_code=code_url,
            pay_params={'out_trade_no': payment_no},
            raw=data,
        )

    def pay_barcode(
        self,
        *,
        payment_no: str,
        amount,
        subject: str,
        auth_code: str,
        notify_url: str = '',
        **kwargs,
    ) -> ChannelResult:
        path = '/v3/pay/transactions/codepay'
        payload = {
            'appid': self.appid,
            'mchid': self.mchid,
            'description': (subject or f'订单{payment_no}')[:127],
            'out_trade_no': payment_no,
            'notify_url': notify_url or self.notify_url,
            'amount': {'total': int(round(float(amount) * 100)), 'currency': 'CNY'},
            'payer': {'auth_code': str(auth_code).strip()},
            'scene_info': {'store_info': {'id': 'POS001'}},
        }
        try:
            data = self._request('POST', path, payload)
        except RuntimeError as exc:
            msg = str(exc)
            if 'USERPAYING' in msg or 'USER_PAYING' in msg:
                return ChannelResult(status='processing', raw={'error': msg})
            raise
        trade_state = data.get('trade_state') or ''
        if trade_state == 'USERPAYING':
            return ChannelResult(
                status='processing',
                transaction_id=data.get('transaction_id') or '',
                raw=data,
            )
        if trade_state in ('', 'SUCCESS') and (data.get('transaction_id') or trade_state == 'SUCCESS'):
            return ChannelResult(
                status='success',
                transaction_id=data.get('transaction_id') or '',
                raw=data,
            )
        return ChannelResult(
            status='processing',
            transaction_id=data.get('transaction_id') or '',
            raw=data,
        )

    def query(self, *, payment_no: str, transaction_id: str = '') -> ChannelResult:
        if transaction_id:
            path = f'/v3/pay/transactions/id/{transaction_id}?mchid={self.mchid}'
        else:
            path = f'/v3/pay/transactions/out-trade-no/{payment_no}?mchid={self.mchid}'
        data = self._request('GET', path)
        trade_state = data.get('trade_state')
        status = 'pending'
        if trade_state == 'SUCCESS':
            status = 'success'
        elif trade_state == 'USERPAYING':
            status = 'processing'
        elif trade_state in ('CLOSED', 'REVOKED', 'PAYERROR'):
            status = 'failed' if trade_state == 'PAYERROR' else 'cancelled'
        return ChannelResult(
            status=status,
            transaction_id=data.get('transaction_id') or transaction_id,
            raw=data,
        )


def get_channel(channel: str) -> BaseChannel:
    if channel in ('cash', 'balance'):
        return SandboxChannel(channel)

    if payment_sandbox_enabled(channel):
        return SandboxChannel(channel)

    try:
        if channel == 'alipay':
            return AlipayChannel()
        if channel == 'wechat_pay':
            return WechatPayChannel()
    except Exception as exc:
        logger.warning('支付通道 %s 初始化失败，回退沙箱: %s', channel, exc)
        return SandboxChannel(channel)

    return SandboxChannel(channel)
