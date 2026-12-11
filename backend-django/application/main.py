# -*- coding: utf-8 -*-

# @Software: PyCharm
from datetime import datetime

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from ninja.main import NinjaAPI
from ninja.errors import HttpError
from ninja.renderers import JSONRenderer
from ninja.responses import NinjaJSONEncoder

from common.fu_auth import BearerAuth, ApiKey
from common.business_exceptions import BusinessException
from common.error_codes import ErrorCode
from core.router import core_router
from core.erp.app_auth_api import router as erp_app_auth_router
from core.erp.portal_api import router as portal_router
from saas.router import router as platform_router


from scheduler.router import scheduler_router
from core.pos.router import pos_router


class MyJsonEncoder(NinjaJSONEncoder):
    def default(self, o):
        if isinstance(o, datetime):
            return o.strftime('%Y-%m-%d %H:%M:%S')
        return super().default(o)


class MyJsonRenderer(JSONRenderer):
    encoder_class = MyJsonEncoder


api = NinjaAPI(auth=[BearerAuth(), ApiKey()], renderer=MyJsonRenderer())

@api.exception_handler(BusinessException)
def handle_business_exception(request, exc: BusinessException):
    return api.create_response(
        request,
        {
            "code": exc.code,
            "msg": exc.message,
            "data": exc.data,
            "detail": exc.message,
        },
        status=exc.status_code,
    )


@api.exception_handler(HttpError)
def handle_http_error(request, exc: HttpError):
    status_code = getattr(exc, "status_code", 400)
    message = getattr(exc, "message", "请求失败")
    code_map = {
        400: ErrorCode.COMMON_BAD_REQUEST,
        401: ErrorCode.COMMON_UNAUTHORIZED,
        403: ErrorCode.COMMON_FORBIDDEN,
        404: ErrorCode.COMMON_NOT_FOUND,
        422: ErrorCode.COMMON_VALIDATION_ERROR,
    }
    error_code = int(code_map.get(status_code, ErrorCode.COMMON_SERVER_ERROR))
    return api.create_response(
        request,
        {
            "code": error_code,
            "msg": str(message),
            "data": None,
            "detail": str(message),
        },
        status=status_code,
    )


@api.exception_handler(Http404)
def handle_http404(request, exc: Http404):
    message = "数据不存在"
    return api.create_response(
        request,
        {
            "code": int(ErrorCode.COMMON_NOT_FOUND),
            "msg": message,
            "data": None,
            "detail": message,
        },
        status=404,
    )


@api.exception_handler(DjangoValidationError)
def handle_validation_error(request, exc: DjangoValidationError):
    message = "; ".join(exc.messages) if getattr(exc, "messages", None) else "参数校验失败"
    return api.create_response(
        request,
        {
            "code": int(ErrorCode.COMMON_VALIDATION_ERROR),
            "msg": message,
            "data": None,
            "detail": message,
        },
        status=422,
    )


api.add_router('/core', core_router)
api.add_router('/appauth', erp_app_auth_router)
api.add_router('/portal', portal_router)
api.add_router('/platform', platform_router)
api.add_router('/pos', pos_router)
api.add_router('/scheduler', scheduler_router)
