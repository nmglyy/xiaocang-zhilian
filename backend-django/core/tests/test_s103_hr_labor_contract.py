# -*- coding: utf-8 -*-
"""S103：劳动合同登记 / 生效 / 解除 / 到期。"""
from datetime import date, timedelta

from common.business_exceptions import BusinessException
from core.hr.contract_model import LaborContract
from core.hr.contract_service import (
    activate_labor_contract,
    create_labor_contract,
    list_expiring_contracts,
    refresh_expired_contracts,
    terminate_labor_contract,
    void_labor_contract,
)
from core.hr.employee_model import Employee
from core.tests.tenant_test_base import TenantTestBase


class S103HrLaborContractTestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.emp = Employee.objects.create(
            code='S103-E01',
            name='合同员工',
            status='active',
        )

    def test_create_active_fixed(self):
        row = create_labor_contract(
            employee_id=str(self.emp.id),
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
            contract_type='fixed',
            probation_months=3,
            activate=True,
        )
        self.assertEqual(row.status, 'active')
        self.assertTrue(row.number)

    def test_fixed_requires_end_date(self):
        with self.assertRaises(BusinessException):
            create_labor_contract(
                employee_id=str(self.emp.id),
                start_date=date(2026, 1, 1),
                contract_type='fixed',
                end_date=None,
            )

    def test_only_one_active(self):
        # 日期相对 today 取值——写死过去的日期会让 activate 合同
        # 直接落 expired（S82 期间踩过），唯一性校验只拦 active
        create_labor_contract(
            employee_id=str(self.emp.id),
            start_date=date.today(),
            end_date=date.today() + timedelta(days=180),
            activate=True,
        )
        with self.assertRaises(BusinessException):
            create_labor_contract(
                employee_id=str(self.emp.id),
                start_date=date.today() + timedelta(days=1),
                end_date=date.today() + timedelta(days=365),
                activate=True,
            )

    def test_terminate_and_void_rules(self):
        row = create_labor_contract(
            employee_id=str(self.emp.id),
            start_date=date(2026, 1, 1),
            end_date=date(2027, 1, 1),
            activate=True,
        )
        terminate_labor_contract(contract_id=str(row.id), reason='协商解除')
        row.refresh_from_db()
        self.assertEqual(row.status, 'terminated')
        with self.assertRaises(BusinessException):
            void_labor_contract(contract_id=str(row.id))

    def test_draft_activate_and_expiring(self):
        row = create_labor_contract(
            employee_id=str(self.emp.id),
            start_date=date.today(),
            end_date=date.today() + timedelta(days=10),
            activate=False,
        )
        self.assertEqual(row.status, 'draft')
        activate_labor_contract(contract_id=str(row.id))
        row.refresh_from_db()
        self.assertEqual(row.status, 'active')
        qs = list_expiring_contracts(within_days=15)
        self.assertTrue(qs.filter(id=row.id).exists())

    def test_refresh_expired(self):
        row = create_labor_contract(
            employee_id=str(self.emp.id),
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            contract_type='fixed',
            activate=True,
        )
        # force active even if create marked expired
        LaborContract.objects.filter(id=row.id).update(status='active')
        n = refresh_expired_contracts(as_of=date(2026, 1, 2))
        self.assertGreaterEqual(n, 1)
        row.refresh_from_db()
        self.assertEqual(row.status, 'expired')
