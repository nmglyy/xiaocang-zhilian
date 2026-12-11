# 销仓智联（开源版）

[English](./README.md) | 简体中文

企业级综合管理系统（以批发商贸为核心场景）。本仓库开源 **后端 API、管理端、移动 SCRM** 三端，便于二次开发与私有化部署。

## 开源范围

| 目录 | 说明 |
| --- | --- |
| [`backend-django/`](./backend-django) | 主后端：Django 5 + Django Ninja（ERP / HCRM / WMS / HR / 财务 / POS API 等） |
| [`web/`](./web) | 管理端：Vue 3 + Element Plus（pnpm monorepo） |
| [`uniapp/`](./uniapp) | 移动 SCRM：线索、客户、商机、拜访 |

其余组件（官网、收银壳、Flutter 进销存、部署脚本、MCP 网关等）不在本开源仓内。

## 能力概览

- 进销存、仓储库位、客户关系、人力资源、生产 / PLM、财务与税票
- 钉钉 / 企微审批与消息触达
- 多租户、角色菜单与接口权限
- POS 接口（收银前端可自接）

## 快速开始

### 1. 后端

```bash
cd backend-django
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
# 配置数据库 / Redis / JWT：复制 env 示例并设置 ZQ_ENV=dev
python manage.py migrate
python manage.py loaddata db_init.json
python manage.py runserver 0.0.0.0:8000
```

- 接口文档：<http://localhost:8000/api/docs>
- 初始账号：`superadmin` / `123456`（**上线务必改密**）

更细说明见 [backend-django/README.md](./backend-django/README.md)。

### 2. 管理端

```bash
cd web
pnpm install
pnpm dev
```

需要 Node.js ≥ 20 与 pnpm。API 地址在 `web/apps/web-ele` 的 `.env*` 中配置（请使用 example，勿提交真实密钥）。

### 3. 移动 SCRM

见 [uniapp/README.md](./uniapp/README.md)。

## 许可证

根目录 [LICENSE](./LICENSE) 为 **Apache License 2.0**。  
`web/` 基于 Vben Admin 改造，其目录内保留上游 **MIT** 声明，请一并遵守。

## 联系

扫码添加微信（售前 / 演示 / 合作）：

![微信联系二维码](./assets/wechat-contact.jpg)

或访问官网：<https://heyi.ld3.cc/>
