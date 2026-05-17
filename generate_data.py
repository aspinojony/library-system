"""
文件名：generate_data.py
描述：建库建表 + 插入示例数据。
说明：连接参数走环境变量（支持 .env），可被 docker-compose 注入。
"""

import datetime
import hashlib
import os
import uuid

import pymysql
import traceback

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

host = os.environ.get('MYSQL_HOST', '127.0.0.1')
port = int(os.environ.get('MYSQL_PORT', '3306'))
user = os.environ.get('MYSQL_USER', 'root')
password = os.environ.get('MYSQL_ROOT_PASSWORD', '123456')
database = os.environ.get('MYSQL_DATABASE', 'book')

DDL = [
    # 原有表
    """create table if not exists user (
        id varchar(50) primary key,
        username varchar(255) unique,
        password varchar(255),
        role int(11),
        create_time datetime,
        delete_flag int(11),
        current_login_time datetime,
        credit_score int default 100,
        blacklist_until datetime default null
    )""",
    """create table if not exists book (
        id varchar(50) primary key,
        book_name varchar(255),
        author varchar(255),
        publish_company varchar(255),
        store_number int(11),
        borrow_number int(11),
        create_time datetime,
        publish_date date
    )""",
    """create table if not exists borrow_info (
        id varchar(50) primary key,
        book_id varchar(50),
        book_name varchar(255),
        borrow_user varchar(255),
        borrow_num int(11),
        borrow_days int(11),
        borrow_time datetime,
        return_time datetime,
        return_flag int(11)
    )""",
    """create table if not exists message (
        id varchar(50) primary key,
        sender_name varchar(255) not null,
        receiver_name varchar(255) not null,
        send_content varchar(255) not null,
        send_time datetime,
        is_replied int(11),
        reply_content varchar(255),
        reply_time datetime
    )""",
    """create table if not exists annoucement (
        id varchar(50) not null,
        annouce_title varchar(255) not null,
        annouce_content varchar(255) not null,
        annouce_time datetime default null,
        primary key (id)
    )""",
    """create table if not exists douban_book (
        img_href varchar(255) default null,
        title varchar(255) default null,
        author varchar(255) default null,
        pub varchar(255) default null,
        pub_year varchar(255) default null,
        price varchar(255) default null,
        grade varchar(255) default null,
        remark_num varchar(255) default null,
        quote varchar(255) default null
    )""",
    # 阅览室
    """create table if not exists reading_room (
        id varchar(50) primary key,
        name varchar(100) not null,
        location varchar(255),
        row_count int not null,
        col_count int not null,
        open_time varchar(10),
        close_time varchar(10),
        status int default 0,
        create_time datetime
    )""",
    # 座位
    """create table if not exists seat (
        id varchar(50) primary key,
        room_id varchar(50) not null,
        seat_no varchar(20) not null,
        row_idx int not null,
        col_idx int not null,
        status int default 0,
        version int default 0,
        index idx_seat_room (room_id),
        index idx_seat_status (status)
    )""",
    # 预约
    """create table if not exists reservation (
        id varchar(50) primary key,
        user_name varchar(255) not null,
        seat_id varchar(50) not null,
        room_id varchar(50) not null,
        seat_no varchar(20),
        reserve_time datetime,
        start_time datetime,
        end_time datetime,
        check_in_time datetime default null,
        leave_time datetime default null,
        leave_deadline datetime default null,
        check_out_time datetime default null,
        status int default 0,
        index idx_res_user (user_name),
        index idx_res_seat (seat_id),
        index idx_res_status (status)
    )""",
    # 违约
    """create table if not exists violation (
        id varchar(50) primary key,
        user_name varchar(255) not null,
        reservation_id varchar(50),
        violation_type int,
        deduct_score int,
        description varchar(255),
        create_time datetime,
        index idx_vio_user (user_name)
    )""",
    # 信用分流水
    """create table if not exists credit_log (
        id varchar(50) primary key,
        user_name varchar(255) not null,
        change_score int,
        reason varchar(255),
        after_score int,
        create_time datetime,
        index idx_credit_user (user_name)
    )""",
    # 黑名单
    """create table if not exists blacklist (
        id varchar(50) primary key,
        user_name varchar(255) not null,
        reason varchar(255),
        start_time datetime,
        end_time datetime,
        status int,
        create_time datetime,
        index idx_bl_user (user_name),
        index idx_bl_status (status)
    )""",
]


def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _md5(s):
    return hashlib.md5(s.encode('utf-8')).hexdigest()


def _uuid():
    return uuid.uuid1().hex


def main():
    try:
        conn = pymysql.connect(host=host, port=int(port), user=user, password=password, charset='utf8mb4')
        cur = conn.cursor()
        print('create database...')
        cur.execute(f'create database if not exists {database} default charset utf8mb4')
        print('database created done.')
        print('-' * 36)
        conn.select_db(database)

        for ddl in DDL:
            cur.execute(ddl)
        # 老库升级：尝试给已有 user 表补两个字段（忽略已存在）
        try:
            cur.execute('alter table user add column credit_score int default 100')
        except Exception:
            pass
        try:
            cur.execute('alter table user add column blacklist_until datetime default null')
        except Exception:
            pass
        print('all tables created.')
        print('-' * 36)
    except Exception as e:
        print('数据库连接信息有误，请检查后重试。')
        print(e.args)
        traceback.print_exc()
        return

    insert_tag = input('是否插入示例数据? 1=插入 2=退出: ').strip()
    if insert_tag != '1':
        print('已退出。')
        cur.close()
        conn.close()
        return

    print('inserting sample data...')

    # 用户：admin / admin123，zhangsan / 123456
    admin_id = _uuid()
    user1_id = _uuid()
    user2_id = _uuid()
    cur.execute("delete from user where username in ('admin','zhangsan','lisi')")
    cur.executemany(
        ("insert into user (id, username, password, role, create_time, delete_flag, "
         "current_login_time, credit_score, blacklist_until) "
         "values (%s,%s,%s,%s,%s,%s,%s,%s,%s)"),
        [
            (admin_id, 'admin', _md5('admin123'), 0, _now(), 0, _now(), 100, None),
            (user1_id, 'zhangsan', _md5('123456'), 1, _now(), 0, _now(), 100, None),
            (user2_id, 'lisi', _md5('123456'), 1, _now(), 0, _now(), 95, None),
        ]
    )

    # 阅览室 + 座位
    cur.execute('delete from seat')
    cur.execute('delete from reading_room')
    rooms = [
        ('一楼自习室', 'A栋1F', 5, 8, '08:00', '22:00'),
        ('二楼安静区', 'A栋2F', 4, 6, '08:00', '22:00'),
    ]
    seats_data = []
    for name, loc, r, c, ot, ct in rooms:
        rid = _uuid()
        cur.execute(
            ('insert into reading_room (id, name, location, row_count, col_count, '
             'open_time, close_time, status, create_time) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)'),
            (rid, name, loc, r, c, ot, ct, 0, _now())
        )
        for ri in range(r):
            for ci in range(c):
                seats_data.append((
                    _uuid(), rid,
                    f"{chr(ord('A') + ri)}{ci + 1:02d}",
                    ri, ci, 0, 0
                ))
    cur.executemany(
        ('insert into seat (id, room_id, seat_no, row_idx, col_idx, status, version) '
         'values (%s,%s,%s,%s,%s,%s,%s)'),
        seats_data
    )

    # 图书种子（20 本经典图书，可借阅）
    cur.execute('delete from borrow_info')
    cur.execute('delete from book')
    book_seed = [
        ('红楼梦',           '曹雪芹',          '人民文学出版社',     10, '1996-12-01'),
        ('活着',             '余华',            '作家出版社',         15, '2012-08-01'),
        ('百年孤独',         '加西亚·马尔克斯', '南海出版公司',       8,  '2011-06-01'),
        ('三体',             '刘慈欣',          '重庆出版社',         20, '2008-01-01'),
        ('飘',               '玛格丽特·米切尔', '译林出版社',         6,  '2010-09-01'),
        ('白夜行',           '东野圭吾',        '南海出版公司',       12, '2008-09-01'),
        ('小王子',           '圣埃克苏佩里',    '人民文学出版社',     18, '2003-08-01'),
        ('安娜·卡列尼娜',    '列夫·托尔斯泰',   '上海译文出版社',     5,  '2007-08-01'),
        ('解忧杂货店',       '东野圭吾',        '南海出版公司',       14, '2014-05-01'),
        ('围城',             '钱锺书',          '人民文学出版社',     9,  '1991-02-01'),
        ('平凡的世界',       '路遥',            '人民文学出版社',     10, '2005-01-01'),
        ('局外人',           '加缪',            '上海译文出版社',     7,  '2010-08-01'),
        ('挪威的森林',       '村上春树',        '上海译文出版社',     13, '2007-07-01'),
        ('哈利·波特与魔法石', 'J.K.罗琳',       '人民文学出版社',     16, '2000-09-01'),
        ('苏菲的世界',       '乔斯坦·贾德',     '作家出版社',         6,  '2007-10-01'),
        ('边城',             '沈从文',          '北京十月文艺出版社', 8,  '2008-04-01'),
        ('霍乱时期的爱情',   '加西亚·马尔克斯', '南海出版公司',       7,  '2012-09-01'),
        ('追风筝的人',       '卡勒德·胡赛尼',   '上海人民出版社',     12, '2006-05-01'),
        ('一九八四',         '乔治·奥威尔',     '上海译文出版社',     10, '2010-04-01'),
        ('人类简史',         '尤瓦尔·赫拉利',   '中信出版社',         9,  '2014-11-01'),
    ]
    book_rows = [(_uuid(), name, author, pub, store, 0, _now(), pdate)
                 for name, author, pub, store, pdate in book_seed]
    cur.executemany(
        ('insert into book (id, book_name, author, publish_company, '
         'store_number, borrow_number, create_time, publish_date) '
         'values (%s,%s,%s,%s,%s,%s,%s,%s)'),
        book_rows
    )

    # 豆瓣推荐图书（离线种子）。img_href 用公开占位图，避免豆瓣防盗链 403。
    cur.execute('delete from douban_book')
    douban_seed = [
        ('https://picsum.photos/seed/book1/80/120',  '红楼梦',         '曹雪芹',     '人民文学出版社', '1996', '59.7', '9.6', '300000', '满纸荒唐言，一把辛酸泪。'),
        ('https://picsum.photos/seed/book2/80/120',  '活着',           '余华',       '作家出版社',     '2012', '20.0', '9.4', '450000', '人是为了活着本身而活着。'),
        ('https://picsum.photos/seed/book3/80/120',  '百年孤独',       '加西亚·马尔克斯', '南海出版公司',  '2011', '39.5', '9.3', '320000', '生命中曾经有过的所有灿烂，终究都需要用寂寞来偿还。'),
        ('https://picsum.photos/seed/book4/80/120',  '三体',           '刘慈欣',     '重庆出版社',     '2008', '23.0', '9.3', '280000', '弱小和无知不是生存的障碍，傲慢才是。'),
        ('https://picsum.photos/seed/book5/80/120',  '飘',             '玛格丽特·米切尔', '译林出版社',  '2010', '40.0', '9.3', '200000', '明天又是新的一天。'),
        ('https://picsum.photos/seed/book6/80/120',  '白夜行',         '东野圭吾',   '南海出版公司',   '2008', '37.5', '9.1', '380000', '我的天空里没有太阳，总是黑夜。'),
        ('https://picsum.photos/seed/book7/80/120',  '小王子',         '圣埃克苏佩里', '人民文学出版社', '2003', '22.0', '9.0', '430000', '所有的大人都曾经是小孩。'),
        ('https://picsum.photos/seed/book8/80/120',  '安娜·卡列尼娜', '列夫·托尔斯泰', '上海译文出版社', '2007', '40.0', '9.0', '120000', '幸福的家庭都是相似的。'),
        ('https://picsum.photos/seed/book9/80/120',  '解忧杂货店',     '东野圭吾',   '南海出版公司',   '2014', '39.5', '8.6', '510000', '请相信你的烦恼，最终会有一个解答。'),
        ('https://picsum.photos/seed/book10/80/120', '围城',           '钱锺书',     '人民文学出版社', '1991', '19.0', '9.3', '270000', '城外的人想冲进去，城里的人想逃出来。'),
        ('https://picsum.photos/seed/book11/80/120', '平凡的世界',     '路遥',       '人民文学出版社', '2005', '64.0', '9.0', '210000', '人最大的痛苦，是心灵深处的痛苦。'),
        ('https://picsum.photos/seed/book12/80/120', '局外人',         '加缪',       '上海译文出版社', '2010', '15.0', '9.1', '110000', '一切伟大的行动和伟大的思想，都有一个微不足道的开始。'),
        ('https://picsum.photos/seed/book13/80/120', '挪威的森林',     '村上春树',   '上海译文出版社', '2007', '25.0', '8.0', '410000', '死并非生的对立面，而是作为生的一部分永存。'),
        ('https://picsum.photos/seed/book14/80/120', '哈利·波特与魔法石', 'J.K.罗琳', '人民文学出版社', '2000', '19.0', '9.1', '180000', '决定我们成为什么样的人，不是我们的能力，而是我们的选择。'),
        ('https://picsum.photos/seed/book15/80/120', '苏菲的世界',     '乔斯坦·贾德', '作家出版社',    '2007', '35.0', '8.9', '90000',  '上帝创造世界用了七天，你呢?'),
        ('https://picsum.photos/seed/book16/80/120', '边城',           '沈从文',     '北京十月文艺出版社', '2008', '15.0', '8.8', '95000', '我走过许多地方的路，行过许多地方的桥，看过许多次数的云，喝过许多种类的酒，却只爱过一个正当最好年龄的人。'),
        ('https://picsum.photos/seed/book17/80/120', '霍乱时期的爱情', '加西亚·马尔克斯', '南海出版公司', '2012', '39.5', '9.0', '110000', '一生中能有这样两次机会的人是幸运的。'),
        ('https://picsum.photos/seed/book18/80/120', '追风筝的人',     '卡勒德·胡赛尼', '上海人民出版社', '2006', '29.0', '8.9', '470000', '为你，千千万万遍。'),
        ('https://picsum.photos/seed/book19/80/120', '一九八四',       '乔治·奥威尔', '上海译文出版社', '2010', '28.0', '9.4', '150000', '所有动物生来平等，但有些动物比其他动物更平等。'),
        ('https://picsum.photos/seed/book20/80/120', '人类简史',       '尤瓦尔·赫拉利', '中信出版社',    '2014', '68.0', '9.1', '170000', '我们以为我们驯化了小麦，事实上是小麦驯化了我们。'),
    ]
    cur.executemany(
        ('insert into douban_book (img_href, title, author, pub, pub_year, price, '
         'grade, remark_num, quote) values (%s,%s,%s,%s,%s,%s,%s,%s,%s)'),
        douban_seed
    )

    conn.commit()
    cur.close()
    conn.close()
    print('-' * 36)
    print('示例账号：')
    print('  管理员: admin / admin123')
    print('  普通用户: zhangsan / 123456')
    print('  普通用户: lisi / 123456')


if __name__ == '__main__':
    main()
