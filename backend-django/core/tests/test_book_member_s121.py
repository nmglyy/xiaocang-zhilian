# -*- coding: utf-8 -*-
"""S121a：账套用户级授权（审计 #35，方案 A：成员表）。

规则：superuser 恒放行；账套未配置任何成员 → 未配置态放行（升级
零破坏）；配置成员后非成员访问 → 403。成员管理端点仅超管。
"""
from datetime import date
from decimal import Decimal

from django.test import RequestFactory

from core.erp.base_model import Client, Warehouse
from core.erp.ledger_book import get_book_by_id, resolve_book_from_request
from core.erp.ledger_model import AccountBook, BookMember
from core.erp.sales_model import SalesOrder
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class BookMemberAccessS121TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.rf = RequestFactory()
        cls.admin = User.objects.create(username='s121admin', password='x', is_superuser=True)
        cls.member = User.objects.create(username='s121member', password='x')
        cls.outsider = User.objects.create(username='s121outsider', password='x')
        cls.book = AccountBook.objects.create(name='S121账套', start_year=2026)

    def test_unconfigured_book_allows_any_user(self):
        """未配置成员 → 未配置态放行（升级零破坏）。"""
        req = self.rf.get('/x')
        req.auth = self.outsider
        result = resolve_book_from_request(req, book_id=str(self.book.id))
        self.assertEqual(str(result.id), str(self.book.id))

    def test_member_user_passes_after_configured(self):
        BookMember.objects.create(book=self.book, user=self.member, role='write')
        req = self.rf.get('/x')
        req.auth = self.member
        result = resolve_book_from_request(req, book_id=str(self.book.id))
        self.assertEqual(str(result.id), str(self.book.id))

    def test_non_member_rejected_after_configured(self):
        BookMember.objects.create(book=self.book, user=self.member, role='write')
        req = self.rf.get('/x')
        req.auth = self.outsider
        with self.assertRaises(Exception) as ctx:
            resolve_book_from_request(req, book_id=str(self.book.id))
        self.assertIn('账套访问权限', str(ctx.exception))

    def test_superuser_always_passes(self):
        BookMember.objects.create(book=self.book, user=self.member, role='write')
        req = self.rf.get('/x')
        req.auth = self.admin
        result = resolve_book_from_request(req, book_id=str(self.book.id))
        self.assertEqual(str(result.id), str(self.book.id))

    def test_get_book_by_id_direct_call_with_user_validated(self):
        BookMember.objects.create(book=self.book, user=self.member, role='write')
        with self.assertRaises(Exception):
            get_book_by_id(str(self.book.id), user=self.outsider)
        get_book_by_id(str(self.book.id), user=self.member)

    def test_removed_member_regains_403(self):
        """移除成员后账套仍处于配置态（还有其他成员）→ 被移除者 403。"""
        BookMember.objects.create(book=self.book, user=self.member, role='write')
        m2 = BookMember.objects.create(book=self.book, user=self.outsider, role='read')
        m2.is_deleted = True
        m2.save(update_fields=['is_deleted'])
        # outsider 被移除但账套仍有 member → 配置态 → outsider 403
        req = self.rf.get('/x')
        req.auth = self.outsider
        with self.assertRaises(Exception):
            resolve_book_from_request(req, book_id=str(self.book.id))


class BookMemberApiS121TestCase(TenantTestBase):
    """成员管理端点：仅超管可操作。"""

    @classmethod
    def setUpTestData(cls):
        cls.rf = RequestFactory()
        cls.admin = User.objects.create(username='s121api', password='x', is_superuser=True)
        cls.normal = User.objects.create(username='s121normal', password='x')
        cls.target = User.objects.create(username='s121target', password='x')
        cls.book = AccountBook.objects.create(name='S121账套B', start_year=2026)

    def _add(self, auth_user):
        from core.erp.ledger_api import add_book_member

        req = self.rf.post(
            f'/x/{self.book.id}/members',
            data={"user_id": str(self.target.id), "role": "write"},
            content_type='application/json',
        )
        req.auth = auth_user
        return add_book_member(req, str(self.book.id), {"user_id": str(self.target.id), "role": "write"})

    def test_admin_adds_and_removes_member(self):
        from core.erp.ledger_api import list_book_members, remove_book_member

        result = self._add(self.admin)
        self.assertEqual(result['role'], 'write')
        req = self.rf.get('/x')
        req.auth = self.admin
        rows = list_book_members(req, str(self.book.id))
        self.assertTrue(any(r['user_id'] == str(self.target.id) for r in rows))
        req2 = self.rf.delete('/x')
        req2.auth = self.admin
        remove_book_member(req2, str(self.book.id), str(self.target.id))
        req3 = self.rf.get('/x')
        req3.auth = self.admin
        rows2 = list_book_members(req3, str(self.book.id))
        self.assertFalse(any(r['user_id'] == str(self.target.id) for r in rows2))

    def test_normal_user_cannot_manage_members(self):
        from core.erp.ledger_api import list_book_members

        req = self.rf.get('/x')
        req.auth = self.normal
        with self.assertRaises(Exception) as ctx:
            list_book_members(req, str(self.book.id))
        self.assertIn('仅管理员', str(ctx.exception))
