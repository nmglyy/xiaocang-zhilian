# -*- coding: utf-8 -*-
"""
多租户测试基类。

背景：项目在 PostgreSQL 下默认启用 django-tenants，DATABASE_ROUTERS 是
TenantSyncRouter。`manage.py test` 建测试库时只会把 SHARED_APPS 迁到 public
schema，core / scheduler（TENANT_APPS）的表压根不建，于是所有基于
`django.test.TestCase` 的用例在 setUpClass 阶段就报
`relation "core_user" does not exist` —— 整个测试套件长期全红、不可跑。

为什么不用 django_tenants 自带的 TenantTestCase / FastTenantTestCase：
两者都重写了 setUpClass 但没有调用 super()，Django 的 TestCase.setUpClass 因此不执行，
结果是 (1) setUpTestData 不会被调用（实测报
`AttributeError: 'XXX' object has no attribute 'supplier'`）；
(2) 用例没有 cls_atomics 事务包裹，数据会在测试之间残留。

本基类的做法：
- 第一个用例类创建 `fast_test` schema 并对 TENANT_APPS 执行迁移，后续类复用；
- schema 切换完成后再调用 Django 的 TestCase.setUpClass，
  保证类级事务与 setUpTestData 都跑在正确的 schema 里。
"""
from django.db import connection
from django.test import TestCase
from django_tenants.utils import get_tenant_domain_model, get_tenant_model

TEST_SCHEMA_NAME = 'fast_test'
TEST_TENANT_NAME = '测试租户'
TEST_TENANT_SLUG = 'fast-test'
TEST_TENANT_DOMAIN = 'tenant.fast-test.com'


class TenantTestBase(TestCase):
    """所有需要访问 core / scheduler 表的测试类都应继承本基类。

    S122/审计#02：质检三门禁生产语义默认开启。绝大多数流程测试
    （完工/报工/缴库）关注非门禁行为，基类统一**关闭门禁**；
    需要门禁语义的测试（如 test_qc_s12）设 `qc_gates_keep_default = True`。
    """

    tenant = None
    qc_gates_keep_default = False

    @classmethod
    def _set_qc_gates(cls, value: bool):
        from core.erp.qc_model import QcGateConfig

        row = QcGateConfig.objects.filter(is_deleted=False).first()
        if row is None:
            QcGateConfig.objects.create(
                block_complete_on_fail=value,
                require_ipqc_before_report=value,
                require_fqc_before_complete=value,
            )
        else:
            QcGateConfig.objects.filter(id=row.id).update(
                block_complete_on_fail=value,
                require_ipqc_before_report=value,
                require_fqc_before_complete=value,
            )

    @classmethod
    def setup_tenant(cls, tenant):
        """saas.Client 的 name / slug 是必填字段，这里统一填默认值。"""
        tenant.name = TEST_TENANT_NAME
        tenant.slug = TEST_TENANT_SLUG

    @classmethod
    def _ensure_test_tenant(cls):
        """复用或创建测试用 schema（建 schema 会顺带迁移 TENANT_APPS）。"""
        if cls.tenant is None or cls.tenant.pk is None:
            tenant_model = get_tenant_model()
            tenant = tenant_model.objects.filter(schema_name=TEST_SCHEMA_NAME).first()
            if tenant is None:
                tenant = tenant_model(schema_name=TEST_SCHEMA_NAME)
                cls.setup_tenant(tenant)
                tenant.save(verbosity=0)
                get_tenant_domain_model().objects.get_or_create(
                    domain=TEST_TENANT_DOMAIN, defaults={'tenant': tenant}
                )
            cls.tenant = tenant

    @classmethod
    def setUpClass(cls):
        cls._ensure_test_tenant()
        connection.set_tenant(cls.tenant)
        # 必须在 schema 切换之后，否则类级事务会开在 public schema 上
        super().setUpClass()
        # schema 切换后（而非之前）才能触及租户表
        if not cls.qc_gates_keep_default:
            cls._set_qc_gates(False)

    @classmethod
    def tearDownClass(cls):
        # 无需恢复：每个用例类的 setUpClass 都会按需重设门禁
        super().tearDownClass()
        connection.set_schema_to_public()
