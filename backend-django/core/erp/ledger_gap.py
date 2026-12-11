# -*- coding: utf-8 -*-
"""差距补齐：发票生凭证、税务底稿、银行对账、固资变动、老板看板、导出。"""
from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Optional

from django.db import transaction
from django.db.models import Count, Sum

from common.utils.excel_utils import dict_to_excel
from core.erp.ledger_book import ensure_default_book
from core.erp.ledger_model import (
    AccountBook,
    AccountSubject,
    BankStatementLine,
    FixedAsset,
    FixedAssetChange,
    JournalEntry,
    TaxEstimate,
    Voucher,
    VoucherEntry,
    VoucherTemplate,
)
from core.erp.ledger_service import (
    SUBJ_ADVANCE_PAYMENT,
    SUBJ_ADVANCE_RECEIPT,
    SUBJ_AP,
    SUBJ_AR,
    SUBJ_BANK,
    SUBJ_CASH,
    SUBJ_REVENUE,
    SUBJ_VAT_INPUT,
    SUBJ_VAT_OUTPUT,
    _entry,
    create_voucher,
    get_subject,
)
from core.erp.money_utils import to_money


def export_rows_excel(rows: list[dict]) -> str:
    if not rows:
        rows = [{'提示': '无数据'}]
    return dict_to_excel(rows)


def enhanced_period_checks(book: AccountBook, year: int, month: int) -> list[dict]:
    checks = []
    drafts = Voucher.objects.filter(
        book=book, voucher_date__year=year, voucher_date__month=month, status='draft'
    ).count()
    approved = Voucher.objects.filter(
        book=book, voucher_date__year=year, voucher_date__month=month, status='approved'
    ).count()
    checks.append({
        'code': 'draft',
        'level': 'error' if drafts else 'ok',
        'message': f'未审核草稿 {drafts} 张' if drafts else '无草稿凭证',
        'count': drafts,
    })
    checks.append({
        'code': 'approved_unposted',
        'level': 'error' if approved else 'ok',
        'message': f'已审未记账 {approved} 张' if approved else '无待记账凭证',
        'count': approved,
    })
    # 断号：同月同凭证字编号不连续
    numbers = list(
        Voucher.objects.filter(
            book=book, voucher_date__year=year, voucher_date__month=month
        )
        .exclude(status='void')
        .values_list('number', flat=True)
    )
    gaps = 0
    by_prefix: dict[str, list[int]] = {}
    for n in numbers:
        parts = str(n).rsplit('-', 1)
        if len(parts) == 2 and parts[1].isdigit():
            by_prefix.setdefault(parts[0], []).append(int(parts[1]))
    for seqs in by_prefix.values():
        seqs.sort()
        for i in range(1, len(seqs)):
            if seqs[i] - seqs[i - 1] > 1:
                gaps += 1
    checks.append({
        'code': 'number_gap',
        'level': 'warning' if gaps else 'ok',
        'message': f'凭证号断号 {gaps} 处' if gaps else '凭证号连续',
        'count': gaps,
    })
    unmatched = BankStatementLine.objects.filter(
        book=book,
        entry_date__year=year,
        entry_date__month=month,
        is_matched=False,
        is_deleted=False,
    ).count()
    # S84：有未勾对即阻断关账（无对账单时 count=0，不误拦）
    checks.append({
        'code': 'bank_unmatched',
        'level': 'error' if unmatched else 'ok',
        'message': f'银行对账单未勾对 {unmatched} 笔' if unmatched else '银行对账已齐',
        'count': unmatched,
    })

    stmt_exists = BankStatementLine.objects.filter(
        book=book,
        entry_date__year=year,
        entry_date__month=month,
        is_deleted=False,
    ).exists()
    if stmt_exists:
        from core.erp.bank_recon_service import bank_reconciliation_statement

        recon = bank_reconciliation_statement(book=book, year=year, month=month)
        recon_diff = to_money(recon.get('diff') or 0)
        checks.append({
            'code': 'bank_recon_diff',
            'level': 'error' if recon_diff != 0 else 'ok',
            'message': (
                '银行存款余额调节表平衡'
                if recon_diff == 0
                else f'银行存款余额调节表不平衡，差额 {recon_diff}'
            ),
            'diff': str(recon_diff),
        })
    else:
        checks.append({
            'code': 'bank_recon_diff',
            'level': 'ok',
            'message': '本期无银行对账单，跳过调节表检查',
            'diff': '0',
        })

    # S84：往来未结 vs 应收/应付总账（不含预收预付科目）
    # S117/审计#15：汇总口径下个别客商错配可互相抵消——不一致时输出
    # 逐客商差异明细（top 5）定位错配；并补预收/预付科目并列对比（审计#14）
    from calendar import monthrange as _mr

    ar_rows = []
    ap_rows = []
    try:
        from core.erp.arap_service import list_open_items

        ar_rows = list_open_items(direction='receivable', include_advance=False)
        ap_rows = list_open_items(direction='payable', include_advance=False)
    except Exception:
        pass
    biz_ar = to_money(sum((Decimal(str(r.get('open_amount') or 0)) for r in ar_rows), Decimal('0')))
    biz_ap = to_money(sum((Decimal(str(r.get('open_amount') or 0)) for r in ap_rows), Decimal('0')))

    def _gl_net(code: str, *, asset_like: bool) -> Decimal:
        subj = AccountSubject.objects.filter(book=book, code=code).first()
        if not subj:
            return to_money(0)
        end = date(year, month, _mr(year, month)[1])
        agg = VoucherEntry.objects.filter(
            voucher__book=book,
            subject=subj,
            voucher__voucher_date__lte=end,
        ).exclude(voucher__status='void').aggregate(
            d=Sum('debit_amount'), c=Sum('credit_amount')
        )
        debit = to_money(agg['d'] or 0)
        credit = to_money(agg['c'] or 0)
        return to_money(debit - credit) if asset_like else to_money(credit - debit)

    def _gl_partner_nets(code: str, *, asset_like: bool) -> dict:
        """总账侧按客商辅助维分组的净额：{partner_id: net}。"""
        subj = AccountSubject.objects.filter(book=book, code=code).first()
        if not subj:
            return {}
        end = date(year, month, _mr(year, month)[1])
        for f in ('aux_customer_id', 'aux_supplier_id'):
            rows = VoucherEntry.objects.filter(
                voucher__book=book,
                subject=subj,
                voucher__voucher_date__lte=end,
                voucher__status__in=['posted', 'approved', 'draft'],
            ).exclude(voucher__status='void').exclude(**{f'{f}__isnull': True}).exclude(**{f: ''})
            if rows.exists():
                agg = rows.values(f).annotate(d=Sum('debit_amount'), c=Sum('credit_amount'))
                nets = {}
                for r in agg:
                    net = to_money(r['d'] or 0) - to_money(r['c'] or 0)
                    nets[str(r[f])] = to_money(net) if asset_like else to_money(-net)
                return nets
        return {}

    gl_ar = _gl_net(SUBJ_AR, asset_like=True)
    gl_ap = _gl_net(SUBJ_AP, asset_like=False)
    ar_diff = abs(biz_ar - gl_ar)
    ap_diff = abs(biz_ap - gl_ap)
    arap_ok = ar_diff <= Decimal('0.01') and ap_diff <= Decimal('0.01')

    message = (
        '往来未结与应收应付总账一致'
        if arap_ok
        else (
            f'往来与总账不一致：应收业务 {biz_ar}/总账 {gl_ar}（差 {ar_diff}），'
            f'应付业务 {biz_ap}/总账 {gl_ap}（差 {ap_diff}）'
        )
    )

    # 逐客商明细：子账 per-partner open vs 总账按 aux 维净额，top 差异 5 家
    mismatch_details = []
    if not arap_ok:
        from core.erp.base_model import Client, Supplier

        ar_by_partner = {}
        for r in ar_rows:
            pid = str(r.get('partner_id') or '')
            ar_by_partner[pid] = ar_by_partner.get(pid, Decimal('0')) + Decimal(
                str(r.get('open_amount') or 0)
            )
        ap_by_partner = {}
        for r in ap_rows:
            pid = str(r.get('partner_id') or '')
            ap_by_partner[pid] = ap_by_partner.get(pid, Decimal('0')) + Decimal(
                str(r.get('open_amount') or 0)
            )
        gl_ar_partners = _gl_partner_nets(SUBJ_AR, asset_like=True)
        gl_ap_partners = _gl_partner_nets(SUBJ_AP, asset_like=False)
        diffs = []
        name_of = {}
        for c in Client.objects.only('id', 'name'):
            name_of[str(c.id)] = c.name
        for s in Supplier.objects.only('id', 'name'):
            name_of[str(s.id)] = s.name
        for pid, biz in ar_by_partner.items():
            gl = gl_ar_partners.get(pid, Decimal('0'))
            d = abs(to_money(biz) - gl)
            if d > Decimal('0.01'):
                diffs.append(('应收', pid, name_of.get(pid, pid), to_money(biz), gl, d))
        for pid, biz in ap_by_partner.items():
            gl = gl_ap_partners.get(pid, Decimal('0'))
            d = abs(to_money(biz) - gl)
            if d > Decimal('0.01'):
                diffs.append(('应付', pid, name_of.get(pid, pid), to_money(biz), gl, d))
        diffs.sort(key=lambda x: x[5], reverse=True)
        mismatch_details = [
            {
                'direction': dr, 'partner_id': pid, 'partner_name': nm,
                'biz_open': str(b), 'gl_net': str(g), 'diff': str(d),
            }
            for dr, pid, nm, b, g, d in diffs[:5]
        ]
        if mismatch_details:
            message += f'；差异客商 top{len(mismatch_details)}：' + '；'.join(
                f"{x['direction']}/{x['partner_name']} 差 {x['diff']}" for x in mismatch_details
            )
            message += '（其余可能被汇总抵消，见明细）'

    checks.append({
        'code': 'arap_gl',
        'level': 'error' if not arap_ok else 'ok',
        'message': message,
        'biz_ar': str(biz_ar),
        'gl_ar': str(gl_ar),
        'biz_ap': str(biz_ap),
        'gl_ap': str(gl_ap),
        'partner_mismatches': mismatch_details,
    })

    # S117/审计#14：预收/预付科目级并列对比（warn 级，不阻断月结，
    # 先并行观察业务预收池与总账科目口径差）
    try:
        from core.erp.arap_service import advance_pool_total

        biz_adv_receipt = advance_pool_total(direction='receivable')
        biz_adv_payment = advance_pool_total(direction='payable')
    except Exception:
        biz_adv_receipt = biz_adv_payment = to_money(0)
    gl_advance_receipt = _gl_net(SUBJ_ADVANCE_RECEIPT, asset_like=False)
    gl_advance_payment = _gl_net(SUBJ_ADVANCE_PAYMENT, asset_like=True)
    adv_receipt_diff = abs(biz_adv_receipt - gl_advance_receipt)
    adv_payment_diff = abs(biz_adv_payment - gl_advance_payment)
    adv_ok = adv_receipt_diff <= Decimal('0.01') and adv_payment_diff <= Decimal('0.01')
    checks.append({
        'code': 'advance_gl',
        'level': 'ok' if adv_ok else 'warn',
        'message': (
            '预收预付池与总账科目一致'
            if adv_ok
            else (
                f'预收预付与总账存在口径差（并列核对，不阻断）：'
                f'预收业务 {biz_adv_receipt}/科目2203 {gl_advance_receipt}（差 {adv_receipt_diff}），'
                f'预付业务 {biz_adv_payment}/科目1123 {gl_advance_payment}（差 {adv_payment_diff}）'
            )
        ),
        'biz_advance_receipt': str(biz_adv_receipt),
        'gl_advance_receipt': str(gl_advance_receipt),
        'biz_advance_payment': str(biz_adv_payment),
        'gl_advance_payment': str(gl_advance_payment),
    })

    # 资产负债表恒等式：资产 = 负债 + 所有者权益（月末）
    from calendar import monthrange

    from core.erp.ledger_reports import balance_sheet

    as_of = date(year, month, monthrange(year, month)[1])
    sheet = balance_sheet(book=book, as_of=as_of)
    bs_ok = bool(sheet.get('balanced'))
    diff = sheet.get('diff', 0)
    hint = sheet.get('hint') or ''
    checks.append({
        'code': 'bs_identity',
        'level': 'error' if not bs_ok else 'ok',
        'message': (
            '资产负债表平衡（资产=负债+权益）'
            if bs_ok
            else (hint or f'资产负债表不平衡，差额 {diff}')
        ),
        'diff': diff,
        'total_assets': sheet.get('total_assets'),
        'total_liability_equity': sheet.get('total_liability_equity'),
    })

    # 本月凭证借贷试算
    agg = VoucherEntry.objects.filter(
        voucher__book=book,
        voucher__voucher_date__year=year,
        voucher__voucher_date__month=month,
    ).exclude(voucher__status='void').aggregate(
        d=Sum('debit_amount'), c=Sum('credit_amount')
    )
    td, tc = to_money(agg['d'] or 0), to_money(agg['c'] or 0)
    trial_ok = td == tc
    checks.append({
        'code': 'trial_balance',
        'level': 'error' if not trial_ok else 'ok',
        'message': (
            '本月凭证借贷平衡'
            if trial_ok
            else f'本月凭证借贷不平衡：借 {td} / 贷 {tc}'
        ),
        'total_debit': str(td),
        'total_credit': str(tc),
    })

    # 日记账 vs 总账：已生成凭证的日记账收支应与现金/银行科目本期发生一致
    for jtype, subj_code, label in (
        ('cash', SUBJ_CASH, '现金'),
        ('bank', SUBJ_BANK, '银行'),
    ):
        j_qs = JournalEntry.objects.filter(
            book=book,
            journal_type=jtype,
            entry_date__year=year,
            entry_date__month=month,
            voucher_id__isnull=False,
        )
        j_in = to_money(j_qs.filter(direction='in').aggregate(s=Sum('amount'))['s'] or 0)
        j_out = to_money(j_qs.filter(direction='out').aggregate(s=Sum('amount'))['s'] or 0)
        subj = AccountSubject.objects.filter(book=book, code=subj_code).first()
        if not subj:
            continue
        gl = VoucherEntry.objects.filter(
            voucher__book=book,
            voucher__voucher_date__year=year,
            voucher__voucher_date__month=month,
            subject=subj,
        ).exclude(voucher__status='void').aggregate(
            d=Sum('debit_amount'), c=Sum('credit_amount')
        )
        gl_debit = to_money(gl['d'] or 0)
        gl_credit = to_money(gl['c'] or 0)
        # 资产类：收入记借、支出记贷
        diff_in = abs(j_in - gl_debit)
        diff_out = abs(j_out - gl_credit)
        ok = diff_in <= Decimal('0.01') and diff_out <= Decimal('0.01')
        checks.append({
            'code': f'journal_gl_{jtype}',
            'level': 'warning' if not ok else 'ok',
            'message': (
                f'{label}日记账与总账一致'
                if ok
                else (
                    f'{label}日记账与总账不一致：日记账收 {j_in}/支 {j_out}，'
                    f'总账借 {gl_debit}/贷 {gl_credit}'
                )
            ),
            'journal_in': str(j_in),
            'journal_out': str(j_out),
            'gl_debit': str(gl_debit),
            'gl_credit': str(gl_credit),
        })
    return checks


@transaction.atomic
def create_voucher_from_tax_invoice(invoice, *, book: Optional[AccountBook] = None, creator=None):
    """销项/进项发票一键生成凭证（价税分离模板）。"""
    book = book or ensure_default_book()
    direction = getattr(invoice, 'direction', None) or getattr(invoice, 'invoice_type', '') or ''
    amount = to_money(getattr(invoice, 'amount', 0) or 0)
    tax = to_money(getattr(invoice, 'tax_amount', 0) or 0)
    total = to_money(getattr(invoice, 'total_amount', None) or (amount + tax))
    inv_no = getattr(invoice, 'invoice_no', None) or getattr(invoice, 'number', '') or str(invoice.id)
    inv_date = getattr(invoice, 'invoice_date', None) or date.today()
    if hasattr(inv_date, 'date'):
        inv_date = inv_date.date()

    is_sales = str(direction).lower() in ('sales', 'out', '销项', 'output')
    summary = f'发票 {inv_no}'
    if is_sales:
        ar = get_subject(SUBJ_AR, book=book)
        income = get_subject(SUBJ_REVENUE, book=book)
        entries = [_entry(ar, debit=total, summary=summary)]
        if tax > 0:
            output = get_subject(SUBJ_VAT_OUTPUT, book=book)
            entries.append(_entry(income, credit=amount, summary=summary))
            entries.append(_entry(output, credit=tax, summary=summary))
        else:
            entries.append(_entry(income, credit=total, summary=summary))
        source_type = 'tax_invoice_sales'
    else:
        expense_or_inv = get_subject('1405', book=book)  # 存货/采购
        ap = get_subject(SUBJ_AP, book=book)
        entries = []
        if tax > 0:
            vat_in = get_subject(SUBJ_VAT_INPUT, book=book)
            entries.append(_entry(expense_or_inv, debit=amount, summary=summary))
            entries.append(_entry(vat_in, debit=tax, summary=summary))
            entries.append(_entry(ap, credit=total, summary=summary))
        else:
            entries.append(_entry(expense_or_inv, debit=total, summary=summary))
            entries.append(_entry(ap, credit=total, summary=summary))
        source_type = 'tax_invoice_purchase'

    return create_voucher(
        voucher_date=inv_date,
        summary=summary,
        entries=entries,
        source_type=source_type,
        source_id=str(invoice.id),
        source_number=inv_no,
        status='posted',
        book=book,
        creator=creator,
        voucher_word='转',
        auto_post=True,
    )


def build_tax_worksheet(*, book: Optional[AccountBook] = None, year: int, month: int) -> dict:
    """增值税申报底稿（从科目发生额取数）。"""
    book = book or ensure_default_book()
    start = date(year, month, 1)
    end = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)

    def _subj_net(code: str) -> Decimal:
        subj = AccountSubject.objects.filter(book=book, code=code).first()
        if not subj:
            return Decimal('0')
        agg = VoucherEntry.objects.filter(
            voucher__book=book,
            voucher__status='posted',
            voucher__voucher_date__gte=start,
            voucher__voucher_date__lt=end,
            subject=subj,
        ).aggregate(d=Sum('debit_amount'), c=Sum('credit_amount'))
        return to_money((agg['c'] or 0) - (agg['d'] or 0)) if subj.balance_direction == 'credit' else to_money(
            (agg['d'] or 0) - (agg['c'] or 0)
        )

    output_tax = abs(_subj_net(SUBJ_VAT_OUTPUT))
    input_tax = abs(_subj_net(SUBJ_VAT_INPUT))
    payable = to_money(max(output_tax - input_tax, Decimal('0')))
    surcharge_rate = Decimal('12')  # 城建+教育附加简化 12%
    surcharge = to_money(payable * surcharge_rate / Decimal('100'))

    TaxEstimate.objects.update_or_create(
        book=book,
        tax_type='vat',
        year=year,
        month=month,
        defaults={
            'input_amount': input_tax,
            'output_amount': output_tax,
            'tax_rate': Decimal('13'),
            'estimated_tax': payable,
            'remark': f'附加税测算 {surcharge}',
        },
    )
    return {
        'year': year,
        'month': month,
        'output_vat': output_tax,
        'input_vat': input_tax,
        'vat_payable': payable,
        'surcharge': surcharge,
        'total_tax': to_money(payable + surcharge),
    }


def match_bank_statement(line_id: str, journal_id: str, *, book: Optional[AccountBook] = None, request=None):
    """
    已迁移到 `core.erp.bank_recon_service.match_bank_statement`（FIN-P1-04）。

    旧实现缺方向校验和日记账反向唯一性校验，会把同一条日记账重复勾到多张对账单，
    导致未达账项凭空消失。这里只保留转发，避免出现两套口径。
    """
    from core.erp.bank_recon_service import match_bank_statement as _impl

    return _impl(line_id, journal_id, book=book, request=request)


def bank_reconciliation_summary(*, book: Optional[AccountBook] = None, year: int, month: int) -> dict:
    """
    已迁移到 `core.erp.bank_recon_service.bank_reconciliation_statement`（FIN-P1-04）。

    旧实现按 `Sum('amount')` 直接相减，不区分收支方向、没有未达账项概念，
    差额恒不等于 0。这里只保留转发。
    """
    from core.erp.bank_recon_service import bank_reconciliation_statement as _impl

    return _impl(book=book, year=year, month=month)


@transaction.atomic
def record_fixed_asset_change(
    *,
    book: AccountBook,
    asset: FixedAsset,
    change_type: str,
    change_date: date,
    amount: Decimal,
    dept_name: str = '',
    remark: str = '',
    creator=None,
) -> FixedAssetChange:
    change = FixedAssetChange.objects.create(
        book=book,
        asset=asset,
        change_type=change_type,
        change_date=change_date,
        amount=to_money(amount),
        dept_name=dept_name or '',
        remark=remark or None,
        sys_creator=creator,
    )
    if change_type == 'dispose':
        asset.status = 'disposed'
        asset.save(update_fields=['status', 'sys_update_datetime'])
        # 借累计折旧/贷固定资产 + 清理损益简化：借管理费用贷固定资产净值
        depr = AccountSubject.objects.filter(book=book, code='1602').first()
        if not depr:
            depr = AccountSubject.objects.create(
                book=book,
                code='1602',
                name='累计折旧',
                subject_type='asset',
                balance_direction='credit',
                level=1,
                is_leaf=True,
                is_system=True,
            )
        # 用管理费用冲净值
        from core.erp.ledger_service import SUBJ_ADMIN_EXPENSE

        expense = get_subject(SUBJ_ADMIN_EXPENSE, book=book)
        # 无固定资产科目时用 1601
        fa_subj = AccountSubject.objects.filter(book=book, code='1601').first()
        if not fa_subj:
            fa_subj = AccountSubject.objects.create(
                book=book,
                code='1601',
                name='固定资产',
                subject_type='asset',
                balance_direction='debit',
                level=1,
                is_leaf=True,
                is_system=True,
            )
        net = to_money(asset.original_value) - to_money(asset.accumulated_depr)
        summary = f'固定资产清理 {asset.code}'
        entries = [
            _entry(depr, debit=to_money(asset.accumulated_depr), summary=summary),
            _entry(expense, debit=net, summary=summary),
            _entry(fa_subj, credit=to_money(asset.original_value), summary=summary),
        ]
        voucher = create_voucher(
            voucher_date=change_date,
            summary=summary,
            entries=entries,
            source_type='fixed_asset_depr',
            source_id=str(change.id),
            status='posted',
            book=book,
            creator=creator,
            voucher_word='转',
            auto_post=True,
        )
        change.voucher = voucher
        change.save(update_fields=['voucher', 'sys_update_datetime'])
    elif change_type == 'transfer' and dept_name:
        asset.dept_name = dept_name
        asset.save(update_fields=['dept_name', 'sys_update_datetime'])
    return change


def boss_dashboard(*, book: Optional[AccountBook] = None) -> dict:
    from core.erp.ledger_reports import income_statement
    from core.erp.ledger_service import subject_balance_sheet

    book = book or ensure_default_book()
    today = date.today()
    bals = subject_balance_sheet(book=book, year=today.year, month=today.month)
    cash = Decimal('0')
    ar = Decimal('0')
    ap = Decimal('0')
    for r in bals:
        code = r['subject_code']
        closing = to_money(r['closing_debit']) - to_money(r['closing_credit'])
        if code in ('1001', '1002') or code.startswith('100'):
            cash += closing
        if code.startswith('1122'):
            ar += closing
        if code.startswith('2202'):
            ap += abs(to_money(r['closing_credit']) - to_money(r['closing_debit']))
    pl = income_statement(book=book, year=today.year, month=today.month)
    draft_n = Voucher.objects.filter(book=book, status='draft').count()
    approved_n = Voucher.objects.filter(book=book, status='approved').count()
    return {
        'book_id': str(book.id),
        'book_name': book.name,
        'as_of': today.isoformat(),
        'cash_balance': to_money(cash),
        'receivable': to_money(ar),
        'payable': to_money(ap),
        'net_profit_ytd': pl.get('net_profit', 0),
        'pending_approve': draft_n,
        'pending_post': approved_n,
        'income_lines': pl.get('lines', []),
    }


def boss_dashboard_export_rows(*, book: Optional[AccountBook] = None) -> list[dict]:
    """
    与 boss_dashboard 同口径导出：
    - 首行 KPI 摘要
    - 随后利润表行（若有）
    """
    data = boss_dashboard(book=book)
    rows: list[dict] = [
        {
            '区块': 'KPI',
            '项目': '账套',
            '金额': data.get('book_name') or '',
            '备注': f"截止 {data.get('as_of') or ''}",
        },
        {
            '区块': 'KPI',
            '项目': '本年累计利润',
            '金额': float(to_money(data.get('net_profit_ytd') or 0)),
            '备注': '',
        },
        {
            '区块': 'KPI',
            '项目': '现金/银行余额',
            '金额': float(to_money(data.get('cash_balance') or 0)),
            '备注': '',
        },
        {
            '区块': 'KPI',
            '项目': '应收余额',
            '金额': float(to_money(data.get('receivable') or 0)),
            '备注': '',
        },
        {
            '区块': 'KPI',
            '项目': '应付余额',
            '金额': float(to_money(data.get('payable') or 0)),
            '备注': '',
        },
        {
            '区块': 'KPI',
            '项目': '待审核凭证',
            '金额': int(data.get('pending_approve') or 0),
            '备注': '',
        },
        {
            '区块': 'KPI',
            '项目': '待记账凭证',
            '金额': int(data.get('pending_post') or 0),
            '备注': '',
        },
    ]
    for line in data.get('income_lines') or []:
        name = (
            line.get('line_name')
            or line.get('name')
            or line.get('title')
            or line.get('line_code')
            or ''
        )
        amount = line.get('amount')
        if amount is None:
            amount = line.get('value')
        if amount is None:
            amount = line.get('balance')
        rows.append({
            '区块': '利润表',
            '项目': str(name),
            '金额': float(to_money(amount or 0)),
            '备注': str(line.get('line_code') or line.get('code') or ''),
        })
    return rows


def save_voucher_template(
    *,
    book: AccountBook,
    name: str,
    voucher_word: str = '记',
    summary: str = '',
    entries: list = None,
    creator=None,
) -> VoucherTemplate:
    obj = VoucherTemplate(
        book=book,
        name=name,
        voucher_word=voucher_word or '记',
        summary=summary or '',
        entries=entries or [],
    )
    if creator is not None:
        obj.sys_creator = creator
    obj.save()
    return obj
