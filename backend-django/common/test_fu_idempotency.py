#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""幂等装饰器单元测试（locmem cache）。"""
from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from ninja.errors import HttpError

from common.fu_idempotency import idempotent


class _Req:
    def __init__(self, key=None, user_id="u1"):
        self.method = "POST"
        self.path = "/api/core/crm/demo"
        self.META = {}
        if key:
            self.META["HTTP_IDEMPOTENCY_KEY"] = key
        self.auth = type("A", (), {"id": user_id})()
        self.GET = {}


@override_settings(
    CACHES={
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
            "LOCATION": "idem-test",
        }
    }
)
class IdempotencyTests(SimpleTestCase):
    def setUp(self):
        cache.clear()
        self.calls = {"n": 0}

        @idempotent(ttl=60, scope="demo")
        def demo(request):
            self.calls["n"] += 1
            return {"ok": True, "n": self.calls["n"]}

        self.demo = demo

    def test_no_key_passthrough(self):
        r1 = self.demo(_Req())
        r2 = self.demo(_Req())
        self.assertEqual(self.calls["n"], 2)
        self.assertEqual(r1["n"], 1)
        self.assertEqual(r2["n"], 2)

    def test_same_key_returns_cached(self):
        req = _Req(key="key-abc-123456")
        r1 = self.demo(req)
        r2 = self.demo(_Req(key="key-abc-123456"))
        self.assertEqual(self.calls["n"], 1)
        self.assertEqual(r1, r2)
        self.assertEqual(r2["n"], 1)

    def test_required_missing_key(self):
        @idempotent(required=True)
        def must(request):
            return {"ok": True}

        with self.assertRaises(HttpError) as ctx:
            must(_Req())
        self.assertEqual(ctx.exception.status_code, 400)

    def test_failure_releases_lock(self):
        @idempotent(ttl=60)
        def boom(request):
            self.calls["n"] += 1
            raise ValueError("fail")

        with self.assertRaises(ValueError):
            boom(_Req(key="fail-key-12345"))
        # 失败后同 key 可再试
        with self.assertRaises(ValueError):
            boom(_Req(key="fail-key-12345"))
        self.assertEqual(self.calls["n"], 2)
