# ************** 默认数据库 配置  ************** #
# ================================================= #
# 数据库类型 MYSQL/SQLSERVER/SQLITE3/POSTGRESQL
import os

DATABASE_TYPE = os.environ.get("DATABASE_TYPE", "POSTGRESQL")
# 数据库地址（Docker 内默认 postgres 服务名）
DATABASE_HOST = os.environ.get("DATABASE_HOST", "postgres")
# 数据库端口
DATABASE_PORT = int(os.environ.get("DATABASE_PORT", 5432))
# 数据库用户名
DATABASE_USER = os.environ.get("PRD_DB_USER", os.environ.get("DATABASE_USER", "zq"))
# 数据库密码
DATABASE_PASSWORD = os.environ.get("PRD_DB_PASSWORD", os.environ.get("DATABASE_PASSWORD", "change-me"))
# 数据库名
DATABASE_NAME = os.environ.get("DATABASE_NAME", "zq_platform")

# ================================================= #
# ******** redis配置 *********** #
# ================================================= #
REDIS_PASSWORD = os.environ.get("REDIS_PASSWORD", "")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = os.environ.get("REDIS_PORT", "6379")
REDIS_DB = os.environ.get("REDIS_DB", "8")
REDIS_URL = f"redis://:{REDIS_PASSWORD or ''}@{REDIS_HOST}:{REDIS_PORT}"

# # ================================================= #
# # ******************** JWT 配置 ***************** #
# # ================================================= #

# JWT 密钥从环境变量读取
JWT_ACCESS_SECRET_KEY = os.environ.get(
    "JWT_ACCESS_SECRET_KEY",
    "default-access-secret-key-change-in-production",
)
JWT_REFRESH_SECRET_KEY = os.environ.get(
    "JWT_REFRESH_SECRET_KEY",
    "default-refresh-secret-key-change-in-production",
)

# ================================================= #
# ******** 其他配置 *********** #
# ================================================= #
IS_DEMO = os.environ.get("IS_DEMO", "false").lower() in ("1", "true", "yes")

ENABLE_SCHEDULER = os.environ.get("ENABLE_SCHEDULER", "true").lower() in ("1", "true", "yes")
# ================================================= #
# ******** OAuth 配置 *********** #
# ================================================= #

# 是否给OAuth登陆用户授予管理员权限（生产环境最好不要这样做）
GRANT_ADMIN_TO_OAUTH_USER = False

# Gitee OAuth
GITEE_CLIENT_ID = os.environ.get("GITEE_CLIENT_ID", "your-gitee-client-id")
GITEE_CLIENT_SECRET = os.environ.get("GITEE_CLIENT_SECRET", "your-gitee-client-secret")
# 注意：前端端口是 5777，回调路径是 /oauth/gitee/callback
GITEE_REDIRECT_URI = os.environ.get("GITEE_REDIRECT_URI", "http://*.ld3.cc/oauth/gitee/callback")

# GitHub OAuth
GITHUB_CLIENT_ID = os.environ.get("GITHUB_CLIENT_ID", "your-github-client-id")
GITHUB_CLIENT_SECRET = os.environ.get("GITHUB_CLIENT_SECRET", "your-github-client-secret")
GITHUB_REDIRECT_URI = os.environ.get("GITHUB_REDIRECT_URI", "http://*.ld3.cc/oauth/github/callback")

# QQ 互联 OAuth
QQ_APP_ID = os.environ.get("QQ_APP_ID", "your-qq-app-id")
QQ_APP_KEY = os.environ.get("QQ_APP_KEY", "your-qq-app-key")
QQ_REDIRECT_URI = os.environ.get("QQ_REDIRECT_URI", "http://*.ld3.cc/oauth/qq/callback")

# Google OAuth
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "your-google-client-id")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "your-google-client-secret")
GOOGLE_REDIRECT_URI = os.environ.get("GOOGLE_REDIRECT_URI", "http://*.ld3.cc/oauth/google/callback")

# 微信开放平台 OAuth
WECHAT_APP_ID = os.environ.get("WECHAT_APP_ID", "your-wechat-app-id")
WECHAT_APP_SECRET = os.environ.get("WECHAT_APP_SECRET", "your-wechat-app-secret")
WECHAT_REDIRECT_URI = os.environ.get("WECHAT_REDIRECT_URI", "http://*.ld3.cc/oauth/wechat/callback")

# Microsoft OAuth
MICROSOFT_CLIENT_ID = os.environ.get("MICROSOFT_CLIENT_ID", "your-microsoft-client-id")
MICROSOFT_CLIENT_SECRET = os.environ.get("MICROSOFT_CLIENT_SECRET", "your-microsoft-client-secret")
MICROSOFT_REDIRECT_URI = os.environ.get(
    "MICROSOFT_REDIRECT_URI",
    "http://*.ld3.cc/oauth/microsoft/callback",
)

# 钉钉 OAuth（未配置时留空，勿用 your-* 占位污染系统配置）
DINGTALK_APP_ID = os.environ.get("DINGTALK_APP_ID", "")
DINGTALK_APP_SECRET = os.environ.get("DINGTALK_APP_SECRET", "")
DINGTALK_REDIRECT_URI = os.environ.get(
    "DINGTALK_REDIRECT_URI", "https://heyi.ld3.cc/oauth/dingtalk/callback"
)

# 飞书 OAuth
FEISHU_APP_ID = os.environ.get("FEISHU_APP_ID", "")
FEISHU_APP_SECRET = os.environ.get("FEISHU_APP_SECRET", "")
FEISHU_REDIRECT_URI = os.environ.get("FEISHU_REDIRECT_URI", "http://localhost:5777/oauth/feishu/callback")

# 企业微信 OAuth
WECOM_CORP_ID = os.environ.get("WECOM_CORP_ID", "")
WECOM_AGENT_ID = os.environ.get("WECOM_AGENT_ID", "")
WECOM_SECRET = os.environ.get("WECOM_SECRET", "")
WECOM_REDIRECT_URI = os.environ.get(
    "WECOM_REDIRECT_URI", "https://heyi.ld3.cc/oauth/wecom/callback"
)

# MES/IoT 开放上报（生产必须配置）
MES_API_TOKEN = os.environ.get("MES_API_TOKEN", "")
