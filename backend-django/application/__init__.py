#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Package initialization — expose Celery app for `celery -A application worker`."""

from .celery import app as celery_app

__all__ = ('celery_app',)
