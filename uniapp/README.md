# cxzl SCRM

销仓智联的客户经营端，给业务员在手机和微信里用。重点是线索、客户、商机和跟进，不承担进销存开单。

采购、销售和库存走 [flutter](../flutter/README.md)。

## 业务

- 线索：列表、新建、详情、跟进中 / 已转化 / 已废弃
- 客户：私海、公海领取、客户 360
- 商机：进行中、赢单、输单
- 拜访签到、工单
- 审批待办、消息

接口走 cxzl 的 Django 后端，账号与管理端相同。

## 本地运行

需要 Node.js 20+ 与 pnpm。先启动 `backend-django`。

```bash
cd uniapp
pnpm install
pnpm dev:h5
pnpm dev:mp
```

微信小程序导入 `dist/dev/mp-weixin`。

打包：

```bash
pnpm build:h5
pnpm build:mp
```

## 目录

```text
src/
├── api/crm.ts
└── pages/
    ├── crm/lead/          # 线索
    ├── crm/hub/           # 客户 / 商机
    ├── crm/account/       # 客户 360
    ├── crm/opportunity/
    ├── crm/activity/      # 拜访签到
    ├── crm/ticket/        # 工单
    ├── workflow/          # 审批
    └── message/
```

技术栈：uni-app、Vue 3、Vite、wot-ui。
