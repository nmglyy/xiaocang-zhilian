#!/usr/bin/env python
# -*- coding: utf-8 -*-

from ninja import Router

from .cart_api import router as cart_router
from .admin_api import router as admin_router
from .config_api import router as config_router
from .customer_api import router as customer_router
from .message_api import router as message_router
from .order_api import router as order_router
from .groupon_api import router as groupon_router
from .payment_gateway_api import router as payment_gateway_router
from .pos_auth_api import router as pos_auth_router
from .print_api import router as print_router
from .product_api import router as product_router
from .store_api import router as store_router
from .user_api import router as user_router

router = Router(tags=["POS-System"])

router.add_router("", pos_auth_router, tags=["POS-Auth"])
router.add_router("", store_router, tags=["POS-Store"])
router.add_router("", user_router, tags=["POS-User"])
router.add_router("", product_router, tags=["POS-Product"])
router.add_router("", message_router, tags=["POS-Message"])
router.add_router("", customer_router, tags=["POS-Customer"])
router.add_router("", cart_router, tags=["POS-Cart"])
router.add_router("", order_router, tags=["POS-Order"])
router.add_router("", config_router, tags=["POS-Config"])
router.add_router("", admin_router, tags=["POS-Admin"])
router.add_router("/payment", payment_gateway_router, tags=["POS-Payment-Gateway"])
router.add_router("", groupon_router, tags=["POS-Groupon"])
router.add_router("", print_router, tags=["POS-Print"])
