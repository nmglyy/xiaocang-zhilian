# -*- coding: utf-8 -*-
"""
@Desc: 承运商轨迹适配器 — mock / 通用 HTTP / 快递100
@Ref:  docs/erp-domain-roadmap-2026-11.md §8 S77/S81

环境变量：
- CARRIER_TRACK_PROVIDER=mock|http|kuaidi100  （默认 mock）
- CARRIER_TRACK_HTTP_URL=           （provider=http）
- CARRIER_TRACK_HTTP_TOKEN=
- KUAIDI100_CUSTOMER=               （provider=kuaidi100）
- KUAIDI100_KEY=
- KUAIDI100_URL=                    （可选，默认 poll.query.do）
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Optional
from urllib.parse import urlencode

import requests
from django.utils import timezone

logger = logging.getLogger(__name__)

# 常用承运商中文名 / 别名 → 快递100 com 编码
CARRIER_CODE_MAP = {
    '顺丰': 'shunfeng',
    '顺丰速运': 'shunfeng',
    'sf': 'shunfeng',
    'shunfeng': 'shunfeng',
    '中通': 'zhongtong',
    '中通快递': 'zhongtong',
    'zhongtong': 'zhongtong',
    '圆通': 'yuantong',
    '圆通速递': 'yuantong',
    'yuantong': 'yuantong',
    '韵达': 'yunda',
    '韵达快递': 'yunda',
    'yunda': 'yunda',
    '申通': 'shentong',
    '申通快递': 'shentong',
    'shentong': 'shentong',
    '极兔': 'jtexpress',
    '极兔速递': 'jtexpress',
    'jtexpress': 'jtexpress',
    '京东': 'jd',
    '京东物流': 'jd',
    'jd': 'jd',
    '邮政': 'youzhengguonei',
    '邮政快递': 'youzhengguonei',
    'ems': 'ems',
    'EMS': 'ems',
    '德邦': 'debangkuaidi',
    '德邦快递': 'debangkuaidi',
}


@dataclass
class CarrierTraceNode:
    happened_at: datetime
    node: str
    detail: str = ''


class BaseCarrierAdapter(ABC):
    @abstractmethod
    def fetch_traces(self, *, carrier: str, tracking_no: str) -> List[CarrierTraceNode]:
        ...


def resolve_carrier_code(carrier: str) -> str:
    """中文名/别名 → 快递公司编码；未知则原样小写去空格（允许直接填 com）。"""
    raw = (carrier or '').strip()
    if not raw:
        return ''
    key = raw.lower()
    if raw in CARRIER_CODE_MAP:
        return CARRIER_CODE_MAP[raw]
    if key in CARRIER_CODE_MAP:
        return CARRIER_CODE_MAP[key]
    return re.sub(r'\s+', '', key)


def _parse_happened_at(raw) -> datetime:
    if isinstance(raw, datetime):
        return raw
    if isinstance(raw, str) and raw.strip():
        text = raw.strip().replace('Z', '+00:00')
        for fmt in (
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%dT%H:%M:%S%z',
            '%Y/%m/%d %H:%M:%S',
        ):
            try:
                return datetime.strptime(text.replace('+00:00', ''), fmt.replace('%z', ''))
            except ValueError:
                continue
        try:
            return datetime.fromisoformat(text)
        except ValueError:
            pass
    return timezone.now()


def _node_from_context(context: str, *, delivered: bool = False) -> str:
    text = (context or '').strip()
    if delivered or '签收' in text or '已代收' in text:
        return '签收'
    if '揽收' in text or '收件' in text or '已收取' in text:
        return '揽收'
    if '派送' in text or '派件' in text:
        return '派送'
    if '退回' in text:
        return '退回'
    return '在途'


class MockCarrierAdapter(BaseCarrierAdapter):
    """无外部依赖：按单号确定性生成 2～3 个节点，便于联调与单测。"""

    def fetch_traces(self, *, carrier: str, tracking_no: str) -> List[CarrierTraceNode]:
        now = timezone.now()
        seed = sum(ord(c) for c in (tracking_no or '0')) % 3
        nodes = [
            CarrierTraceNode(
                happened_at=now - timedelta(hours=18 + seed),
                node='揽收',
                detail=f'{carrier} 已揽收（mock）',
            ),
            CarrierTraceNode(
                happened_at=now - timedelta(hours=6 + seed),
                node='在途',
                detail=f'运输途中 · {tracking_no[-4:] if tracking_no else ""}（mock）',
            ),
        ]
        if seed == 0:
            nodes.append(
                CarrierTraceNode(
                    happened_at=now - timedelta(minutes=30),
                    node='签收',
                    detail='已签收（mock）',
                )
            )
        return nodes


class HttpCarrierAdapter(BaseCarrierAdapter):
    """通用 HTTP：POST {carrier, tracking_no, carrier_code} → {traces:[...]}"""

    def __init__(self, url: str, token: str = ''):
        self.url = url
        self.token = token

    def fetch_traces(self, *, carrier: str, tracking_no: str) -> List[CarrierTraceNode]:
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        try:
            resp = requests.post(
                self.url,
                json={
                    'carrier': carrier,
                    'carrier_code': resolve_carrier_code(carrier),
                    'tracking_no': tracking_no,
                },
                headers=headers,
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json() or {}
        except requests.RequestException as exc:
            logger.warning('HttpCarrierAdapter 请求失败: %s', exc)
            raise
        traces = data.get('traces') or data.get('data') or []
        out: List[CarrierTraceNode] = []
        for t in traces:
            if not isinstance(t, dict):
                continue
            context = str(t.get('detail') or t.get('context') or '')
            node = str(t.get('node') or t.get('status') or '') or _node_from_context(context)
            out.append(
                CarrierTraceNode(
                    happened_at=_parse_happened_at(t.get('happened_at') or t.get('time') or t.get('ftime')),
                    node=node,
                    detail=context,
                )
            )
        return out


class Kuaidi100CarrierAdapter(BaseCarrierAdapter):
    """快递100 实时查询（企业 customer+key）。

    文档：https://api.kuaidi100.com/document/5f0ffb5ebc8da837cbd8aefc
    未配置密钥时 fetch 抛业务可读错误，不静默回退 mock（避免误以为已对接）。
    """

    DEFAULT_URL = 'https://poll.kuaidi100.com/poll/query.do'

    def __init__(self, customer: str, key: str, url: str | None = None):
        self.customer = (customer or '').strip()
        self.key = (key or '').strip()
        self.url = (url or self.DEFAULT_URL).strip()

    def fetch_traces(self, *, carrier: str, tracking_no: str) -> List[CarrierTraceNode]:
        if not self.customer or not self.key:
            raise RuntimeError('快递100未配置：请设置 KUAIDI100_CUSTOMER / KUAIDI100_KEY')
        com = resolve_carrier_code(carrier)
        if not com:
            raise RuntimeError(f'无法识别承运商编码: {carrier}')
        param = json.dumps({'com': com, 'num': tracking_no, 'resultv2': '1'}, ensure_ascii=False)
        sign = hashlib.md5(f'{param}{self.key}{self.customer}'.encode('utf-8')).hexdigest().upper()
        body = urlencode({'customer': self.customer, 'sign': sign, 'param': param})
        try:
            resp = requests.post(
                self.url,
                data=body,
                headers={'Content-Type': 'application/x-www-form-urlencoded'},
                timeout=15,
            )
            resp.raise_for_status()
            data = resp.json() or {}
        except requests.RequestException as exc:
            logger.warning('Kuaidi100 请求失败: %s', exc)
            raise

        status = str(data.get('status') or data.get('returnCode') or '')
        if status and status not in ('200', '0'):
            msg = data.get('message') or data.get('returnCode') or f'快递100返回 {status}'
            raise RuntimeError(str(msg))

        delivered = str(data.get('state') or '') in ('3', '301', '302', '303', '304') or str(
            data.get('ischeck') or ''
        ) == '1'
        rows = data.get('data') or []
        # 快递100 通常最新在前；写入时按时间升序更易读时间线
        parsed: List[CarrierTraceNode] = []
        for t in rows:
            if not isinstance(t, dict):
                continue
            context = str(t.get('context') or '')
            parsed.append(
                CarrierTraceNode(
                    happened_at=_parse_happened_at(t.get('ftime') or t.get('time')),
                    node=_node_from_context(context, delivered=False),
                    detail=context,
                )
            )
        parsed.sort(key=lambda n: n.happened_at)
        if delivered and parsed:
            last = parsed[-1]
            if last.node != '签收':
                parsed.append(
                    CarrierTraceNode(
                        happened_at=last.happened_at,
                        node='签收',
                        detail=last.detail or '已签收',
                    )
                )
            else:
                # 确保签收节点被识别（context 已含签收时 _node_from_context 已处理）
                pass
        elif delivered and not parsed:
            parsed.append(
                CarrierTraceNode(
                    happened_at=timezone.now(),
                    node='签收',
                    detail='已签收',
                )
            )
        return parsed


def get_carrier_provider() -> str:
    return (os.environ.get('CARRIER_TRACK_PROVIDER') or 'mock').strip().lower()


def get_carrier_adapter() -> BaseCarrierAdapter:
    provider = get_carrier_provider()
    if provider == 'http':
        url = os.environ.get('CARRIER_TRACK_HTTP_URL') or ''
        if not url:
            logger.warning('CARRIER_TRACK_HTTP_URL 未配置，回退 mock')
            return MockCarrierAdapter()
        return HttpCarrierAdapter(url, os.environ.get('CARRIER_TRACK_HTTP_TOKEN') or '')
    if provider in ('kuaidi100', 'kd100', '快递100'):
        return Kuaidi100CarrierAdapter(
            os.environ.get('KUAIDI100_CUSTOMER') or '',
            os.environ.get('KUAIDI100_KEY') or '',
            os.environ.get('KUAIDI100_URL') or None,
        )
    return MockCarrierAdapter()


def carrier_provider_info() -> dict:
    """只读诊断：当前 provider 与是否具备密钥（不回传密钥本身）。"""
    provider = get_carrier_provider()
    info = {'provider': provider, 'ready': True, 'hint': ''}
    if provider == 'http':
        ready = bool(os.environ.get('CARRIER_TRACK_HTTP_URL'))
        info['ready'] = ready
        info['hint'] = '' if ready else '缺少 CARRIER_TRACK_HTTP_URL'
    elif provider in ('kuaidi100', 'kd100', '快递100'):
        ready = bool(os.environ.get('KUAIDI100_CUSTOMER') and os.environ.get('KUAIDI100_KEY'))
        info['ready'] = ready
        info['hint'] = '' if ready else '缺少 KUAIDI100_CUSTOMER / KUAIDI100_KEY'
    else:
        info['hint'] = '默认 mock，联调可用；生产请切 http 或 kuaidi100'
    return info
