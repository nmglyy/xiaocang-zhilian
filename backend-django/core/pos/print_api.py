import base64
import uuid
from datetime import datetime
from enum import Enum
from typing import List, Optional

from django.template import Context, Template
from ninja import Router, Schema

from common.fu_auth import BearerAuth

router = Router(auth=BearerAuth())


class PrintType(str, Enum):
    RECEIPT = 'receipt'
    LABEL = 'label'
    INVOICE = 'invoice'
    REPORT = 'report'


class PrintStatus(str, Enum):
    PENDING = 'pending'
    PRINTING = 'printing'
    SUCCESS = 'success'
    FAILED = 'failed'


class PrintItemSchema(Schema):
    name: str
    quantity: float
    unit_price: float
    total_price: float
    specification: Optional[str] = None


class ReceiptPrintSchema(Schema):
    order_no: str
    store_name: str
    store_address: Optional[str] = None
    store_phone: Optional[str] = None
    cashier_name: str
    print_time: str
    items: List[PrintItemSchema]
    subtotal: float
    discount: float = 0
    tax: float = 0
    total_amount: float
    payment_method: str
    paid_amount: float
    change: float = 0
    member_name: Optional[str] = None
    member_points: Optional[int] = None
    barcode: Optional[str] = None
    qr_code: Optional[str] = None
    footer_message: Optional[str] = '感谢您的惠顾，欢迎再次光临'


class LabelPrintSchema(Schema):
    goods_name: str
    goods_code: str
    barcode: str
    specification: Optional[str] = None
    unit: Optional[str] = None
    price: float
    production_date: Optional[str] = None
    expiration_date: Optional[str] = None
    batch_number: Optional[str] = None
    warehouse_name: Optional[str] = None


class PrintTaskSchema(Schema):
    id: str
    print_type: str
    printer_name: str
    status: str
    content: dict
    created_at: str
    printed_at: Optional[str] = None
    error_message: Optional[str] = None


class PrintRequestSchema(Schema):
    print_type: str
    printer_name: Optional[str] = 'default'
    content: dict
    copies: int = 1


class PrinterSchema(Schema):
    name: str
    type: str
    status: str
    is_default: bool = False


class ResponseSchema(Schema):
    code: int
    msg: str
    data: Optional[dict | list] = None


RECEIPT_TEMPLATE = """
================================
        {{ store_name }}
================================
{% if store_address %}{{ store_address }}
{% endif %}{% if store_phone %}电话: {{ store_phone }}
{% endif %}
订单号: {{ order_no }}
收银员: {{ cashier_name }}
打印时间: {{ print_time }}
--------------------------------
商品          数量    单价    小计
--------------------------------
{% for item in items %}{{ item.name|slice:":12" }}  {{ item.quantity }}  {{ item.unit_price }}  {{ item.total_price }}
{% endfor %}--------------------------------
小计:                      {{ subtotal }}
{% if discount > 0 %}优惠:                     -{{ discount }}
{% endif %}{% if tax > 0 %}税费:                      {{ tax }}
{% endif %}--------------------------------
合计:                      {{ total_amount }}
支付方式: {{ payment_method }}
实收:                      {{ paid_amount }}
{% if change > 0 %}找零:                      {{ change }}
{% endif %}{% if member_name %}
会员: {{ member_name }}
积分: {{ member_points }}
{% endif %}
================================
{{ footer_message }}
================================
"""

LABEL_TEMPLATE = """
--------------------------------
商品: {{ goods_name|slice:":16" }}
编码: {{ goods_code }}
{% if specification %}规格: {{ specification }}
{% endif %}价格: {{ price }}
{% if batch_number %}批次: {{ batch_number }}
{% endif %}{% if production_date %}生产日期: {{ production_date }}
{% endif %}{% if expiration_date %}有效期至: {{ expiration_date }}
{% endif %}
||||||||||||||||||||
||||||||||||||||||||
--------------------------------
"""


_print_tasks: dict[str, dict] = {}
_printers = {
    'default': {'name': 'default', 'type': 'thermal', 'status': 'online', 'is_default': True},
    'label_printer': {'name': 'label_printer', 'type': 'label', 'status': 'online', 'is_default': False},
    'invoice_printer': {'name': 'invoice_printer', 'type': 'dot_matrix', 'status': 'online', 'is_default': False},
}


def success_response(data, msg: str = '操作成功'):
    return {'code': 200, 'msg': msg, 'data': data}


def generate_task_id() -> str:
    return str(uuid.uuid4())


def render_receipt(content: dict) -> str:
    return Template(RECEIPT_TEMPLATE).render(Context(content))


def render_label(content: dict) -> str:
    return Template(LABEL_TEMPLATE).render(Context(content))


class MockPrinter:
    @staticmethod
    def print_receipt(content: dict, printer_name: str = 'default') -> dict:
        return {
            'success': True,
            'printer': printer_name,
            'content_type': 'text',
            'content': render_receipt(content),
            'pages': 1,
        }

    @staticmethod
    def print_label(content: dict, printer_name: str = 'label_printer') -> dict:
        return {
            'success': True,
            'printer': printer_name,
            'content_type': 'text',
            'content': render_label(content),
            'pages': 1,
        }

    @staticmethod
    def print_pdf(pdf_content: bytes, printer_name: str = 'default') -> dict:
        return {
            'success': True,
            'printer': printer_name,
            'content_type': 'pdf',
            'content': base64.b64encode(pdf_content).decode(),
            'pages': 1,
        }


@router.get('/print/printers', response=ResponseSchema, summary='获取打印机列表')
def get_printers(request):
    return success_response(list(_printers.values()))


@router.get('/print/printers/{printer_name}/status', response=ResponseSchema, summary='获取打印机状态')
def get_printer_status(request, printer_name: str):
    printer = _printers.get(printer_name)
    if not printer:
        return {'code': 404, 'msg': '打印机不存在', 'data': None}
    return success_response(printer)


@router.post('/print/receipt', response=ResponseSchema, summary='打印小票')
def print_receipt(request, data: ReceiptPrintSchema):
    task_id = generate_task_id()
    content = data.model_dump()
    content['print_time'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    result = MockPrinter.print_receipt(content)
    task = {
        'id': task_id,
        'print_type': PrintType.RECEIPT.value,
        'printer_name': 'default',
        'status': PrintStatus.SUCCESS.value if result['success'] else PrintStatus.FAILED.value,
        'content': content,
        'created_at': datetime.now().isoformat(),
        'printed_at': datetime.now().isoformat() if result['success'] else None,
        'error_message': None if result['success'] else '打印失败',
    }
    _print_tasks[task_id] = task
    return success_response({'task_id': task_id, 'status': task['status'], 'receipt_text': result.get('content')}, '打印成功')


@router.post('/print/label', response=ResponseSchema, summary='打印标签')
def print_label(request, data: LabelPrintSchema):
    task_id = generate_task_id()
    content = data.model_dump()
    result = MockPrinter.print_label(content, 'label_printer')
    task = {
        'id': task_id,
        'print_type': PrintType.LABEL.value,
        'printer_name': 'label_printer',
        'status': PrintStatus.SUCCESS.value if result['success'] else PrintStatus.FAILED.value,
        'content': content,
        'created_at': datetime.now().isoformat(),
        'printed_at': datetime.now().isoformat() if result['success'] else None,
        'error_message': None if result['success'] else '打印失败',
    }
    _print_tasks[task_id] = task
    return success_response({'task_id': task_id, 'status': task['status'], 'label_text': result.get('content')}, '打印成功')


@router.post('/print/batch-labels', response=ResponseSchema, summary='批量打印标签')
def print_batch_labels(request, labels: List[LabelPrintSchema]):
    task_ids: list[str] = []
    for label_data in labels:
        task_id = generate_task_id()
        content = label_data.model_dump()
        result = MockPrinter.print_label(content, 'label_printer')
        task = {
            'id': task_id,
            'print_type': PrintType.LABEL.value,
            'printer_name': 'label_printer',
            'status': PrintStatus.SUCCESS.value if result['success'] else PrintStatus.FAILED.value,
            'content': content,
            'created_at': datetime.now().isoformat(),
            'printed_at': datetime.now().isoformat() if result['success'] else None,
            'error_message': None if result['success'] else '打印失败',
        }
        _print_tasks[task_id] = task
        task_ids.append(task_id)
    return success_response({'task_ids': task_ids, 'total': len(labels), 'success': len(task_ids)}, f'成功创建 {len(labels)} 条打印任务')


@router.get('/print/tasks', response=ResponseSchema, summary='获取打印任务列表')
def get_print_tasks(request, print_type: Optional[str] = None, status: Optional[str] = None, limit: int = 20):
    tasks = list(_print_tasks.values())
    if print_type:
        tasks = [item for item in tasks if item['print_type'] == print_type]
    if status:
        tasks = [item for item in tasks if item['status'] == status]
    tasks.sort(key=lambda item: item['created_at'], reverse=True)
    return success_response(tasks[:limit])


@router.get('/print/tasks/{task_id}', response=ResponseSchema, summary='获取打印任务详情')
def get_print_task(request, task_id: str):
    task = _print_tasks.get(task_id)
    if not task:
        return {'code': 404, 'msg': '打印任务不存在', 'data': None}
    return success_response(task)


@router.post('/print/tasks/{task_id}/retry', response=ResponseSchema, summary='重试打印任务')
def retry_print_task(request, task_id: str):
    task = _print_tasks.get(task_id)
    if not task:
        return {'code': 404, 'msg': '打印任务不存在', 'data': None}
    if task['status'] != PrintStatus.FAILED.value:
        return {'code': 400, 'msg': '当前任务无需重试', 'data': None}

    if task['print_type'] == PrintType.RECEIPT.value:
        result = MockPrinter.print_receipt(task['content'], task['printer_name'])
    elif task['print_type'] == PrintType.LABEL.value:
        result = MockPrinter.print_label(task['content'], task['printer_name'])
    else:
        return {'code': 400, 'msg': '暂不支持该打印类型', 'data': None}

    task['status'] = PrintStatus.SUCCESS.value if result['success'] else PrintStatus.FAILED.value
    task['printed_at'] = datetime.now().isoformat() if result['success'] else None
    task['error_message'] = None if result['success'] else '打印失败'
    return success_response(task, '重试完成')


@router.post('/print/preview', response=ResponseSchema, summary='打印预览')
def print_preview(request, print_type: str, content: dict):
    if print_type == PrintType.RECEIPT.value:
        preview_text = render_receipt(content)
    elif print_type == PrintType.LABEL.value:
        preview_text = render_label(content)
    else:
        return {'code': 400, 'msg': '暂不支持该打印类型', 'data': None}
    return success_response({'print_type': print_type, 'preview': preview_text})
