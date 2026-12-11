# DAOKE-POS Integration Guide

本文档面向 `DAOKE-POS`，只描述 `/api/pos/*` 的典型联调流程。

## 1. Login

请求：

```http
POST /api/pos/login
Content-Type: application/json
```

```json
{
  "account": "cashier01",
  "password": "123456"
}
```

响应：

```json
{
  "code": 200,
  "msg": "success",
  "data": {
    "id": "7c2f9c8a-xxxx-xxxx-xxxx-xxxxxxxxxxxx",
    "accessToken": "jwt-access-token",
    "refreshToken": "jwt-refresh-token",
    "expireTime": 1719999999,
    "username": "cashier01",
    "realName": "张三"
  }
}
```

后续请求统一带：

```http
Authorization: Bearer <accessToken>
```

前端取值时使用：

- `res.data.accessToken`
- `res.data.refreshToken`
- `res.data.username`
- `res.data.realName`

## 2. Bootstrap

建议登录后依次请求：

1. `GET /api/pos/userinfo`
2. `GET /api/pos/store/info`
3. `POST /api/pos/user/menu`
4. `GET /api/pos/product/get_one_category`

## 3. Customer Flow

创建客户：

```http
POST /api/pos/customer/create
```

```json
{
  "name": "VIP Customer",
  "phone": "13800000002",
  "contact": "Alice",
  "level": "gold",
  "address": "Shanghai"
}
```

更新客户：

```http
POST /api/pos/customer/update
```

```json
{
  "client_id": "client-id",
  "name": "VIP Customer Updated",
  "birthday": "2024-03-04",
  "remark": "updated"
}
```

## 4. Cart Flow

加购：

```http
POST /api/pos/cart/set_cart/{uid}
```

```json
{
  "goods_id": "goods-id",
  "quantity": 2,
  "client_id": "client-id",
  "staff_id": "cashier-id"
}
```

查购物车：

```http
GET /api/pos/cart/get_cart/{uid}/{staff_id}
```

改数量：

```http
PUT /api/pos/cart/set_cart_num/{uid}
```

```json
{
  "id": "cart-id",
  "number": 3
}
```

试算：

```http
POST /api/pos/order/compute/{uid}
```

```json
{
  "cart_id": ["cart-id"]
}
```

## 5. Order Flow

下单：

```http
POST /api/pos/order/create/{uid}
```

```json
{
  "cart_id": ["cart-id"],
  "client_id": "client-id",
  "pay_type": "cash",
  "remarks": "paid order"
}
```

常用支付方式：

- `cash`
- `creditCard`
- `alipayWechat`
- `wechat`
- `alipay`
- `yue`

查订单列表：

```http
POST /api/pos/order/get_order_list
```

```json
{
  "page": 1,
  "limit": 10
}
```

查订单详情：

```http
GET /api/pos/order/get_order_Info/{order_id}
```

查订单状态流水：

```http
GET /api/pos/order/get_order_status/{order_id}
```

## 6. Hang Order Flow

挂单：

```http
POST /api/pos/order/cashier/hang
```

```json
{
  "cart_id": ["cart-id"],
  "remarks": "hold this order"
}
```

挂单列表：

```http
GET /api/pos/order/get_hang_list/{cashier_id}
```

挂单详情：

```http
GET /api/pos/order/get_user_list/{order_id}
```

删除挂单：

```http
DELETE /api/pos/order/del_hang?id={order_id}
```

## 7. Refund Flow

退款：

```http
POST /api/pos/order/refund/{order_id}
```

```json
{
  "refund_price": 10,
  "remark": "partial refund"
}
```

退款备注：

```http
PUT /api/pos/order/refund/remark/{refund_id}
```

```json
{
  "remark": "manager approved"
}
```

退款列表：

```http
GET /api/pos/order/get_refund_list
```

退款详情：

```http
GET /api/pos/order/get_refund_Info/{refund_id}
```

## 8. Write-off Flow

核销列表：

```http
POST /api/pos/order/get_verify_list
```

```json
{
  "page": 1,
  "limit": 10
}
```

核销商品：

```http
GET /api/pos/order/verify_cart_info/{order_id}
```

核销：

```http
PUT /api/pos/order/write_off/{order_id}
```

```json
{
  "remark": "checked"
}
```

## 9. Auxiliary APIs

支付方式列表：

```http
GET /api/pos/order/cashier/cashier_scan
```

优惠券列表：

```http
POST /api/pos/order/coupon_list/{uid}
```

当前默认返回空数组：

```json
{
  "code": 200,
  "msg": "success",
  "data": []
}
```

## 10. Compatibility Notes

- `GET /api/pos/user/cashier_info ` 末尾保留空格，兼容旧客户端
- `POST /api/pos/user/user_Info` 保留原大小写，兼容旧客户端
- 新客户端建议统一只使用文档中列出的主路径

## 11. Verification

当前回归测试：

```bash
cd backend-django
..\..\.venv\Scripts\python.exe manage.py test core.pos.test_pos_smoke
```

当前 smoke tests 已覆盖登录、客户、购物车、下单、退款、核销、挂单和支付方式等主流程。
