#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
@Time: 2025-12-31
@File: pos_constants.py
@Desc: POS系统常量定义
"""

# 订单状态
ORDER_STATUS_CHOICES = [
    ('draft', '草稿'),
    ('pending', '待付款'),
    ('pending_payment', '待支付'),
    ('paid', '已付款'),
    ('completed', '已完成'),
    ('cancelled', '已取消'),
]

# 支付方式
PAYMENT_METHOD_CHOICES = [
    ('cash', '现金'),
    ('alipay', '支付宝'),
    ('wechat', '微信'),
    ('card', '银行卡'),
    ('credit', '信用额度'),
    ('member_balance', '会员余额'),
    ('groupon', '团购券'),
    ('other', '其他'),
]

# 支付状态
PAYMENT_STATUS_CHOICES = [
    ('pending', '待支付'),
    ('success', '支付成功'),
    ('completed', '已支付'),  # 兼容旧数据，等同 success
    ('failed', '支付失败'),
    ('cancelled', '已取消'),
    ('refunded', '已退款'),
]

# 积分记录类型
POINTS_RECORD_TYPE_CHOICES = [
    ('earned', '获得积分'),
    ('deducted', '扣除积分'),
    ('expired', '积分过期'),
]

# 库存变动类型
INVENTORY_CHANGE_TYPE_CHOICES = [
    ('stock_in', '入库'),
    ('stock_out', '出库'),
    ('damage', '损坏'),
    ('adjustment', '调整'),
    ('sale', '销售出库'),
    ('return', '退货入库'),
]

# 订单类型
ORDER_TYPE_CHOICES = [
    ('retail', '零售'),
    ('wholesale', '批发'),
    ('vip', '会员'),
    ('groupon', '团购'),
    ('recharge', '储值充值'),
]

# 客户等级
CUSTOMER_LEVEL_CHOICES = [
    ('normal', '普通客户'),
    ('silver', '银卡会员'),
    ('gold', '金卡会员'),
    ('platinum', '白金会员'),
    ('diamond', '钻石会员'),
]

# 优惠券类型
COUPON_TYPE_CHOICES = [
    ('discount', '折扣券'),
    ('cash', '现金券'),
    ('gift', '礼品券'),
]

# 退款状态
REFUND_STATUS_CHOICES = [
    ('pending', '待处理'),
    ('approved', '已批准'),
    ('rejected', '已拒绝'),
    ('completed', '已完成'),
]

# 核销状态
WRITE_OFF_STATUS_CHOICES = [
    ('pending', '待核销'),
    ('verified', '已核销'),
    ('cancelled', '已取消'),
]