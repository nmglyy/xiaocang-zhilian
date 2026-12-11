# -*- coding: utf-8 -*-
"""S87 HR P2：编制占用 + 工资总额策略 + 变更留痕。"""
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.dept.dept_model import Dept
from core.hr.employee_model import Employee
from core.hr.headcount_model import EmployeeChangeLog, HeadcountQuota, WageYearCap
from core.hr.headcount_service import (
    check_headcount_capacity,
    check_wage_cap,
    record_employee_changes,
    snapshot_employee,
)
from core.hr.payroll_service import save_payroll_draft
from core.post.post_model import Post
from core.system_config.system_config_service import SystemConfigService
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S87HrHeadcountTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s87_user', password='secret')
        cls.dept = Dept.objects.create(name='研发部', code='S87-D1')
        cls.post = Post.objects.create(name='工程师', code='S87-P1')
        HeadcountQuota.objects.create(dept=cls.dept, post=cls.post, quota=1)
        WageYearCap.objects.create(year=2026, amount=Decimal('5000'))

    def setUp(self):
        SystemConfigService.set_values('hr', {
            'headcount_over_mode': 'none',
            'wage_cap_mode': 'none',
        })

    def test_headcount_block_when_over(self):
        Employee.objects.create(
            code='S87-E01',
            name='甲',
            dept=self.dept,
            post=self.post,
            status='active',
        )
        SystemConfigService.set_values('hr', {'headcount_over_mode': 'block'})
        with self.assertRaises(BusinessException):
            check_headcount_capacity(
                dept_id=str(self.dept.id),
                post_id=str(self.post.id),
                status='active',
            )

    def test_headcount_warn_returns_message(self):
        Employee.objects.create(
            code='S87-E02',
            name='乙',
            dept=self.dept,
            post=self.post,
            status='active',
        )
        msg = check_headcount_capacity(
            dept_id=str(self.dept.id),
            post_id=str(self.post.id),
            status='active',
            mode='warn',
        )
        self.assertIsNotNone(msg)
        self.assertIn('超限', msg)

    def test_headcount_none_skips(self):
        Employee.objects.create(
            code='S87-E03',
            name='丙',
            dept=self.dept,
            post=self.post,
            status='active',
        )
        msg = check_headcount_capacity(
            dept_id=str(self.dept.id),
            post_id=str(self.post.id),
            status='active',
            mode='none',
        )
        self.assertIsNone(msg)

    def test_left_status_not_counted(self):
        Employee.objects.create(
            code='S87-E04',
            name='丁',
            dept=self.dept,
            post=self.post,
            status='left',
        )
        SystemConfigService.set_values('hr', {'headcount_over_mode': 'block'})
        # 编制1，离职不占，可再入1人
        msg = check_headcount_capacity(
            dept_id=str(self.dept.id),
            post_id=str(self.post.id),
            status='active',
        )
        self.assertIsNone(msg)

    def test_wage_cap_block(self):
        emp = Employee.objects.create(code='S87-E05', name='戊', status='active')
        SystemConfigService.set_values('hr', {'wage_cap_mode': 'block'})
        with self.assertRaises(BusinessException):
            save_payroll_draft(
                year=2026,
                month=3,
                lines=[{'employee_id': str(emp.id), 'amount': Decimal('6000')}],
            )

    def test_wage_cap_warn(self):
        msg = check_wage_cap(year=2026, add_amount=Decimal('6000'), mode='warn')
        self.assertIsNotNone(msg)
        self.assertIn('超限', msg)

    def test_employee_change_log(self):
        emp = Employee.objects.create(
            code='S87-E06',
            name='己',
            dept=self.dept,
            status='active',
            hourly_rate=Decimal('100'),
        )
        before = snapshot_employee(emp)
        emp.status = 'probation'
        emp.hourly_rate = Decimal('120')
        emp.save()
        record_employee_changes(
            emp,
            before=before,
            after=snapshot_employee(emp),
            operator=self.user,
        )
        logs = list(EmployeeChangeLog.objects.filter(employee=emp).order_by('field'))
        fields = {x.field for x in logs}
        self.assertIn('status', fields)
        self.assertIn('hourly_rate', fields)
