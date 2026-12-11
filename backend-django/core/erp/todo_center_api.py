# -*- coding: utf-8 -*-
"""S44/S46：待办中心接口（只读汇总 + 个人视角）。"""
from ninja import Router

from common.fu_schema import response_success

router = Router()


def _scope_handler(request, scope: str):
    """ECN 是唯一有责任人字段的域，只有它能按人过滤。"""
    if scope != 'mine':
        return None
    return getattr(getattr(request, 'auth', None), 'username', None) or None


@router.get('/todo-center', summary='待办中心（库存/财务/PLM/对账跨域汇总）')
def get_todo_center(
    request, stale_days: int = 7, overdue_days: int = 30, scope: str = 'all'
):
    """一次拉齐四域待办，每项带跳转链接。

    - `scope=all`：全公司口径（默认）；
    - `scope=mine`：ECN 只统计指派给自己的事项，其余域无责任人字段仍为全量；
    - 返回的分组已按当前账号菜单授权裁剪，无权查看的域不会出现。
    """
    from core.erp.todo_center_service import build_todo_center

    return response_success(
        data=build_todo_center(
            stale_days=stale_days,
            overdue_days=overdue_days,
            user=getattr(request, 'auth', None),
            scope=scope,
        )
    )


@router.get('/todo-center/trend', summary='待办趋势（每日快照）')
def get_todo_trend(request, days: int = 14):
    """只读：返回最近 N 天已采集的快照点与对比。

    缺数据不补零——空档和「归零」是两件事。
    """
    from core.erp.todo_trend_service import todo_trend

    return response_success(data=todo_trend(days=days))


@router.post('/todo-center/snapshot', summary='采集今日待办快照')
def post_todo_snapshot(request, note: str = None):
    """手动触发一次采集；定时任务每天也会跑一次，重复采集覆盖当天。"""
    from core.erp.todo_trend_service import capture_todo_snapshot

    return response_success(
        data=capture_todo_snapshot(user=getattr(request, 'auth', None), note=note)
    )


@router.get('/todo-center/detail', summary='待办项明细（抽屉懒加载）')
def get_todo_detail(
    request,
    key: str,
    limit: int = 50,
    stale_days: int = 7,
    overdue_days: int = 30,
    scope: str = 'all',
):
    """返回某一待办项的明细行；ECN 类目支持前端就地「标记完成」。"""
    from core.erp.todo_center_service import todo_detail

    return response_success(
        data=todo_detail(
            key,
            limit=limit,
            stale_days=stale_days,
            overdue_days=overdue_days,
            handler=_scope_handler(request, scope),
        )
    )


@router.get('/todo-center/detail/export', summary='待办项明细导出 CSV')
def export_todo_detail(
    request,
    key: str,
    limit: int = 500,
    stale_days: int = 7,
    overdue_days: int = 30,
    scope: str = 'all',
):
    """S52：与抽屉同口径导出，便于发给对应负责人线下跟进。"""
    from core.erp.csv_export import csv_response
    from core.erp.todo_center_service import todo_detail

    detail = todo_detail(
        key,
        limit=limit,
        stale_days=stale_days,
        overdue_days=overdue_days,
        handler=_scope_handler(request, scope),
    )
    return csv_response(
        f'todo-{key}.csv',
        detail['columns'],
        [row['cells'] for row in detail['rows']],
    )
