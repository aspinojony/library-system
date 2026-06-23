# 图书与座位管理系统



基于 PyQt5 的桌面端图书馆综合管理系统。整合**图书借阅** + **阅览室座位预约** + **信用积分黑名单**三大业务，配套后台违约自动检测与处理。

> 面向求职展示：这是一个包含 **MySQL 数据建模、Redis 分布式锁、后台定时任务、角色权限、复杂业务状态机** 的完整课程/工程实践项目，不只是简单 GUI Demo。

## 运行截图

> 本地真实启动 PyQt5 客户端后截取。当前仓库保留登录窗口截图；主界面建议后续手动登录确认后继续补充。

<p align="center">
  <img src="docs/images/login-window-cropped.png" alt="登录窗口" width="420" />
</p>

## 项目亮点

- **业务闭环完整**：覆盖注册登录、图书管理、借还续借、阅览室预约、信用积分、黑名单、消息公告、管理员运营看板。
- **后端能力明确**：使用 MySQL 8 进行多表结构化存储，围绕借阅记录、座位预约、信用分、公告消息等业务设计数据模型。
- **并发与一致性处理**：座位预约引入 Redis 分布式锁；无 Redis 时降级到进程内锁，保证单机环境下可运行。
- **后台任务调度**：使用 APScheduler 定时检测逾期、未签到、暂离超时等违约场景，并自动扣分/拉黑/解封。
- **工程可运行性**：提供 Docker Compose、`.env.example`、初始化脚本、Windows 启动说明和使用手册，便于复现和演示。

> 文档导航：项目说明（本文档） · [使用手册](USAGE.md) · [Windows 启动指南](README.windows.md) · [English](README.en.md)

---

## 功能一览

| 模块 | 主要能力 |
|------|---------|
| 用户系统 | 注册 / 登录（MD5）/ 角色区分（管理员、普通用户）/ 黑名单登录拦截 |
| 图书管理 | 增删改查、按书名/作者/出版社即时搜索、卡片网格 + 表格双视图 |
| 借阅流程 | 借书 → 续借 → 还书；自动维护库存与逾期标记 |
| 座位预约 | 可视化阅览室布局，8 状态预约机：预约 / 签到 / 暂离 / 销假 / 签退 / 取消 / 三种违约 |
| 阅览室运营 | 管理员可增改删阅览室、自动初始化座位、开闭维护状态 |
| 信用体系 | 100 初始分；违约扣分（未签到 10 / 暂离超时 5 / 超期 8）；< 60 分自动入黑名单 7 天，到期自动解封 |
| 消息与公告 | 用户向管理员发反馈，管理员回复；管理员发布公告，首页展示 |
| 管理员后台 | 独立运营总览：KPI 卡 + 待办事项 + 近 7 天借阅趋势 + 热门图书 Top 5 + 公告管理 |

---

## 技术栈

- **Python 3.9 ~ 3.14**（实测 3.10 / 3.14 均可）
- **PyQt5 5.15.x**（UI 框架）
- **MySQL 8.0**（主存储，utf8mb4）
- **Redis**（可选，分布式锁；不装会自动降级到进程内锁）
- **APScheduler 3.10.x**（后台定时任务，缺失时降级到 `threading.Timer`）

依赖列表见 [`requirements.txt`](requirements.txt)。

---

## 快速开始

> **推荐路径**：Docker 跑 MySQL + Redis，主机跑 PyQt5 GUI。新电脑 clone 完成后约 5 分钟跑起来。

### 路径 A：Docker Compose（推荐）

适用：本机有 Docker Desktop。

```bash
git clone https://github.com/aspinojony/library-system.git
cd library-system

cp .env.example .env             # 1. 复制配置模板（默认值通常够用，要改密码就改 .env）
docker compose up -d             # 2. 启动 MySQL + Redis 容器

python -m venv venv              # 3. 建 Python 虚拟环境
source venv/bin/activate         #    Windows: venv\Scripts\activate
pip install -r requirements.txt  # 4. 装 Python 依赖

python generate_data.py          # 5. 建表 + 示例数据（提示时输入 1）
python main.py                   # 6. 启动 GUI
```

容器日常管理：

```bash
docker compose logs -f mysql     # 看 MySQL 日志
docker compose down              # 停止（数据保留在 volume）
docker compose down -v           # 停止并清空所有数据
```

### 路径 B：本机直接装 MySQL（无 Docker 环境）

适用：不想装 Docker、或部署到生产服务器。

#### 1. 安装 Python 依赖

```bash
python -m venv venv
source venv/bin/activate      # macOS / Linux
# venv\Scripts\activate       # Windows
pip install -r requirements.txt
```

> **Python 3.13/3.14 注意**：`requirements.txt` 把 `PyQt5-sip` 钉在了 12.13.0，但该版本没有 cp313/cp314 wheel。在 3.13+ 上请改用：
> ```bash
> pip install PyQt5==5.15.10 PyMySQL==1.1.1 requests==2.32.3 beautifulsoup4==4.12.3 redis==5.0.7 APScheduler==3.10.4 python-dateutil==2.9.0.post0 python-dotenv==1.0.1
> ```
> （让 pip 自动选 PyQt5-sip 12.18.0 这个有 cp314 wheel 的版本）

#### 2. 准备 MySQL

启动本机 MySQL，默认配置：

| 项 | 值 |
|---|---|
| host | 127.0.0.1 |
| port | 3306 |
| user | root |
| password | 123456 |

密码不一致请复制 `.env.example` 为 `.env`，修改其中的 `MYSQL_ROOT_PASSWORD`。代码会自动读 `.env`，不用改源文件。

#### 3. 初始化数据库

```bash
python generate_data.py
# 提示「是否插入示例数据」时输入 1 回车
```

会自动建 `book` 库、12 张表，并写入：

- 管理员账号 `admin / admin123`
- 普通用户 `zhangsan / 123456`、`lisi / 123456`
- 2 间阅览室共 64 个座位
- 20 本示例图书 + 20 条豆瓣推荐占位数据

#### 4. （可选）启动 Redis

```bash
redis-server
```

不启动也能跑，预约座位会用进程内锁，单进程下仍并发安全。

#### 5. 启动主程序

```bash
python main.py
```

用上面的账号登录即可。

> 一键自检脚本：[`setup_check.py`](setup_check.py) 会按顺序检查 Python 版本、依赖、MySQL、表完整性，并能自动初始化数据库。

---

## 配置说明

所有连接参数走环境变量（也支持 `.env` 文件，被 [`python-dotenv`](https://github.com/theskumar/python-dotenv) 自动加载）。优先级：

```
实际环境变量  >  .env 文件  >  代码里的默认值
```

`.env.example` 列出了所有可配项，主要包括：

| 变量 | 默认 | 说明 |
|---|---|---|
| `MYSQL_HOST` | `127.0.0.1` | MySQL 主机 |
| `MYSQL_PORT` | `3306` | MySQL 端口 |
| `MYSQL_USER` | `root` | MySQL 用户名 |
| `MYSQL_ROOT_PASSWORD` | `123456` | MySQL 密码 |
| `MYSQL_DATABASE` | `book` | 数据库名 |
| `REDIS_HOST` | `127.0.0.1` | Redis 主机 |
| `REDIS_PORT` | `6379` | Redis 端口 |
| `REDIS_DB` | `0` | Redis db index |
| `LOG_LEVEL` | `INFO` | 日志级别（`DEBUG` / `INFO` / `WARNING`） |

`.env` 已在 `.gitignore` 中，不会被提交。

---

## 目录结构

```
library-master/
├── main.py                  # 主入口
├── generate_data.py         # 建库建表 + 示例数据
├── seed_books.py            # 单独补图书种子（幂等）
├── setup_check.py           # 环境自检 / 一键修复
├── frozen_dir.py            # 资源路径解析（兼容 PyInstaller 打包）
├── requirements.txt
│
├── res/
│   ├── img/                 # 图标、占位图
│   └── style/
│       ├── style.qss        # 全局 QSS 样式（冷淡生产力风）
│       └── img/             # qss 引用的小图标
│
├── ui/                      # Qt Designer 生成的界面文件（不要手改）
│   ├── *.ui                 # Designer 源文件
│   └── *.py                 # pyuic5 生成的 Python 文件
│
├── view/                    # 业务窗口（继承 ui/ 并接上业务逻辑）
│   ├── login_window.py
│   ├── main_window.py       # 主窗口（角色化导航 + Header）
│   ├── home_window.py       # 普通用户首页（个人 dashboard + 推荐 + 公告）
│   ├── admin_dashboard.py   # 管理员运营总览（KPI / 待办 / 趋势 / Top5 / 公告）
│   ├── book_manage_window.py# 图书管理（卡片网格 + 表格双视图）
│   ├── borrow_info_window.py
│   ├── reservation_window.py
│   ├── seat_layout_window.py
│   ├── credit_window.py
│   ├── blacklist_window.py
│   └── …
│
├── util/                    # 工具与服务层
│   ├── dbutil.py            # MySQL 封装 + SQL 注入防护
│   ├── common_util.py       # 路径、MD5、UUID、消息框等
│   ├── ui_helpers.py        # StatCard / StatusBadge / BookCard / SearchBox 等组件
│   ├── lock_util.py         # 分布式锁（Redis 优先，失败降级 threading）
│   ├── state_machine.py     # 座位 / 预约状态机定义
│   ├── reservation_service.py # 预约相关业务逻辑
│   ├── credit_service.py    # 信用扣分 / 黑名单管理
│   ├── scheduler_service.py # 后台定时任务（每 60s 扫描违约）
│   └── crawl_util.py        # 豆瓣图书爬虫（可选）
│
├── README.md                # 你正在看的这份
├── USAGE.md                 # 使用手册（用户 + 管理员）
└── README.windows.md        # Windows 详细启动指南
```

---

## 数据库设计（12 张表）

| 表 | 说明 |
|---|---|
| `user` | 用户（id / username / password / role / credit_score / blacklist_until） |
| `book` | 图书（id / book_name / author / publish_company / store_number / borrow_number） |
| `borrow_info` | 借阅记录（borrow_user / book_id / borrow_time / return_time / return_flag） |
| `message` | 用户给管理员的反馈（sender / receiver / send_content / reply_content / is_replied） |
| `annoucement` | 管理员公告（title / content / time） |
| `douban_book` | 首页推荐占位数据 |
| `reading_room` | 阅览室（name / location / row × col / open_time / close_time / status） |
| `seat` | 座位（room_id / seat_no / row_idx / col_idx / status / version） |
| `reservation` | 预约（user / seat_id / start_time / end_time / 状态 0~7） |
| `violation` | 违约流水（user / reservation_id / type / deduct_score） |
| `credit_log` | 信用变更流水（user / change_score / reason / after_score） |
| `blacklist` | 黑名单（user / reason / start_time / end_time / status） |

字符集：`utf8mb4`，引擎：`InnoDB`。

---

## 关键状态机

### 预约状态（8 个）

```
PENDING(0) ──签到──> ACTIVE(1) ──暂离──> ON_LEAVE(2)
   │                  │                    │
   │                  ├──签退──> COMPLETED(3)
   │                  └──超期──> OVERDUE(7) ⚠️ 违约
   │                  
   ├──取消──> CANCELLED(4)
   └──未签到──> NO_SHOW(5) ⚠️ 违约
   
ON_LEAVE ──销假──> ACTIVE
ON_LEAVE ──超时──> LEAVE_TIMEOUT(6) ⚠️ 违约
```

完整定义见 [`util/state_machine.py`](util/state_machine.py)。

### 信用扣分模型

| 违约类型 | 扣分 |
|---|---|
| 超时未签到 | 10 |
| 暂离超时 | 5 |
| 超期未签退 | 8 |
| 其他 | 3 |

信用分 < 60 自动加入黑名单 7 天，到期自动解封并恢复到 60 分。

---

## 并发与安全

- **SQL 参数化**：全 `%s` 占位符，表名 / 列名走白名单校验（`util/dbutil.py:41-49`），杜绝 SQL 注入
- **分布式锁**：座位预约用 Redis `SETNX + EX`；释放走 Lua 脚本避免误删（`util/lock_util.py`）；Redis 不可用时降级到 `threading.Lock`
- **乐观锁**：`seat.version` CAS 更新（`util/dbutil.py:239`），保证跨进程下不会超卖
- **密码 MD5**：登录密文存储（注：MD5 已不是安全实践，仅用于课程项目演示，生产建议 bcrypt/argon2）

---

## 后台调度

`util/scheduler_service.py` 每 60s 执行一次：

1. `handle_no_show()` — 开始时间过 15 分钟未签到 → 标记 `NO_SHOW`，扣 10 分
2. `handle_leave_timeout()` — 暂离超过 30 分钟 → 标记 `LEAVE_TIMEOUT`，扣 5 分
3. `handle_overdue()` — 结束时间过 30 分钟未签退 → 标记 `OVERDUE`，扣 8 分
4. `auto_release_expired_blacklist()` — 满 7 天的黑名单 → 自动解封，恢复 60 分

APScheduler 不可用时降级到 `threading.Timer` 兜底（`scheduler_service.py:59-72`）。

可配置参数集中在 [`util/state_machine.py`](util/state_machine.py) 的 `Config` 类。

---

## 开发约定

- **`ui/*.py` 不要手改** —— 这些是 `pyuic5` 从 `.ui` 文件自动生成的，下次重新生成会丢。所有 UI 行为补充都写在 `view/` 对应文件里。
- **视图层禁止跨层访问** —— 业务逻辑放 `util/*_service.py`；`view/` 只负责事件 → 服务调用 → 信号回 UI。
- **新增控件优先用 `util/ui_helpers.py`** —— 已经有 StatCard / StatusBadge / BookCard / SearchBox / EmptyState 等，避免重复造轮子。

---

## 常见问题

详见 [README.windows.md](README.windows.md) 的「常见问题」章节。

---

## License

MIT
