# -*- coding: utf-8 -*-
"""端到端单据链路时间线（S121c/审计#06，方案 A：链路时间线）。

从任一单据出发，沿已知单据关系图 BFS 双向展开：
订单 → 出入库 → 退货 / 发票 / 收付款 → 凭证（Voucher.source_*）。
每个节点输出类型/编号/日期/状态/金额，供前端时间线渲染。
"""
from __future__ import annotations

from decimal import Decimal
from typing import Optional

from core.erp.finance_model import Payment, Receipt, ReturnRefund
from core.erp.invoice_model import TaxInvoice
from core.erp.ledger_model import Voucher
from core.erp.purchase_model import PurchaseIn, PurchaseOrder, PurchaseReturn
from core.erp.sales_model import SalesOrder, SalesOut, SalesReturn

# node_type -> (Model, 日期字段, 金额字段, 编号字段)
NODE_MODELS = {
    'sales_order': (SalesOrder, 'order_date', 'total_amount', 'number'),
    'sales_out': (SalesOut, 'out_date', 'total_amount', 'number'),
    'sales_return': (SalesReturn, 'return_date', 'total_amount', 'number'),
    'purchase_order': (PurchaseOrder, 'order_date', 'total_amount', 'number'),
    'purchase_in': (PurchaseIn, 'in_date', 'total_amount', 'number'),
    'purchase_return': (PurchaseReturn, 'return_date', 'total_amount', 'number'),
    'tax_invoice': (TaxInvoice, 'invoice_date', 'total_amount', 'invoice_no'),
    'receipt': (Receipt, 'receipt_date', 'total_amount', 'number'),
    'payment': (Payment, 'payment_date', 'total_amount', 'number'),
    'return_refund': (ReturnRefund, 'refund_date', 'amount', 'number'),
    'voucher': (Voucher, 'voucher_date', 'total_debit', 'number'),
}

LABELS = {
    'sales_order': '销售订单', 'sales_out': '销售出库', 'sales_return': '销售退货',
    'purchase_order': '采购订单', 'purchase_in': '采购入库', 'purchase_return': '采购退货',
    'tax_invoice': '税务发票', 'receipt': '收款单', 'payment': '付款单',
    'return_refund': '退款单', 'voucher': '会计凭证',
}

# 下游展开边：from_type -> list[(to_type, callable(id)->qs)]
DOWNSTREAM = {
    'sales_order': [
        ('sales_out', lambda i: SalesOut.objects.filter(sales_order_id=i, is_deleted=False)),
    ],
    'sales_out': [
        ('sales_return', lambda i: SalesReturn.objects.filter(sales_out_id=i, is_deleted=False)),
        ('tax_invoice', lambda i: TaxInvoice.objects.filter(sales_out_id=i, is_deleted=False)),
        ('receipt', lambda i: Receipt.objects.filter(items__sales_out_id=i, is_deleted=False).distinct()),
    ],
    'sales_return': [
        ('return_refund', lambda i: ReturnRefund.objects.filter(sales_return_id=i, is_deleted=False)),
    ],
    'purchase_order': [
        ('purchase_in', lambda i: PurchaseIn.objects.filter(purchase_order_id=i, is_deleted=False)),
    ],
    'purchase_in': [
        ('purchase_return', lambda i: PurchaseReturn.objects.filter(purchase_in_id=i, is_deleted=False)),
        ('tax_invoice', lambda i: TaxInvoice.objects.filter(purchase_in_id=i, is_deleted=False)),
        ('payment', lambda i: Payment.objects.filter(items__purchase_in_id=i, is_deleted=False).distinct()),
    ],
    'purchase_return': [
        ('return_refund', lambda i: ReturnRefund.objects.filter(purchase_return_id=i, is_deleted=False)),
    ],
}

# 上游回溯边：from_type -> (上游字段, 上游类型)
UPSTREAM = {
    'sales_out': ('sales_order', 'sales_order'),
    'sales_return': ('sales_out', 'sales_out'),
    'sales_order': (None, None),
    'purchase_in': ('purchase_order', 'purchase_order'),
    'purchase_return': ('purchase_in', 'purchase_in'),
    'tax_invoice': ('sales_out', 'sales_out'),
    'receipt': (None, None),  # 行级上游已由下游边覆盖
    'payment': (None, None),
}

ALLOWED_TYPES = set(NODE_MODELS)


def _node(node_type: str, obj) -> dict:
    model, date_field, amount_field, number_field = NODE_MODELS[node_type]
    return {
        'node_type': node_type,
        'label': LABELS.get(node_type, node_type),
        'id': str(obj.id),
        'number': str(getattr(obj, number_field, '') or ''),
        'date': str(getattr(obj, date_field, None) or '')[:10],
        'status': str(getattr(obj, 'status', '') or ''),
        'amount': str(getattr(obj, amount_field, None) or Decimal('0')),
    }


def build_doc_chain(order_type: str, order_id: str, *, max_nodes: int = 60) -> dict:
    """从 (order_type, order_id) 出发 BFS 展开全链路。

    返回 {root, nodes: [...], edges: [[from_id, to_id], ...]}。
    未知 order_type → 400；节点数超 max_nodes 截断（防环形放大）。
    """
    from common.business_exceptions import raise_business_error
    from common.error_codes import ErrorCode

    if order_type not in ALLOWED_TYPES:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'不支持的链路根类型: {order_type}',
        )
    model, _d, _a, _n = NODE_MODELS[order_type]
    root = model.objects.filter(id=order_id, is_deleted=False).first()
    if not root:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '链路根单据不存在', status_code=404)

    nodes: dict[str, dict] = {}
    edges: list[list[str]] = []
    queue: list[tuple[str, object]] = [(order_type, root)]

    while queue and len(nodes) < max_nodes:
        ntype, obj = queue.pop(0)
        key = f'{ntype}:{obj.id}'
        if key in nodes:
            continue
        nodes[key] = _node(ntype, obj)

        # 下游展开
        for to_type, finder in DOWNSTREAM.get(ntype, []):
            for child in finder(obj.id):
                ckey = f'{to_type}:{child.id}'
                edges.append([key, ckey])
                if ckey not in nodes and len(nodes) < max_nodes:
                    queue.append((to_type, child))

        # 上游回溯（保证从中间单据也能看到全链）
        up_field, up_type = UPSTREAM.get(ntype, (None, None))
        if up_type:
            up = getattr(obj, up_field, None)
            if up is not None and not getattr(up, 'is_deleted', False):
                ukey = f'{up_type}:{up.id}'
                edges.append([ukey, key])
                if ukey not in nodes and len(nodes) < max_nodes:
                    queue.append((up_type, up))

        # 凭证（source_type/source_id 直查；类型名映射到单据类型）
        for vo in Voucher.objects.filter(
            source_id=str(obj.id), source_type__in=[ntype, ntype.replace('_', '-')], is_deleted=False
        ).exclude(status='void'):
            vkey = f'voucher:{vo.id}'
            edges.append([key, vkey])
            if vkey not in nodes and len(nodes) < max_nodes:
                queue.append(('voucher', vo))

    # 去重边
    seen_edges = set()
    unique_edges = []
    for a, b in edges:
        if (a, b) not in seen_edges:
            seen_edges.add((a, b))
            unique_edges.append([a, b])

    return {
        'root': f'{order_type}:{order_id}',
        'nodes': sorted(nodes.values(), key=lambda n: n['date'] or '9999'),
        'edges': unique_edges,
    }
