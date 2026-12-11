# -*- coding: utf-8 -*-
"""S31 产品文档库：文档类型 + 有效版本解析 + 版本互斥。

验收口径（roadmap §8 S31）：产品可查全部受控文档有效版本。
"""
from core.erp.drawing_doc_service import (
    get_valid_doc,
    product_doc_library,
    supersede_previous_released,
)
from core.erp.drawing_model import DrawingDoc
from core.erp.goods_model import Goods, GoodsUnit
from core.tests.tenant_test_base import TenantTestBase


class ProductDocLibraryS31TestCase(TenantTestBase):
    @classmethod
    def setUpTestData(cls):
        cls.unit = GoodsUnit.objects.create(name='S31件')
        cls.product = Goods.objects.create(
            number='S31-P', name='S31成品', unit=cls.unit, can_purchase=True
        )

    def _mk(self, doc_no, version='1.0', doc_type='drawing', status='draft', **kw):
        return DrawingDoc.objects.create(
            doc_no=doc_no,
            doc_type=doc_type,
            title=f'{doc_no} 标题',
            version=version,
            product=self.product,
            status=status,
            **kw,
        )

    # ---------- 存量等价 ----------

    def test_legacy_doc_defaults_to_drawing_type(self):
        doc = self._mk('DWG-A')
        self.assertEqual(doc.doc_type, 'drawing')

    # ---------- 有效版本 ----------

    def test_valid_doc_resolves_released(self):
        self._mk('DWG-B', version='1.0', status='released')
        v2 = self._mk('DWG-B', version='2.0', status='draft')
        valid = get_valid_doc(self.product.id, 'DWG-B')
        self.assertIsNotNone(valid)
        self.assertEqual(valid.version, '1.0')

        v2.status = 'released'
        v2.save()
        supersede_previous_released(v2)
        valid = get_valid_doc(self.product.id, 'DWG-B')
        self.assertEqual(valid.version, '2.0')
        v1 = DrawingDoc.objects.get(doc_no='DWG-B', version='1.0')
        v1.refresh_from_db()
        self.assertEqual(v1.status, 'obsolete')

    def test_library_groups_by_doc_no(self):
        self._mk('SPEC-1', doc_type='spec', status='released')
        self._mk('SPEC-1', version='2.0', doc_type='spec', status='draft')
        self._mk('WI-1', doc_type='work_instruction', status='draft')

        lib = product_doc_library(self.product.id)
        self.assertEqual(lib['total'], 2)
        by_no = {i['doc_no']: i for i in lib['items']}
        self.assertEqual(by_no['SPEC-1']['valid']['version'], '1.0')
        self.assertEqual(by_no['SPEC-1']['version_count'], 2)
        self.assertIsNone(by_no['WI-1']['valid'])

        lib_valid_only = product_doc_library(self.product.id, valid_only=True)
        self.assertEqual([i['doc_no'] for i in lib_valid_only['items']], ['SPEC-1'])

    def test_library_filters_by_doc_type(self):
        self._mk('DWG-C', status='released')
        self._mk('INS-1', doc_type='inspection_standard', status='released')
        lib = product_doc_library(self.product.id, doc_type='inspection_standard')
        self.assertEqual([i['doc_no'] for i in lib['items']], ['INS-1'])

    # ---------- 隔离 ----------

    def test_other_product_not_leaked(self):
        other = Goods.objects.create(
            number='S31-P2', name='S31成品B', unit=self.unit, can_purchase=True
        )
        self._mk('DWG-D', status='released')
        DrawingDoc.objects.create(
            doc_no='DWG-D',
            title='别的产品同名文档',
            version='9.0',
            product=other,
            status='released',
        )
        self.assertEqual(get_valid_doc(self.product.id, 'DWG-D').version, '1.0')
        lib = product_doc_library(other.id)
        self.assertEqual(lib['items'][0]['valid']['version'], '9.0')

    # ---------- 互斥边界 ----------

    def test_supersede_keeps_draft_versions(self):
        self._mk('DWG-E', status='released')
        v2 = self._mk('DWG-E', version='2.0', status='draft')
        v2.status = 'released'
        v2.save()
        affected = supersede_previous_released(v2)
        self.assertEqual(affected, 1)
        self.assertEqual(
            DrawingDoc.objects.filter(doc_no='DWG-E', status='draft').count(), 0
        )
        self.assertEqual(
            DrawingDoc.objects.filter(doc_no='DWG-E', status='released').count(), 1
        )
