# -*- coding: utf-8 -*-
"""S101：企微/钉钉已绑账号 → Employee。"""
from core.hr.employee_model import Employee
from core.hr.employee_oa_service import sync_employees_from_oa
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S101EmployeeOaSyncTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.u_ww = User.objects.create(
            username='s101_ww',
            password='secret',
            name='企微张三',
            wecom_userid='ww_zhangsan',
            mobile='13900001001',
        )
        cls.u_dd = User.objects.create(
            username='s101_dd',
            password='secret',
            name='钉钉李四',
            dingtalk_unionid='dd_lisi',
            mobile='13900001002',
        )
        cls.u_plain = User.objects.create(
            username='s101_plain',
            password='secret',
            name='无OA',
            mobile='13900001003',
        )

    def test_sync_wecom_creates(self):
        r = sync_employees_from_oa(provider='wecom')
        self.assertEqual(r['created'], 1)
        emp = Employee.objects.get(user=self.u_ww, is_deleted=False)
        self.assertEqual(emp.name, '企微张三')
        self.assertTrue(emp.code.startswith('WW') or emp.code.startswith('E'))
        self.assertIn('oa:', emp.remark or '')

    def test_sync_dingtalk_creates(self):
        r = sync_employees_from_oa(provider='dingtalk')
        self.assertEqual(r['created'], 1)
        self.assertTrue(Employee.objects.filter(user=self.u_dd, is_deleted=False).exists())

    def test_sync_both_skips_plain_and_idempotent(self):
        r1 = sync_employees_from_oa(provider='both')
        self.assertEqual(r1['created'], 2)
        self.assertFalse(Employee.objects.filter(user=self.u_plain, is_deleted=False).exists())
        r2 = sync_employees_from_oa(provider='both', update_existing=True)
        self.assertEqual(r2['created'], 0)
        self.assertGreaterEqual(r2['skipped'] + r2['updated'], 2)

    def test_bind_by_mobile_then_update(self):
        orphan = Employee.objects.create(
            code='S101-ORPHAN',
            name='旧名',
            status='active',
            mobile='13900001001',
        )
        r = sync_employees_from_oa(provider='wecom', update_existing=True)
        self.assertEqual(r['updated'], 1)
        orphan.refresh_from_db()
        self.assertEqual(str(orphan.user_id), str(self.u_ww.id))
        self.assertEqual(orphan.name, '企微张三')

    def test_dry_run_no_write(self):
        before = Employee.objects.filter(is_deleted=False).count()
        r = sync_employees_from_oa(provider='both', dry_run=True)
        self.assertEqual(r['created'], 2)
        self.assertTrue(r['dry_run'])
        self.assertEqual(Employee.objects.filter(is_deleted=False).count(), before)

    def test_left_employee_not_auto_rehire(self):
        emp = Employee.objects.create(
            code='S101-LEFT',
            name='已离职',
            status='left',
            user=self.u_ww,
        )
        r = sync_employees_from_oa(provider='wecom', update_existing=True)
        self.assertEqual(r['created'], 0)
        emp.refresh_from_db()
        self.assertEqual(emp.status, 'left')
        self.assertEqual(emp.name, '已离职')
