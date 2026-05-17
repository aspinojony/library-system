"""
seed_books.py - 给 book 表补 20 本示例图书
独立运行，幂等：已存在的同名书不会重复插入。

用法：python seed_books.py
"""
import datetime
import os
import uuid
import pymysql

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


HOST = os.environ.get('MYSQL_HOST', '127.0.0.1')
PORT = int(os.environ.get('MYSQL_PORT', '3306'))
USER = os.environ.get('MYSQL_USER', 'root')
PASSWORD = os.environ.get('MYSQL_ROOT_PASSWORD', '123456')
DB = os.environ.get('MYSQL_DATABASE', 'book')


def _uuid():
    return uuid.uuid1().hex


def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


# (book_name, author, publish_company, store_number, publish_date)
BOOKS = [
    ('红楼梦',           '曹雪芹',          '人民文学出版社',    10, '1996-12-01'),
    ('活着',             '余华',            '作家出版社',        15, '2012-08-01'),
    ('百年孤独',         '加西亚·马尔克斯', '南海出版公司',      8,  '2011-06-01'),
    ('三体',             '刘慈欣',          '重庆出版社',        20, '2008-01-01'),
    ('飘',               '玛格丽特·米切尔', '译林出版社',        6,  '2010-09-01'),
    ('白夜行',           '东野圭吾',        '南海出版公司',      12, '2008-09-01'),
    ('小王子',           '圣埃克苏佩里',    '人民文学出版社',    18, '2003-08-01'),
    ('安娜·卡列尼娜',    '列夫·托尔斯泰',   '上海译文出版社',    5,  '2007-08-01'),
    ('解忧杂货店',       '东野圭吾',        '南海出版公司',      14, '2014-05-01'),
    ('围城',             '钱锺书',          '人民文学出版社',    9,  '1991-02-01'),
    ('平凡的世界',       '路遥',            '人民文学出版社',    10, '2005-01-01'),
    ('局外人',           '加缪',            '上海译文出版社',    7,  '2010-08-01'),
    ('挪威的森林',       '村上春树',        '上海译文出版社',    13, '2007-07-01'),
    ('哈利·波特与魔法石', 'J.K.罗琳',       '人民文学出版社',    16, '2000-09-01'),
    ('苏菲的世界',       '乔斯坦·贾德',     '作家出版社',        6,  '2007-10-01'),
    ('边城',             '沈从文',          '北京十月文艺出版社', 8,  '2008-04-01'),
    ('霍乱时期的爱情',   '加西亚·马尔克斯', '南海出版公司',      7,  '2012-09-01'),
    ('追风筝的人',       '卡勒德·胡赛尼',   '上海人民出版社',    12, '2006-05-01'),
    ('一九八四',         '乔治·奥威尔',     '上海译文出版社',    10, '2010-04-01'),
    ('人类简史',         '尤瓦尔·赫拉利',   '中信出版社',        9,  '2014-11-01'),
]


def main():
    try:
        conn = pymysql.connect(host=HOST, port=PORT, user=USER, password=PASSWORD,
                               db=DB, charset='utf8mb4')
    except Exception as e:
        print(f'[失败] 连不上 MySQL: {e}')
        print('请确认 MySQL 已启动，且账号密码与脚本顶部一致。')
        return

    cur = conn.cursor()
    inserted = 0
    skipped = 0
    for name, author, pub, store, pdate in BOOKS:
        cur.execute('select count(*) from book where book_name=%s', (name,))
        if cur.fetchone()[0] > 0:
            skipped += 1
            continue
        cur.execute(
            ('insert into book (id, book_name, author, publish_company, '
             'store_number, borrow_number, create_time, publish_date) '
             'values (%s, %s, %s, %s, %s, %s, %s, %s)'),
            (_uuid(), name, author, pub, store, 0, _now(), pdate)
        )
        inserted += 1
    conn.commit()
    cur.close()
    conn.close()
    print(f'完成：新增 {inserted} 本，跳过已存在 {skipped} 本。')
    print('打开主程序的「图书管理」即可看到。')


if __name__ == '__main__':
    main()
