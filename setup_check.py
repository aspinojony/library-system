"""
setup_check.py - 一键环境自检 + 数据库初始化
用法：python setup_check.py

会按顺序检查：
  1. Python 版本
  2. 依赖包是否齐全
  3. MySQL 是否连得上
  4. book 库是否存在、12 张表是否齐全
  5. 缺啥提示装啥、缺表自动调 generate_data.py 建
"""
import os
import sys
import subprocess
import importlib

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

REQUIRED_PACKAGES = {
    'PyQt5': 'PyQt5==5.15.10',
    'pymysql': 'PyMySQL==1.1.1',
    'requests': 'requests==2.32.3',
    'bs4': 'beautifulsoup4==4.12.3',
    'redis': 'redis==5.0.7',
    'apscheduler': 'APScheduler==3.10.4',
    'dateutil': 'python-dateutil==2.9.0.post0',
    'dotenv': 'python-dotenv==1.0.1',
}

REQUIRED_TABLES = [
    'user', 'book', 'borrow_info', 'message', 'annoucement', 'douban_book',
    'reading_room', 'seat', 'reservation', 'violation', 'credit_log', 'blacklist',
]


def step(n, msg):
    print(f'\n[{n}] {msg}')
    print('-' * 50)


def check_python():
    step(1, 'Python 版本')
    print(f'当前: Python {sys.version.split()[0]}')
    if sys.version_info < (3, 8):
        print('   建议升级到 3.9 / 3.10 / 3.11')
        return False
    print('   OK')
    return True


def check_packages():
    step(2, '依赖包')
    missing = []
    for mod, pip_name in REQUIRED_PACKAGES.items():
        try:
            importlib.import_module(mod)
            print(f'   [OK]  {mod}')
        except ImportError:
            print(f'   [缺] {mod}  (pip install {pip_name})')
            missing.append(pip_name)
    if missing:
        print('\n执行下面命令一次性补齐：')
        print(f'   {sys.executable} -m pip install ' + ' '.join(missing))
        ans = input('\n现在自动安装? [y/N]: ').strip().lower()
        if ans == 'y':
            subprocess.check_call([sys.executable, '-m', 'pip', 'install'] + missing)
            return True
        return False
    return True


def check_mysql_and_tables():
    step(3, 'MySQL 连接')
    try:
        import pymysql
    except ImportError:
        print('   pymysql 没装，跳过')
        return False

    try:
        conn = pymysql.connect(
            host=os.environ.get('MYSQL_HOST', '127.0.0.1'),
            port=int(os.environ.get('MYSQL_PORT', '3306')),
            user=os.environ.get('MYSQL_USER', 'root'),
            password=os.environ.get('MYSQL_ROOT_PASSWORD', '123456'),
            charset='utf8mb4',
        )
    except Exception as e:
        print(f'   [失败] 连不上 MySQL: {e}')
        print('   请确认：MySQL 服务已启动 / 账号密码与 .env 一致 / 端口未冲突')
        print('   推荐用 docker compose up -d 启动')
        return False
    print('   [OK]  连接成功')

    step(4, 'book 库 + 表完整性')
    cur = conn.cursor()
    cur.execute('show databases')
    dbs = {row[0] for row in cur.fetchall()}
    db_name = os.environ.get('MYSQL_DATABASE', 'book')
    if db_name not in dbs:
        print(f'   {db_name} 库不存在')
        cur.close()
        conn.close()
        return _init_db()
    conn.select_db(db_name)
    cur.execute('show tables')
    existing = {row[0] for row in cur.fetchall()}
    missing = [t for t in REQUIRED_TABLES if t not in existing]
    cur.close()
    conn.close()
    if missing:
        print(f'   缺表: {missing}')
        return _init_db()
    print(f'   [OK]  12 张表齐全')
    return True


def _init_db():
    print('\n需要运行 generate_data.py 初始化数据库。')
    ans = input('现在自动运行? [y/N]: ').strip().lower()
    if ans != 'y':
        print('请手动执行：python generate_data.py（提示时输入 1）')
        return False
    proc = subprocess.Popen([sys.executable, 'generate_data.py'],
                            stdin=subprocess.PIPE, text=True)
    proc.communicate(input='1\n')
    return proc.returncode == 0


def main():
    print('=' * 50)
    print(' 图书馆管理系统 - 环境自检')
    print('=' * 50)
    ok = check_python()
    ok = check_packages() and ok
    ok = check_mysql_and_tables() and ok
    print('\n' + '=' * 50)
    if ok:
        print(' 全部检查通过，可以启动 main.py')
    else:
        print(' 检查未通过，请按提示修复后重新运行本脚本')
    print('=' * 50)


if __name__ == '__main__':
    main()
