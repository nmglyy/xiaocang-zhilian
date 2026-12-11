# -*- coding: utf-8 -*-
"""PLM 图纸文档 + 总览 API"""
from typing import List, Optional

from django.db import IntegrityError, transaction
from django.utils import timezone
from ninja import Router
from ninja.errors import HttpError

from common.fu_crud import create as fu_create
from core.erp.drawing_doc_service import (
    assert_doc_no_unique_per_product,
    product_doc_library,
    supersede_previous_released,
)
from core.erp.drawing_model import DrawingDoc
from core.erp.drawing_schema import (
    DrawingDocIn,
    DrawingDocOut,
    DrawingRejectIn,
    PlmOverviewOut,
    PlmStructureCheckOut,
    PlmStructureGateOut,
)
from core.erp.ecn_model import EcnOrder
from core.erp.manufacture_model import Bom
from core.erp.plm_structure_service import (
    build_structure_check,
    get_product_structure_gate,
    structure_summary_counts,
)

router = Router()


def _actor_name(request) -> str | None:
    user = getattr(request, 'auth', None)
    if not user:
        return None
    return (
        getattr(user, 'name', None)
        or getattr(user, 'username', None)
        or str(getattr(user, 'id', '') or '')
    ) or None


def _serialize(doc: DrawingDoc) -> dict:
    product = doc.product
    bom = doc.bom
    routing = doc.routing
    project = getattr(doc, 'project', None)
    return {
        'id': str(doc.id),
        'doc_no': doc.doc_no,
        'doc_type': doc.doc_type,
        'doc_type_display': doc.get_doc_type_display(),
        'title': doc.title,
        'version': doc.version,
        'product_id': str(doc.product_id),
        'product_number': getattr(product, 'number', None),
        'product_name': getattr(product, 'name', None),
        'bom_id': str(doc.bom_id) if doc.bom_id else None,
        'bom_number': getattr(bom, 'number', None) if bom else None,
        'bom_version': getattr(bom, 'version', None) if bom else None,
        'routing_id': str(doc.routing_id) if doc.routing_id else None,
        'routing_number': getattr(routing, 'number', None) if routing else None,
        'project_id': str(doc.project_id) if doc.project_id else None,
        'project_code': getattr(project, 'code', None) if project else None,
        'project_name': getattr(project, 'name', None) if project else None,
        'file_id': doc.file_id,
        'file_name': doc.file_name,
        'status': doc.status,
        'status_display': doc.get_status_display(),
        'submitted_at': doc.submitted_at,
        'submitted_by': doc.submitted_by,
        'approved_at': doc.approved_at,
        'approved_by': doc.approved_by,
        'released_at': doc.released_at,
        'reject_reason': doc.reject_reason,
        'remark': doc.remark,
        'sys_create_datetime': doc.sys_create_datetime,
    }


def _load(drawing_id: str) -> DrawingDoc:
    return DrawingDoc.objects.select_related('product', 'bom', 'routing', 'project').get(
        id=drawing_id
    )


@router.get('/plm/overview', response=PlmOverviewOut, summary='PLM总览')
def plm_overview(request):
    active_boms = Bom.objects.filter(is_deleted=False, is_active=True)
    active_ids = list(active_boms.values_list('id', flat=True))
    with_drawing = set(
        DrawingDoc.objects.filter(
            is_deleted=False, status='released', bom_id__in=active_ids
        ).values_list('bom_id', flat=True)
    ) if active_ids else set()
    without_drawing = len([i for i in active_ids if i not in with_drawing])
    structure = structure_summary_counts()

    return {
        'active_bom_count': len(active_ids),
        'open_ecn_count': EcnOrder.objects.filter(
            is_deleted=False, stage='ecn', status='draft'
        ).count(),
        'open_ecr_count': EcnOrder.objects.filter(
            is_deleted=False, stage='ecr', status__in=('draft', 'submitted', 'approved')
        ).count(),
        'draft_drawing_count': DrawingDoc.objects.filter(
            is_deleted=False, status='draft'
        ).count(),
        'pending_drawing_count': DrawingDoc.objects.filter(
            is_deleted=False, status='pending_review'
        ).count(),
        'released_drawing_count': DrawingDoc.objects.filter(
            is_deleted=False, status='released'
        ).count(),
        'active_bom_without_drawing_count': without_drawing,
        **structure,
    }


@router.get('/plm/structure-check', response=PlmStructureCheckOut, summary='EBOM与工艺对照')
def plm_structure_check(request, only_issues: bool = True):
    return build_structure_check(only_issues=only_issues, limit=500)


@router.get(
    '/plm/structure-gate/{product_id}',
    response=PlmStructureGateOut,
    summary='单产品结构门禁（软提示）',
)
def plm_structure_gate(request, product_id: str, bom_id: Optional[str] = None):
    return get_product_structure_gate(product_id, bom_id=bom_id)


@router.get('/plm/product/{product_id}/documents', summary='产品文档库（受控文档有效版本）')
def api_product_documents(
    request,
    product_id: str,
    doc_type: Optional[str] = None,
    valid_only: bool = False,
):
    """按产品聚合受控文档：每组（doc_no）给出当前有效版本与版本数。"""
    return product_doc_library(product_id, doc_type=doc_type, valid_only=valid_only)


@router.get('/drawing', response=List[DrawingDocOut], summary='图纸文档列表')
def list_drawings(
    request,
    product_id: Optional[str] = None,
    bom_id: Optional[str] = None,
    routing_id: Optional[str] = None,
    project_id: Optional[str] = None,
    status: Optional[str] = None,
    doc_type: Optional[str] = None,
):
    qs = DrawingDoc.objects.filter(is_deleted=False).select_related(
        'product', 'bom', 'routing', 'project'
    )
    if product_id:
        qs = qs.filter(product_id=product_id)
    if bom_id:
        qs = qs.filter(bom_id=bom_id)
    if routing_id:
        qs = qs.filter(routing_id=routing_id)
    if project_id:
        qs = qs.filter(project_id=project_id)
    if status:
        qs = qs.filter(status=status)
    if doc_type:
        qs = qs.filter(doc_type=doc_type)
    return [_serialize(d) for d in qs.order_by('-sys_create_datetime')[:500]]


@router.post('/drawing', response=DrawingDocOut, summary='新建图纸文档')
def create_drawing(request, data: DrawingDocIn):
    payload = data.dict()
    if not payload.get('doc_no'):
        payload['doc_no'] = DrawingDoc.get_number()
    if payload.get('doc_type') and payload['doc_type'] not in dict(DrawingDoc.DOC_TYPE_CHOICES):
        raise HttpError(400, '文档类型取值非法')
    assert_doc_no_unique_per_product(payload.get('product_id'), payload['doc_no'])
    try:
        doc = fu_create(request, payload, DrawingDoc)
    except IntegrityError:
        raise HttpError(400, '同产品下图号+版本已存在')
    return _serialize(_load(doc.id))


@router.put('/drawing/{drawing_id}', response=DrawingDocOut, summary='更新图纸文档')
def update_drawing(request, drawing_id: str, data: DrawingDocIn):
    doc = DrawingDoc.objects.filter(id=drawing_id, is_deleted=False).first()
    if not doc:
        raise HttpError(404, '图纸文档不存在')
    if doc.status == 'obsolete':
        raise HttpError(400, '已作废文档不可编辑')
    if doc.status in ('released', 'pending_review'):
        raise HttpError(400, '待审/已发放文档请新建版本或先驳回/作废')
    doc.doc_no = data.doc_no or doc.doc_no
    if data.doc_type:
        if data.doc_type not in dict(DrawingDoc.DOC_TYPE_CHOICES):
            raise HttpError(400, '文档类型取值非法')
        doc.doc_type = data.doc_type
    doc.title = data.title
    doc.version = data.version or doc.version
    doc.product_id = data.product_id
    doc.bom_id = data.bom_id
    doc.routing_id = data.routing_id
    doc.project_id = data.project_id
    doc.file_id = data.file_id
    doc.file_name = data.file_name
    doc.remark = data.remark
    try:
        doc.save()
    except IntegrityError:
        raise HttpError(400, '同产品下图号+版本已存在')
    return _serialize(_load(doc.id))


@router.post('/drawing/{drawing_id}/submit', response=DrawingDocOut, summary='提交审签')
@transaction.atomic
def submit_drawing(request, drawing_id: str):
    doc = DrawingDoc.objects.select_for_update().filter(id=drawing_id, is_deleted=False).first()
    if not doc:
        raise HttpError(404, '图纸文档不存在')
    if doc.status not in ('draft',):
        raise HttpError(400, '仅草稿可提交审签')
    doc.status = 'pending_review'
    doc.submitted_at = timezone.now()
    doc.submitted_by = _actor_name(request)
    doc.reject_reason = None
    doc.save(
        update_fields=[
            'status',
            'submitted_at',
            'submitted_by',
            'reject_reason',
            'sys_update_datetime',
        ]
    )
    return _serialize(_load(doc.id))


@router.post('/drawing/{drawing_id}/approve', response=DrawingDocOut, summary='审签发放')
@transaction.atomic
def approve_drawing(request, drawing_id: str):
    doc = DrawingDoc.objects.select_for_update().filter(id=drawing_id, is_deleted=False).first()
    if not doc:
        raise HttpError(404, '图纸文档不存在')
    if doc.status != 'pending_review':
        raise HttpError(400, '仅待审签可发放')
    now = timezone.now()
    actor = _actor_name(request)
    doc.status = 'released'
    doc.approved_at = now
    doc.approved_by = actor
    doc.released_at = now
    doc.save(
        update_fields=[
            'status',
            'approved_at',
            'approved_by',
            'released_at',
            'sys_update_datetime',
        ]
    )
    # S31：版本互斥——同产品同文档号的其他 released 版本自动作废
    supersede_previous_released(doc, actor)
    return _serialize(_load(doc.id))


@router.post('/drawing/{drawing_id}/reject', response=DrawingDocOut, summary='驳回审签')
@transaction.atomic
def reject_drawing(request, drawing_id: str, data: DrawingRejectIn = DrawingRejectIn()):
    doc = DrawingDoc.objects.select_for_update().filter(id=drawing_id, is_deleted=False).first()
    if not doc:
        raise HttpError(404, '图纸文档不存在')
    if doc.status != 'pending_review':
        raise HttpError(400, '仅待审签可驳回')
    doc.status = 'draft'
    doc.reject_reason = (data.reason or '')[:256] or None
    doc.save(update_fields=['status', 'reject_reason', 'sys_update_datetime'])
    return _serialize(_load(doc.id))


@router.post('/drawing/{drawing_id}/release', response=DrawingDocOut, summary='发放图纸（兼容：待审签→发放）')
@transaction.atomic
def release_drawing(request, drawing_id: str):
    """兼容旧前端：草稿也可直接发放；优先走审签路径。"""
    doc = DrawingDoc.objects.select_for_update().filter(id=drawing_id, is_deleted=False).first()
    if not doc:
        raise HttpError(404, '图纸文档不存在')
    if doc.status == 'draft':
        doc.status = 'pending_review'
        doc.submitted_at = timezone.now()
        doc.submitted_by = _actor_name(request)
        doc.save(update_fields=['status', 'submitted_at', 'submitted_by', 'sys_update_datetime'])
    if doc.status != 'pending_review':
        raise HttpError(400, '仅草稿/待审签可发放')
    now = timezone.now()
    actor = _actor_name(request)
    doc.status = 'released'
    doc.approved_at = now
    doc.approved_by = actor
    doc.released_at = now
    doc.save(
        update_fields=[
            'status',
            'approved_at',
            'approved_by',
            'released_at',
            'sys_update_datetime',
        ]
    )
    # S31：版本互斥——同产品同文档号的其他 released 版本自动作废
    supersede_previous_released(doc, actor)
    return _serialize(_load(doc.id))


@router.post('/drawing/{drawing_id}/obsolete', response=DrawingDocOut, summary='作废图纸')
@transaction.atomic
def obsolete_drawing(request, drawing_id: str):
    doc = DrawingDoc.objects.select_for_update().filter(id=drawing_id, is_deleted=False).first()
    if not doc:
        raise HttpError(404, '图纸文档不存在')
    if doc.status == 'obsolete':
        raise HttpError(400, '文档已作废')
    doc.status = 'obsolete'
    doc.save(update_fields=['status', 'sys_update_datetime'])
    return _serialize(_load(doc.id))


@router.delete('/drawing/{drawing_id}', summary='删除草稿图纸')
def delete_drawing(request, drawing_id: str):
    doc = DrawingDoc.objects.filter(id=drawing_id, is_deleted=False).first()
    if not doc:
        raise HttpError(404, '图纸文档不存在')
    if doc.status != 'draft':
        raise HttpError(400, '仅草稿可删除')
    doc.is_deleted = True
    doc.save(update_fields=['is_deleted', 'sys_update_datetime'])
    return {'success': True}
