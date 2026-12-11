# -*- coding: utf-8 -*-
"""S90：干部任免薄做 — 登记留痕 + 可选回写职级名。"""
from datetime import date

from core.hr.cadre_model import CadreAppointment
from core.hr.cadre_service import create_cadre_appointment, void_cadre_appointment
from core.hr.employee_model import Employee
from core.hr.headcount_model import EmployeeChangeLog
from core.tests.tenant_test_base import TenantTestBase
from core.user.user_model import User


class S90HrCadreTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create(username='s90_user', password='secret', name='组织干部')
        cls.emp = Employee.objects.create(
            code='S90-E01',
            name='赵六',
            status='active',
            grade_name='科员',
        )

    def test_create_appointment_defaults_title_from(self):
        row = create_cadre_appointment(
            employee_id=str(self.emp.id),
            action='promote',
            effective_date=date(2026, 11, 20),
            title_to='副科长',
            decision_org='董事会',
            doc_ref='董发〔2026〕12号',
            creator=self.user,
        )
        self.assertEqual(row.status, 'effective')
        self.assertEqual(row.title_from, '科员')
        self.assertEqual(row.title_to, '副科长')
        self.assertTrue(row.number)

    def test_sync_employee_title_writes_change_log(self):
        row = create_cadre_appointment(
            employee_id=str(self.emp.id),
            action='appoint',
            effective_date=date(2026, 11, 21),
            title_to='科长',
            sync_employee_title=True,
            creator=self.user,
        )
        self.emp.refresh_from_db()
        self.assertEqual(self.emp.grade_name, '科长')
        log = EmployeeChangeLog.objects.filter(
            employee=self.emp, field='grade_name', new_value='科长'
        ).first()
        self.assertIsNotNone(log)
        self.assertIn(row.number, log.remark)

    def test_void_appointment(self):
        row = create_cadre_appointment(
            employee_id=str(self.emp.id),
            action='remove',
            effective_date=date(2026, 11, 18),
            title_to='',
            creator=self.user,
        )
        void_cadre_appointment(row, operator=self.user)
        row.refresh_from_db()
        self.assertEqual(row.status, 'void')

    def test_employee_cadre_query(self):
        create_cadre_appointment(
            employee_id=str(self.emp.id),
            action='transfer',
            effective_date=date(2026, 10, 1),
            title_to='主办',
            creator=self.user,
        )
        qs = CadreAppointment.objects.filter(employee_id=self.emp.id, is_deleted=False)
        self.assertGreaterEqual(qs.count(), 1)
