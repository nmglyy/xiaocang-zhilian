#!/usr/bin/env python
# -*- coding: utf-8 -*-

from typing import List, Optional, Tuple

from django.shortcuts import get_object_or_404

from core.auth.auth_service import AuthService
from core.user.user_model import User


class PosAuthService:
    @staticmethod
    def resolve_login_identity(
        username: Optional[str] = None,
        mobile: Optional[str] = None,
        account: Optional[str] = None,
    ) -> Tuple[Optional[str], Optional[str]]:
        return username or account, mobile

    @staticmethod
    def login(
        username: Optional[str],
        mobile: Optional[str],
        account: Optional[str],
        password: str,
        ip_address: str,
        user_agent: str = "",
    ) -> Tuple[User, str, str, int]:
        resolved_username, resolved_mobile = PosAuthService.resolve_login_identity(
            username=username,
            mobile=mobile,
            account=account,
        )
        user = AuthService.authenticate_user(
            resolved_username,
            resolved_mobile,
            password,
            ip_address,
            user_agent=user_agent,
        )
        access_token, refresh_token, expire_time = AuthService.create_token_response(user)
        login_username = resolved_username or resolved_mobile
        AuthService.record_login_session(
            user,
            login_username,
            ip_address,
            user_agent,
            login_type="password",
        )
        return user, access_token, refresh_token, expire_time

    @staticmethod
    def refresh_token(request) -> Tuple[User, str, str, int]:
        return AuthService.refresh_access_token(request)

    @staticmethod
    def logout(request) -> None:
        AuthService.logout_user(request)

    @staticmethod
    def get_current_user(user_id: str) -> User:
        return get_object_or_404(User, id=user_id)

    @staticmethod
    def get_permission_codes(user_id: str) -> List[str]:
        user = User.objects.get(id=user_id)
        return AuthService.get_user_permission_codes(user) or []
