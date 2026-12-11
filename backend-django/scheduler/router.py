#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Scheduler router configuration.
"""
from ninja import Router

from scheduler.api import router as scheduler_api_router


scheduler_router = Router()
scheduler_router.add_router("", scheduler_api_router, tags=["Scheduler"])
