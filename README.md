# Xiaocang Zhilian (Open Source)

English | [简体中文](./README.zh-CN.md)

An enterprise operations platform focused on wholesale trade. This repository open-sources the **API backend, admin console, and mobile SCRM** for self-hosting and secondary development.

## What's included

| Path | Role |
| --- | --- |
| [`backend-django/`](./backend-django) | Primary API — Django 5 + Django Ninja (ERP / HCRM / WMS / HR / finance / POS APIs, …) |
| [`web/`](./web) | Admin console — Vue 3 + Element Plus (pnpm monorepo) |
| [`uniapp/`](./uniapp) | Mobile SCRM — leads, accounts, opportunities, visits |

Marketing site, cashier shell, Flutter inventory app, deploy scripts, and MCP gateway are **not** part of this open-source tree.

## Features

- Purchasing, sales, warehouse locations, CRM, HR, manufacturing / PLM, finance & tax invoices
- DingTalk / WeCom approvals and notifications
- Multi-tenant isolation, role menus, and API-level permissions
- POS APIs (bring your own cashier UI)

## Quick start

### Backend

```bash
cd backend-django
python -m venv venv
# Windows: venv\Scripts\activate
# macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
# Configure DB / Redis / JWT from env samples; set ZQ_ENV=dev
python manage.py migrate
python manage.py loaddata db_init.json
python manage.py runserver 0.0.0.0:8000
```

- API docs: <http://localhost:8000/api/docs>
- Seed account: `superadmin` / `123456` (**change immediately in production**)

See [backend-django/README.md](./backend-django/README.md) for details.

### Admin

```bash
cd web
pnpm install
pnpm dev
```

Requires Node.js ≥ 20 and pnpm. Set the API base URL in `web/apps/web-ele` env files (use examples; do not commit secrets).

### Mobile SCRM

See [uniapp/README.md](./uniapp/README.md).

## License

Root [LICENSE](./LICENSE) is **Apache License 2.0**.  
`web/` is derived from Vben Admin and keeps its upstream **MIT** notice — please comply with both.

## Contact

Scan to add WeChat (sales / demo / partnership):

![WeChat QR](./assets/wechat-contact.jpg)

Website: <https://heyi.ld3.cc/>
