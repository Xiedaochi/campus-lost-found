# 校园失物招领与二手交易平台（Django 版）

> 《软件开发框架》课程项目 · 学号 24071120525 · 谢道驰
>
> 把校园里“找一找”和“卖一卖”两条链路收进同一个系统：**发布要登记、检索能筛选、认领要审批、交易要留痕、违规能举报、数据可复盘**。
>
> 技术栈：**Python 3.9 + Django 4.2 + SQLite/MySQL 双数据库 + 原生 HTML/CSS + Django 模板**。

---

## 一、环境配置（本机已配好，2026-12-13 验证通过）

| 组件 | 版本 / 路径 | 说明 |
| --- | --- | --- |
| Python | **3.9.1**（`C:\Users\23828\AppData\Local\Programs\Python\Python39`） | 课程统一版本；`py -3.9` 可调用 |
| 项目虚拟环境 | **`venv\`**（项目根目录内，37MB） | 独立环境，已装 Django 4.2.16 / mysqlclient 2.2.4 / Pillow 10.4.0，与智慧停车项目一致 |
| MySQL | **9.4.0**，服务名 **`MySQL94`**，`D:\MYSQL\bin\mysqld.exe` | 127.0.0.1:3306，root / 123456；`D:\MYSQL\bin` 已加入用户 PATH |
| 数据库 | **`campus_lost_found`**（utf8mb4 / utf8mb4_unicode_ci） | 已建库、已迁移、已灌演示数据 |
| SQLite | `test_db.sqlite3` | 演示模式自动建库，已灌干净演示数据 |

> 三个启动入口（`启动_演示模式.bat`、`启动_MySQL模式.bat`、`启动.ps1`）都**只用项目内 `venv\Scripts\python.exe` 的绝对路径**，不读取 PATH 上的 `python`；若 venv 被删，脚本会自动用 `py -3.9 -m venv venv` 重建并 `pip install -r requirements.txt`，无需手动配环境。

> **注意**：本机 PATH 上的 `python` 是系统 Python 3.13/3.11，**没有装 Django**。直接在项目里敲 `python manage.py runserver` 会报 `ModuleNotFoundError: No module named 'django'`。解决办法见「二、快速开始 → 启动常见问题」。

**换电脑 / 重装后的环境准备（备查）：**

```powershell
# 1) 安装 Python 3.9（勾选 Add to PATH），并安装 MySQL 9.x（服务名 MySQL94，root 密码 123456）
# 2) 启动 MySQL 服务（管理员 PowerShell）
net start MySQL94
# 3) 建库
D:\MYSQL\bin\mysql.exe -uroot -p123456 -e "CREATE DATABASE IF NOT EXISTS campus_lost_found DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
# 4) 建虚拟环境并装依赖（在项目根目录）
py -3.9 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

---

## 二、快速开始（两种模式）

### 方式 0：PowerShell 一键启动（推荐命令行用户）

```powershell
cd D:\软件开发框架\校园失物招领与二手交易平台
.\启动.ps1              # 演示模式（SQLite）
.\启动.ps1 -Mode mysql  # 正式模式（MySQL）
```

脚本会自动：选 venv 解释器 → 依赖自检 → 8000 端口占用检查 → 迁移 → 灌演示数据 → 起服务并延迟 4 秒打开浏览器。`Ctrl+C` 停止服务。

### 方式 A：演示模式（SQLite，免启动 MySQL，推荐课堂演示/答辩）

**直接双击项目根目录的 `启动_演示模式.bat`** 即可。脚本会自动：检查/创建 venv → 安装依赖 → 迁移建表 → 灌入演示数据 → 启动服务并打开浏览器。

或命令行（使用项目 venv）：

```powershell
cd D:\软件开发框架\校园失物招领与二手交易平台
$env:DJANGO_SETTINGS_MODULE="campus.settings_test"
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe scripts\init_demo.py
.\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

打开 http://127.0.0.1:8000/

### 方式 B：正式模式（MySQL，对齐课程 MySQL 实验）

**双击 `启动_MySQL模式.bat`**（脚本会先检测 MySQL 连接，再迁移、灌数据、启动）。或命令行：

```powershell
cd D:\软件开发框架\校园失物招领与二手交易平台
$env:DJANGO_SETTINGS_MODULE="campus.settings"
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe scripts\init_demo.py
.\venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

> 数据库账号密码在 `campus/settings.py` 的 `DATABASES` 中，也可用环境变量 `DB_NAME/DB_USER/DB_PASSWORD/DB_HOST/DB_PORT` 覆盖。
> 若提示无法连接 MySQL：先以管理员身份运行 `net start MySQL94`，并确认已建 `campus_lost_found` 库。

### 启动常见问题

| 现象 | 原因 | 解决 |
| --- | --- | --- |
| `ModuleNotFoundError: No module named 'django'` | 用了 PATH 上的系统 `python`（3.13/3.11），不是项目 venv | 改用 `.\venv\Scripts\python.exe manage.py runserver`，或先激活：`.\venv\Scripts\Activate.ps1`（提示符出现 `(venv)` 才对） |
| 浏览器打开显示"无法访问此网站" | 服务进程没起，或黑窗口被关掉 | 重新运行启动脚本，保持窗口开启；看到 `Starting development server at http://127.0.0.1:8000/` 再访问 |
| `That port is already in use` / 启动脚本询问是否结束进程 | 8000 端口被上次的 runserver 占用 | 启动脚本回答 `Y`；或手动 `Get-NetTCPConnection -LocalPort 8000 \| ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }` |
| `Activate.ps1` 无法加载，禁止运行脚本 | PowerShell 执行策略限制 | `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` 后重试 |

### 演示账号

| 角色 | 用户名 | 密码 |
| --- | --- | --- |
| 管理员 | `admin` | `admin123456` |
| 学生（本人） | `xiedaochi` | `123456` |
| 演示用户 | `xiaoming` / `xiaohong` / `agou` | `123456` |

也可在登录页自行注册。

### 一键自测（41 项端到端）

```powershell
# SQLite 演示库测试（默认）
$env:DJANGO_SETTINGS_MODULE="campus.settings_test"
.\venv\Scripts\python.exe scripts\smoke.py

# MySQL 正式库测试（会自动创建/使用测试库 test_campus_lost_found）
$env:DJANGO_SETTINGS_MODULE="campus.settings"
.\venv\Scripts\python.exe scripts\smoke.py
```

使用 Django 测试客户端走通 **41 项**核心流程（页面渲染、登录、发布、认领审核、订单流转、举报、封禁、权限拦截），使用独立测试库，不影响演示数据。**两种数据库模式均已实测 41/41 通过。**

**完整质量门槛（推荐提交前运行）**：

```powershell
$env:DJANGO_SETTINGS_MODULE="campus.settings_test"
.\venv\Scripts\python.exe manage.py test app01 -v 1
.\venv\Scripts\python.exe scripts\security_check.py
powershell -ExecutionPolicy Bypass -File scripts\check_all.ps1
powershell -ExecutionPolicy Bypass -File scripts\coverage.ps1
```

> 标准 TestCase 共 **72 个**（11 个测试类，含分页 6 例）；端到端冒烟 **41 项**；安全自查 **14 项**；coverage.py 总覆盖率 **87.9%**（HTML 报告见 `htmlcov/index.html`）。

---

## 三、功能清单（对应项目任务书）

### 1. 信息可检索
- 三类信息统一发布：**寻物启事 / 招领启事 / 二手交易**
- 多条件组合筛选：类型、分类、关键词（标题/描述/地点）、地点、价格区间、发布时间区间、排序（最新/最热/价格）
- 首页搜索框、列表筛选栏、分类快捷入口

### 2. 流转可追踪（状态机 + 操作日志）
- **认领链路**：`待审核 pending → 已通过·待交接 approved → 已完成认领 completed`；可 `驳回 rejected`
- **交易链路**：`待卖家确认 pending → 已付款·待交货 paid → 交易完成 done`；可 `取消 cancelled`
- 每次状态变更写入 `OperationLog`（操作人、动作、对象、详情、IP、时间），后台可查
- 详情页展示认领申请时间线；个人中心分“我发布的 / 我的认领 / 我的订单”

### 3. 违规可处置
- 物品详情页可**举报**（虚假信息 / 违规物品 / 欺诈 / 骚扰 / 其他 + 详细说明）
- 后台举报处理：核实并处理（可勾选**同时下架物品**、**同时封禁用户**）或驳回
- 信息管理：管理员可强制下架并填写原因
- 用户管理：搜索、封禁 / 解封；被封禁账号无法登录
- 普通用户访问 `/admin/` 被 `admin_required` 装饰器拦截

### 4. 数据可复盘（管理看板）
- 8 项指标卡：信息总数、在架数、待审核认领、待处理举报、成功认领、完成交易、注册用户、封禁用户
- 近 7 天发布趋势柱状图（纯 CSS，无第三方图表库）
- 信息类型分布环形图（conic-gradient，后端预计算百分比）、分类分布
- **认领成功率** = 已完成认领 / 已审结认领

### 5. 列表分页与工程质量

- 前台列表每页 9 条、个人中心每个标签每页 10 条、后台表格每页 15 条、审计日志每页 20 条；翻页保留筛选与标签参数，非法 / 越界页码自动兜底。
- 72 个标准 TestCase、41 项端到端冒烟、14 项安全自查，`check_all.ps1` 一键门槛；coverage.py 总覆盖率 87.9%。

---

## 四、目录结构（Django 标准分层）

```
校园失物招领与二手交易平台/
├── manage.py                     # Django 管理入口（默认 campus.settings = MySQL）
├── requirements.txt
├── README.md
├── 启动_演示模式.bat              # SQLite 一键启动（自动 migrate + 灌数据）
├── 启动_MySQL模式.bat             # MySQL 正式启动
├── test_db.sqlite3               # SQLite 演示库（运行后生成）
├── campus/                       # 项目配置包（相当于 mysite/smartparking）
│   ├── settings.py               # 正式配置：MySQL、模板、静态、媒体、自定义用户
│   ├── settings_test.py          # 演示配置：SQLite（仅替换 DATABASES）
│   ├── urls.py                   # 根路由（含 media 开发服务）
│   ├── wsgi.py / asgi.py
├── app01/                        # 业务应用（对应课程 app01 惯例）
│   ├── models.py                 # 6 张业务表 + 状态机常量（User/Item/Claim/Order/Report/OperationLog）
│   ├── views_auth.py             # 注册/登录/退出
│   ├── views_main.py             # 前台：首页/检索/发布/详情/认领/订单/举报/个人中心
│   ├── views_admin.py            # 后台：看板/信息/认领/订单/举报/用户/日志
│   ├── urls.py                   # 全部业务路由
│   ├── admin.py                  # Django 自带 admin 注册（可选原生后台）
│   ├── apps.py
│   ├── context_processors.py      # 全局模板变量（状态字典、分类等）
│   ├── utils.py                  # 操作日志、权限装饰器、安全跳转、上传校验、分页
│   ├── templatetags/app_tags.py # get_item 过滤器、item_card/empty_state/pagination 标签
│   ├── migrations/               # 数据库迁移文件
│   └── management/commands/     # 预留自定义命令
├── templates/                    # 根模板目录（settings DIRS 指向这里）
│   ├── base.html                 # 前台布局
│   ├── index/items/item_detail/publish/login/register/me/error.html
│   ├── _tags/                    # inclusion 片段（物品卡片、空状态、分页导航）
│   └── admin/                   # 后台布局 + 7 个管理页
├── static/css/style.css          # 全套样式（响应式）
├── static/js/main.js
├── media/uploads/                # 物品图片上传目录（按年月分目录）
└── scripts/
    ├── init_demo.py              # 幂等演示数据（含谢道驰账号）
    ├── smoke.py                  # 41 项端到端冒烟测试
    ├── security_check.py         # 14 项安全自查（AST+正则）
    ├── check_all.ps1             # 一键质量门槛（check+test+smoke+security）
    └── coverage.ps1              # 可选：覆盖率报告（87.9%，输出 htmlcov/）
```

---

## 五、数据库设计（6 张业务表，另含 Django 内置表）

| 表（db_table） | 模型 | 作用 | 关键字段 |
| --- | --- | --- | --- |
| `users` | User（扩展 AbstractUser） | 用户/管理员 | username、password、nickname、phone、college、role、status |
| `items` | Item | 三类信息主表 | owner(FK)、type、title、category、description、location、event_time、price、image、status、view_count |
| `claims` | Claim | 认领申请 | item(FK)、applicant(FK)、contact、proof、status、reviewer、review_note、各节点时间 |
| `orders` | Order | 二手订单 | item(FK)、buyer/seller(FK)、price、contact、status、paid/done/cancelled_at |
| `reports` | Report | 举报 | reporter、item、target_user、reason、detail、status、handler、handle_note |
| `operation_logs` | OperationLog | 操作日志 | user、action、target_type、target_id、detail、ip、created_at |

> 外键均使用 `on_delete` 策略；`USE_TZ=False` 全程本地时间，避免时差。

### 状态机

- 物品：寻物/招领 `open → claimed`（或 `removed`）；二手 `on_sale → sold`（或 `removed`）
- 认领：`pending → approved → completed`；`pending → rejected`
- 订单：`pending → paid → done`；`pending/paid → cancelled`
- 举报：`pending → resolved / rejected`

---

## 六、主要路由

### 前台
| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/` | 首页 | 公开 |
| GET | `/items/` | 多条件检索 | 公开 |
| GET | `/items/<id>/` | 详情 | 公开 |
| GET/POST | `/publish/` | 发布（含图片） | 登录 |
| POST | `/items/<id>/claim/` | 提交认领 | 登录 |
| POST | `/claims/<id>/review/` | 审核认领 | 发布者/管理员 |
| POST | `/claims/<id>/complete/` | 确认交接完成 | 发布者/管理员 |
| POST | `/items/<id>/order/` | 下单 | 登录 |
| POST | `/orders/<id>/<action>/` | confirm/pay/done/cancel | 买卖双方 |
| POST | `/items/<id>/report/` | 举报 | 登录 |
| GET | `/me/?tab=items/claims/orders` | 个人中心 | 登录 |
| POST | `/items/<id>/remove/` | 下架 | 发布者/管理员 |
| GET/POST | `/login/` `/register/` `/logout/` | 认证 | 公开 |

### 后台（前缀 `/admin/`，仅管理员）
`/admin/` 看板 · `/admin/items/` 信息 · `/admin/claims/` 认领 · `/admin/orders/` 交易 · `/admin/reports/` 举报 · `/admin/users/` 用户 · `/admin/logs/` 日志

> 另有 Django 自带后台 `/django-admin/`（可直接管理各表）。

---

## 七、答辩演示流程（建议按此走一遍）

1. **发布**：`xiedaochi / 123456` 登录 → 发布一条寻物启事，填地点、时间、悬赏。
2. **检索**：退出后在首页/列表用类型、分类、价格、关键词组合筛选。
3. **认领审批**：换 `xiaohong` 对招领信息提交带“物品特征凭证”的认领；再用发布者账号在“个人中心 → 我的认领”审核通过并确认完成，物品变“已认领”。
4. **二手交易**：买家下单 → 卖家确认 → 买家标记付款 → 双方确认完成，商品变“已售出”，状态全程留痕。
5. **举报处置**：对可疑物品举报 → `admin/admin123456` 进后台 → 举报处理中核实，可联动下架/封禁。
6. **数据复盘**：看板看发布趋势、类型占比、认领成功率；操作日志看全部关键动作。

---

## 八、安全与实现说明

- 密码使用 Django 自带 PBKDF2 哈希（`make_password`/`check_password`），不明文存储。
- 所有写操作经 `@login_required` / `@admin_required` 与资源归属校验，越权返回 403/重定向。
- 表单使用 Django CSRF 防护；ORM 参数化查询防注入；模板自动转义防 XSS。
- 上传图片校验扩展名、`ImageField` 落盘到 `media/uploads/年月/`，单文件限 8MB。
- 后端二次校验标题/描述长度、价格非负、状态机前置状态，不仅依赖前端。
- 本项目为课程设计/演示用途，`SECRET_KEY` 为开发固定值，生产部署请替换并改用 gunicorn/waitress 与正式数据库。

---

## 九、可扩展方向（后续迭代；列表分页与覆盖率已于 2026-12-15 落地）

- 站内消息/邮件通知（认领审核、订单状态变更）
- 多图上传、收藏、认领取件码/交接二维码
- 交易评价与信用分、违规累计处罚
- 前后端分离（Django REST Framework + Vue/React）
- 接入 Redis 缓存、Celery 异步任务
