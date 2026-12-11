# -*- coding: utf-8 -*-
"""
税务发票离线识别：
1) PDF 优先抽文本（pypdf）
2) 图片 / 扫描 PDF → RapidOCR（进程内或 HTTP 旁路服务）
3) 正则抽取常见发票字段，供前端预填
"""
from __future__ import annotations

import io
import logging
import os
import re
import tempfile
from typing import Any

import httpx

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.file_manager.file_manager_model import FileManager
from core.file_manager.storage_backends import get_storage_backend
from core.system_config.system_config_service import SystemConfigService

logger = logging.getLogger(__name__)

IMAGE_EXTS = {"jpg", "jpeg", "png", "bmp", "webp", "tif", "tiff"}
PDF_EXTS = {"pdf"}


def _cfg(key: str, default: str = "") -> str:
    return str(SystemConfigService.get_value("erp_invoice", key, default) or "").strip()


def is_invoice_ocr_enabled() -> bool:
    value = _cfg("ocr_enabled", "true")
    return value.lower() in {"1", "true", "yes", "on"}


def is_tax_bureau_verify_enabled() -> bool:
    value = _cfg("tax_bureau_verify_enabled", "false")
    return value.lower() in {"1", "true", "yes", "on"}


def _read_file_bytes(file_obj: FileManager) -> bytes:
    storage = get_storage_backend()
    if getattr(file_obj, "storage_type", "local") == "local" or not hasattr(storage, "get_file_content"):
        base = getattr(storage, "base_path", None)
        if not base:
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "无法读取本地文件存储路径")
        full_path = os.path.join(base, file_obj.storage_path)
        if not os.path.exists(full_path):
            raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "附件文件不存在", status_code=404)
        with open(full_path, "rb") as f:
            return f.read()

    resp = storage.get_file_content(file_obj.storage_path)
    data = getattr(resp, "data", None)
    if data is not None:
        return data if isinstance(data, (bytes, bytearray)) else bytes(data)
    if hasattr(resp, "read"):
        return resp.read()
    raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "无法读取附件内容")


def _ext_of(file_obj: FileManager) -> str:
    ext = (file_obj.file_ext or "").lstrip(".").lower()
    if ext:
        return ext
    name = file_obj.name or ""
    if "." in name:
        return name.rsplit(".", 1)[-1].lower()
    return ""


def _extract_pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError:
        return ""

    try:
        reader = PdfReader(io.BytesIO(data))
        parts = []
        for page in reader.pages[:5]:
            parts.append(page.extract_text() or "")
        return "\n".join(parts).strip()
    except Exception:
        logger.exception("PDF 文本提取失败")
        return ""


def _pdf_first_page_png(data: bytes) -> bytes | None:
    """扫描 PDF 转首屏图片（可选依赖 pymupdf）。"""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return None

    try:
        doc = fitz.open(stream=data, filetype="pdf")
        if doc.page_count < 1:
            return None
        page = doc.load_page(0)
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        return pix.tobytes("png")
    except Exception:
        logger.exception("PDF 转图片失败")
        return None


def _ocr_local_rapidocr(image_bytes: bytes) -> list[str]:
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ImportError:
        return []

    engine = RapidOCR()
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
        tmp.write(image_bytes)
        tmp_path = tmp.name
    try:
        result, _ = engine(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    lines: list[str] = []
    for item in result or []:
        # [[box], text, score]
        if isinstance(item, (list, tuple)) and len(item) >= 2:
            text = item[1]
            if text:
                lines.append(str(text))
    return lines


def _ocr_http(image_bytes: bytes, filename: str = "invoice.png") -> list[str]:
    url = _cfg("ocr_http_url", "http://ocr:9000/ocr")
    if not url:
        return []

    try:
        with httpx.Client(timeout=60.0) as client:
            resp = client.post(
                url,
                files={"file": (filename, image_bytes, "application/octet-stream")},
            )
            resp.raise_for_status()
            payload = resp.json()
    except Exception:
        logger.exception("HTTP OCR 调用失败 url=%s", url)
        return []

    if isinstance(payload, dict):
        if isinstance(payload.get("lines"), list):
            return [str(x) for x in payload["lines"] if x]
        if payload.get("text"):
            return [str(payload["text"])]
        data = payload.get("data")
        if isinstance(data, list):
            lines = []
            for item in data:
                if isinstance(item, (list, tuple)) and len(item) >= 2:
                    lines.append(str(item[1]))
                elif isinstance(item, dict) and item.get("text"):
                    lines.append(str(item["text"]))
                elif isinstance(item, str):
                    lines.append(item)
            return lines
    if isinstance(payload, list):
        lines = []
        for item in payload:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                lines.append(str(item[1]))
            elif isinstance(item, str):
                lines.append(item)
        return lines
    return []


def _ocr_image(image_bytes: bytes, filename: str = "invoice.png") -> tuple[list[str], str]:
    """返回 (行文本, 引擎名)。"""
    mode = (_cfg("ocr_mode", "auto") or "auto").lower()
    if mode in {"local", "auto"}:
        lines = _ocr_local_rapidocr(image_bytes)
        if lines:
            return lines, "rapidocr_local"
    if mode in {"http", "auto"}:
        lines = _ocr_http(image_bytes, filename=filename)
        if lines:
            return lines, "rapidocr_http"
    return [], "none"


def _normalize_date(raw: str) -> str | None:
    raw = (raw or "").strip()
    m = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", raw)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    m = re.search(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", raw)
    if m:
        return f"{int(m.group(1)):04d}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"
    return None


def _normalize_money(raw: str) -> float | None:
    if raw is None:
        return None
    s = str(raw).replace(",", "").replace("￥", "").replace("¥", "").replace(" ", "")
    m = re.search(r"-?\d+(?:\.\d+)?", s)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def _first_match(text: str, patterns: list[str]) -> str | None:
    for pattern in patterns:
        m = re.search(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
        if m:
            val = (m.group(1) if m.lastindex else m.group(0)).strip()
            val = re.sub(r"\s+", "", val) if re.fullmatch(r"[\dA-Za-z\s]+", val) else val.strip()
            if val:
                return val
    return None


def _company_names(text: str) -> list[str]:
    """提取疑似企业名称（含公司/厂/店等）。"""
    names = []
    for m in re.finditer(
        r"([\u4e00-\u9fffA-Za-z0-9（）()·]{2,80}(?:公司|有限公司|股份有限公司|厂|店|中心|研究院))",
        text,
    ):
        name = re.sub(r"\s+", "", m.group(1))
        # 过滤表头噪声
        if any(x in name for x in ("项目名称", "规格型号", "价税合计", "开票人")):
            continue
        if name not in names:
            names.append(name)
    return names


def _tax_ids(text: str) -> list[str]:
    ids = []
    for m in re.finditer(r"\b([0-9A-Z]{15,20})\b", text.upper()):
        val = m.group(1)
        # 排除全电发票 20 位号码（通常以 2 开头的纯数字长号）
        if val.isdigit() and len(val) == 20 and val.startswith("2"):
            continue
        if val not in ids:
            ids.append(val)
    return ids


def _fields_enough(fields: dict[str, Any]) -> bool:
    """关键字段是否够用：号码 + 购销方至少一方 + 金额类至少一个。"""
    has_no = bool(fields.get("invoice_no"))
    has_party = bool(fields.get("buyer_name") or fields.get("seller_name"))
    has_money = any(fields.get(k) is not None for k in ("total_amount", "amount", "tax_amount"))
    return has_no and has_party and has_money


def _merge_fields(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    out = dict(base or {})
    for k, v in (extra or {}).items():
        if v in (None, "", [], {}):
            continue
        if out.get(k) in (None, "", [], {}):
            out[k] = v
    return out


def parse_invoice_fields(text: str) -> dict[str, Any]:
    """
    从识别/抽取文本中解析发票字段。
    兼容：旧版纸票标签同行；全电票 PDF 文本层「标签/值分行、购销左右并排」。
    """
    compact = text or ""
    fields: dict[str, Any] = {}

    # ---- 号码：允许「发票号码：」与数字分行；全电 20 位 ----
    invoice_no = _first_match(
        compact,
        [
            r"发票号码[：:\s]*([0-9]{8,20})",
            r"发票号码[：:\s]*(?:\n[^\n]{0,40}){0,3}?\n?\s*([0-9]{8,20})",
            r"(?<!\d)([0-9]{20})(?!\d)",  # 全电发票号码
            r"号码[：:\s]*([0-9]{8,20})",
        ],
    )
    if invoice_no:
        fields["invoice_no"] = invoice_no

    invoice_code = _first_match(
        compact,
        [
            r"发票代码[：:\s]*([0-9]{10,12})",
            r"发票代码[：:\s]*(?:\n[^\n]{0,40}){0,2}?\n?\s*([0-9]{10,12})",
        ],
    )
    # 全电票无代码：若 20 位号被误当代码则忽略
    if invoice_code and not (invoice_code.isdigit() and len(invoice_code) == 20):
        fields["invoice_code"] = invoice_code

    date_raw = _first_match(
        compact,
        [
            r"开票日期[：:\s]*([0-9]{4}\s*年\s*[0-9]{1,2}\s*月\s*[0-9]{1,2}\s*日)",
            r"开票日期[：:\s]*([0-9]{4}[-/.][0-9]{1,2}[-/.][0-9]{1,2})",
            r"开票日期[：:\s]*(?:\n[^\n]{0,40}){0,2}?\n?\s*([0-9]{4}\s*年\s*[0-9]{1,2}\s*月\s*[0-9]{1,2}\s*日)",
            r"([0-9]{4}\s*年\s*[0-9]{1,2}\s*月\s*[0-9]{1,2}\s*日)",
        ],
    )
    if date_raw:
        normalized = _normalize_date(date_raw)
        if normalized:
            fields["invoice_date"] = normalized

    # ---- 购销方：传统同行标签 ----
    buyer_name = _first_match(
        compact,
        [
            r"购买方名称[：:\s]*([^\n\r]+)",
            r"购方名称[：:\s]*([^\n\r]+)",
            r"购买方[：:\s]*名称[：:\s]*([^\n\r]+)",
        ],
    )
    seller_name = _first_match(
        compact,
        [
            r"销售方名称[：:\s]*([^\n\r]+)",
            r"销方名称[：:\s]*([^\n\r]+)",
            r"销售方[：:\s]*名称[：:\s]*([^\n\r]+)",
        ],
    )

    # OCR：名称：xxx，结合「购买方/销售方信息」区块
    if not buyer_name or not seller_name:
        block_buy = re.search(
            r"购买方信息([\s\S]{0,200}?)(?:销售方信息|项目名称|合计|价税合计|$)",
            compact,
        )
        block_sell = re.search(
            r"销售方信息([\s\S]{0,200}?)(?:购买方信息|项目名称|合计|价税合计|$)",
            compact,
        )
        if block_buy and not buyer_name:
            n = _first_match(block_buy.group(1), [r"名称[：:\s]*([^\n\r]+)"])
            if n:
                buyer_name = n
        if block_sell and not seller_name:
            n = _first_match(block_sell.group(1), [r"名称[：:\s]*([^\n\r]+)"])
            if n:
                seller_name = n

    # 全电 PDF 文本层：左右栏并排
    # 名称： 名称：
    # 统一社会信用代码/...： 统一社会信用代码/...：
    # 购方公司 销方公司
    if not buyer_name or not seller_name:
        m = re.search(
            r"名称[：:\s]*名称[：:\s]*\n"
            r"(?:[^\n]*纳税人识别号[^\n]*\n)?"
            r"\s*([^\n\r]*?(?:公司|厂|店|中心|研究院)[^\n\r]*?)\s{2,}([^\n\r]*?(?:公司|厂|店|中心|研究院)[^\n\r]*)",
            compact,
        )
        if not m:
            # 宽松：含两个「…公司」的同一行
            m = re.search(
                r"([\u4e00-\u9fffA-Za-z0-9（）()·]{2,60}(?:公司|厂|店|中心))\s{1,}"
                r"([\u4e00-\u9fffA-Za-z0-9（）()·]{2,60}(?:公司|厂|店|中心))",
                compact,
            )
        if m:
            left, right = re.sub(r"\s+", "", m.group(1)), re.sub(r"\s+", "", m.group(2))
            if "识别号" not in left and "信用代码" not in left and not buyer_name:
                buyer_name = left
            if "识别号" not in right and "信用代码" not in right and not seller_name:
                seller_name = right

    # OCR 常见：连续两行「名称：xxx」
    if not buyer_name or not seller_name:
        name_lines = re.findall(r"名称[：:\s]*([^\n\r]+)", compact)
        name_lines = [re.sub(r"\s+", "", x) for x in name_lines if x and len(x.strip()) >= 4]
        name_lines = [x for x in name_lines if "名称" not in x]
        if len(name_lines) >= 2:
            # 若中间出现「销售方信息」，则第一段为购、第二段为销（或相反时用信息块校正）
            if compact.find("销售方信息") > 0 and compact.find("名称") >= 0:
                # 默认：先读到的为购方（左栏），后为销方
                if not buyer_name:
                    buyer_name = name_lines[0]
                if not seller_name:
                    seller_name = name_lines[1]
            else:
                if not buyer_name:
                    buyer_name = name_lines[0]
                if not seller_name:
                    seller_name = name_lines[1]

    if not buyer_name or not seller_name:
        companies = _company_names(compact)
        if len(companies) >= 2:
            if not buyer_name:
                buyer_name = companies[0]
            if not seller_name:
                seller_name = companies[1]
        elif len(companies) == 1:
            if not buyer_name:
                buyer_name = companies[0]

    if buyer_name:
        fields["buyer_name"] = buyer_name[:128]
    if seller_name:
        fields["seller_name"] = seller_name[:128]

    buyer_tax = _first_match(
        compact,
        [
            r"购买方[\s\S]{0,80}?纳税人识别号[：:\s]*([A-Z0-9]{15,20})",
            r"购方税号[：:\s]*([A-Z0-9]{15,20})",
            r"购买方信息[\s\S]{0,120}?([0-9A-Z]{15,20})",
        ],
    )
    seller_tax = _first_match(
        compact,
        [
            r"销售方[\s\S]{0,80}?纳税人识别号[：:\s]*([A-Z0-9]{15,20})",
            r"销方税号[：:\s]*([A-Z0-9]{15,20})",
            r"销售方信息[\s\S]{0,120}?([0-9A-Z]{15,20})",
        ],
    )

    # 全电并排税号：同一行两个识别号
    if not buyer_tax or not seller_tax:
        m = re.search(
            r"统一社会信用代码/纳税人识别号[：:\s]*统一社会信用代码/纳税人识别号[：:\s]*\n\s*([0-9A-Z]{15,20})\s+([0-9A-Z]{15,20})",
            compact,
            flags=re.IGNORECASE,
        )
        if not m:
            m = re.search(
                r"([0-9A-Z]{15,20})\s+([0-9A-Z]{15,20})",
                compact,
                flags=re.IGNORECASE,
            )
        if m:
            left, right = m.group(1).upper(), m.group(2).upper()
            if left.isdigit() and len(left) == 20 and left.startswith("2"):
                pass
            else:
                if not buyer_tax:
                    buyer_tax = left
                if not seller_tax:
                    seller_tax = right

    if not buyer_tax or not seller_tax:
        ids = _tax_ids(compact)
        if len(ids) >= 2:
            if not buyer_tax:
                buyer_tax = ids[0]
            if not seller_tax:
                seller_tax = ids[1]
        elif len(ids) == 1 and not buyer_tax:
            buyer_tax = ids[0]

    if buyer_tax:
        fields["buyer_tax_no"] = buyer_tax
    if seller_tax:
        fields["seller_tax_no"] = seller_tax

    # ---- 金额 ----
    total_amount = _normalize_money(
        _first_match(
            compact,
            [
                r"价税合计[\s\S]{0,40}?[（(]小写[）)][\s\S]{0,20}?[￥¥]\s*([0-9,]+\.?[0-9]*)",
                r"价税合计[（(]?小写[）)]?[：:\s]*[￥¥]?\s*([0-9,]+\.?[0-9]*)",
                r"[（(]小写[）)]\s*[￥¥]?\s*([0-9,]+\.?[0-9]*)",
                r"价税合计[\s\S]{0,60}?[￥¥]\s*([0-9,]+\.?[0-9]*)",
            ],
        )
        or ""
    )
    if total_amount is not None:
        fields["total_amount"] = total_amount

    # 「合 计 ¥ 1909.13 ¥ 114.55」
    m_sum = re.search(
        r"合\s*计\s*[￥¥]\s*([0-9,]+\.?[0-9]*)\s*[￥¥]\s*([0-9,]+\.?[0-9]*)",
        compact,
    )
    amount = None
    tax_amount = None
    if m_sum:
        amount = _normalize_money(m_sum.group(1))
        tax_amount = _normalize_money(m_sum.group(2))
    if amount is None:
        amount = _normalize_money(
            _first_match(
                compact,
                [
                    r"合计金额[：:\s]*[￥¥]?\s*([0-9,]+\.?[0-9]*)",
                    r"金额合计[：:\s]*[￥¥]?\s*([0-9,]+\.?[0-9]*)",
                ],
            )
            or ""
        )
    if tax_amount is None:
        tax_amount = _normalize_money(
            _first_match(
                compact,
                [
                    r"合计税额[：:\s]*[￥¥]?\s*([0-9,]+\.?[0-9]*)",
                    r"税额合计[：:\s]*[￥¥]?\s*([0-9,]+\.?[0-9]*)",
                ],
            )
            or ""
        )
    if amount is not None:
        fields["amount"] = amount
    if tax_amount is not None:
        fields["tax_amount"] = tax_amount

    tax_rate = _first_match(
        compact,
        [
            r"税率[：:\s]*([0-9]+(?:\.[0-9]+)?)%?",
            r"(?<!\d)([0-9]{1,2}(?:\.[0-9]+)?)%\s",
        ],
    )
    if tax_rate:
        try:
            fields["tax_rate"] = float(tax_rate)
        except ValueError:
            pass

    # 电子发票类型提示
    if "电子发票" in compact or "全电" in compact:
        fields.setdefault("invoice_type", "electronic")

    items = _parse_invoice_items(compact)
    if items:
        fields["items"] = items
        # 明细齐全时用明细汇总校正表头金额
        sum_amount = sum(float(i.get("amount") or 0) for i in items)
        sum_tax = sum(float(i.get("tax_amount") or 0) for i in items)
        if sum_amount > 0 and not fields.get("amount"):
            fields["amount"] = round(sum_amount, 2)
        if sum_tax > 0 and not fields.get("tax_amount"):
            fields["tax_amount"] = round(sum_tax, 2)
        if fields.get("amount") is not None and fields.get("tax_amount") is not None:
            if not fields.get("total_amount"):
                fields["total_amount"] = round(
                    float(fields["amount"]) + float(fields["tax_amount"]), 2
                )
        if items[0].get("tax_rate") is not None and fields.get("tax_rate") is None:
            fields["tax_rate"] = items[0]["tax_rate"]

    return fields


def _parse_invoice_items(text: str) -> list[dict[str, Any]]:
    """
    解析发票明细行。
    常见：*生产生活服务*软件服务 套 1.00 1909.13 1909.13 6% 114.55
    全电 PDF 可能把末字（如「费」）拆到下一行。
    """
    if not text:
        return []

    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    # 截取项目表区域
    start = 0
    end = len(lines)
    for i, ln in enumerate(lines):
        if "项目名称" in ln.replace(" ", ""):
            start = i + 1
            break
    for i in range(start, len(lines)):
        compact = lines[i].replace(" ", "")
        if compact.startswith("合计") or compact.startswith("价税合计") or compact == "备注":
            end = i
            break

    body = lines[start:end]
    # 合并被拆行的品名续字（仅当上一行尚未像完整明细时）
    item_tail_re = re.compile(
        r"[0-9]+(?:\.[0-9]+)?\s+[0-9]+(?:\.[0-9]+)?%\s+[0-9]+(?:\.[0-9]+)?\s*$"
    )
    merged: list[str] = []
    for ln in body:
        if (
            merged
            and len(ln) <= 2
            and re.fullmatch(r"[\u4e00-\u9fffA-Za-z]+", ln)
            and not re.search(r"\d", ln)
            and not item_tail_re.search(merged[-1])
        ):
            # 续字插入到第一个数字之前（品名区）
            prev = merged[-1]
            mpos = re.search(r"\s+[0-9]", prev)
            if mpos:
                merged[-1] = prev[: mpos.start()] + ln + prev[mpos.start() :]
            else:
                merged[-1] = prev + ln
        else:
            merged.append(ln)

    # 不要求行尾严格结束，允许尾部噪声
    item_re = re.compile(
        r"(?P<name>\*[^*\n]+?\*[^\n]*?|"
        r"[\u4e00-\u9fffA-Za-z0-9（）()\-_/·*]{2,80}?)"
        r"\s+(?P<unit>[\u4e00-\u9fffA-Za-z]{1,8})"
        r"\s+(?P<qty>[0-9]+(?:\.[0-9]+)?)"
        r"\s+(?P<price>[0-9]+(?:\.[0-9]+)?)"
        r"\s+(?P<amount>[0-9]+(?:\.[0-9]+)?)"
        r"\s+(?P<rate>[0-9]+(?:\.[0-9]+)?)%"
        r"\s+(?P<tax>[0-9]+(?:\.[0-9]+)?)"
    )

    items: list[dict[str, Any]] = []
    for ln in merged:
        if "规格型号" in ln or ln.replace(" ", "") in {"项目名称", "税额", "金额"}:
            continue
        m = item_re.search(ln)
        if not m:
            continue

        name = re.sub(r"\s+", "", m.group("name") or "").strip()
        if not name or name in {"合计", "价税合计"}:
            continue
        # 若下一合并逻辑未吃到续字，尝试把紧跟的孤立汉字并入品名（仅展示）
        unit = (m.group("unit") or "").strip() or None
        try:
            qty = float(m.group("qty"))
            price = float(m.group("price"))
            amount = float(m.group("amount"))
            rate = float(m.group("rate"))
            tax = float(m.group("tax"))
        except (TypeError, ValueError):
            continue

        items.append(
            {
                "goods_name": name[:128],
                "unit_name": unit,
                "quantity": qty,
                "price": price,
                "amount": amount,
                "tax_rate": rate,
                "tax_amount": tax,
            }
        )

    # 把紧随明细后的单字续行并入上一条品名（如「软件服务」+「费」）
    if items and body:
        for i, ln in enumerate(body):
            if item_re.search(ln) and i + 1 < len(body):
                nxt = body[i + 1]
                if len(nxt) <= 2 and re.fullmatch(r"[\u4e00-\u9fff]+", nxt):
                    # 找到对应 items 中刚解析出的那条
                    for it in items:
                        if it["goods_name"] in ln.replace(" ", "") or ln.replace(" ", "").startswith(
                            it["goods_name"][:6]
                        ):
                            if not it["goods_name"].endswith(nxt):
                                it["goods_name"] = (it["goods_name"] + nxt)[:128]
                            break

    return items


def recognize_invoice_file(file_id: str) -> dict[str, Any]:
    if not is_invoice_ocr_enabled():
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "发票 OCR 未启用（系统配置 erp_invoice.ocr_enabled）")

    file_obj = FileManager.objects.filter(id=file_id, type="file", is_deleted=False).first()
    if not file_obj:
        raise_business_error(ErrorCode.COMMON_VALIDATION_ERROR, "文件不存在", status_code=404)

    data = _read_file_bytes(file_obj)
    ext = _ext_of(file_obj)
    engine = "none"
    lines: list[str] = []
    text = ""
    fields: dict[str, Any] = {}

    if ext in PDF_EXTS:
        pdf_text = _extract_pdf_text(data)
        if len(re.sub(r"\s+", "", pdf_text)) >= 20:
            text = pdf_text
            engine = "pdf_text"
            fields = parse_invoice_fields(text)
        # 全电票文本层常「标签/值分行、左右并排」，字段不足时再用 OCR 补全
        need_ocr = (not fields) or (not _fields_enough(fields))
        if need_ocr or not text:
            ocr_lines, ocr_engine = _ocr_image(data, filename=file_obj.name or "invoice.pdf")
            if not ocr_lines:
                png = _pdf_first_page_png(data)
                if png:
                    ocr_lines, ocr_engine = _ocr_image(
                        png, filename=f"{file_obj.name or 'invoice'}.png"
                    )
            if ocr_lines:
                ocr_text = "\n".join(ocr_lines)
                ocr_fields = parse_invoice_fields(ocr_text)
                fields = _merge_fields(fields, ocr_fields)
                lines = ocr_lines
                if engine == "pdf_text":
                    engine = "pdf_text+rapidocr_http" if "http" in ocr_engine else f"pdf_text+{ocr_engine}"
                    text = (text + "\n" + ocr_text).strip()
                else:
                    engine = ocr_engine
                    text = ocr_text
            elif not text:
                raise_business_error(
                    ErrorCode.COMMON_VALIDATION_ERROR,
                    "该 PDF 无法识别，请确认已启动 deploy/ocr（http://ocr:9000）或上传清晰图片",
                )
    elif ext in IMAGE_EXTS or (file_obj.mime_type or "").startswith("image/"):
        lines, engine = _ocr_image(data, filename=file_obj.name or "invoice.jpg")
        text = "\n".join(lines)
        fields = parse_invoice_fields(text)
    else:
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            f"暂不支持的附件类型: .{ext or 'unknown'}，请上传 PDF/图片",
        )

    if not text.strip():
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            "未能识别出文字，请检查附件清晰度，或确认已部署 RapidOCR（本地/HTTP）",
        )

    if not fields:
        fields = parse_invoice_fields(text)

    return {
        "file_id": str(file_obj.id),
        "file_name": file_obj.name,
        "engine": engine,
        "raw_text": text[:8000],
        "lines": lines[:200] if lines else [ln for ln in text.splitlines() if ln.strip()][:200],
        "fields": fields,
    }
