# ************** 默认数据库 配置  ************** #
# ================================================= #
# 数据库类型 MYSQL/SQLSERVER/SQLITE3/POSTGRESQL
import os

DATABASE_TYPE = os.environ.get('DATABASE_TYPE', 'POSTGRESQL')
# 多租户默认随 PG 开启（settings 内 MULTI_TENANT_ENABLED）；显式关闭：MULTI_TENANT_ENABLED=false
# TENANT_BASE_DOMAIN 由 settings 读 os.environ
# 数据库地址
DATABASE_HOST = os.environ.get('DATABASE_HOST', '127.0.0.1')
# 数据库端口
DATABASE_PORT = int(os.environ.get('DATABASE_PORT', 5432))
# 数据库用户名
DATABASE_USER = os.environ.get('DB_USER', os.environ.get('DATABASE_USER', 'postgres'))
# 数据库密码
DATABASE_PASSWORD = os.environ.get('DB_PASSWORD', os.environ.get('DATABASE_PASSWORD', '123456'))
# 数据库名
DATABASE_NAME = os.environ.get('DATABASE_NAME', 'erp')

# ================================================= #
# ******** redis配置  *********** #
# ================================================= #
REDIS_PASSWORD = os.environ.get('REDIS_PASSWORD', '123456')
REDIS_HOST = os.environ.get('REDIS_HOST', '127.0.0.1')
REDIS_PORT = os.environ.get('REDIS_PORT', '6379')
REDIS_DB = os.environ.get('REDIS_DB', '2')
REDIS_URL = os.environ.get(
    'REDIS_URL',
    f"redis://:{REDIS_PASSWORD or ''}@{REDIS_HOST}:{REDIS_PORT}",
)
# AI 业务助手（可选）
AI_ENABLED = os.environ.get('AI_ENABLED', 'true')
AI_API_KEY = os.environ.get('AI_API_KEY', os.environ.get('OPENAI_API_KEY', ''))
AI_BASE_URL = os.environ.get('AI_BASE_URL', '')
AI_MODEL = os.environ.get('AI_MODEL', 'gpt-4o-mini')
AI_DAILY_TOKEN_LIMIT_PER_USER = int(os.environ.get('AI_DAILY_TOKEN_LIMIT_PER_USER', '200000'))

# MES/IoT 开放上报（S14）；生产务必覆盖
MES_API_TOKEN = os.environ.get('MES_API_TOKEN', 'dev-mes-token-change-me')

# # ================================================= #
# # ******************** JWT 配置 ***************** #
# # ================================================= #

# JWT 密钥从环境变量读取
JWT_ACCESS_SECRET_KEY = os.environ.get(
    'JWT_ACCESS_SECRET_KEY',
    'default-access-secret-key-change-in-production'
)
JWT_REFRESH_SECRET_KEY = os.environ.get(
    'JWT_REFRESH_SECRET_KEY',
    'default-refresh-secret-key-change-in-production'
)

# ================================================= #
# ******** 其他配置 *********** #
# ================================================= #
IS_DEMO = False

ENABLE_SCHEDULER = True

# ================================================= #
# ******** OAuth 配置 *********** #
# ================================================= #

# 是否给OAuth登陆用户授予管理员权限（生产环境最好不要这样做）
GRANT_ADMIN_TO_OAUTH_USER = True

# Gitee OAuth
GITEE_CLIENT_ID = os.environ.get('GITEE_CLIENT_ID', 'your-gitee-client-id')
GITEE_CLIENT_SECRET = os.environ.get('GITEE_CLIENT_SECRET', 'your-gitee-client-secret')
# 注意：前端端口是 5777，回调路径是 /oauth/gitee/callback
GITEE_REDIRECT_URI = os.environ.get('GITEE_REDIRECT_URI', 'http://localhost:5777/oauth/gitee/callback')

# GitHub OAuth
GITHUB_CLIENT_ID = os.environ.get('GITHUB_CLIENT_ID', 'your-github-client-id')
GITHUB_CLIENT_SECRET = os.environ.get('GITHUB_CLIENT_SECRET', 'your-github-client-secret')
GITHUB_REDIRECT_URI = os.environ.get('GITHUB_REDIRECT_URI', 'http://localhost:5777/oauth/github/callback')

# QQ 互联 OAuth
QQ_APP_ID = os.environ.get('QQ_APP_ID', 'your-qq-app-id')
QQ_APP_KEY = os.environ.get('QQ_APP_KEY', 'your-qq-app-key')
QQ_REDIRECT_URI = os.environ.get('QQ_REDIRECT_URI', 'http://localhost:5777/oauth/qq/callback')

# Google OAuth
GOOGLE_CLIENT_ID = os.environ.get('GOOGLE_CLIENT_ID', 'your-google-client-id')
GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', 'your-google-client-secret')
GOOGLE_REDIRECT_URI = os.environ.get('GOOGLE_REDIRECT_URI', 'http://localhost:5777/oauth/google/callback')

# 微信开放平台 OAuth
WECHAT_APP_ID = os.environ.get('WECHAT_APP_ID', 'your-wechat-app-id')
WECHAT_APP_SECRET = os.environ.get('WECHAT_APP_SECRET', 'your-wechat-app-secret')
WECHAT_REDIRECT_URI = os.environ.get('WECHAT_REDIRECT_URI', 'http://localhost:5777/oauth/wechat/callback')

# Microsoft OAuth
MICROSOFT_CLIENT_ID = os.environ.get('MICROSOFT_CLIENT_ID', 'your-microsoft-client-id')
MICROSOFT_CLIENT_SECRET = os.environ.get('MICROSOFT_CLIENT_SECRET', 'your-microsoft-client-secret')
MICROSOFT_REDIRECT_URI = os.environ.get('MICROSOFT_REDIRECT_URI', 'http://localhost:5777/oauth/microsoft/callback')

# 钉钉 OAuth
DINGTALK_APP_ID = os.environ.get('DINGTALK_APP_ID', '')
DINGTALK_APP_SECRET = os.environ.get('DINGTALK_APP_SECRET', '')
DINGTALK_REDIRECT_URI = os.environ.get('DINGTALK_REDIRECT_URI', 'http://localhost:5777/oauth/dingtalk/callback')

# 飞书 OAuth
FEISHU_APP_ID = os.environ.get('FEISHU_APP_ID', 'your-feishu-app-id')
FEISHU_APP_SECRET = os.environ.get('FEISHU_APP_SECRET', 'your-feishu-app-secret')
FEISHU_REDIRECT_URI = os.environ.get('FEISHU_REDIRECT_URI', 'http://localhost:5777/oauth/feishu/callback')

# 企业微信 OAuth
WECOM_CORP_ID = os.environ.get('WECOM_CORP_ID', '')
WECOM_AGENT_ID = os.environ.get('WECOM_AGENT_ID', '')
WECOM_SECRET = os.environ.get('WECOM_SECRET', '')
WECOM_REDIRECT_URI = os.environ.get('WECOM_REDIRECT_URI', 'http://localhost:5777/oauth/wecom/callback')

# ================================================= #
# ******** 支付通道（POS 网关）*********** #
# ================================================= #
# true=沙箱模拟；false 且凭证齐全时走真实微信/支付宝
PAYMENT_SANDBOX = os.environ.get('PAYMENT_SANDBOX', 'true').lower() == 'true'

# 支付宝当面付
ALIPAY_APP_ID = os.environ.get('ALIPAY_APP_ID', '')
ALIPAY_APP_PRIVATE_KEY = os.environ.get('ALIPAY_APP_PRIVATE_KEY', '')
ALIPAY_PUBLIC_KEY = os.environ.get('ALIPAY_PUBLIC_KEY', '')
ALIPAY_NOTIFY_URL = os.environ.get('ALIPAY_NOTIFY_URL', '')
ALIPAY_SIGN_TYPE = os.environ.get('ALIPAY_SIGN_TYPE', 'RSA2')
ALIPAY_DEBUG = os.environ.get('ALIPAY_DEBUG', 'true').lower() == 'true'

# 微信支付 APIv3 Native
WECHAT_PAY_MCHID = os.environ.get('WECHAT_PAY_MCHID', '')
WECHAT_PAY_APPID = os.environ.get('WECHAT_PAY_APPID', '')
WECHAT_PAY_API_V3_KEY = os.environ.get('WECHAT_PAY_API_V3_KEY', '')
WECHAT_PAY_SERIAL_NO = os.environ.get('WECHAT_PAY_SERIAL_NO', '')
WECHAT_PAY_PRIVATE_KEY = os.environ.get('WECHAT_PAY_PRIVATE_KEY', '')
WECHAT_PAY_NOTIFY_URL = os.environ.get('WECHAT_PAY_NOTIFY_URL', '')

# ================================================= #
# ******** 邮件配置 *********** #
# ================================================= #
EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.qq.com')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', 587))
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'True').lower() == 'true'
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')  # 授权码
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', EMAIL_HOST_USER)

# ================================================= #
# ******** AI 平台配置 *********** #
# ================================================= #

# OpenAI
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')
OPENAI_API_BASE = os.environ.get('OPENAI_API_BASE', 'https://api.openai.com/v1')

# Anthropic Claude
ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY', '')

# 阿里通义千问
QWEN_API_KEY = os.environ.get('QWEN_API_KEY', '')

# 阿里云百炼 DashScope（语音识别/合成）
# 获取 API Key: https://help.aliyun.com/zh/model-studio/get-api-key
DASHSCOPE_API_KEY = os.environ.get('DASHSCOPE_API_KEY', 'sk-1c3799cb5acc455a9532e3800ddd0b41')

# Ollama (本地)
OLLAMA_HOST = os.environ.get('OLLAMA_HOST', 'http://localhost:11434')
