# -*- coding: utf-8 -*-
"""
演示模式配置：SQLite，免安装 MySQL，双击 启动_演示模式.bat 即用。
与 settings.py 唯一区别是数据库引擎，其余完全一致。
"""
from .settings import *  # noqa: F401,F403

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "test_db.sqlite3",  # noqa: F405
    }
}

# 演示模式下关闭 DEBUG 也无妨，保持 True 便于排错
DEBUG = True
