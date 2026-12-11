#!/usr/bin/env python
# -*- coding: utf-8 -*-
from django.core.management.base import BaseCommand, CommandError

from saas.service import TenantProvisionService


class Command(BaseCommand):
    help = '开通租户：CREATE SCHEMA + migrate + 首管账号（需 MULTI_TENANT_ENABLED）'

    def add_arguments(self, parser):
        parser.add_argument('client_id', help='Client UUID')
        parser.add_argument('--admin-username', default='admin')
        parser.add_argument('--admin-password', default=None)
        parser.add_argument('--admin-name', default='管理员')
        parser.add_argument('--admin-email', default='')
        parser.add_argument('--force', action='store_true')

    def handle(self, *args, **options):
        try:
            client = TenantProvisionService.provision_client(
                client_id=options['client_id'],
                admin_username=options['admin_username'],
                admin_password=options['admin_password'],
                admin_name=options['admin_name'],
                admin_email=options['admin_email'],
                force=options['force'],
            )
        except Exception as exc:
            # HttpError / 其它
            msg = getattr(exc, 'message', None) or str(exc)
            raise CommandError(msg) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f'开通完成: {client.slug} schema={client.schema_name} status={client.status}'
            )
        )
