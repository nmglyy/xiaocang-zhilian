# -*- coding: utf-8 -*-
"""
单据编号并发分配（序列表 + select_for_update）
"""
from __future__ import annotations

import re
from typing import Type

from django.db import models, transaction

from common.fu_model import RootModel


class DocumentNumberSequence(RootModel):
    """单据号序列，按 key 行锁递增，避免并发重复。"""

    key = models.CharField(max_length=64, unique=True, verbose_name='序列键')
    prefix = models.CharField(max_length=32, verbose_name='前缀')
    last_value = models.PositiveIntegerField(default=0, verbose_name='当前序号')
    pad_width = models.PositiveSmallIntegerField(default=3, verbose_name='序号位数')

    class Meta:
        db_table = 'erp_document_number_sequence'
        verbose_name = '单据号序列'
        verbose_name_plural = verbose_name

    def __str__(self):
        return f'{self.key}:{self.prefix}{self.last_value}'


def _parse_default(default_number: str) -> tuple[str, int, int]:
    """从默认样例解析前缀、起始参考值位数。如 SO001 -> ('SO', 3, 1)."""
    match = re.match(r'^(.*?)(\d+)$', default_number)
    if not match:
        return default_number, 3, 0
    prefix, digits = match.group(1), match.group(2)
    return prefix, len(digits), int(digits)


def _seed_max_value(model_cls: Type[models.Model], prefix: str, number_field: str = 'number') -> int:
    max_val = 0
    for number in model_cls.objects.values_list(number_field, flat=True).iterator():
        if not number:
            continue
        text = str(number)
        if prefix and not text.startswith(prefix):
            continue
        found = re.findall(r'\d+', text)
        if not found:
            continue
        max_val = max(max_val, int(found[-1]))
    return max_val


@transaction.atomic
def allocate_document_number(
    *,
    key: str,
    default_number: str,
    seed_model: Type[models.Model] | None = None,
    number_field: str = 'number',
) -> str:
    """
    原子分配下一个单据号。
    首次创建序列时，若提供 seed_model，则从已有单据最大序号续号。
    """
    prefix, pad_width, _ = _parse_default(default_number)
    seq, created = DocumentNumberSequence.objects.select_for_update().get_or_create(
        key=key,
        defaults={
            'prefix': prefix,
            'last_value': 0,
            'pad_width': pad_width,
        },
    )

    if created and seed_model is not None:
        seeded = _seed_max_value(seed_model, seq.prefix, number_field)
        if seeded > seq.last_value:
            seq.last_value = seeded

    seq.last_value += 1
    if seq.pad_width < pad_width:
        seq.pad_width = pad_width
    seq.save(update_fields=['last_value', 'pad_width', 'sys_update_datetime'])
    return f'{seq.prefix}{str(seq.last_value).zfill(seq.pad_width)}'


def next_number(
    model_cls: Type[models.Model],
    default_number: str,
    *,
    key: str | None = None,
    number_field: str = 'number',
) -> str:
    """模型 get_number 便捷封装。"""
    seq_key = key or model_cls.__name__
    return allocate_document_number(
        key=seq_key,
        default_number=default_number,
        seed_model=model_cls,
        number_field=number_field,
    )
