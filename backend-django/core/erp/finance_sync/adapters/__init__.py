# -*- coding: utf-8 -*-
from core.erp.finance_sync.adapters.base import AdapterResult, BaseFinanceAdapter
from core.erp.finance_sync.adapters.k3cloud import K3CloudAdapter
from core.erp.finance_sync.adapters.tplus import TPlusAdapter


def get_adapter(target: str, cfg: dict) -> BaseFinanceAdapter:
    if target == "tplus":
        return TPlusAdapter(cfg)
    if target == "k3cloud":
        return K3CloudAdapter(cfg)
    raise ValueError(f"unsupported finance sync target: {target}")


__all__ = ["AdapterResult", "BaseFinanceAdapter", "K3CloudAdapter", "TPlusAdapter", "get_adapter"]
