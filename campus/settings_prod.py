# -*- coding: utf-8 -*-
"""
生产 / 部署配置（在开发配置 campus.settings 基础上收紧安全默认值）。

使用步骤：
  1. 复制 .env.example 为 .env，填入 DJANGO_SECRET_KEY 与 DJANGO_ALLOWED_HOSTS；
  2. 启动：
       set DJANGO_SETTINGS_MODULE=campus.settings_prod
       python manage.py migrate
       python manage.py collectstatic --noinput
       python manage.py runserver 0.0.0.0:8000      # 仅用于演示
     正式部署建议 waitress/gunicorn + Nginx 反向代理；
  3. DEBUG=False 后 Django 不再托管 media 与 static，需由 Nginx / 对象存储提供。

对应 PDF 阶段6「发布与回滚」：本配置是发布门槛的一部分，密钥不入库、
安全头与日志齐备，回滚时切回上一版本代码并恢复数据库备份即可。
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 极简 .env 加载（不引入第三方依赖）；必须在 import settings 之前执行，
# 这样 settings.py 中 DATABASES 读取的 DB_* 环境变量也能来自 .env。
# ---------------------------------------------------------------------------
def _load_dotenv():
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        os.environ.setdefault(key, val)


_load_dotenv()

from .settings import *  # noqa: E402,F401,F403  (导入开发/基础配置)


def _env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ("1", "true", "yes", "on")


# ---------------------------------------------------------------------------
# 密钥：必须来自环境变量 / .env，缺失或仍为开发密钥时拒绝启动
# ---------------------------------------------------------------------------
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "").strip()
if not SECRET_KEY:
    raise ImproperlyConfigured(
        "生产配置必须设置 DJANGO_SECRET_KEY：请复制 .env.example 为 .env 并填写。"
        "可用以下命令生成：\n"
        "  python -c \"from django.core.management.utils import "
        "get_random_secret_key; print(get_random_secret_key())\"")
if SECRET_KEY.startswith("django-insecure-"):
    raise ImproperlyConfigured("生产环境不得使用 django-insecure- 开头的开发密钥。")

# ---------------------------------------------------------------------------
# 调试与主机白名单
# ---------------------------------------------------------------------------
DEBUG = False
ALLOWED_HOSTS = [
    h.strip() for h in
    os.environ.get("DJANGO_ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if h.strip()
]

# ---------------------------------------------------------------------------
# 安全响应头与 Cookie 策略
# ---------------------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True     # 防 MIME 嗅探
SECURE_BROWSER_XSS_FILTER = True       # 浏览器 XSS 过滤（旧浏览器兼容）
X_FRAME_OPTIONS = "SAMEORIGIN"         # 防点击劫持，允许同源框架
SECURE_REFERRER_POLICY = "same-origin"  # 仅向同源发送 Referer
SESSION_COOKIE_HTTPONLY = True         # JS 无法读取会话 Cookie
CSRF_COOKIE_HTTPONLY = False           # 模板表单使用 {% csrf_token %}，无需 JS 读取

# 仅在 HTTPS 反向代理后把 DJANGO_HTTPS 置为 1
_HTTPS = _env_bool("DJANGO_HTTPS", False)
SESSION_COOKIE_SECURE = _HTTPS
CSRF_COOKIE_SECURE = _HTTPS
SECURE_SSL_REDIRECT = _HTTPS
if _HTTPS:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

# ---------------------------------------------------------------------------
# 静态文件：collectstatic 后由 Nginx / WhiteNoise 托管
# ---------------------------------------------------------------------------
STATIC_ROOT = BASE_DIR / "static_collected"

# ---------------------------------------------------------------------------
# 日志：控制台 + 文件轮转（普通日志与安全日志分离），便于审计与排障
# ---------------------------------------------------------------------------
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
        "file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "django.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "encoding": "utf-8",
            "formatter": "verbose",
        },
        "security_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "security.log"),
            "maxBytes": 5 * 1024 * 1024,
            "backupCount": 5,
            "encoding": "utf-8",
            "formatter": "verbose",
        },
    },
    "loggers": {
        "django": {"handlers": ["console", "file"], "level": "INFO", "propagate": False},
        "django.security": {
            "handlers": ["console", "security_file"],
            "level": "WARNING", "propagate": False,
        },
        "app01": {"handlers": ["console", "file"], "level": "INFO", "propagate": False},
    },
}
