# -*- coding: utf-8 -*-
"""S95：招聘薄做 — 需求/候选人/入职转员工。"""
from datetime import date
from decimal import Decimal

from common.business_exceptions import BusinessException
from core.hr.employee_model import Employee
from core.hr.recruit_model import Candidate, JobRequisition
from core.hr.recruit_service import (
    create_candidate,
    create_job_requisition,
    hire_candidate,
    update_candidate_status,
    void_job_requisition,
)
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S95HrRecruitTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s95_user', password='secret')

    def test_hire_creates_employee_and_closes_when_full(self):
        req = create_job_requisition(
            title='后端工程师',
            headcount=1,
            creator=self.user,
        )
        cand = create_candidate(
            name='张三',
            mobile='13800000001',
            requisition_id=str(req.id),
            creator=self.user,
        )
        update_candidate_status(cand, status='offer', operator=self.user)
        hired = hire_candidate(
            cand,
            code='S95-E01',
            hire_date=date(2026, 7, 1),
            hourly_rate=Decimal('120'),
            operator=self.user,
        )
        self.assertEqual(hired.status, 'hired')
        self.assertTrue(hired.employee_id)
        emp = Employee.objects.get(id=hired.employee_id)
        self.assertEqual(emp.code, 'S95-E01')
        self.assertEqual(emp.name, '张三')
        self.assertEqual(emp.status, 'probation')
        self.assertEqual(emp.hourly_rate, Decimal('120.00'))
        req.refresh_from_db()
        self.assertEqual(req.status, 'closed')

    def test_void_blocked_after_hire(self):
        req = create_job_requisition(title='产品经理', headcount=2, creator=self.user)
        cand = create_candidate(name='李四', requisition_id=str(req.id), creator=self.user)
        hire_candidate(cand, code='S95-E02', operator=self.user)
        with self.assertRaises(BusinessException):
            void_job_requisition(req, operator=self.user)

    def test_rejected_cannot_hire(self):
        cand = create_candidate(name='王五', creator=self.user)
        update_candidate_status(cand, status='rejected', operator=self.user)
        with self.assertRaises(BusinessException):
            hire_candidate(cand, operator=self.user)

    def test_cannot_create_as_hired_directly(self):
        with self.assertRaises(BusinessException):
            create_candidate(name='赵六', status='hired', creator=self.user)

    def test_tables_exist(self):
        self.assertEqual(JobRequisition._meta.db_table, 'hr_job_requisition')
        self.assertEqual(Candidate._meta.db_table, 'hr_candidate')
