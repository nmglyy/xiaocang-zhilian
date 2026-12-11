# -*- coding: utf-8 -*-
"""
企微 / 钉钉已绑账号 → Employee（HR OA 生态主数据薄做）。

前置：系统配置「组织同步」已把钉钉/企微通讯录写入 User（wecom_userid / dingtalk_unionid）。
本服务不重复拉取 OA 通讯录，只把本地已绑定 OA ID 的账号物化为员工档案。
"""
from __future__ import annotations

from typing import Optional

from django.db import transaction
from django.db.models import Q

from common.business_exceptions import raise_business_error
from common.error_codes import ErrorCode
from core.hr.employee_model import Employee
from core.user.user_model import User


def _oa_user_qs(provider: str):
    qs = User.objects.filter(is_deleted=False, is_active=True)
    if provider == 'wecom':
        return qs.exclude(Q(wecom_userid__isnull=True) | Q(wecom_userid=''))
    if provider == 'dingtalk':
        return qs.exclude(Q(dingtalk_unionid__isnull=True) | Q(dingtalk_unionid=''))
    # both
    return qs.filter(
        Q(wecom_userid__isnull=False) & ~Q(wecom_userid='')
        | Q(dingtalk_unionid__isnull=False) & ~Q(dingtalk_unionid='')
    )


def _pick_post_id(user: User) -> Optional[str]:
    post = user.post.filter(is_deleted=False).order_by('code').first()
    return str(post.id) if post else None


def _suggest_code(user: User, provider: str) -> str:
    """优先用 OA ID 稳定工号；冲突则走自动编号。"""
    if provider == 'wecom' and (user.wecom_userid or '').strip():
        raw = f"WW{(user.wecom_userid or '').strip()}"
    elif provider == 'dingtalk' and (user.dingtalk_unionid or '').strip():
        raw = f"DD{(user.dingtalk_unionid or '').strip()}"
    elif (user.wecom_userid or '').strip():
        raw = f"WW{(user.wecom_userid or '').strip()}"
    elif (user.dingtalk_unionid or '').strip():
        raw = f"DD{(user.dingtalk_unionid or '').strip()}"
    else:
        raw = ''
    code = ''.join(ch for ch in raw if ch.isalnum() or ch in '-_')[:32]
    if code and not Employee.objects.filter(code=code, is_deleted=False).exists():
        return code
    return Employee.get_number()


def _find_employee_for_user(user: User) -> Optional[Employee]:
    emp = (
        Employee.objects.filter(user_id=user.id, is_deleted=False)
        .order_by('-sys_create_datetime')
        .first()
    )
    if emp:
        return emp
    mobile = (user.mobile or '').strip()
    if mobile:
        return (
            Employee.objects.filter(mobile=mobile, is_deleted=False, user__isnull=True)
            .order_by('-sys_create_datetime')
            .first()
        )
    return None


@transaction.atomic
def sync_employees_from_oa(
    *,
    provider: str = 'both',
    update_existing: bool = True,
    dry_run: bool = False,
    operator=None,
) -> dict:
    provider = (provider or 'both').strip().lower()
    if provider not in ('wecom', 'dingtalk', 'both'):
        raise_business_error(
            ErrorCode.COMMON_VALIDATION_ERROR,
            'provider 仅支持 wecom / dingtalk / both',
        )

    users = list(_oa_user_qs(provider).select_related('dept').prefetch_related('post'))
    created = 0
    updated = 0
    skipped = 0
    samples: list[dict] = []

    for user in users:
        emp = _find_employee_for_user(user)
        display_name = (user.name or user.username or '').strip() or '未命名'
        mobile = (user.mobile or '').strip()
        dept_id = user.dept_id
        post_id = _pick_post_id(user)

        if emp is None:
            if dry_run:
                created += 1
                if len(samples) < 20:
                    samples.append(
                        {
                            'action': 'create',
                            'user_id': str(user.id),
                            'name': display_name,
                            'mobile': mobile,
                        }
                    )
                continue
            emp = Employee(
                code=_suggest_code(user, provider),
                name=display_name,
                status='active',
                user=user,
                dept_id=dept_id,
                post_id=post_id,
                mobile=mobile,
                can_timesheet=True,
                remark=f'oa:{provider}',
            )
            emp.sys_creator = operator
            emp.save()
            created += 1
            if len(samples) < 20:
                samples.append(
                    {
                        'action': 'create',
                        'employee_id': str(emp.id),
                        'code': emp.code,
                        'name': emp.name,
                    }
                )
            continue

        if not update_existing:
            skipped += 1
            continue

        changed = False
        if not emp.user_id:
            emp.user = user
            changed = True
        if display_name and emp.name != display_name:
            emp.name = display_name
            changed = True
        if mobile and emp.mobile != mobile:
            emp.mobile = mobile
            changed = True
        if dept_id and emp.dept_id != dept_id:
            emp.dept_id = dept_id
            changed = True
        if post_id and emp.post_id != post_id:
            emp.post_id = post_id
            changed = True
        if emp.status == 'left':
            # OA 仍活跃账号：不自动复职，留给 HR 人工处理
            skipped += 1
            continue
        if not changed:
            skipped += 1
            continue
        if dry_run:
            updated += 1
            if len(samples) < 20:
                samples.append(
                    {
                        'action': 'update',
                        'employee_id': str(emp.id),
                        'code': emp.code,
                        'name': display_name,
                    }
                )
            continue
        emp.sys_modifier = operator
        emp.save()
        updated += 1
        if len(samples) < 20:
            samples.append(
                {
                    'action': 'update',
                    'employee_id': str(emp.id),
                    'code': emp.code,
                    'name': emp.name,
                }
            )

    return {
        'provider': provider,
        'dry_run': dry_run,
        'scanned': len(users),
        'created': created,
        'updated': updated,
        'skipped': skipped,
        'samples': samples,
    }
