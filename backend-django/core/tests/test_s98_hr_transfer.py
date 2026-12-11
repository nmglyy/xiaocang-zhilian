# -*- coding: utf-8 -*-
"""S98：调岗单 H2-02 — 生效回写档案、待生效、作废回滚、变更留痕。"""
from datetime import date, timedelta
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.dept.dept_model import Dept
from core.hr.employee_model import Employee
from core.hr.headcount_model import EmployeeChangeLog
from core.hr.transfer_model import EmployeeTransfer
from core.hr.transfer_service import (
    apply_employee_transfer,
    create_employee_transfer,
    void_employee_transfer,
)
from core.post.post_model import Post
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S98HrTransferTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s98_user', password='secret', name='人事')
        cls.dept_a = Dept.objects.create(name='研发部', code='S98-DA')
        cls.dept_b = Dept.objects.create(name='产品部', code='S98-DB')
        cls.post_a = Post.objects.create(name='工程师', code='S98-PA')
        cls.post_b = Post.objects.create(name='产品经理', code='S98-PB')
        cls.emp = Employee.objects.create(
            code='S98-E01',
            name='钱七',
            dept=cls.dept_a,
            post=cls.post_a,
            status='active',
            hourly_rate=Decimal('100.00'),
            grade_code='G1',
            grade_name='初级',
        )

    def test_create_applies_today_and_writes_change_log(self):
        row = create_employee_transfer(
            employee_id=str(self.emp.id),
            effective_date=date.today(),
            dept_to_id=str(self.dept_b.id),
            post_to_id=str(self.post_b.id),
            hourly_rate_to=Decimal('120.00'),
            grade_code_to='G2',
            grade_name_to='中级',
            creator=self.user,
        )
        self.assertEqual(row.status, 'effective')
        self.assertTrue(row.number)
        self.emp.refresh_from_db()
        self.assertEqual(str(self.emp.dept_id), str(self.dept_b.id))
        self.assertEqual(str(self.emp.post_id), str(self.post_b.id))
        self.assertEqual(self.emp.hourly_rate, Decimal('120.00'))
        self.assertEqual(self.emp.grade_name, '中级')
        log = EmployeeChangeLog.objects.filter(
            employee=self.emp, field='dept_id', new_value=str(self.dept_b.id)
        ).first()
        self.assertIsNotNone(log)
        self.assertIn(row.number, log.remark)

    def test_future_date_stays_scheduled_until_apply(self):
        future = date.today() + timedelta(days=7)
        row = create_employee_transfer(
            employee_id=str(self.emp.id),
            effective_date=future,
            dept_to_id=str(self.dept_b.id),
            creator=self.user,
        )
        self.assertEqual(row.status, 'scheduled')
        self.emp.refresh_from_db()
        self.assertEqual(str(self.emp.dept_id), str(self.dept_a.id))

        apply_employee_transfer(row, operator=self.user)
        row.refresh_from_db()
        self.emp.refresh_from_db()
        self.assertEqual(row.status, 'effective')
        self.assertEqual(str(self.emp.dept_id), str(self.dept_b.id))

    def test_void_restores_employee(self):
        row = create_employee_transfer(
            employee_id=str(self.emp.id),
            effective_date=date.today(),
            dept_to_id=str(self.dept_b.id),
            hourly_rate_to=Decimal('150.00'),
            creator=self.user,
        )
        void_employee_transfer(row, operator=self.user)
        row.refresh_from_db()
        self.emp.refresh_from_db()
        self.assertEqual(row.status, 'void')
        self.assertEqual(str(self.emp.dept_id), str(self.dept_a.id))
        self.assertEqual(self.emp.hourly_rate, Decimal('100.00'))

    def test_no_change_rejected(self):
        with self.assertRaises(BusinessException):
            create_employee_transfer(
                employee_id=str(self.emp.id),
                effective_date=date.today(),
                dept_to_id=str(self.dept_a.id),
                creator=self.user,
            )

    def test_left_employee_rejected(self):
        left = Employee.objects.create(
            code='S98-E02',
            name='孙八',
            status='left',
            dept=self.dept_a,
        )
        with self.assertRaises(BusinessException):
            create_employee_transfer(
                employee_id=str(left.id),
                effective_date=date.today(),
                dept_to_id=str(self.dept_b.id),
                creator=self.user,
            )

    def test_employee_transfer_query(self):
        create_employee_transfer(
            employee_id=str(self.emp.id),
            effective_date=date.today(),
            post_to_id=str(self.post_b.id),
            creator=self.user,
        )
        qs = EmployeeTransfer.objects.filter(employee_id=self.emp.id, is_deleted=False)
        self.assertGreaterEqual(qs.count(), 1)
