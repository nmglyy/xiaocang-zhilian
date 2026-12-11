#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""SaaS Celery 任务。"""
import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name='saas.provision_tenant', bind=True, max_retries=1, soft_time_limit=600)
def provision_tenant_task(
    self,
    client_id: str,
    admin_username: str = 'admin',
    admin_password: str | None = None,
    admin_name: str = '管理员',
    admin_email: str = '',
    force: bool = False,
    actor_id: str = '',
    ip: str = '',
):
    """异步开通租户：schema + migrate + 首管 + 菜单种子。"""
    from saas.models import PlatformUser
    from saas.service import TenantProvisionService

    actor = None
    if actor_id:
        actor = PlatformUser.objects.filter(pk=actor_id).first()

    try:
        client = TenantProvisionService.provision_client(
            client_id=client_id,
            admin_username=admin_username,
            admin_password=admin_password,
            admin_name=admin_name,
            admin_email=admin_email,
            force=force,
            actor=actor,
            ip=ip,
        )
        return {
            'ok': True,
            'client_id': str(client.pk),
            'slug': client.slug,
            'schema_name': client.schema_name,
            'status': client.status,
        }
    except Exception as exc:
        logger.exception('provision_tenant_task failed: %s', client_id)
        # ninja HttpError 带 message
        message = getattr(exc, 'message', None) or str(exc)
        return {'ok': False, 'client_id': client_id, 'error': message}
