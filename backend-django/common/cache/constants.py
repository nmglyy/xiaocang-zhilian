"""Cache timeout and key-prefix constants."""


class CacheStrategy:
    """缓存策略：超时时间定义"""

    DATA_CACHE_SHORT = 300
    DATA_CACHE_MEDIUM = 1800
    DATA_CACHE_LONG = 3600
    DATA_CACHE_VERY_LONG = 86400

    SESSION_CACHE = 1800
    PERMISSION_CACHE = 300
    ROLE_CACHE = 3600
    USER_CACHE = 1800

    TEMP_CODE_CACHE = 600
    TEMP_TOKEN_CACHE = 1800
    TEMP_DATA_CACHE = 300

    RATE_LIMIT_CACHE = 60
    LOGIN_ATTEMPT_CACHE = 300
    IP_LOCKOUT_CACHE = 900

    CONFIG_CACHE = 86400
    DICT_CACHE = 86400
    MENU_CACHE = 3600


class CacheKeyPrefix:
    """缓存键前缀定义，便于管理和查询"""

    DICT = "cache:dict"
    DICT_ITEMS = "cache:dict_items"
    MENU = "cache:menu"
    DEPT = "cache:dept"
    ROLE = "cache:role"
    PERMISSION = "cache:permission"

    USER = "cache:user"
    USER_PERMISSION = "cache:user_permission"
    USER_ROLES = "cache:user_roles"
    USER_MENUS = "cache:user_menus"
    USER_DATA_SCOPE = "cache:user_data_scope"
    SESSION = "cache:session"
    TOKEN_BLACKLIST = "cache:token_blacklist"

    SMS_CODE = "cache:sms_code"
    EMAIL_CODE = "cache:email_code"
    TEMP_TOKEN = "cache:temp_token"

    LOGIN_ATTEMPT = "cache:login_attempt"
    IP_LOCKOUT = "cache:ip_lockout"
    API_RATE_LIMIT = "cache:api_rate_limit"

    SYSTEM_CONFIG = "cache:system_config"
    WHITE_API_LIST = "cache:white_api_list"
