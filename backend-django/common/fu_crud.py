#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Generic CRUD helpers for Django Ninja APIs."""
from __future__ import annotations

import uuid
from typing import Any, Type
from urllib.parse import unquote

from django.db.models import Model, QuerySet
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from ninja import Schema
from openpyxl.reader.excel import load_workbook

from application.settings import BASE_DIR
from common.fu_schema import FuFilters
from common.utils.excel_utils import dict_to_excel


class ImportSchema(Schema):
    path: str


def _schema_to_dict(data: Any, **kwargs) -> dict:
    """Pydantic v2 ``model_dump`` with v1 ``dict`` fallback."""
    if hasattr(data, "model_dump"):
        return data.model_dump(**kwargs)
    return data.dict(**kwargs)


def batch_create(request, list_data: list[dict], model: Type[Model]) -> int:
    list_subject = model.objects.bulk_create([model(**item) for item in list_data])
    return len(list_subject)


def create(request, data: dict | Schema, model: Type[Model]) -> QuerySet:
    user_info = request.auth
    if not isinstance(data, dict):
        data = _schema_to_dict(data)
    data["sys_creator_id"] = user_info.id
    query_set = model.objects.create(**data)
    if isinstance(query_set.id, uuid.UUID):
        query_set.id = str(query_set.id)
    return query_set


def delete(id: str, model: Type[Model]) -> Type[Model]:
    instance = get_object_or_404(model, id=id)
    instance.delete()
    instance.id = id
    return instance


def batch_delete(ids: list[str], model: Type[Model]) -> int:
    return model.objects.filter(id__in=ids).delete()[0]


def update(request, id: str, data: dict | Schema, model: Type[Model]) -> Type[Model]:
    if not isinstance(data, dict):
        data = _schema_to_dict(data, exclude_none=True)
    instance = get_object_or_404(model, id=id)
    for attr, value in data.items():
        setattr(instance, attr, value)
    instance.save()
    return instance


def retrieve(request, model: Type[Model], filters: FuFilters = FuFilters()) -> QuerySet:
    query_set = model.objects.all()
    if filters is not None:
        for attr, value in _schema_to_dict(filters).items():
            if getattr(filters, attr) == "":
                setattr(filters, attr, None)
        query_set = filters.filter(query_set)
    return query_set


def get_or_none(model: Type[Model], *args, **kwargs):
    try:
        return model.objects.get(*args, **kwargs)
    except model.DoesNotExist:
        return None


def export_data(request, model, scheme, export_fields):
    title_dict = {}
    for field in export_fields:
        field_obj = getattr(model, field).field
        title_dict[field] = field_obj.help_text

    qs = retrieve(request, model)
    list_data = []
    for qs_item in qs:
        qs_item = scheme.from_orm(qs_item)
        dict_data = {}
        for item, value in title_dict.items():
            dict_data[value] = getattr(qs_item, item)
        list_data.append(dict_data)

    file_url = dict_to_excel(list_data)
    return FileResponse(open(file_url, "rb"), as_attachment=True)


def import_data(request, model, scheme, data, import_fields):
    title_dict = {}
    for field in import_fields:
        field_obj = getattr(model, field).field
        title_dict[field_obj.help_text] = field_obj.column
    file_path = str(BASE_DIR) + "/" + unquote(data.path)
    wb = load_workbook(file_path)
    ws = wb.active
    title_value = []
    for index_row, row in enumerate(ws.values):
        if index_row == 0:
            title_value = row
            continue
        dict_data = {}
        for index, cell in enumerate(row):
            title_cell = title_value[index]
            value = title_dict.get(title_cell)
            if value is not None:
                dict_data[value] = cell
        create(request, scheme(**dict_data), model)
    return {"msg": "导入成功"}
