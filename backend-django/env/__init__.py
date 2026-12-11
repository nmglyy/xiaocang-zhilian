import os
from pathlib import Path

# 优先加载 backend-django/.env（若存在）
try:
    from dotenv import load_dotenv

    _env_file = Path(__file__).resolve().parent.parent / '.env'
    if _env_file.exists():
        load_dotenv(_env_file, override=False)
except ImportError:
    pass

# dev, uat, prd
ENV = os.environ.get('ZQ_ENV', 'dev')

if ENV == 'dev':
    from env.dev_env import *
elif ENV == 'uat':
    from env.uat_env import *
elif ENV == 'prd':
    from env.prd_env import *
