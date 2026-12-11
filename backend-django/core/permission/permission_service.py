#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: permission_service.py
@Desc: Permission Service - 权限生成服务 - 从 Django Ninja Router 自动扫描 API 并生成权限
"""
"""
Permission Service - 权限生成服务
从 Django Ninja Router 自动扫描 API 并生成权限
"""
import logging
from typing import List, Dict, Tuple

from common.fu_cache import PermissionCacheManager
from core.menu.menu_model import Menu
from core.permission.permission_model import Permission

logger = logging.getLogger(__name__)


class PermissionGenerator:
    """权限生成器 - 从 API 路由自动生成权限"""

    @staticmethod
    def extract_api_info(path: str, method: str) -> Tuple[str, str]:
        """
        从 API 路径提取菜单编码和权限编码
        
        示例：
        - /api/core/user -> menu_code: 'user', perm_code: 'user:read'
        - /api/core/user (POST) -> menu_code: 'user', perm_code: 'user:create'
        """
        # 移除前缀
        path = path.replace('/api/core/', '').replace('/api/system/', '')

        # 提取第一个路径段作为菜单编码
        parts = path.strip('/').split('/')
        menu_code = parts[0] if parts else 'unknown'

        # 根据 HTTP 方法映射权限操作
        method_map = {
            'GET': 'read',
            'POST': 'create',
            'PUT': 'update',
            'PATCH': 'update',
            'DELETE': 'delete',
        }

        operation = method_map.get(method.upper(), 'access')
        perm_code = f"{menu_code}:{operation}"

        return menu_code, perm_code

    @staticmethod
    def get_all_routes_from_ninja_api(api_instance) -> List[Dict]:
        """
        从 NinjaAPI 实例获取所有已注册的路由
        
        返回格式：
        [
            {
                'path': '/api/core/user',
                'method': 'GET',
                'operation_id': 'list_user',
                'summary': '获取用户列表'
            }
        ]
        """
        routes = []

        try:
            # 方法1：通过 get_openapi_schema 获取 OpenAPI 规范（最可靠）
            if hasattr(api_instance, 'get_openapi_schema'):
                try:
                    schema = api_instance.get_openapi_schema()
                    if schema and 'paths' in schema:
                        for path, path_item in schema['paths'].items():
                            for method, operation in path_item.items():
                                if method in ['get', 'post', 'put', 'delete', 'patch']:
                                    routes.append({
                                        'path': path,
                                        'method': method.upper(),
                                        'operation_id': operation.get('operationId', ''),
                                        'summary': operation.get('summary', ''),
                                    })
                    logger.info(f"通过 OpenAPI schema 获取到 {len(routes)} 个路由")
                    return routes
                except Exception as e:
                    logger.warning(f"通过 OpenAPI schema 获取路由失败: {str(e)}")

            # 方法2：访问 NinjaAPI 的 _routers 属性
            if hasattr(api_instance, '_routers'):
                for router in api_instance._routers:
                    if hasattr(router, 'path_operations'):
                        for path, operations in router.path_operations.items():
                            for operation in operations:
                                routes.append({
                                    'path': path,
                                    'method': operation.methods[0] if operation.methods else 'GET',
                                    'operation_id': getattr(operation, 'operation_id', ''),
                                    'summary': getattr(operation, 'summary', ''),
                                })
                if routes:
                    logger.info(f"通过 _routers 获取到 {len(routes)} 个路由")
                    return routes

            # 方法3：尝试访问 _operations 属性
            if hasattr(api_instance, '_operations'):
                for operation in api_instance._operations:
                    if hasattr(operation, 'path') and hasattr(operation, 'methods'):
                        routes.append({
                            'path': operation.path,
                            'method': operation.methods[0] if operation.methods else 'GET',
                            'operation_id': getattr(operation, 'operation_id', ''),
                            'summary': getattr(operation, 'summary', ''),
                        })
                if routes:
                    logger.info(f"通过 _operations 获取到 {len(routes)} 个路由")
                    return routes

            logger.warning("无法从 NinjaAPI 获取路由信息")

        except Exception as e:
            logger.error(f"获取路由失败: {str(e)}")

        return routes

    @staticmethod
    def auto_generate_permissions(api_instance, dry_run: bool = False) -> Dict:
        """
        自动生成权限
        
        Args:
            api_instance: NinjaAPI 实例
            dry_run: 如果为 True，只返回将要生成的权限，不实际创建
        
        Returns:
            {
                'created': 10,
                'skipped': 5,
                'failed': 0,
                'permissions': [...]
            }
        """
        routes = PermissionGenerator.get_all_routes_from_ninja_api(api_instance)

        created_count = 0
        skipped_count = 0
        failed_count = 0
        permissions_data = []

        for route in routes:
            try:
                path = route['path']
                method = route['method']

                from core.permission.menu_api_map import (
                    build_permission_code,
                    match_menus_for_path,
                )

                # S120/审计#33：一个路径可能并列命中多个菜单（refunds 同挂
                # 采购/销售退货、现金/银行日记账共享路径）。原实现单值取
                # 第一个 → 权限只挂到 ErpPurchaseReturn，销售侧用户在鉴权层
                # 拿不到 refunds 权限。现改为每个命中菜单各生成一条权限
                # （鉴权按 api_path+method 匹配，任一角色持有即放行）。
                matches = match_menus_for_path(path)
                generated = False
                if matches:
                    http_method_map = {
                        'GET': 0,
                        'POST': 1,
                        'PUT': 2,
                        'DELETE': 3,
                        'PATCH': 4,
                    }
                    http_method = http_method_map.get(method.upper(), 0)
                    seen_menus = set()
                    for menu_name, _prefix in matches:
                        if menu_name in seen_menus:
                            continue
                        seen_menus.add(menu_name)
                        menu = Menu.objects.filter(
                            name=menu_name, is_deleted=False
                        ).first()
                        if not menu:
                            logger.warning(f"菜单不存在，跳过权限 path={path} menu={menu_name}")
                            continue
                        perm_code = build_permission_code(menu_name, method, path)
                        # 检查权限是否已存在（按 menu+path+method）
                        if Permission.objects.filter(
                            menu_id=menu.id,
                            api_path=path,
                            http_method=http_method,
                        ).exists():
                            skipped_count += 1
                            continue
                        if Permission.objects.filter(menu_id=menu.id, code=perm_code).exists():
                            perm_code = f"{perm_code[:58]}_{http_method}"[:64]
                        perm_data = {
                            'menu_id': menu.id,
                            'name': (route.get('summary') or f"{menu.name} {method}")[:64],
                            'code': perm_code[:64],
                            'permission_type': 1,  # API权限
                            'api_path': path[:200],
                            'http_method': http_method,
                            'description': (route.get('summary') or f"{menu.name} API")[:255],
                            'is_active': True,
                        }
                        if not dry_run:
                            Permission.objects.create(**perm_data)
                            created_count += 1
                            logger.info(f"创建权限: {perm_code}")
                        else:
                            created_count += 1
                        permissions_data.append(perm_data)
                        generated = True
                    if generated:
                        continue
                    # 并列命中但菜单都不存在 → 走下方回退逻辑
                if not matches:
                    # 回退：旧逻辑用路径首段猜菜单（兼容无映射资源）
                    menu_code, perm_code = PermissionGenerator.extract_api_info(path, method)
                    menu = (
                        Menu.objects.filter(name__iexact=menu_code, is_deleted=False).first()
                        or Menu.objects.filter(path__icontains=f"/{menu_code}", is_deleted=False).first()
                    )
                    if not menu:
                        logger.warning(f"菜单不存在，跳过权限 path={path}")
                        skipped_count += 1
                        continue

                if not menu:
                    logger.warning(f"菜单不存在，跳过权限 path={path}")
                    skipped_count += 1
                    continue

                http_method_map = {
                    'GET': 0,
                    'POST': 1,
                    'PUT': 2,
                    'DELETE': 3,
                    'PATCH': 4,
                }
                http_method = http_method_map.get(method.upper(), 0)

                # 检查权限是否已存在（按 path+method）
                exists = Permission.objects.filter(
                    menu_id=menu.id,
                    api_path=path,
                    http_method=http_method,
                ).exists()

                if exists:
                    skipped_count += 1
                    continue

                if Permission.objects.filter(menu_id=menu.id, code=perm_code).exists():
                    perm_code = f"{perm_code[:58]}_{http_method}"[:64]

                perm_data = {
                    'menu_id': menu.id,
                    'name': (route.get('summary') or f"{menu.name} {method}")[:64],
                    'code': perm_code[:64],
                    'permission_type': 1,  # API权限
                    'api_path': path[:200],
                    'http_method': http_method,
                    'description': (route.get('summary') or f"{menu.name} API")[:255],
                    'is_active': True,
                }

                if not dry_run:
                    Permission.objects.create(**perm_data)
                    created_count += 1
                    logger.info(f"创建权限: {perm_code}")
                else:
                    created_count += 1

                permissions_data.append(perm_data)

            except Exception as e:
                failed_count += 1
                logger.error(f"生成权限失败: {str(e)}")

        # 清除缓存（LocMem 等后端不支持 delete_pattern，跳过即可）
        if created_count > 0 and not dry_run:
            try:
                PermissionCacheManager.invalidate_permission_cache()
            except NotImplementedError:
                logger.warning("当前缓存后端不支持批量失效，跳过权限缓存清理")

        return {
            'created': created_count,
            'skipped': skipped_count,
            'failed': failed_count,
            'permissions': permissions_data,
        }
