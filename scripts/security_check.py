# -*- coding: utf-8 -*-
"""
安全自查脚本（对应 PDF 阶段6 安全专项 / 附录 A 的 /security-scan 等价动作）。

纯标准库实现（ast + 正则 + pathlib），不依赖 Django 环境，可直接作为 CI 门槛：
    python scripts/security_check.py

检查项：
  1. 模板 XSS：项目自有模板不得使用 |safe / mark_safe / autoescape off；
  2. 裸 SQL：业务代码不得使用 .raw() / .execute()（统一走 ORM，防 SQL 注入）；
  3. 写操作方法限制：读取 request.POST 且无 method 守卫的视图必须 @require_POST；
     无参状态变更端点（退出/完成/下架/封禁等）必须显式登记并加 @require_POST；
  4. 生产配置：settings_prod.py 必须 DEBUG=False、密钥走环境变量、HOSTS 收紧、
     具备安全响应头与日志配置；
  5. 密钥：生产配置不得硬编码 django-insecure- 开发密钥。

退出码：0 全部通过（允许 WARN）；1 存在 FAIL（CI 应失败）。
"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP_DIR = ROOT / "app01"
TPL_DIR = ROOT / "templates"
CAMPUS_DIR = ROOT / "campus"

# 无 request.POST 参数的状态变更端点（URL 路径参数驱动），必须显式限制 POST
STATE_CHANGE_VIEWS = {
    "logout_view", "claim_complete", "order_action", "item_remove",
    "takedown", "report_handle", "user_ban",
}

results = []  # (level, name, detail)  level: PASS / WARN / FAIL


def add(level, name, detail=""):
    results.append((level, name, detail))


def iter_py_files(base, exclude=("migrations", "__pycache__", "venv")):
    for p in base.rglob("*.py"):
        if any(part in exclude for part in p.parts):
            continue
        yield p


# ---------------------------------------------------------------------------
# 1. 模板 XSS
# ---------------------------------------------------------------------------
def check_templates_xss():
    bad_patterns = [
        (re.compile(r"\|\s*safe\b"), "模板使用了 |safe 过滤器（可能绕过自动转义）"),
        (re.compile(r"mark_safe\s*\("), "模板使用 mark_safe"),
        (re.compile(r"autoescape\s+off"), "模板关闭了自动转义"),
    ]
    hits = 0
    for tpl in TPL_DIR.rglob("*.html"):
        text = tpl.read_text(encoding="utf-8", errors="ignore")
        for pat, desc in bad_patterns:
            for m in pat.finditer(text):
                line = text[:m.start()].count("\n") + 1
                add("FAIL", "模板 XSS", f"{tpl.relative_to(ROOT)}:{line} {desc}")
                hits += 1
    if hits == 0:
        add("PASS", "模板 XSS", "项目自有模板未使用 |safe / mark_safe / autoescape off，自动转义有效")


# ---------------------------------------------------------------------------
# 2. 裸 SQL
# ---------------------------------------------------------------------------
def check_raw_sql():
    hits = 0
    for py in iter_py_files(APP_DIR):
        text = py.read_text(encoding="utf-8", errors="ignore")
        for pat, label in [(r"\.raw\s*\(", "QuerySet.raw()"),
                           (r"\.execute\s*\(", "cursor.execute()")]:
            for m in re.finditer(pat, text):
                line = text[:m.start()].count("\n") + 1
                add("FAIL", "裸 SQL", f"{py.relative_to(ROOT)}:{line} 发现 {label}，应使用 ORM")
                hits += 1
    if hits == 0:
        add("PASS", "裸 SQL", "业务代码全部使用 Django ORM，未发现 .raw()/.execute()")


# ---------------------------------------------------------------------------
# 3. 写操作 HTTP 方法限制（AST）
# ---------------------------------------------------------------------------
def _decorator_names(func):
    names = []
    for dec in func.decorator_list:
        if isinstance(dec, ast.Name):
            names.append(dec.id)
        elif isinstance(dec, ast.Call) and isinstance(dec.func, ast.Name):
            names.append(dec.func.id)
    return names


def _reads_request_post(func):
    for node in ast.walk(func):
        if isinstance(node, ast.Attribute) and node.attr == "POST":
            return True
    return False


def _has_post_guard(func):
    """是否存在 request.method == 'POST' 形式的 GET/POST 混合守卫。"""
    for node in ast.walk(func):
        if isinstance(node, ast.Compare) and isinstance(node.left, ast.Attribute) \
                and node.left.attr == "method":
            for comp in node.comparators:
                if isinstance(comp, ast.Constant) and comp.value == "POST":
                    return True
    return False


def check_method_guard():
    missing = []
    for py in iter_py_files(APP_DIR):
        if not py.name.startswith("views"):
            continue
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.FunctionDef):
                continue
            decs = _decorator_names(node)
            if "require_POST" in decs:
                continue
            # C1：直接读 request.POST 且没有 method 守卫的纯写视图
            if _reads_request_post(node) and not _has_post_guard(node):
                missing.append(f"{py.name}:{node.name}（读取 request.POST 但未加 @require_POST）")
            # C2：显式登记的无参状态变更端点
            if node.name in STATE_CHANGE_VIEWS:
                missing.append(f"{py.name}:{node.name}（状态变更端点未加 @require_POST）")
    if missing:
        for m in missing:
            add("FAIL", "方法限制", m)
    else:
        add("PASS", "方法限制", "所有状态变更视图均已限制为 POST（GET 无法触发写操作）")


# ---------------------------------------------------------------------------
# 4. 生产配置
# ---------------------------------------------------------------------------
def check_prod_settings():
    prod = CAMPUS_DIR / "settings_prod.py"
    if not prod.exists():
        add("FAIL", "生产配置", "缺少 campus/settings_prod.py")
        return
    text = prod.read_text(encoding="utf-8")

    if re.search(r"^DEBUG\s*=\s*False", text, re.M):
        add("PASS", "生产配置", "DEBUG=False")
    else:
        add("FAIL", "生产配置", "settings_prod.py 必须设置 DEBUG=False")

    if re.search(r"SECRET_KEY\s*=\s*os\.environ\.get", text):
        add("PASS", "生产配置", "SECRET_KEY 从环境变量/.env 读取")
    else:
        add("FAIL", "生产配置", "SECRET_KEY 必须从环境变量读取，不得硬编码")

    if re.search(r"ALLOWED_HOSTS\s*=\s*\[", text) and '"*"' not in text and "'*'" not in text:
        add("PASS", "生产配置", "ALLOWED_HOSTS 已收紧为环境变量白名单")
    else:
        add("FAIL", "生产配置", "ALLOWED_HOSTS 不得为 ['*']")

    for header in ["X_FRAME_OPTIONS", "SECURE_CONTENT_TYPE_NOSNIFF",
                   "SECURE_REFERRER_POLICY", "SESSION_COOKIE_HTTPONLY"]:
        if header in text:
            add("PASS", "安全头", f"已配置 {header}")
        else:
            add("FAIL", "安全头", f"缺少 {header}")

    if "LOGGING" in text and "RotatingFileHandler" in text:
        add("PASS", "日志", "生产日志配置（控制台 + 文件轮转）")
    else:
        add("FAIL", "日志", "缺少 LOGGING 文件轮转配置")

    if "django-insecure-" in text and "startswith(\"django-insecure-\")" not in text \
            and "startswith('django-insecure-')" not in text:
        add("FAIL", "密钥", "settings_prod.py 中出现硬编码 django-insecure- 密钥")
    else:
        add("PASS", "密钥", "未在生产配置中硬编码开发密钥")


# ---------------------------------------------------------------------------
# 5. 开发配置提示（WARN，不阻断）
# ---------------------------------------------------------------------------
def check_dev_settings_warn():
    dev = CAMPUS_DIR / "settings.py"
    if dev.exists():
        text = dev.read_text(encoding="utf-8")
        if re.search(r"^DEBUG\s*=\s*True", text, re.M):
            add("WARN", "开发配置", "campus/settings.py 为 DEBUG=True 开发配置，"
                                    "部署必须改用 campus.settings_prod")
        if "django-insecure-" in text:
            add("WARN", "开发配置", "campus/settings.py 含课程演示用固定 SECRET_KEY，"
                                    "仅限本机演示，生产用 settings_prod 注入")


def main():
    print("=" * 64)
    print("校园失物招领与二手交易平台 —— 安全自查（security_check）")
    print("=" * 64)
    check_templates_xss()
    check_raw_sql()
    check_method_guard()
    check_prod_settings()
    check_dev_settings_warn()

    fail = warn = 0
    for level, name, detail in results:
        icon = {"PASS": "✅", "WARN": "⚠️ ", "FAIL": "❌"}[level]
        print(f"{icon} [{level}] {name}" + (f" —— {detail}" if detail else ""))
        if level == "FAIL":
            fail += 1
        elif level == "WARN":
            warn += 1

    print("-" * 64)
    print(f"合计：{len(results)} 项检查，FAIL {fail}，WARN {warn}")
    if fail:
        print("存在高危问题，CI 门槛不通过，请修复后再提交。")
        sys.exit(1)
    print("安全自查通过（WARN 为开发环境提示，不阻断）。")
    sys.exit(0)


if __name__ == "__main__":
    main()
