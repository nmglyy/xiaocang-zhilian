# -*- coding: utf-8 -*-
"""CSV 导出公共助手（S39 引入，S52 起供各域复用）。

带 UTF-8 BOM：Excel 双击打开不乱码；这是给一线人员用的格式，
不是给程序消费的格式（程序消费请走 JSON 接口）。
"""
from __future__ import annotations

from django.http import HttpResponse


def csv_response(filename: str, header: list, rows: list) -> HttpResponse:
    """生成 CSV 下载响应。header/rows 都是字符串列表，数值请先格式化。"""
    import csv
    import io

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(header)
    for row in rows:
        writer.writerow(row)
    resp = HttpResponse('\ufeff' + buf.getvalue(), content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    return resp
