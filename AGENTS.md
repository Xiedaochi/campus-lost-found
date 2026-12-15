# AGENTS.md —— 校园失物招领与二手交易平台 · 工程协作规范

> 本文件是 AI Agent 与开发者在本仓库工作时必须遵守的约定，对应《AI Agent 软件工程实战》
> 六阶段中的「阶段4 工程化与协作（AGENTS.md / Harness / CI）」。
> 任何代码改动都应先读本文档，并在提交前通过第 8 节的质量门槛。

---

## 1. 项目简介

面向校园场景的**失物招领 + 二手交易**一体化平台，覆盖「信息发布 → 检索 → 认领/下单 →
审核/确认 → 完成/处置 → 审计留痕」全流程，含学生前台与管理员后台。

- 技术栈：Python 3.9 + Django 4.2（MTV）+ SQLite（演示）/ MySQL 9（正式）+ 原生 HTML/CSS/JS
- 自定义用户模型：`app01.User`（`AUTH_USER_MODEL = "app01.User"`）
- 6 张核心业务表：`users / items / claims / orders / reports / operation_logs`（外加 Django 内置表）

## 2. 目录结构

```
校园失物招领与二手交易平台/
├── manage.py
├── requirements.txt
├── AGENTS.md                    # 本文件：工程协作规范
├── README.md                    # 面向使用者的运行说明
├── .gitignore / .env.example    # 忽略规则 / 生产环境变量模板
├── campus/                      # 项目配置包
│   ├── settings.py              # 基础配置（MySQL，开发演示，DEBUG=True）
│   ├── settings_test.py         # SQLite 演示配置（冒烟/测试默认）
│   ├── settings_prod.py         # 生产配置（DEBUG=False、安全头、日志、密钥走环境变量）
│   ├── urls.py / wsgi.py / asgi.py
├── app01/                       # 业务应用
│   ├── models.py                # 6 张业务表 + 状态机常量（唯一事实来源）
│   ├── views_auth.py            # 注册 / 登录 / 退出
│   ├── views_main.py            # 前台：首页/检索/详情/发布/认领/订单/举报/个人中心
│   ├── views_admin.py           # 后台：看板/信息/认领/订单/举报/用户/日志
│   ├── urls.py                  # 业务路由（name 供 {% url %} 反解）
│   ├── utils.py                 # 权限装饰器、安全跳转、上传校验、审计日志、分页
│   ├── context_processors.py    # 全局模板变量（状态字典等）
│   ├── templatetags/app_tags.py # 自定义过滤器、item_card/empty_state/pagination 标签
│   ├── admin.py / apps.py
│   ├── migrations/              # 数据库迁移
│   └── tests.py                 # 标准 TestCase（72 个用例，见第 7 节）
├── templates/                   # 前台 9 页 + admin/ 7 页 + _tags/ 3 个片段（含分页）
├── static/                      # css/style.css、js/main.js
├── media/uploads/               # 用户上传图片（.gitkeep 保留目录，内容不入库）
├── scripts/
│   ├── init_demo.py             # 幂等演示数据（账号/物品/认领/订单/举报）
│   ├── smoke.py                 # 41 项端到端冒烟（Django test client，独立测试库）
│   ├── security_check.py        # 安全自查（AST+正则，CI 门槛，纯标准库）
│   ├── check_all.ps1            # 一键门槛：check + test + smoke + security
│   └── coverage.ps1             # 可选：coverage.py 覆盖率报告（不阻断门槛）
└── 启动_演示模式.bat / 启动_MySQL模式.bat
```

## 3. 环境与常用命令

解释器统一使用项目内虚拟环境 `venv\Scripts\python.exe`（Python 3.9，已装 Django 4.2.16、
mysqlclient、Pillow）。所有命令在项目根目录执行。

```powershell
# 0) 激活/使用 venv（也可直接用 .\venv\Scripts\python.exe）
.\venv\Scripts\Activate.ps1

# 1) 系统检查
$env:DJANGO_SETTINGS_MODULE="campus.settings_test"
python manage.py check

# 2) 数据库迁移与演示数据（SQLite 演示库）
python manage.py migrate
python scripts\init_demo.py

# 3) 启动开发服务器（默认 SQLite 演示模式）
python manage.py runserver 127.0.0.1:8000

# 4) 标准单元/集成测试（独立测试库，不影响演示数据；当前 72 个用例）
python manage.py test app01 -v 2

# 5) 端到端冒烟（41 项）
python scripts\smoke.py

# 6) 安全自查
python scripts\security_check.py

# 7) 一键质量门槛（推荐提交前必跑）
powershell -ExecutionPolicy Bypass -File scripts\check_all.ps1

# 8) 可选：覆盖率报告（终端 + htmlcov/index.html，当前总覆盖率 87.9%）
powershell -ExecutionPolicy Bypass -File scripts\coverage.ps1
```

MySQL 正式模式：先启动服务 `MySQL94`（`net start MySQL94`，需管理员），
`set DJANGO_SETTINGS_MODULE=campus.settings`，再 migrate + init_demo。
生产模式：复制 `.env.example` 为 `.env` 并填密钥，`set DJANGO_SETTINGS_MODULE=campus.settings_prod`。

## 4. 账号（仅课程演示，生产必须改密）

| 角色 | 用户名 | 密码 | 说明 |
|---|---|---|---|
| 管理员 | `admin` | `admin123456` | 后台 `/admin/`（自定义后台） |
| 学生本人 | `xiedaochi` | `123456` | 谢道驰 / 24071120525 / 软件工程学院 |
| 演示用户 | `xiaoming` / `xiaohong` / `agou` | `123456` | 覆盖卖家/买家/发布者视角 |

## 5. 代码规范与分层

1. **分层职责**：`models.py` 定义表结构、状态机常量与业务约束；`views_*.py` 只做
   参数接收、校验、编排与响应；可复用逻辑放 `utils.py`；展示逻辑放模板/标签。
2. **状态机集中管理**：物品/认领/订单/举报/用户状态一律使用 `models.py` 中的
   `TextChoices` 常量（如 `ItemStatus.OPEN`），禁止在视图/模板里写裸字符串状态。
3. **ORM 优先**：所有数据库操作走 Django ORM，禁止 `.raw()` / `.execute()` 拼 SQL
   （`security_check.py` 会拦截）；列表查询用 `select_related/prefetch_related` 消除 N+1。
4. **模板安全**：Django 模板默认自动转义，**禁止** `|safe`、`mark_safe`、`autoescape off`；
   确需渲染富文本时先在后端做白名单净化。
5. **命名**：视图函数用小写蛇形；URL `name` 用动词短语（`claim_review`、`order_action`）；
   模板与静态文件见名知意；中文注释说明“为什么”，而非复述“做什么”。
6. **时间**：`USE_TZ=False`，统一本地时间（Asia/Shanghai），写入用 `timezone.now()`。
7. **不破坏既有流程**：改动前先读 `scripts/smoke.py` 与 `app01/tests.py`，改动后必须全绿。

## 6. 安全红线（与 security_check.py 对应）

- **认证授权**：密码必须 `set_password` 哈希、登录走 `authenticate`；受保护视图加
  `@login_required`，后台加 `@admin_required`；资源操作必须校验归属（owner/buyer/seller/admin）。
- **HTTP 方法**：**所有写操作（增/删/改/状态流转/退出）必须加 `@require_POST`**，
  模板对应表单必须带 `{% csrf_token %}`；GET 不得触发任何状态变更。
- **开放重定向**：跳转外部地址前必须经 `utils.safe_redirect()`（基于
  `url_has_allowed_host_and_scheme` 同源校验），禁止直接 `redirect(request.GET['next'])`。
- **文件上传**：统一走 `utils.validate_image_upload()`——扩展名白名单
  （jpg/jpeg/png/gif/webp）、≤8MB、Pillow `verify()` 校验真实图片内容；禁止保存任意文件。
- **注入防护**：只用 ORM；模板自动转义；后台回跳参数走白名单 + `urlencode`。
- **封禁一致性**：封禁同时置 `status=banned` 与 `is_active=False`（认证层 + 业务层双重失效），
  登录视图对“密码正确但被封禁”给出明确提示；`login_required` 每次请求检查封禁并踢下线。
- **审计留痕**：发布、认领审核、订单、举报处理、封禁、下架等关键动作写 `OperationLog`。
- **密钥与配置**：开发配置 `settings.py` 的固定密钥仅限本机演示；生产必须用
  `settings_prod.py` 从环境变量/`.env` 注入 `DJANGO_SECRET_KEY`，`DEBUG=False`、
  `ALLOWED_HOSTS` 白名单、安全响应头与日志齐备；`.env` 不得提交。
- **上传/请求体积**：全局 `DATA_UPLOAD_MAX_MEMORY_SIZE` / `FILE_UPLOAD_MAX_MEMORY_SIZE` 8MB。

## 7. 测试规范（阶段5 TDD / 阶段6 验收）

- 两套测试互补，**都必须通过**：
  - `app01/tests.py`：标准 `TestCase`（当前 72 个、11 个测试类），覆盖正常、异常、边界、越权、安全、跨模块闭环、分页；
  - `scripts/smoke.py`：端到端主流程冒烟（41 项），用独立测试库，不污染演示数据。
- **新增功能必须同时补 TestCase**，至少覆盖：正常路径、非法输入/边界、权限/越权、
  状态机非法流转、跨模块联动（如认领完成→物品 claimed、订单完成→商品 sold）。
- 修复缺陷时，先在 `tests.py` 写一个能复现该缺陷的失败用例（RED），再修复（GREEN），
  最后重构（REFACTOR），并在提交信息中关联。
- 测试不得依赖外部网络或 MySQL；默认走 `campus.settings_test`（SQLite 内存/测试库）。

## 8. 提交前质量门槛（CI 等价检查）

提交前在项目根执行：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check_all.ps1
```

它依次运行 `manage.py check` → `manage.py test app01` → `smoke.py` → `security_check.py`，
任一失败即中断。也可分别运行以定位问题。
覆盖率为可选独立步骤：`scripts/coverage.ps1`（coverage.py，当前总覆盖率 87.9%，报告输出到 `htmlcov/`），不纳入 `check_all.ps1` 的阻断条件。

## 9. Git 提交规范（阶段5 可追溯）

- 仓库已 `git init`（分支 `main`），`.gitignore` 排除 `venv/`、`*.sqlite3`、`__pycache__/`、
  `media/uploads/*`、`.env`、`logs/`、`static_collected/`、`.coverage`、`htmlcov/`、`coverage.xml`。
- 采用 Conventional Commits，**一个功能/一次修复一次提交**，便于回溯与答辩演示：
  - `feat:` 新功能（如 `feat: 补齐发布者认领审核 UI 闭环`）
  - `fix:` 缺陷修复（如 `fix: 检索非法日期参数导致 500`）
  - `security:` 安全加固（如 `security: 写操作限制 POST 并修复开放重定向`）
  - `test:` 测试（如 `test: 新增 72 个 TestCase 覆盖状态机、越权与分页`）
  - `docs:` 文档（如 `docs: 新增 AGENTS.md 与代码整改报告`）
  - `chore:` 工程化（如 `chore: 新增 CI 门槛脚本与生产配置`）
- 提交信息用中文简述“做了什么、为什么”，必要时在正文列出对应 PDF 阶段/条款。
- 不要提交 `venv/`、数据库文件、`.env`、`__pycache__`、`logs/`。

## 10. 发布、备份与回滚（阶段6）

**首次生产部署**
1. 准备 MySQL 库 `campus_lost_found`（utf8mb4），复制 `.env.example` 为 `.env` 并填密钥/主机；
2. `set DJANGO_SETTINGS_MODULE=campus.settings_prod`；
3. `python manage.py migrate` → `python manage.py collectstatic --noinput`；
4. 用 waitress/gunicorn 启动 WSGI，Nginx 反向代理并托管 `static/`、`media/`；
5. 初始化演示数据可选：`python scripts\init_demo.py`（生产环境谨慎，会清空业务表）。

**数据备份**
- MySQL：`mysqldump -u root -p campus_lost_found > backup_YYYYMMDD.sql`（建议每日）；
- SQLite：直接复制 `test_db.sqlite3`（演示库）。

**回滚**
1. 代码回滚：`git log --oneline` 找到上一稳定提交，`git checkout <commit>`（或 `git revert`）；
2. 数据库回滚：用备份 SQL 恢复，或 `python manage.py migrate <app> <迁移名>` 回退迁移；
3. 静态资源：重新 `collectstatic`；
4. 回滚后必须重跑 `check_all.ps1` 与关键页面 HTTP 验证。

## 11. 给 AI Agent 的工作约定

- 小步改动、每步可验证：改完一个模块立即跑相关测试，不要一次性大改后再调试。
- 不破坏既有 41 项冒烟与 72 个 TestCase；若需调整断言，必须说明原因并保证覆盖意图不丢失。
- 涉及模板改动后，用 `manage.py test` 或真实 `runserver` 渲染验证（Django 模板语法错误
  只有渲染时才暴露）。
- 新增写接口时，同步完成：路由、`@require_POST`、模板 CSRF 表单、`utils` 校验、
  `tests.py` 用例、`security_check.py` 清单（如为无参状态变更端点）。
- 完成后更新 `docs/代码整改报告.md` 或 README，说明改动、验证结果与遗留项。
