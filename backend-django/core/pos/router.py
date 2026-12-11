#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
POS router configuration.
"""
from ninja import Router

from core.pos.pos_api import router as pos_api_router
from core.pos.store_api import router as store_api_router


pos_router = Router()
pos_router.add_router("", pos_api_router, tags=["POS"])
pos_router.add_router("", store_api_router, tags=["POS-Store-Management"])

