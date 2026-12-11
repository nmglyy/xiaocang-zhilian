#!/usr/bin/env python
# -*- coding: utf-8 -*-

from dataclasses import dataclass
from typing import Any


@dataclass
class BusinessException(Exception):
    code: int
    message: str
    status_code: int = 400
    data: Any = None

    def __str__(self) -> str:
        return self.message


def raise_business_error(code: int, message: str, status_code: int = 400, data: Any = None):
    raise BusinessException(code=code, message=message, status_code=status_code, data=data)
