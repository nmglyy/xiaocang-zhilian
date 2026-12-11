# -*- coding: utf-8 -*-
"""S63：波次拣货 API。"""
from typing import Optional

from ninja import Router, Schema

router = Router()


class WavePickCreateIn(Schema):
    warehouse_id: str
    sales_out_ids: list[str]
    remark: Optional[str] = None


@router.get('/wave-pick', summary='波次拣货列表')
def api_list_wave_picks(
    request,
    status: Optional[str] = None,
    warehouse_id: Optional[str] = None,
    keyword: Optional[str] = None,
):
    from core.erp.wave_pick_service import list_wave_picks

    return list_wave_picks(status=status, warehouse_id=warehouse_id, keyword=keyword)


@router.post('/wave-pick', summary='创建波次拣货')
def api_create_wave_pick(request, data: WavePickCreateIn):
    from core.erp.wave_pick_service import create_wave_pick, get_wave, wave_pick_out

    wave = create_wave_pick(
        warehouse_id=data.warehouse_id,
        sales_out_ids=data.sales_out_ids,
        remark=data.remark,
        user=request.auth,
    )
    return wave_pick_out(get_wave(str(wave.id)))


@router.get('/wave-pick/{wave_id}', summary='波次拣货详情')
def api_get_wave_pick(request, wave_id: str):
    from core.erp.wave_pick_service import get_wave, wave_pick_out

    return wave_pick_out(get_wave(wave_id))


@router.post('/wave-pick/{wave_id}/release', summary='释放波次')
def api_release_wave_pick(request, wave_id: str):
    from core.erp.wave_pick_service import get_wave, release_wave_pick, wave_pick_out

    wave = release_wave_pick(wave_id)
    return wave_pick_out(get_wave(str(wave.id)))


@router.post('/wave-pick/{wave_id}/cancel', summary='取消波次')
def api_cancel_wave_pick(request, wave_id: str):
    from core.erp.wave_pick_service import cancel_wave_pick, get_wave, wave_pick_out

    wave = cancel_wave_pick(wave_id)
    return wave_pick_out(get_wave(str(wave.id)))


@router.get('/wave-pick/{wave_id}/export', summary='拣货单导出（按 FEFO 展开批次）')
def api_export_wave_pick(request, wave_id: str):
    from core.erp.csv_export import csv_response
    from core.erp.wave_pick_service import get_wave, wave_pick_export_rows

    header, rows = wave_pick_export_rows(get_wave(wave_id))
    return csv_response('wave-pick.csv', header, rows)


@router.post('/wave-pick/{wave_id}/push-approve', summary='波次成员批量推审核')
def api_push_wave_orders(request, wave_id: str):
    from core.erp.wave_pick_service import get_wave, push_wave_orders, wave_pick_out

    result = push_wave_orders(wave_id, user=request.auth)
    result['wave'] = wave_pick_out(get_wave(wave_id))
    return result


class WavePickLinePickIn(Schema):
    picked_quantity: float


@router.post('/wave-pick/line/{line_id}/pick', summary='记录拣货数量')
def api_pick_wave_line(request, line_id: str, data: WavePickLinePickIn):
    from core.erp.wave_pick_service import get_wave, pick_wave_line, wave_pick_out

    line = pick_wave_line(
        line_id, picked_quantity=data.picked_quantity, user=request.auth
    )
    return wave_pick_out(get_wave(str(line.wave_id)))
