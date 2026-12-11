# POS Module

`core/pos` 是给 `DAOKE-POS` 单独使用的后端模块，统一通过 `/api/pos/*` 暴露接口。

## Scope

- 只服务 `DAOKE-POS`，不再给当前仓库下的 `web/` 前端消费
- POS 路由、Schema、Service、测试都收敛在 `core/pos`
- 允许复用通用用户、鉴权、ERP 主数据和公共工具

## Directory

```text
core/pos/
├── pos_api.py            # POS 路由聚合入口
├── pos_auth_api.py       # POS 认证接口
├── pos_auth_schema.py    # POS 登录/刷新 token schema
├── pos_auth_service.py   # POS 认证服务
├── store_api.py          # 门店信息
├── user_api.py           # 收银员、菜单、用户信息
├── product_api.py        # 商品、分类、扫码
├── customer_api.py       # 客户
├── cart_api.py           # 购物车、试算
├── order_api.py          # 订单、挂单、退款、核销
├── config_api.py         # POS 配置
├── pos_schema.py         # POS 业务响应 schema
├── pos_service.py        # POS 业务逻辑
├── pos_model.py          # POS 模型
├── test_pos_smoke.py     # POS smoke tests
└── router.py             # /api/pos 路由挂载
```

## Base URL

- Base path: `/api/pos`
- Auth header: `Authorization: Bearer <accessToken>`

## Response Format

认证接口现在也统一返回业务包裹结构：

```json
{
  "code": 200,
  "msg": "success",
  "data": {
    "id": "user-id",
    "accessToken": "jwt-access-token",
    "refreshToken": "jwt-refresh-token",
    "expireTime": 1719999999,
    "username": "cashier01",
    "realName": "张三"
  }
}
```

业务接口统一返回：

```json
{
  "code": 200,
  "msg": "success",
  "data": {}
}
```

## Auth APIs

- `POST /api/pos/login`
- `POST /api/pos/refresh_token`
- `GET /api/pos/logout`
- `GET /api/pos/userinfo`
- `GET /api/pos/permCode`

登录请求示例：

```json
{
  "account": "cashier01",
  "password": "123456"
}
```

登录响应中的 token 取值路径：

- `data.accessToken`
- `data.refreshToken`
- `data.expireTime`
- `data.username`
- `data.realName`

兼容字段：

- `account`
- `username`
- `mobile`
- `password`

## Store APIs

- `GET /api/pos/store/info`

## User APIs

- `POST /api/pos/user/info`
- `POST /api/pos/user/menu`
- `GET /api/pos/user/cashier_info`
- `GET /api/pos/user/cashier_info `
- `GET /api/pos/user/cashier_list`
- `POST /api/pos/user/user_Info`
- `GET /api/pos/order/cashier/staff`

兼容说明：

- `/user/cashier_info ` 末尾保留空格，兼容旧客户端历史路径
- `/user/user_Info` 保留原大小写，兼容旧客户端历史调用

## Product APIs

- `GET /api/pos/product/get_one_category`
- `GET /api/pos/product/get_list`
- `GET /api/pos/product/v2/get_list`
- `GET /api/pos/product/get_info/{goods_id}/{user_id}`
- `GET /api/pos/product/get_attr/{goods_id}/{user_id}`
- `POST /api/pos/order/cashier/code`

## Customer APIs

- `GET /api/pos/customer/search`
- `GET /api/pos/customer/basic-info/{client_id}`
- `GET /api/pos/customer/detail-info/{client_id}`
- `POST /api/pos/customer/create`
- `POST /api/pos/customer/update`
- `POST /api/pos/customer/switch/{cashier_id}`
- `POST /api/pos/user/switch/{cashier_id}`

当前这组接口已经有明确的响应 `Schema`，适合直接给 `DAOKE-POS` 对接。

## Cart APIs

- `POST /api/pos/cart/set_cart/{uid}`
- `GET /api/pos/cart/get_cart/{uid}/{staff_id}`
- `PUT /api/pos/cart/set_cart_num/{uid}`
- `PUT /api/pos/cart/change_cart`
- `DELETE /api/pos/cart/del_cart/{uid}`
- `POST /api/pos/order/compute/{uid}`

当前这组接口已经有明确的响应 `Schema`，适合直接给 `DAOKE-POS` 对接。

## Order APIs

- `POST /api/pos/order/create/{uid}`
- `POST /api/pos/order/get_order_list`
- `GET /api/pos/order/get_order_Info/{order_id}`
- `GET /api/pos/order/get_order_status/{order_id}`
- `POST /api/pos/order/pay/{order_id}`
- `POST /api/pos/order/cashier/hang`
- `GET /api/pos/order/get_hang_list/{cashier_id}`
- `GET /api/pos/order/get_user_list/{order_id}`
- `DELETE /api/pos/order/del_hang`
- `DELETE /api/pos/order/cashier/hang`
- `POST /api/pos/order/refund/{order_id}`
- `PUT /api/pos/order/refund/remark/{refund_id}`
- `GET /api/pos/order/get_refund_list`
- `GET /api/pos/order/get_refund_Info/{refund_id}`
- `POST /api/pos/order/get_verify_list`
- `GET /api/pos/order/verify_cart_info`
- `GET /api/pos/order/verify_cart_info/{order_id}`
- `PUT /api/pos/order/write_off/{order_id}`
- `GET /api/pos/order/cashier/cashier_scan`
- `POST /api/pos/order/coupon_list/{uid}`

订单主干、退款、挂单、核销和支付方式接口都已经补上明确的响应 `Schema`。

## Config APIs

- `GET /api/pos/erp/config`

## Integration Flow

建议联调顺序：

1. `POST /api/pos/login`
2. `GET /api/pos/userinfo`
3. `GET /api/pos/store/info`
4. `POST /api/pos/user/menu`
5. `GET /api/pos/product/get_one_category`
6. `POST /api/pos/cart/set_cart/{uid}`
7. `GET /api/pos/cart/get_cart/{uid}/{staff_id}`
8. `POST /api/pos/order/compute/{uid}`
9. `POST /api/pos/order/create/{uid}`
10. `GET /api/pos/order/get_order_Info/{order_id}`
11. `POST /api/pos/order/refund/{order_id}`
12. `PUT /api/pos/order/write_off/{order_id}`

更完整的联调示例见 [DAOKE_POS_INTEGRATION.md](/E:/zq-platform-main/zq-platform-main/backend-django/core/pos/DAOKE_POS_INTEGRATION.md)。

## Smoke Test

当前 smoke tests 位于 [test_pos_smoke.py](/E:/zq-platform-main/zq-platform-main/backend-django/core/pos/test_pos_smoke.py)，已覆盖：

- 登录
- 用户信息
- 门店信息
- 菜单
- 商品分类
- 客户创建/更新
- 购物车增改删/试算
- 下单
- 退款/退款备注
- 核销
- 挂单
- 支付方式/优惠券列表

运行方式：

```bash
cd backend-django
..\..\.venv\Scripts\python.exe manage.py test core.pos.test_pos_smoke
```

## Shared Dependencies

POS 模块内部允许复用以下公共能力：

- `core.user.user_model.User`
- `core.auth.auth_service.AuthService`
- `common.fu_auth`
- ERP 主数据模型，例如客户、商品、分类、账户

约束：

- POS 路由、Schema、Service 保持在 `core/pos`
- 不再通过 `web/` 项目消费 POS 接口
- `DAOKE-POS` 联调时只对接 `/api/pos/*`

## Notes

- 当前模块里有少量兼容旧客户端的历史路径和命名，暂时保留
- 新客户端不要继续扩散使用这些历史兼容路径
- 接口返回结构现在优先通过 `Schema` 固化，减少前后端联调时的字段漂移
