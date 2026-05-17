"""
文件名：dbutil.py
描述：数据库辅助类，封装 MySQL 连接和参数化的增删改查。
说明：全部 SQL 使用占位符 %s，杜绝字符串拼接以防 SQL 注入。
"""

import os
import pymysql


class DBHelp:
    instance = None

    def __init__(self, host=None, port=None, user=None, pwd=None, db=None, charset='utf8mb4'):
        host = host or os.environ.get('MYSQL_HOST', '127.0.0.1')
        port = int(port or os.environ.get('MYSQL_PORT', '3306'))
        user = user or os.environ.get('MYSQL_USER', 'root')
        pwd = pwd if pwd is not None else os.environ.get('MYSQL_ROOT_PASSWORD', '123456')
        db = db or os.environ.get('MYSQL_DATABASE', 'book')
        self._conn = pymysql.connect(host=host, port=port, user=user, passwd=pwd, db=db, charset=charset)
        self._cur = self._conn.cursor()

    # ------------ 连接/事务 ------------
    @classmethod
    def get_instance(cls):
        if cls.instance is None:
            cls.instance = DBHelp()
        return cls.instance

    def close(self):
        try:
            self._cur.close()
        except Exception:
            pass
        try:
            self._conn.close()
        except Exception:
            pass

    def db_commit(self):
        self._conn.commit()

    def db_rollback(self):
        self._conn.rollback()

    # 表名/字段名属于代码常量，不会来自用户输入，但仍做白名单校验保险
    _ALLOWED_TABLES = {
        'user', 'book', 'borrow_info', 'message', 'annoucement', 'douban_book',
        'reading_room', 'seat', 'reservation', 'violation', 'credit_log', 'blacklist',
    }
    _ALLOWED_COLUMNS = {
        'id', 'username', 'book_name', 'sender_name', 'receiver_name',
        'borrow_user', 'author', 'publish_company', 'is_replied',
        'room_id', 'user_name', 'seat_id', 'status', 'reservation_id',
    }

    def _check_ident(self, name, allow):
        if name not in allow:
            raise ValueError(f'非法标识符: {name}')

    # ------------ 通用查询 ------------
    def query_all(self, table_name):
        self._check_ident(table_name, self._ALLOWED_TABLES)
        sql = f'select * from {table_name}'
        count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    def query_super(self, table_name, column_name, condition):
        self._check_ident(table_name, self._ALLOWED_TABLES)
        self._check_ident(column_name, self._ALLOWED_COLUMNS)
        sql = f'select * from {table_name} where {column_name}=%s'
        count = self._cur.execute(sql, (condition,))
        return count, self._cur.fetchall()

    def delete(self, table_name, column_name, condition):
        self._check_ident(table_name, self._ALLOWED_TABLES)
        self._check_ident(column_name, self._ALLOWED_COLUMNS)
        sql = f'delete from {table_name} where {column_name}=%s'
        self._cur.execute(sql, (condition,))

    # ------------ 用户 ------------
    def add_user(self, data):
        sql = ("insert into user (id, username, password, role, create_time, delete_flag, "
               "current_login_time, credit_score, blacklist_until) "
               "values (%s, %s, %s, %s, %s, %s, %s, %s, %s)")
        # 兼容旧调用：长度 7 的 data 自动补默认值
        if len(data) == 7:
            data = list(data) + [100, None]
        self._cur.execute(sql, data)

    def update_user_credit(self, user_name, score):
        self._cur.execute('update user set credit_score=%s where username=%s', (score, user_name))

    def update_user_blacklist(self, user_name, until):
        self._cur.execute('update user set blacklist_until=%s where username=%s', (until, user_name))

    def get_user_credit(self, user_name):
        """老库可能没有 credit_score 列，做容错。返回 (credit_score, blacklist_until)"""
        try:
            self._cur.execute('select credit_score, blacklist_until from user where username=%s',
                              (user_name,))
            row = self._cur.fetchone()
            return row if row else (None, None)
        except Exception:
            # 触发回滚以避免事务挂起
            try:
                self._conn.rollback()
            except Exception:
                pass
            return (100, None)

    def get_blacklist_by_id(self, blacklist_id):
        self._cur.execute('select * from blacklist where id=%s', (blacklist_id,))
        return self._cur.fetchone()

    # ------------ 图书 ------------
    def add_book(self, data):
        sql = ("insert into book (id, book_name, author, publish_company, store_number, "
               "borrow_number, create_time, publish_date) values (%s, %s, %s, %s, %s, %s, %s, %s)")
        self._cur.execute(sql, data)

    def update_super(self, table_name, column_name, condition, data):
        self._check_ident(table_name, self._ALLOWED_TABLES)
        self._check_ident(column_name, self._ALLOWED_COLUMNS)
        sql = (f'update {table_name} set book_name=%s, author=%s, publish_company=%s, '
               f'publish_date=%s, store_number=%s where {column_name}=%s')
        params = (data[0], data[1], data[2], data[3], data[4], condition)
        self._cur.execute(sql, params)

    def update_borrow(self, book_id):
        self._cur.execute('update book set store_number=store_number-1 where id=%s', (book_id,))
        self._cur.execute('update book set borrow_number=borrow_number+1 where id=%s', (book_id,))

    def update_borrow_return(self, book_id):
        self._cur.execute('update book set store_number=store_number+1 where id=%s', (book_id,))
        self._cur.execute('update book set borrow_number=borrow_number-1 where id=%s', (book_id,))

    def update_borrow_statue(self, borrow_id):
        self._cur.execute('update borrow_info set return_flag=1 where id=%s', (borrow_id,))

    def insert_borrow_info(self, data):
        sql = ("insert into borrow_info (id, book_id, book_name, borrow_user, borrow_num, "
               "borrow_days, borrow_time, return_time, return_flag) "
               "values (%s, %s, %s, %s, %s, %s, %s, %s, %s)")
        self._cur.execute(sql, data)

    def update_renew(self, data):
        sql = ('update borrow_info set borrow_days=borrow_days+%s, return_time=%s where id=%s')
        self._cur.execute(sql, (data[0], data[1], data[2]))

    # ------------ 消息 ------------
    def insert_message_info(self, data):
        sql = ("insert into message (id, sender_name, receiver_name, send_content, "
               "send_time, is_replied) values(%s, %s, %s, %s, %s, %s)")
        self._cur.execute(sql, data)

    def update_message_info(self, data):
        sql = 'update message set is_replied=1, reply_content=%s, reply_time=%s where id=%s'
        self._cur.execute(sql, (data[0], data[1], data[2]))

    def del_message_info(self, id_):
        self._cur.execute('delete from message where id=%s', (id_,))

    def query_message_super(self, column_name, condition):
        self._check_ident(column_name, self._ALLOWED_COLUMNS)
        sql = f'select * from message where {column_name}=%s order by send_time desc'
        count = self._cur.execute(sql, (condition,))
        return count, self._cur.fetchall()

    def query_user_message(self, username):
        sql = ('select * from message where sender_name=%s or receiver_name=%s '
               'order by send_time desc')
        count = self._cur.execute(sql, (username, username))
        return count, self._cur.fetchall()

    # ------------ 公告 ------------
    def insert_annouce_info(self, data):
        sql = ('insert into annoucement (id, annouce_title, annouce_content, annouce_time) '
               'values(%s, %s, %s, %s)')
        self._cur.execute(sql, data)

    def query_annouce(self):
        sql = 'select * from annoucement order by annouce_time desc'
        count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    def query_douban(self):
        sql = 'select * from douban_book order by rand() limit 15'
        count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    # ============ 阅览室 / 座位 / 预约 ============
    def insert_reading_room(self, data):
        sql = ('insert into reading_room (id, name, location, row_count, col_count, '
               'open_time, close_time, status, create_time) '
               'values (%s, %s, %s, %s, %s, %s, %s, %s, %s)')
        self._cur.execute(sql, data)

    def update_reading_room(self, data):
        sql = ('update reading_room set name=%s, location=%s, row_count=%s, col_count=%s, '
               'open_time=%s, close_time=%s, status=%s where id=%s')
        self._cur.execute(sql, data)

    def query_reading_rooms(self):
        sql = 'select * from reading_room order by create_time desc'
        count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    def query_reading_room_by_id(self, room_id):
        sql = 'select * from reading_room where id=%s'
        self._cur.execute(sql, (room_id,))
        return self._cur.fetchone()

    def delete_reading_room(self, room_id):
        # 删阅览室时一并删座位
        self._cur.execute('delete from seat where room_id=%s', (room_id,))
        self._cur.execute('delete from reading_room where id=%s', (room_id,))

    def update_reading_room_status(self, room_id, status):
        self._cur.execute('update reading_room set status=%s where id=%s', (status, room_id))

    def cancel_active_reservations_of_room(self, room_id):
        self._cur.execute(
            'update reservation set status=4 where room_id=%s and status in (0,1,2)',
            (room_id,)
        )

    def batch_insert_seat(self, rows):
        sql = ('insert into seat (id, room_id, seat_no, row_idx, col_idx, status, version) '
               'values (%s, %s, %s, %s, %s, %s, %s)')
        self._cur.executemany(sql, rows)

    def delete_seats_of_room(self, room_id):
        self._cur.execute('delete from seat where room_id=%s', (room_id,))

    def query_seats_by_room(self, room_id):
        sql = 'select * from seat where room_id=%s order by row_idx, col_idx'
        count = self._cur.execute(sql, (room_id,))
        return count, self._cur.fetchall()

    def query_seat_by_id(self, seat_id):
        self._cur.execute('select * from seat where id=%s', (seat_id,))
        return self._cur.fetchone()

    def update_seat_status_cas(self, seat_id, new_status, expected_status, expected_version):
        """乐观锁：仅当 status & version 匹配时更新。返回受影响行数。"""
        sql = ('update seat set status=%s, version=version+1 where id=%s '
               'and status=%s and version=%s')
        return self._cur.execute(sql, (new_status, seat_id, expected_status, expected_version))

    def force_update_seat_status(self, seat_id, new_status):
        sql = 'update seat set status=%s, version=version+1 where id=%s'
        self._cur.execute(sql, (new_status, seat_id))

    # 预约
    def insert_reservation(self, data):
        sql = ('insert into reservation (id, user_name, seat_id, room_id, seat_no, '
               'reserve_time, start_time, end_time, check_in_time, leave_time, '
               'leave_deadline, check_out_time, status) '
               'values (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)')
        self._cur.execute(sql, data)

    def update_reservation_status(self, reservation_id, status, extra=None):
        """extra 为可选 dict，可包含 check_in_time/leave_time/leave_deadline/check_out_time"""
        fields = ['status=%s']
        params = [status]
        if extra:
            for k in ('check_in_time', 'leave_time', 'leave_deadline', 'check_out_time'):
                if k in extra:
                    fields.append(f'{k}=%s')
                    params.append(extra[k])
        params.append(reservation_id)
        sql = f"update reservation set {', '.join(fields)} where id=%s"
        self._cur.execute(sql, params)

    def query_reservation_by_id(self, reservation_id):
        self._cur.execute('select * from reservation where id=%s', (reservation_id,))
        return self._cur.fetchone()

    def query_reservations_by_user(self, user_name):
        sql = 'select * from reservation where user_name=%s order by reserve_time desc'
        count = self._cur.execute(sql, (user_name,))
        return count, self._cur.fetchall()

    def query_all_reservations(self):
        sql = 'select * from reservation order by reserve_time desc'
        count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    def query_reservations_by_status(self, status):
        sql = 'select * from reservation where status=%s order by reserve_time desc'
        count = self._cur.execute(sql, (status,))
        return count, self._cur.fetchall()

    def query_pending_overdue_check_in(self, deadline_dt):
        """查询所有「已预约但还没签到，且开始时间已过 deadline 分钟」的记录"""
        sql = ('select * from reservation where status=0 and start_time < %s')
        count = self._cur.execute(sql, (deadline_dt,))
        return count, self._cur.fetchall()

    def query_leave_timeout(self, now_dt):
        sql = 'select * from reservation where status=2 and leave_deadline < %s'
        count = self._cur.execute(sql, (now_dt,))
        return count, self._cur.fetchall()

    def query_active_overdue(self, now_dt):
        sql = 'select * from reservation where status in (1, 2) and end_time < %s'
        count = self._cur.execute(sql, (now_dt,))
        return count, self._cur.fetchall()

    def query_active_reservation_of_seat(self, seat_id):
        """查询该座位上仍未结束的预约（用于显示当前占用者）"""
        sql = ('select * from reservation where seat_id=%s and status in (0,1,2) '
               'order by reserve_time desc limit 1')
        self._cur.execute(sql, (seat_id,))
        return self._cur.fetchone()

    # 违约 / 信用 / 黑名单
    def insert_violation(self, data):
        sql = ('insert into violation (id, user_name, reservation_id, violation_type, '
               'deduct_score, description, create_time) values (%s, %s, %s, %s, %s, %s, %s)')
        self._cur.execute(sql, data)

    def query_violations(self, user_name=None):
        if user_name:
            sql = 'select * from violation where user_name=%s order by create_time desc'
            count = self._cur.execute(sql, (user_name,))
        else:
            sql = 'select * from violation order by create_time desc'
            count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    def insert_credit_log(self, data):
        sql = ('insert into credit_log (id, user_name, change_score, reason, after_score, '
               'create_time) values (%s, %s, %s, %s, %s, %s)')
        self._cur.execute(sql, data)

    def query_credit_logs(self, user_name=None):
        if user_name:
            sql = 'select * from credit_log where user_name=%s order by create_time desc'
            count = self._cur.execute(sql, (user_name,))
        else:
            sql = 'select * from credit_log order by create_time desc'
            count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    def insert_blacklist(self, data):
        sql = ('insert into blacklist (id, user_name, reason, start_time, end_time, '
               'status, create_time) values (%s, %s, %s, %s, %s, %s, %s)')
        self._cur.execute(sql, data)

    def query_blacklist(self, only_active=False):
        if only_active:
            sql = 'select * from blacklist where status=0 order by create_time desc'
        else:
            sql = 'select * from blacklist order by create_time desc'
        count = self._cur.execute(sql)
        return count, self._cur.fetchall()

    def query_active_blacklist_of_user(self, user_name):
        sql = ('select * from blacklist where user_name=%s and status=0 '
               'order by end_time desc limit 1')
        self._cur.execute(sql, (user_name,))
        return self._cur.fetchone()

    def update_blacklist_status(self, blacklist_id, status):
        self._cur.execute('update blacklist set status=%s where id=%s', (status, blacklist_id))

    def query_expired_blacklist(self, now_dt):
        sql = 'select * from blacklist where status=0 and end_time < %s'
        count = self._cur.execute(sql, (now_dt,))
        return count, self._cur.fetchall()
