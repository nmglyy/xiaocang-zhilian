# -*- coding: utf-8 -*-
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class VoucherPayload:
    """适配器无关的本地凭证快照"""

    external_code: str
    voucher_date: str
    summary: str
    number: str
    entries: List[Dict[str, Any]]  # remote_code, summary, debit, credit
    remote_id: str = ""


@dataclass
class AdapterResult:
    ok: bool
    skipped: bool = False
    remote_id: str = ""
    request_payload: Dict[str, Any] = field(default_factory=dict)
    response_payload: Dict[str, Any] = field(default_factory=dict)
    error: str = ""


class BaseFinanceAdapter(ABC):
    def __init__(self, cfg: dict):
        self.cfg = cfg or {}

    @abstractmethod
    def test_connection(self) -> AdapterResult:
        ...

    @abstractmethod
    def create_voucher(self, payload: VoucherPayload) -> AdapterResult:
        ...

    @abstractmethod
    def void_voucher(self, payload: VoucherPayload) -> AdapterResult:
        ...
