#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: tasks.py
@Desc: Scheduler Tasks - 定时任务定义 - 在此文件中定义所有的定时任务函数
"""
"""
Scheduler Tasks - 定时任务定义
在此文件中定义所有的定时任务函数
"""
import logging
import os
import subprocess
from pathlib import Path

from django.conf import settings

logger = logging.getLogger(__name__)


def load_initial_data():
    """
    加载初始数据任务
    执行 manage.py loaddata db_init.json
    
    使用方法：
    在调度器中配置此任务，任务代码为：scheduler.tasks.load_initial_data
    """
    try:
        # 获取项目根目录（backend-django目录）
        base_dir = settings.BASE_DIR
        
        # manage.py 路径
        manage_py = base_dir / 'manage.py'
        
        # db_init.json 文件路径（假设在项目根目录）
        fixture_file = base_dir / 'db_init.json'
        
        # 检查文件是否存在
        if not manage_py.exists():
            error_msg = f"manage.py 文件不存在: {manage_py}"
            logger.error(error_msg)
            return {"success": False, "error": error_msg}
        
        if not fixture_file.exists():
            error_msg = f"db_init.json 文件不存在: {fixture_file}"
            logger.error(error_msg)
            return {"success": False, "error": error_msg}
        
        logger.info(f"开始执行 loaddata 命令，加载文件: {fixture_file}")
        
        # 构建命令
        # 使用当前 Python 解释器执行 manage.py
        cmd = [
            'python',
            str(manage_py),
            'loaddata',
            str(fixture_file)
        ]
        
        # 执行命令
        result = subprocess.run(
            cmd,
            cwd=str(base_dir),
            capture_output=True,
            text=True,
            timeout=300  # 5分钟超时
        )
        
        # 记录输出
        if result.stdout:
            logger.info(f"命令输出: {result.stdout}")
        
        if result.stderr:
            logger.warning(f"命令错误输出: {result.stderr}")
        
        # 检查返回码
        if result.returncode == 0:
            success_msg = f"成功加载初始数据: {fixture_file}"
            logger.info(success_msg)
            return {
                "success": True,
                "message": success_msg,
                "stdout": result.stdout,
                "stderr": result.stderr
            }
        else:
            error_msg = f"加载初始数据失败，返回码: {result.returncode}"
            logger.error(error_msg)
            return {
                "success": False,
                "error": error_msg,
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr
            }
            
    except subprocess.TimeoutExpired:
        error_msg = "执行 loaddata 命令超时（超过5分钟）"
        logger.error(error_msg)
        return {"success": False, "error": error_msg}
    
    except Exception as e:
        error_msg = f"执行 loaddata 命令时发生异常: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg, "exception": str(e)}


def example_task():
    """
    示例任务
    演示如何编写一个简单的定时任务
    
    使用方法：
    在调度器中配置此任务，任务代码为：scheduler.tasks.example_task
    """
    logger.info("示例任务开始执行")
    
    try:
        # 执行任务逻辑
        result = "任务执行成功"
        logger.info(result)
        return {"success": True, "message": result}
    
    except Exception as e:
        error_msg = f"任务执行失败: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg}


def cleanup_old_logs():
    """
    清理旧日志任务
    删除超过30天的调度器执行日志
    
    使用方法：
    在调度器中配置此任务，任务代码为：scheduler.tasks.cleanup_old_logs
    建议配置为每天凌晨执行一次
    """
    from datetime import timedelta
    from django.utils import timezone
    from scheduler.models import SchedulerLog
    
    try:
        # 计算30天前的时间
        cutoff_date = timezone.now() - timedelta(days=30)
        
        # 删除旧日志
        deleted_count, _ = SchedulerLog.objects.filter(
            start_time__lt=cutoff_date
        ).delete()
        
        success_msg = f"成功清理 {deleted_count} 条旧日志记录"
        logger.info(success_msg)
        
        return {
            "success": True,
            "message": success_msg,
            "deleted_count": deleted_count
        }
    
    except Exception as e:
        error_msg = f"清理旧日志失败: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg}


def inventory_warnings_check():
    """
    库存预警检查任务
    检查库存上下限、临期、呆滞库存等预警信息
    
    使用方法：
    在调度器中配置此任务，任务代码为：scheduler.tasks.inventory_warnings_check
    建议配置为每天凌晨2点执行一次
    """
    from core.erp.stock_flow_service import BatchAllocationService
    import logging
    
    logger = logging.getLogger(__name__)
    
    try:
        logger.info("开始执行库存预警检查")
        
        # 检查各种预警
        inventory_warnings = BatchAllocationService.check_inventory_warnings()
        expiration_warnings = BatchAllocationService.check_expiration_warnings()
        stale_warnings = BatchAllocationService.check_stale_inventory()
        
        all_warnings = inventory_warnings + expiration_warnings + stale_warnings
        
        # 这里可以发送通知给相关人员
        for warning in all_warnings:
            logger.warning(warning['message'])
            # TODO: 实现通知发送逻辑（站内消息、邮件、短信等）
        
        result_msg = f"库存预警检查完成，发现 {len(all_warnings)} 个预警"
        logger.info(result_msg)
        
        return {
            "success": True,
            "message": result_msg,
            "total_warnings": len(all_warnings),
            "inventory_warnings": len(inventory_warnings),
            "expiration_warnings": len(expiration_warnings),
            "stale_inventory_warnings": len(stale_warnings)
        }
    
    except Exception as e:
        error_msg = f"库存预警检查失败: {str(e)}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg}


def inventory_reconcile_snapshot():
    """
    库存对账快照（S40）
    每天为「库位对账」「批次对账」各采集一条全仓快照，用于观察差异是否收敛。

    使用方法：
    在调度器中配置此任务，任务代码为：scheduler.tasks.inventory_reconcile_snapshot
    建议每天 03:00 执行一次（在库存预警检查之后）
    """
    import logging

    from core.erp.reconcile_snapshot_service import capture_snapshot

    logger = logging.getLogger(__name__)

    try:
        snapshots = []
        for scope in ('location', 'batch'):
            # 同日重复运行只更新当天那一条，避免趋势图出现多个同日点
            snap = capture_snapshot(
                scope, None, None, note='定时快照', dedupe_same_day=True
            )
            snapshots.append(
                {
                    'scope': scope,
                    'diff_rows': snap['diff_rows'],
                    'positive_total': snap['positive_total'],
                    'negative_total': snap['negative_total'],
                }
            )
        message = '；'.join(
            f"{s['scope']} 差异 {s['diff_rows']} 行" for s in snapshots
        )
        logger.info('库存对账快照完成：%s', message)
        return {'success': True, 'message': message, 'snapshots': snapshots}
    except Exception as e:
        error_msg = f'库存对账快照失败: {e}'
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


def todo_center_snapshot():
    """
    待办趋势快照（S47）

    调度器任务代码：scheduler.tasks.todo_center_snapshot
    建议每天 08:30 执行（上班前落点，当天进页面就能看到趋势）

    固定采全公司口径，与触发人权限无关；同一天重复执行覆盖当天，不会重复累积。
    """
    from core.erp.todo_trend_service import capture_todo_snapshot

    try:
        result = capture_todo_snapshot(note='定时采集')
        msg = (
            f"待办快照{'已新建' if result.get('created') else '已覆盖'}："
            f"{result['snapshot_date']} 共 {result['total_count']} 项"
        )
        logger.info(msg)
        return {'success': True, 'message': msg, **result}
    except Exception as e:
        error_msg = f'待办快照失败: {e}'
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


def carrier_trace_sync(limit: int = 50):
    """
    未签收运单轨迹批量同步（S81）

    调度器任务代码：scheduler.tasks.carrier_trace_sync
    建议每 2 小时一次。provider=mock 时也会跑（写假轨迹），
    生产请配置 CARRIER_TRACK_PROVIDER=kuaidi100|http。
    """
    from core.erp.shipment_service import sync_open_shipments

    try:
        result = sync_open_shipments(limit=limit)
        msg = (
            f"承运商同步：成功 {result.get('synced')} / 失败 {result.get('failed')}，"
            f"新增 {result.get('created_total')} 条"
        )
        logger.info(msg)
        return {'success': True, 'message': msg, **result}
    except Exception as e:
        error_msg = f'承运商同步失败: {e}'
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


def finance_arap_overdue_notify(days: int = 30, dry_run: bool = False):
    """
    应收应付逾期预警（S43）

    调度器任务代码：scheduler.tasks.finance_arap_overdue_notify
    建议每天 09:00 执行一次（工作时间开始，便于当天跟进）

    收件人取「有账龄/应收/应付菜单授权」的启用用户，取不到则回退超管；
    同一收件人 24 小时内只推一条（策略层限流）。
    """
    from core.erp.arap_overdue_notify_service import notify_finance_overdue

    try:
        result = notify_finance_overdue(days=days, dry_run=dry_run)
        if result.get('skipped'):
            msg = f"逾期预警跳过：{result['skipped']}"
        else:
            msg = (
                f"逾期预警已推送：{result.get('title')} → {result.get('recipient_count')} 人"
            )
        logger.info(msg)
        return {'success': result.get('success', False), 'message': msg, **result}
    except Exception as e:
        error_msg = f"逾期预警失败: {e}"
        logger.error(error_msg, exc_info=True)
        return {'success': False, 'error': error_msg}


def crm_overdue_notify():
    """
    CRM 逾期待办 + 工单 SLA + 退换货状态回写（站内 + 企微）

    调度器任务代码：scheduler.tasks.crm_overdue_notify
    建议每 15～30 分钟执行一次
    """
    from core.crm import crm_service as svc

    try:
        overdue = svc.notify_overdue_activities()
        sla = svc.notify_ticket_sla_breach()
        returns = svc.sync_pending_return_tickets()
        msg = f"CRM通知完成 overdue={overdue} sla={sla} returns={returns}"
        logger.info(msg)
        return {
            "success": True,
            "message": msg,
            "overdue": overdue,
            "sla": sla,
            "returns": returns,
        }
    except Exception as e:
        error_msg = f"CRM逾期/SLA/退换货同步失败: {e}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg}


def crm_pool_reclaim():
    """
    CRM 公海自动回收

    调度器任务代码：scheduler.tasks.crm_pool_reclaim
    建议每天凌晨执行
    """
    from core.crm import crm_service as svc

    try:
        result = svc.reclaim_stale_accounts(dry_run=False)
        msg = f"公海回收完成 count={result.get('count')}"
        logger.info(msg)
        return {"success": True, "message": msg, **result}
    except Exception as e:
        error_msg = f"公海回收失败: {e}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg}


def crm_tag_rules_run():
    """
    CRM 自动标签规则执行

    调度器任务代码：scheduler.tasks.crm_tag_rules_run
    建议每天凌晨执行
    """
    from core.crm import crm_segment_service as seg_svc

    try:
        # 默认同步企微（有映射才推）；量很大时可在调度参数侧改代码关闭
        result = seg_svc.apply_tag_rules(dry_run=False, sync_wecom=True, wecom_push_limit=200)
        wecom = result.get("wecom") or {}
        msg = (
            f"自动标签完成 scanned={result.get('scanned')} "
            f"tagged={result.get('tagged')} removed={result.get('removed')} "
            f"wecom_pushed={wecom.get('pushed')} skipped={wecom.get('skipped')}"
        )
        logger.info(msg)
        return {"success": True, "message": msg, **result}
    except Exception as e:
        error_msg = f"自动标签失败: {e}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg}


def crm_wecom_tags_compensate():
    """
    企微客户标签补偿同步 → CRM（P2）

    调度器任务代码：scheduler.tasks.crm_wecom_tags_compensate
    建议每小时执行；默认 merge_add，只处理 24h 内未同步的已绑客户
    """
    from core.crm import wecom_tag_service as tag_svc

    try:
        result = tag_svc.compensate_tags_from_wecom(
            mode="merge_add",
            limit=200,
            stale_hours=24,
            only_stale=True,
        )
        msg = (
            f"企微标签补偿完成 scanned={result.get('scanned')} "
            f"ok={result.get('ok')} changed={result.get('changed')} "
            f"skipped={result.get('skipped')} failed={result.get('failed')}"
        )
        logger.info(msg)
        return {"success": True, "message": msg, **result}
    except Exception as e:
        error_msg = f"企微标签补偿失败: {e}"
        logger.error(error_msg, exc_info=True)
        return {"success": False, "error": error_msg}
