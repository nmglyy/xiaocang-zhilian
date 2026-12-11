#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
幂等补齐采购订单 dept_id 列（模型有字段但历史库可能缺列）。

用法:
  python manage.py ensure_purchase_order_dept
"""
from __future__ import annotations

from django.core.management.base import BaseCommand
from django.db import connection


class Command(BaseCommand):
    help = "Ensure purchase_order.dept_id column exists (idempotent)"

    def handle(self, *args, **options):
        with connection.cursor() as c:
            c.execute(
                "SELECT EXISTS ("
                " SELECT 1 FROM information_schema.tables"
                " WHERE table_schema=current_schema() AND table_name='purchase_order')"
            )
            if not c.fetchone()[0]:
                self.stdout.write(self.style.WARNING("purchase_order table missing, skip"))
                return

            c.execute(
                "SELECT EXISTS ("
                " SELECT 1 FROM information_schema.columns"
                " WHERE table_schema=current_schema()"
                " AND table_name='purchase_order' AND column_name='dept_id')"
            )
            if c.fetchone()[0]:
                self.stdout.write("dept_id already exists")
                return

            c.execute(
                "ALTER TABLE purchase_order "
                "ADD COLUMN dept_id varchar(36) NULL"
            )
            self.stdout.write(self.style.SUCCESS("added purchase_order.dept_id"))
