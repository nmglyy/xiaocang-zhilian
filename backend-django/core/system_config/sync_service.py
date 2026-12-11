#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""组织同步：钉钉 / 企业微信 / 飞书"""
import hashlib
import logging
from typing import Any, Dict, List, Optional

import requests
from django.db import models, transaction
from django.utils import timezone

from core.dept.dept_model import Dept
from core.post.post_model import Post
from core.system_config.system_config_service import SystemConfigService
from core.user.user_model import User

logger = logging.getLogger(__name__)

_PROVIDER_POST_PREFIX = {
    "dingtalk": "dd",
    "wecom": "ww",
    "feishu": "fs",
}


def _now_iso() -> str:
    return timezone.now().isoformat()


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return default


def _normalize_title(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, dict):
        # 飞书偶发嵌套
        value = value.get("name") or value.get("job_title") or ""
    text = str(value).strip()
    return text[:64]


def _ensure_post_from_title(title: str, provider: str) -> Optional[Post]:
    """
    方案 A：按职位文案 upsert 本地岗位。
    code 仅允许字母数字下划线横线，故用稳定哈希；同名优先复用。
    """
    title = _normalize_title(title)
    if not title:
        return None

    existing = Post.objects.filter(name=title, is_deleted=False).first()
    if existing:
        if not existing.status:
            existing.status = True
            existing.save(update_fields=["status", "sys_update_datetime"])
        return existing

    prefix = _PROVIDER_POST_PREFIX.get(provider, "sync")
    digest = hashlib.sha1(f"{provider}:{title}".encode("utf-8")).hexdigest()[:10]
    code = f"{prefix}p_{digest}"[:32]
    # 极端碰撞：追加短后缀
    if Post.objects.filter(code=code).exists():
        code = f"{prefix}p_{digest[:8]}{hashlib.md5(title.encode()).hexdigest()[:4]}"[:32]

    post = Post(
        name=title,
        code=code,
        post_type=4,
        post_level=3,
        status=True,
        description=f"synced from {provider}",
    )
    post.save()
    return post


def _bind_user_post_from_title(user: User, title: Any, provider: str) -> bool:
    """有职位文案则绑定对应岗位（覆盖为该同步岗位）；无文案则不改岗位。"""
    post = _ensure_post_from_title(title, provider)
    if not post:
        return False
    user.post.set([post])
    return True


class OrgSyncService:
    """组织同步服务"""

    GROUP_MAP = {
        "dingtalk": "sync_dingtalk",
        "wecom": "sync_wecom",
        "feishu": "sync_feishu",
    }

    # ---------- config ----------
    @classmethod
    def get_config(cls, provider: str) -> Dict[str, str]:
        group = cls.GROUP_MAP[provider]
        data = SystemConfigService.get_group_public(group)
        # 前端不需要看统计内部字段
        return data

    @classmethod
    def update_config(cls, provider: str, payload: Dict[str, Optional[str]]) -> Dict[str, str]:
        group = cls.GROUP_MAP[provider]
        clean = {k: v for k, v in payload.items() if v is not None}
        return SystemConfigService.update_group(group, clean)

    @classmethod
    def get_stats(cls, provider: str) -> Dict[str, Any]:
        group = cls.GROUP_MAP[provider]
        raw = SystemConfigService.get_group_raw(group)
        prefix = "dingtalk" if provider == "dingtalk" else provider
        # 未同步数量：本地尚未绑定外部 ID 的用户（近似）
        if provider == "dingtalk":
            not_synced_user = (
                User.objects.filter(is_deleted=False)
                .filter(models.Q(dingtalk_unionid__isnull=True) | models.Q(dingtalk_unionid=""))
                .count()
            )
            not_synced_dept = Dept.objects.filter(is_deleted=False).exclude(
                code__startswith="dingtalk:"
            ).count()
        elif provider == "feishu":
            not_synced_user = (
                User.objects.filter(is_deleted=False)
                .filter(models.Q(feishu_union_id__isnull=True) | models.Q(feishu_union_id=""))
                .count()
            )
            not_synced_dept = Dept.objects.filter(is_deleted=False).exclude(
                code__startswith="feishu:"
            ).count()
        else:
            not_synced_user = User.objects.filter(is_deleted=False).count()
            not_synced_dept = Dept.objects.filter(is_deleted=False).exclude(
                code__startswith="wecom:"
            ).count()

        return {
            "dept": {
                "total_count": _to_int(raw.get("dept_sync_total")),
                "success_count": _to_int(raw.get("dept_sync_success")),
                "fail_count": _to_int(raw.get("dept_sync_fail")),
                "not_synced": not_synced_dept,
                "sync_time": raw.get("dept_sync_time") or None,
            },
            "user": {
                "total_count": _to_int(raw.get("user_sync_total")),
                "success_count": _to_int(raw.get("user_sync_success")),
                "fail_count": _to_int(raw.get("user_sync_fail")),
                "not_synced": not_synced_user,
                "sync_time": raw.get("user_sync_time") or None,
                "post_bound": _to_int(raw.get("post_sync_bound")),
            },
        }

    @classmethod
    def callback_status(cls, provider: str) -> Dict[str, Any]:
        group = cls.GROUP_MAP[provider]
        raw = SystemConfigService.get_group_raw(group)
        registered = raw.get("callback_registered") == "true"
        events = []
        if raw.get("enable_dept_event") == "true":
            events.append("dept")
        if raw.get("enable_user_event") == "true":
            events.append("user")
        return {
            "registered": registered,
            "events": events,
            "callback_url": raw.get("callback_url") or "",
        }

    @classmethod
    def register_callback(cls, provider: str) -> Dict[str, Any]:
        group = cls.GROUP_MAP[provider]
        raw = SystemConfigService.get_group_raw(group)
        if not raw.get("callback_url"):
            raise ValueError("请先填写回调 URL")
        SystemConfigService.set_values(group, {"callback_registered": "true"})
        return cls.callback_status(provider)

    @classmethod
    def delete_callback(cls, provider: str) -> Dict[str, Any]:
        group = cls.GROUP_MAP[provider]
        SystemConfigService.set_values(group, {"callback_registered": "false"})
        return cls.callback_status(provider)

    # ---------- tokens ----------
    @classmethod
    def _dingtalk_token(cls, app_key: str, app_secret: str) -> str:
        resp = requests.get(
            "https://oapi.dingtalk.com/gettoken",
            params={"appkey": app_key, "appsecret": app_secret},
            timeout=15,
        )
        data = resp.json()
        if data.get("errcode") not in (0, None) or not data.get("access_token"):
            raise ValueError(data.get("errmsg") or "钉钉获取 token 失败")
        return data["access_token"]

    @classmethod
    def _wecom_token(cls, corp_id: str, corp_secret: str) -> str:
        resp = requests.get(
            "https://qyapi.weixin.qq.com/cgi-bin/gettoken",
            params={"corpid": corp_id, "corpsecret": corp_secret},
            timeout=15,
        )
        data = resp.json()
        if data.get("errcode") not in (0, None) or not data.get("access_token"):
            raise ValueError(data.get("errmsg") or "企业微信获取 token 失败")
        return data["access_token"]

    @classmethod
    def _feishu_token(cls, app_id: str, app_secret: str) -> str:
        resp = requests.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": app_id, "app_secret": app_secret},
            timeout=15,
        )
        data = resp.json()
        if data.get("code") not in (0, None) or not data.get("tenant_access_token"):
            raise ValueError(data.get("msg") or "飞书获取 token 失败")
        return data["tenant_access_token"]

    @classmethod
    def test_connection(cls, provider: str, payload: Dict[str, Optional[str]]) -> Dict[str, str]:
        group = cls.GROUP_MAP[provider]
        raw = SystemConfigService.get_group_raw(group)

        if provider == "dingtalk":
            app_key = payload.get("app_key") or raw.get("app_key")
            app_secret = payload.get("app_secret") or raw.get("app_secret")
            if not app_key or not app_secret or "***" in (app_secret or ""):
                if "***" in (app_secret or ""):
                    app_secret = raw.get("app_secret")
            if not app_key or not app_secret:
                raise ValueError("请填写 AppKey / AppSecret")
            cls._dingtalk_token(app_key, app_secret)
        elif provider == "wecom":
            corp_id = payload.get("corp_id") or raw.get("corp_id")
            corp_secret = payload.get("corp_secret") or raw.get("corp_secret")
            if corp_secret and "***" in corp_secret:
                corp_secret = raw.get("corp_secret")
            if not corp_id or not corp_secret:
                raise ValueError("请填写 CorpId / CorpSecret")
            cls._wecom_token(corp_id, corp_secret)
        else:
            app_id = payload.get("app_id") or raw.get("app_id")
            app_secret = payload.get("app_secret") or raw.get("app_secret")
            if app_secret and "***" in app_secret:
                app_secret = raw.get("app_secret")
            if not app_id or not app_secret:
                raise ValueError("请填写 AppId / AppSecret")
            cls._feishu_token(app_id, app_secret)
        return {"ok": "true"}

    # ---------- dept tree ----------
    @classmethod
    def get_dept_tree(cls, provider: str, payload: Dict[str, Optional[str]]) -> List[Dict]:
        group = cls.GROUP_MAP[provider]
        raw = SystemConfigService.get_group_raw(group)

        if provider == "dingtalk":
            app_key = payload.get("app_key") or raw.get("app_key")
            app_secret = payload.get("app_secret") or raw.get("app_secret")
            if app_secret and "***" in app_secret:
                app_secret = raw.get("app_secret")
            token = cls._dingtalk_token(app_key, app_secret)
            return cls._dingtalk_dept_tree(token)
        if provider == "wecom":
            corp_id = payload.get("corp_id") or raw.get("corp_id")
            corp_secret = payload.get("corp_secret") or raw.get("corp_secret")
            if corp_secret and "***" in corp_secret:
                corp_secret = raw.get("corp_secret")
            token = cls._wecom_token(corp_id, corp_secret)
            return cls._wecom_dept_tree(token)
        app_id = payload.get("app_id") or raw.get("app_id")
        app_secret = payload.get("app_secret") or raw.get("app_secret")
        if app_secret and "***" in app_secret:
            app_secret = raw.get("app_secret")
        token = cls._feishu_token(app_id, app_secret)
        return cls._feishu_dept_tree(token)

    @classmethod
    def _dingtalk_dept_tree(cls, token: str) -> List[Dict]:
        resp = requests.post(
            f"https://oapi.dingtalk.com/topapi/v2/department/listsub?access_token={token}",
            json={"dept_id": 1},
            timeout=20,
        )
        data = resp.json()
        if data.get("errcode") not in (0, None):
            raise ValueError(data.get("errmsg") or "获取钉钉部门失败")
        nodes = data.get("result") or []
        return [
            {
                "dept_id": n.get("dept_id"),
                "name": n.get("name"),
                "children": [],
            }
            for n in nodes
        ]

    @classmethod
    def _wecom_dept_tree(cls, token: str) -> List[Dict]:
        resp = requests.get(
            "https://qyapi.weixin.qq.com/cgi-bin/department/list",
            params={"access_token": token},
            timeout=20,
        )
        data = resp.json()
        if data.get("errcode") not in (0, None):
            raise ValueError(data.get("errmsg") or "获取企业微信部门失败")
        depts = data.get("department") or []
        by_id = {
            d["id"]: {"dept_id": d["id"], "name": d["name"], "parentid": d.get("parentid"), "children": []}
            for d in depts
        }
        roots = []
        for node in by_id.values():
            parent = by_id.get(node.get("parentid"))
            if parent and parent["dept_id"] != node["dept_id"]:
                parent["children"].append(node)
            else:
                roots.append(node)
        for node in by_id.values():
            node.pop("parentid", None)
        return roots

    @classmethod
    def _feishu_dept_tree(cls, token: str) -> List[Dict]:
        resp = requests.get(
            "https://open.feishu.cn/open-apis/contact/v3/departments",
            params={"parent_department_id": "0", "fetch_child": "true", "page_size": 50},
            headers={"Authorization": f"Bearer {token}"},
            timeout=20,
        )
        data = resp.json()
        if data.get("code") not in (0, None):
            raise ValueError(data.get("msg") or "获取飞书部门失败")
        items = (data.get("data") or {}).get("items") or []
        return [
            {
                "dept_id": it.get("open_department_id") or it.get("department_id"),
                "name": (it.get("name") or ""),
                "children": [],
            }
            for it in items
        ]

    # ---------- sync ----------
    @classmethod
    def sync_dept(cls, provider: str) -> Dict[str, Any]:
        group = cls.GROUP_MAP[provider]
        raw = SystemConfigService.get_group_raw(group)
        tree = cls.get_dept_tree(provider, {})
        prefix = {"dingtalk": "dingtalk", "wecom": "wecom", "feishu": "feishu"}[provider]
        success, fail, total = 0, 0, 0

        def walk(nodes: List[Dict], parent: Optional[Dept] = None):
            nonlocal success, fail, total
            for node in nodes:
                total += 1
                code = f"{prefix}:{node.get('dept_id')}"
                try:
                    with transaction.atomic():
                        dept = Dept.objects.filter(code=code, is_deleted=False).first()
                        if not dept:
                            dept = Dept(code=code, name=node.get("name") or code, parent=parent)
                        else:
                            dept.name = node.get("name") or dept.name
                            dept.parent = parent
                        dept.save()
                        success += 1
                        walk(node.get("children") or [], dept)
                except Exception as exc:
                    logger.exception("sync dept failed: %s", exc)
                    fail += 1

        root_id = raw.get("sync_root_dept_id") or raw.get("sync_dept_id")
        if root_id:
            # 仅同步选中节点（树接口可能是扁平一级，尽量匹配）
            filtered = [n for n in tree if str(n.get("dept_id")) == str(root_id)]
            walk(filtered or tree)
        else:
            walk(tree)

        SystemConfigService.set_values(
            group,
            {
                "dept_sync_total": str(total),
                "dept_sync_success": str(success),
                "dept_sync_fail": str(fail),
                "dept_sync_time": _now_iso(),
            },
        )
        return {"total": total, "success": success, "fail": fail}

    @classmethod
    def sync_user(cls, provider: str) -> Dict[str, Any]:
        """尽量拉取用户；同步时顺带按职位文案 upsert 岗位并绑定用户。"""
        group = cls.GROUP_MAP[provider]
        raw = SystemConfigService.get_group_raw(group)
        success, fail, total, post_bound = 0, 0, 0, 0
        try:
            if provider == "dingtalk":
                token = cls._dingtalk_token(raw.get("app_key"), raw.get("app_secret"))
                dept_id = raw.get("sync_root_dept_id") or raw.get("sync_dept_id") or "1"
                resp = requests.post(
                    f"https://oapi.dingtalk.com/topapi/v2/user/list?access_token={token}",
                    json={"dept_id": int(dept_id), "cursor": 0, "size": 100},
                    timeout=30,
                )
                data = resp.json()
                if data.get("errcode") not in (0, None):
                    raise ValueError(data.get("errmsg") or "拉取钉钉用户失败")
                users = (data.get("result") or {}).get("list") or []
                for u in users:
                    total += 1
                    try:
                        unionid = u.get("unionid") or u.get("userid")
                        mobile = u.get("mobile") or ""
                        name = u.get("name") or unionid
                        user = None
                        if unionid:
                            user = User.objects.filter(dingtalk_unionid=unionid, is_deleted=False).first()
                        if not user and mobile:
                            user = User.objects.filter(mobile=mobile, is_deleted=False).first()
                        if not user:
                            username = f"dd_{unionid}"[:150]
                            if User.objects.filter(username=username).exists():
                                username = f"dd_{unionid}_{total}"[:150]
                            user = User(
                                username=username,
                                name=name,
                                mobile=mobile or None,
                                dingtalk_unionid=unionid,
                            )
                            user.set_password("ChangeMe@123")
                        else:
                            user.name = name or user.name
                            if unionid:
                                user.dingtalk_unionid = unionid
                            if mobile:
                                user.mobile = mobile
                        user.save()
                        if _bind_user_post_from_title(user, u.get("title"), provider):
                            post_bound += 1
                        success += 1
                    except Exception as exc:
                        logger.exception("sync dingtalk user failed: %s", exc)
                        fail += 1
            elif provider == "wecom":
                token = cls._wecom_token(raw.get("corp_id"), raw.get("corp_secret"))
                dept_id = raw.get("sync_root_dept_id") or raw.get("sync_dept_id") or "1"
                resp = requests.get(
                    "https://qyapi.weixin.qq.com/cgi-bin/user/list",
                    params={"access_token": token, "department_id": dept_id},
                    timeout=30,
                )
                data = resp.json()
                if data.get("errcode") not in (0, None):
                    raise ValueError(data.get("errmsg") or "拉取企业微信用户失败")
                for u in data.get("userlist") or []:
                    total += 1
                    try:
                        userid = u.get("userid")
                        name = u.get("name") or userid
                        mobile = u.get("mobile") or ""
                        user = None
                        if userid:
                            user = User.objects.filter(wecom_userid=userid, is_deleted=False).first()
                        if not user and mobile:
                            user = User.objects.filter(mobile=mobile, is_deleted=False).first()
                        if not user:
                            username = f"ww_{userid}"[:150]
                            user = User(
                                username=username,
                                name=name,
                                mobile=mobile or None,
                                wecom_userid=userid,
                            )
                            user.set_password("ChangeMe@123")
                        else:
                            user.name = name or user.name
                            if userid:
                                user.wecom_userid = userid
                            if mobile and not user.mobile:
                                user.mobile = mobile
                        user.save()
                        if _bind_user_post_from_title(user, u.get("position"), provider):
                            post_bound += 1
                        success += 1
                    except Exception as exc:
                        logger.exception("sync wecom user failed: %s", exc)
                        fail += 1
            else:
                token = cls._feishu_token(raw.get("app_id"), raw.get("app_secret"))
                resp = requests.get(
                    "https://open.feishu.cn/open-apis/contact/v3/users",
                    params={"department_id": "0", "page_size": 50},
                    headers={"Authorization": f"Bearer {token}"},
                    timeout=30,
                )
                data = resp.json()
                if data.get("code") not in (0, None):
                    raise ValueError(data.get("msg") or "拉取飞书用户失败")
                for u in (data.get("data") or {}).get("items") or []:
                    total += 1
                    try:
                        union_id = u.get("union_id") or u.get("user_id") or u.get("open_id")
                        name = (u.get("name") or {}).get("name") if isinstance(u.get("name"), dict) else (u.get("name") or union_id)
                        mobile = u.get("mobile") or ""
                        user = User.objects.filter(feishu_union_id=union_id, is_deleted=False).first() if union_id else None
                        if not user and mobile:
                            user = User.objects.filter(mobile=mobile, is_deleted=False).first()
                        if not user:
                            username = f"fs_{union_id}"[:150]
                            user = User(
                                username=username,
                                name=name,
                                mobile=mobile or None,
                                feishu_union_id=union_id,
                            )
                            user.set_password("ChangeMe@123")
                        else:
                            user.name = name or user.name
                            if union_id:
                                user.feishu_union_id = union_id
                        user.save()
                        if _bind_user_post_from_title(user, u.get("job_title"), provider):
                            post_bound += 1
                        success += 1
                    except Exception as exc:
                        logger.exception("sync feishu user failed: %s", exc)
                        fail += 1
        except Exception as exc:
            logger.exception("sync user failed: %s", exc)
            fail = max(fail, 1)
            if total == 0:
                total = 1

        SystemConfigService.set_values(
            group,
            {
                "user_sync_total": str(total),
                "user_sync_success": str(success),
                "user_sync_fail": str(fail),
                "user_sync_time": _now_iso(),
                "post_sync_bound": str(post_bound),
            },
        )
        return {
            "total": total,
            "success": success,
            "fail": fail,
            "post_bound": post_bound,
        }
