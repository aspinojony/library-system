# Windows 启动指南

## 1. 准备环境

- **Python**：建议 3.9 / 3.10 / 3.11（PyQt5 5.15 在 3.12+ 上偶发 dll 问题）
- **MySQL**：建议 8.0（5.7 也可）
- **Redis**（可选）：装了能启用分布式锁，不装会自动降级到进程内锁

下载地址：
- Python：https://www.python.org/downloads/windows/（安装时勾选 *Add to PATH*）
- MySQL：https://dev.mysql.com/downloads/installer/
- Redis for Windows：https://github.com/tporadowski/redis/releases（可选）

## 2. 装依赖

打开 PowerShell 或 cmd，进入项目根目录：

```bat
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

如果 PyQt5 装不上，单独尝试：
```bat
pip install PyQt5==5.15.10 PyQt5-Qt5==5.15.2 PyQt5-sip==12.13.0
```

## 3. 配置 MySQL

启动 MySQL 服务，并确认：

| 项 | 值 |
|---|---|
| host | 127.0.0.1 |
| port | 3306 |
| user | root |
| password | 123456 |

如果你的密码不同，**改这两处**：

- `generate_data.py` 第 14-17 行
- `util/dbutil.py` 第 13 行的 `DBHelp.__init__` 默认参数

## 4. 初始化数据库

```bat
python generate_data.py
```

控制台会提示「是否插入示例数据? 1=插入 2=退出」，输入 **1** 并回车。

执行成功后会建好 `book` 库 + 全部表，并写入：

- 管理员账号：`admin` / `admin123`
- 普通用户：`zhangsan` / `123456`、`lisi` / `123456`
- 两间阅览室（一楼自习室、二楼安静区）共 64 个座位
- 20 本豆瓣推荐图书（用占位图，首页推荐位会显示）

## 5. （可选）启动 Redis

```bat
redis-server.exe
```

不启动也能跑，预约座位会用进程内锁——单进程仍并发安全。

## 6. 启动主程序

```bat
python main.py
```

GUI 弹出后用上面的账号登录即可。

## 7. （可选）跑豆瓣爬虫

如果你想从豆瓣实时抓 Top250 替换种子数据：

```bat
python -m util.crawl_util
```

豆瓣有反爬，可能需要多次重试；建议保留种子数据作为兜底。

## 常见问题

**Q：`pip install -r requirements.txt` 报 `invalid requirement`？**
A：用文本编辑器（VSCode/Notepad++）以 UTF-8 重新保存 `requirements.txt` 后再装。本仓库已修复编码。

**Q：登录后窗口任务栏图标显示为 Python 默认？**
A：`view/login_window.py` 已通过 `SetCurrentProcessExplicitAppUserModelID` 处理；如果仍异常，把 `res/img/app-icon.jpg` 删掉重新生成或换成 256×256 的 ico/png。

**Q：归还图书后库存数没增加？**
A：本次已修复（`view/borrow_info_window.py` 的 `return_book` 现在会调用 `update_borrow_return`）。

**Q：首页推荐图书空白？**
A：跑过 `generate_data.py` 并输入 1 后就会有 20 本种子数据。如果想要更多，跑 `python -m util.crawl_util`。

**Q：控制台中文乱码（GBK 报错）？**
A：在 PowerShell 跑：`chcp 65001`，把代码页切到 UTF-8 再启动。
