# backend-django

销仓智联主后端：Django 5 + Django Ninja，多租户 ERP / HCRM / WMS / HR / 财务 / POS 等 API。

## 环境变量

用 `ZQ_ENV` 切换环境：

```bash
ZQ_ENV=dev   # 开发
ZQ_ENV=uat   # 预发
ZQ_ENV=prd   # 生产
```

本地常用示例：

```bash
ZQ_ENV=dev
DJANGO_DEBUG=true
# 数据库 / Redis 也可在 env/dev_env.py 基础上用环境变量覆盖
```

生产至少应显式配置：

```bash
ZQ_ENV=prd
DJANGO_DEBUG=false
DJANGO_SECRET_KEY=replace-with-a-secure-secret
DJANGO_ALLOWED_HOSTS=erp.example.com,api.example.com
DJANGO_CORS_ALLOWED_ORIGINS=https://erp.example.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://erp.example.com
JWT_ACCESS_SECRET_KEY=replace-access-secret
JWT_REFRESH_SECRET_KEY=replace-refresh-secret
PRD_DB_USER=postgres
PRD_DB_PASSWORD=replace-db-password
REDIS_PASSWORD=replace-redis-password
```

说明：

- `DJANGO_ALLOWED_HOSTS`、`DJANGO_CORS_ALLOWED_ORIGINS`、`DJANGO_CSRF_TRUSTED_ORIGINS` 用逗号分隔
- 生产环境不要开启 `DEBUG=True` / `ALLOWED_HOSTS=['*']` / 全开 CORS
- 基础连接信息以 `env/dev_env.py`、`env/uat_env.py`、`env/prd_env.py` 为准，密钥一律用环境变量覆盖

## 安装

```bash
python -m venv venv
# Windows: venv\Scripts\activate
pip install -r requirements.txt
```

可选国内镜像：

```bash
pip install -i https://mirrors.tuna.tsinghua.edu.cn/pypi/web/simple -r requirements.txt
```

## 数据库

```bash
python manage.py makemigrations core scheduler
python manage.py migrate
python manage.py loaddata db_init.json
```

初始超管：`superadmin` / `123456`（上线务必修改）。

依赖：PostgreSQL（django-tenants）、Redis。

## 启动

```bash
python manage.py runserver 0.0.0.0:8000
```

- Swagger：<http://localhost:8000/api/docs>
- ReDoc：<http://localhost:8000/api/redoc>

定时任务（可选，另开进程）：

```bash
python start_scheduler.py
```

## 目录提示

| 路径 | 作用 |
| --- | --- |
| `application/` | 设置、Ninja 入口、Celery |
| `core/` | 业务模块（ERP / HR / CRM / 权限等） |
| `common/` | 鉴权、CRUD、缓存等公共能力 |
| `scheduler/` | APScheduler 任务 |
| `env/` | 分环境配置 |

## 安全提醒（开源部署）

- 不要提交真实 `.env`、生产 JWT / 数据库密码
- `db_init.json` 仅用于本地演示，生产请改密并收敛权限
- 企微 / 钉钉 / 支付等第三方密钥只放环境变量或系统配置后台
