# -*- coding: utf-8 -*-
"""税务发票服务"""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.erp.invoice_model import TaxInvoice, TaxInvoiceAttachment, TaxInvoiceItem
from core.erp.money_utils import to_money, to_qty, to_rate
from core.file_manager.file_manager_model import FileManager


def _recalc_header(invoice: TaxInvoice):
    amount = to_money(0)
    tax = to_money(0)
    for item in invoice.items.all():
        amount += to_money(item.amount)
        tax += to_money(item.tax_amount)
    invoice.amount = amount
    invoice.tax_amount = tax
    invoice.total_amount = to_money(amount + tax)
    invoice.save(update_fields=['amount', 'tax_amount', 'total_amount', 'sys_update_datetime'])


def _save_items(invoice: TaxInvoice, items: list):
    invoice.items.all().delete()
    for row in items or []:
        TaxInvoiceItem.objects.create(
            invoice=invoice,
            goods_name=row.get('goods_name') or '',
            goods_id=row.get('goods_id'),
            spec=row.get('spec'),
            unit_name=row.get('unit_name'),
            quantity=to_qty(row.get('quantity') or 0),
            price=to_money(row.get('price') or 0, '0.0001'),
            amount=to_money(row.get('amount') or 0),
            tax_rate=to_rate(row.get('tax_rate') or 0),
            tax_amount=to_money(row.get('tax_amount') or 0),
            remark=row.get('remark'),
        )
    if items:
        _recalc_header(invoice)


def _sync_attachments(invoice: TaxInvoice, attachment_ids: list | None, creator=None):
    """按 file_id 列表重建附件（保序）。None 表示不改。"""
    if attachment_ids is None:
        return

    ids = [str(x).strip() for x in attachment_ids if str(x).strip()]
    invoice.attachments.all().delete()
    if not ids:
        return

    files = {
        str(f.id): f
        for f in FileManager.objects.filter(id__in=ids, type='file', is_deleted=False)
    }
    for idx, file_id in enumerate(ids):
        fobj = files.get(file_id)
        if not fobj:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'附件不存在: {file_id}')
        att = TaxInvoiceAttachment(
            invoice=invoice,
            file=file_id,
            name=fobj.name or file_id,
            file_ext=fobj.file_ext,
            mime_type=fobj.mime_type,
            sort=idx,
        )
        if creator is not None:
            att.sys_creator = creator
        att.save()


def add_attachment(invoice: TaxInvoice, file_id: str, name: str | None = None, sort: int = 0, creator=None):
    fobj = FileManager.objects.filter(id=file_id, type='file', is_deleted=False).first()
    if not fobj:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '附件文件不存在', status_code=404)
    att = TaxInvoiceAttachment(
        invoice=invoice,
        file=str(fobj.id),
        name=name or fobj.name or str(fobj.id),
        file_ext=fobj.file_ext,
        mime_type=fobj.mime_type,
        sort=sort,
    )
    if creator is not None:
        att.sys_creator = creator
    att.save()
    return att


def _inherit_project_from_docs(data: dict) -> dict:
    """从关联出库/入库继承核算项目号。"""
    if data.get('project_id'):
        return data
    sales_out_id = data.get('sales_out_id')
    purchase_in_id = data.get('purchase_in_id')
    if sales_out_id:
        from core.erp.sales_model import SalesOut

        src = SalesOut.objects.filter(id=sales_out_id, is_deleted=False).only(
            'project_id', 'project_name'
        ).first()
        if src and src.project_id:
            data['project_id'] = str(src.project_id)
            data['project_name'] = src.project_name or data.get('project_name')
            return data
    if purchase_in_id:
        from core.erp.purchase_model import PurchaseIn

        src = PurchaseIn.objects.filter(id=purchase_in_id, is_deleted=False).only(
            'project_id', 'project_name'
        ).first()
        if src and src.project_id:
            data['project_id'] = str(src.project_id)
            data['project_name'] = src.project_name or data.get('project_name')
    return data


@transaction.atomic
def build_invoice_identity_key(
    *,
    direction: str,
    invoice_code: str | None,
    invoice_no: str | None,
    seller_tax_no: str | None,
) -> str:
    """税票防重键：方向|代码|号码|销方税号。"""
    code = (invoice_code or '').strip() or '-'
    no = (invoice_no or '').strip()
    seller = (seller_tax_no or '').strip() or '-'
    if not no:
        return ''
    return f'{direction}|{code}|{no}|{seller}'


def assert_invoice_identity_unique(invoice: TaxInvoice, *, exclude_id: str | None = None) -> None:
    key = build_invoice_identity_key(
        direction=invoice.direction,
        invoice_code=invoice.invoice_code,
        invoice_no=invoice.invoice_no,
        seller_tax_no=invoice.seller_tax_no,
    )
    invoice.identity_key = key or None
    if not key or invoice.status == 'void' or invoice.is_deleted:
        invoice.identity_key = None
        return
    qs = TaxInvoice.objects.filter(identity_key=key, is_deleted=False).exclude(status='void')
    if exclude_id:
        qs = qs.exclude(id=exclude_id)
    if qs.exists():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'税票已存在（号码 {invoice.invoice_no}），禁止重复登记',
            data={'identity_key': key},
        )


def create_invoice(data: dict, creator=None) -> TaxInvoice:
    items = data.pop('items', []) or []
    attachment_ids = data.pop('attachment_ids', None)
    if data.get('direction') not in dict(TaxInvoice.DIRECTION_CHOICES):
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '发票方向无效')

    amount = to_money(data.pop('amount', 0) or 0)
    tax_amount = to_money(data.pop('tax_amount', 0) or 0)
    total_amount = to_money(data.pop('total_amount', 0) or 0)
    tax_rate = to_rate(data.pop('tax_rate', 0) or 0)
    data.pop('number', None)
    data = _inherit_project_from_docs(data)
    is_red = bool(data.get('is_red') or data.get('status') == 'red')
    original_id = data.get('original_invoice_id')
    if is_red and not original_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '红字发票须关联原蓝字发票')
    if original_id:
        orig = TaxInvoice.objects.filter(id=original_id, is_deleted=False).first()
        if not orig:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '原蓝字发票不存在', status_code=404)
        if orig.is_red or orig.status == 'red':
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '不能以红字发票作为原票')
        data['is_red'] = True

    invoice = TaxInvoice(
        number=TaxInvoice.get_number(),
        status='red' if is_red else 'draft',
        amount=amount,
        tax_amount=tax_amount,
        total_amount=total_amount,
        tax_rate=tax_rate,
        **{k: v for k, v in data.items() if k != 'status'},
    )
    if is_red:
        invoice.is_red = True
        invoice.status = 'red'
    if creator is not None:
        invoice.sys_creator = creator
    assert_invoice_identity_unique(invoice)
    invoice.save()
    # CharField 主键 default=uuid.uuid4 时内存中可能仍是 UUID，统一成 str 避免响应校验失败
    invoice.id = str(invoice.id)
    if items:
        _save_items(invoice, [i if isinstance(i, dict) else i.dict() for i in items])
    if attachment_ids is not None:
        _sync_attachments(invoice, attachment_ids, creator=creator)
    return invoice


@transaction.atomic
def update_invoice(invoice: TaxInvoice, data: dict) -> TaxInvoice:
    if invoice.status == 'void':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废发票不可修改')
    items = data.pop('items', None)
    attachment_ids = data.pop('attachment_ids', None)
    data = _inherit_project_from_docs(data)
    for key, value in data.items():
        if key in ('amount', 'tax_amount', 'total_amount'):
            setattr(invoice, key, to_money(value or 0))
        elif key == 'tax_rate':
            setattr(invoice, key, to_rate(value or 0))
        else:
            setattr(invoice, key, value)
    if invoice.is_red or invoice.status == 'red':
        invoice.is_red = True
        if not invoice.original_invoice_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '红字发票须关联原蓝字发票')
    assert_invoice_identity_unique(invoice, exclude_id=str(invoice.id))
    invoice.save()
    if items is not None:
        _save_items(invoice, [i if isinstance(i, dict) else i.dict() for i in items])
    if attachment_ids is not None:
        _sync_attachments(invoice, attachment_ids)
    return invoice


def _cfg(key: str, default: str = '') -> str:
    from core.system_config.system_config_service import SystemConfigService

    return str(SystemConfigService.get_value('erp_invoice', key, default) or default).strip()


def match_tolerance():
    from decimal import Decimal

    try:
        return Decimal(str(_cfg('match_tolerance', '0.05') or '0.05'))
    except Exception:
        return Decimal('0.05')


def require_match_before_certify() -> bool:
    return _cfg('require_match_before_certify', 'true').lower() in {'1', 'true', 'yes', 'on'}


def _apply_deductible(invoice: TaxInvoice):
    """专票进项默认可抵扣；普票与销项不可认证抵扣。"""
    invoice.deductible = invoice.direction == 'input' and invoice.invoice_type == 'special'


@transaction.atomic
def update_invoice_status(invoice: TaxInvoice, status: str, remark: str = '') -> TaxInvoice:
    valid = dict(TaxInvoice.STATUS_CHOICES)
    if status == 'issued':
        status = 'registered'
    if status not in valid:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, f'无效状态: {status}')
    if invoice.status == 'void' and status != 'void':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废不可恢复')
    if status == 'certified':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请使用认证接口完成进项认证')
    old = invoice.status
    if status == 'registered':
        _apply_deductible(invoice)
        # S120/审计#22：登记即须挂来源单——销项必挂出库单、进项必挂
        # 入库单。原实现可凭空登记 registered，直接进入申报销项/进项
        # 口径（有票无货）。勾稽入口虽拦，但申报统计不看勾稽。
        if invoice.direction == 'output' and not invoice.sales_out_id:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '销项发票登记前请先关联销售出库单',
            )
        if invoice.direction == 'input' and not invoice.purchase_in_id:
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '进项发票登记前请先关联采购入库单',
            )
        # 开启单据项目必填时，登记即要求项目号（与审核态门闸对齐）
        from core.erp.project_policy import assert_doc_project_required

        assert_doc_project_required(invoice, doc_label='税务发票', new_status='approved')
    if status == 'void' and old == 'certified':
        from core.erp.ledger_service import sync_tax_invoice_certify_voucher

        sync_tax_invoice_certify_voucher(invoice, old_status='certified', new_status='void')
        invoice.certify_voucher_id = None
    invoice.status = status
    if status == 'void':
        invoice.identity_key = None
    if remark:
        invoice.remark = remark
    invoice.save()
    return invoice


def _linked_doc(invoice: TaxInvoice):
    if invoice.direction == 'input':
        if not invoice.purchase_in_id:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '进项发票请先关联采购入库单')
        from core.erp.purchase_model import PurchaseIn

        doc = PurchaseIn.objects.filter(id=invoice.purchase_in_id, is_deleted=False).prefetch_related('items').first()
        if not doc:
            raise_business_error(ErrorCode.COMMON_NOT_FOUND, '采购入库单不存在', status_code=404)
        return doc
    if not invoice.sales_out_id:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '销项发票请先关联销售出库单')
    from core.erp.sales_model import SalesOut

    doc = SalesOut.objects.filter(id=invoice.sales_out_id, is_deleted=False).prefetch_related('items').first()
    if not doc:
        raise_business_error(ErrorCode.COMMON_NOT_FOUND, '销售出库单不存在', status_code=404)
    return doc


@transaction.atomic
def match_invoice(invoice: TaxInvoice, *, force: bool = False) -> dict:
    """一票挂一单：比对价税合计与税额，容差内视为勾稽通过。"""
    if invoice.status == 'void':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废发票不可勾稽')
    if invoice.status == 'certified':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已认证发票请先作废再调整勾稽')
    from core.erp.ledger_service import _doc_tax_totals
    from core.erp.money_utils import to_money

    doc = _linked_doc(invoice)
    _net, doc_tax, doc_gross = _doc_tax_totals(doc)
    # S120/审计#24：支持部分开票——同一单据允许多张票累计勾稽。
    # 累计基数 = 已勾稽到该单据的其他票（matched/certified、非红票、
    # 非作废、排除本票）金额；比较「累计 + 本票」vs 单据总额。
    doc_filter = (
        {'sales_out_id': doc.id} if invoice.direction == 'output' else {'purchase_in_id': doc.id}
    )
    prior = TaxInvoice.objects.filter(
        **doc_filter,
        match_status='matched',
        status__in=['matched', 'certified'],
        is_red=False,
        is_deleted=False,
    ).exclude(id=invoice.id)
    prior_gross = to_money(sum((to_money(t.total_amount) for t in prior), Decimal('0')))
    prior_tax = to_money(sum((to_money(t.tax_amount or 0) for t in prior), Decimal('0')))
    # S120/审计#24：部分开票语义——累计（含本票）不超过单据金额即通过；
    # 票额不必等于单据额（允许多张票分次凑整）。超额量 > 容差才拒绝。
    cum_gross = to_money(prior_gross + to_money(invoice.total_amount))
    cum_tax = to_money(prior_tax + to_money(invoice.tax_amount or 0))
    gross_over = cum_gross - doc_gross
    tax_over = cum_tax - doc_tax
    diff = to_money(max(gross_over, tax_over, Decimal('0')))
    tol = match_tolerance()
    ok = diff <= tol
    invoice.match_diff_amount = diff
    # S82：往来主体不一致硬阻断（不可用金额强制勾稽绕过）
    if invoice.direction == 'input' and invoice.supplier_id and getattr(doc, 'supplier_id', None):
        if str(invoice.supplier_id) != str(doc.supplier_id):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '发票供应商与入库单供应商不一致，禁止勾稽',
            )
    if invoice.direction == 'output' and invoice.client_id and getattr(doc, 'client_id', None):
        if str(invoice.client_id) != str(doc.client_id):
            raise_business_error(
                ErrorCode.COMMON_VALIDATION_ERROR,
                '发票客户与出库单客户不一致，禁止勾稽',
            )
    if invoice.is_red or invoice.status == 'red':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '红字发票请走红冲关联流程，不可按蓝字勾稽')
    if invoice.verify_status in {'red', 'void'}:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'税局查验状态为 {invoice.verify_status}，禁止勾稽进申报口径',
        )
    if ok or force:
        invoice.match_status = 'matched' if ok else 'forced'
        if invoice.status in {'draft', 'issued', 'registered'}:
            invoice.status = 'matched'
        _apply_deductible(invoice)
    else:
        invoice.match_status = 'diff'
        invoice.save()
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'票单差额 {diff} 超过容差 {tol}，可核对后强制勾稽',
            data={'diff': str(diff), 'tolerance': str(tol)},
        )
    invoice.save()
    return {
        'matched': True,
        'forced': bool(force and not ok),
        'diff': str(diff),
        'doc_total': str(doc_gross),
        'doc_tax': str(doc_tax),
        'warnings': [],
        'status': invoice.status,
    }


@transaction.atomic
def certify_invoice(invoice: TaxInvoice, certify_period: str) -> TaxInvoice:
    """进项专票认证：待认证进项 → 进项税额。同一采购入库只允许一张已认证可抵扣票。"""
    period = (certify_period or '').strip()
    if len(period) != 7 or period[4] != '-':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '认证所属期格式应为 YYYY-MM')
    if invoice.direction != 'input':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '销项发票不需要进项认证')
    if invoice.status == 'void':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '已作废发票不可认证')
    # S114/审计#21：红字发票（含税局查验已红冲的）不得认证抵扣进项税——
    # 勾稽入口早已拦截（match_invoice），认证入口此前漏拦
    if invoice.is_red or invoice.status == 'red':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '红字发票不可认证抵扣')
    if invoice.verify_status in {'red', 'void'}:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f'税局查验状态为 {invoice.verify_status}，禁止认证抵扣',
        )
    if invoice.status == 'certified':
        return invoice
    _apply_deductible(invoice)
    if not invoice.deductible or invoice.invoice_type != 'special':
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '仅增值税专用发票进项可认证抵扣')
    if require_match_before_certify() and invoice.match_status not in {'matched', 'forced'}:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '请先完成票单勾稽再认证')
    from core.erp.project_policy import assert_doc_project_required

    assert_doc_project_required(invoice, doc_label='税务发票认证', new_status='approved')
    if invoice.purchase_in_id:
        dup = TaxInvoice.objects.filter(
            purchase_in_id=invoice.purchase_in_id,
            status='certified',
            deductible=True,
            is_deleted=False,
        ).exclude(id=invoice.id).exists()
        if dup:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '该采购入库已有已认证可抵扣进项，禁止重复认证')
    from django.utils import timezone

    from core.erp.ledger_service import sync_tax_invoice_certify_voucher

    old = invoice.status if invoice.status != 'certified' else 'matched'
    invoice.status = 'certified'
    invoice.certified_at = timezone.now()
    invoice.certify_period = period
    invoice.save()
    voucher = sync_tax_invoice_certify_voucher(invoice, old_status=old, new_status='certified')
    if voucher is not None:
        invoice.certify_voucher_id = voucher.id
        invoice.save(update_fields=['certify_voucher', 'sys_update_datetime'])
    return invoice


def vat_summary(period: str) -> dict:
    """申报底稿：销项计提、已登记销项、已认证进项、未认证进项。"""
    from django.db.models import Sum

    from core.erp.ledger_model import VoucherEntry
    from core.erp.ledger_service import SUBJ_VAT_INPUT, SUBJ_VAT_OUTPUT, SUBJ_VAT_PAID, ensure_default_subjects
    from core.erp.money_utils import to_money

    raw = (period or '').strip()
    if len(raw) != 7:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, '期间格式应为 YYYY-MM')
    year, month = int(raw[:4]), int(raw[5:7])
    ensure_default_subjects()

    def _posted(code: str):
        agg = VoucherEntry.objects.filter(
            voucher__status='posted',
            voucher__voucher_date__year=year,
            voucher__voucher_date__month=month,
            subject__code=code,
            is_deleted=False,
        ).aggregate(d=Sum('debit_amount'), c=Sum('credit_amount'))
        return to_money(agg['d'] or 0), to_money(agg['c'] or 0)

    out_d, out_c = _posted(SUBJ_VAT_OUTPUT)
    in_d, in_c = _posted(SUBJ_VAT_INPUT)
    paid_d, _paid_c = _posted(SUBJ_VAT_PAID)
    output_accrued = to_money(out_c - out_d)
    input_certified_gl = to_money(in_d - in_c)

    output_invoices = TaxInvoice.objects.filter(
        direction='output',
        is_deleted=False,
        invoice_date__year=year,
        invoice_date__month=month,
    ).exclude(status__in=['void', 'red']).exclude(is_red=True).exclude(
        verify_status__in=['red', 'void', 'not_found', 'mismatch']
    )
    # 红字票税额按负数冲减销项底稿
    red_output = TaxInvoice.objects.filter(
        direction='output',
        is_deleted=False,
        is_red=True,
        invoice_date__year=year,
        invoice_date__month=month,
    ).exclude(status='void')
    output_invoice_tax = to_money(output_invoices.aggregate(s=Sum('tax_amount'))['s'] or 0) - to_money(
        red_output.aggregate(s=Sum('tax_amount'))['s'] or 0
    )
    certified = TaxInvoice.objects.filter(
        direction='input',
        status='certified',
        certify_period=raw,
        is_deleted=False,
    )
    input_certified_inv = to_money(certified.aggregate(s=Sum('tax_amount'))['s'] or 0)
    pending_qs = TaxInvoice.objects.filter(
        direction='input',
        deductible=True,
        is_deleted=False,
    ).exclude(status__in=['void', 'certified', 'draft'])
    pending = [
        {
            'id': str(row.id),
            'invoice_no': row.invoice_no,
            'tax_amount': str(row.tax_amount),
            'status': row.status,
            'purchase_in_id': str(row.purchase_in_id) if row.purchase_in_id else None,
        }
        for row in pending_qs.order_by('-invoice_date')[:50]
    ]
    payable = to_money(output_accrued - input_certified_gl - paid_d)
    return {
        'period': raw,
        'output_accrued': str(output_accrued),
        'output_invoice_tax': str(output_invoice_tax),
        'output_diff': str(to_money(output_accrued - output_invoice_tax)),
        'input_certified_gl': str(input_certified_gl),
        'input_certified_invoice': str(input_certified_inv),
        'vat_paid': str(paid_d),
        'vat_payable_estimate': str(payable),
        'pending_input': pending,
    }
