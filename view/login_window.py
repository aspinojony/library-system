"""
文件名：login_window.py
描述：实现登录窗口的交互以及登录验证
"""
import sys
from threading import Thread
import PyQt5.QtGui
from PyQt5.QtWidgets import QWidget, QApplication
from PyQt5.QtCore import pyqtSignal, Qt
from ui.login_window import Ui_Form
from view.main_window import MainWindow
from util.dbutil import DBHelp
from util.common_util import msg_box, get_md5, APP_ICON, SYS_STYLE
from util.credit_service import is_user_in_blacklist
from view.register_window import RegisterWindow

# 仅 Windows 下设置 AppUserModelID，让任务栏图标正确显示
if sys.platform == 'win32':
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("myappid")
    except Exception:
        pass

class LoginWindow(Ui_Form, QWidget):
    login_done_signal = pyqtSignal(int)

    def __init__(self):
        """
        登陆界面类构造函数,初始化类属性等.
        """
        super(LoginWindow, self).__init__()
        self.setupUi(self)
        self.role = None
        self.init_ui()
        self.main_window = None
        self.register_win = None
        self.init_slot()

    def init_ui(self):
        """
        初始化界面UI元素
        """
        self.setWindowTitle('用户登录')
        self.setWindowIcon(PyQt5.QtGui.QIcon(APP_ICON))
        self.login_pushButton.setProperty('class', 'Aqua')#给按钮设置qss样式
        self.register_pushButton.setProperty('class', 'Aqua')
        # self.pushButton.setProperty('class', 'Aqua')
        # self.pushButton_2.setProperty('class', 'Aqua')
        self.setStyleSheet(SYS_STYLE)
        self.setWindowFlags(Qt.WindowCloseButtonHint|Qt.WindowMinimizeButtonHint)

    def init_slot(self):
        """
        初始化登录界面的信号槽连接
        """
        self.register_pushButton.clicked.connect(lambda: self.btn_slot('register'))
        self.login_pushButton.clicked.connect(lambda: self.btn_slot('login'))

        # self.pushButton.clicked.connect(self.face_login)
        # self.pushButton_2.clicked.connect(self.face_register)
        self.login_done_signal.connect(self.handle_login)

    def btn_slot(self, tag):
        """
        按钮点击事件槽函数
        :param tag: 点击的按钮的TAG
        :return: 出错返回,不执行后续操作逻辑
        """

        # 注册
        if tag == 'register':
            self.register_win = RegisterWindow(self)  # 对这个构造函数进行了修改，同步后删除本注释
            self.hide()  # 新增一行，这些修改达到注册时隐藏登录窗口的效果，注册完成后再恢复显示
            self.register_win.show()

        # 登陆
        if tag == 'login':
            username = self.username_lineEdit.text()
            password = self.password_lineEdit.text()
            if '' in [username, password]:
                msg_box(self, '提示', '请输入用户名或密码!')
                return
            login_th = Thread(target=self.login, args=(username, password))
            login_th.start()

    def login(self, username, password):
        """
        登陆子线程用户验证
        :param username: 需要验证的用户名
        :param password: 匹配的密码
        :return: 验证出错返回,并发射相应TAG的信号
        """
        db = DBHelp()
        count, res = db.query_super(table_name='user', column_name='username', condition=username)
        if count == 0:
            self.login_done_signal.emit(1)
            return
        if get_md5(password) != res[0][2]:
            self.login_done_signal.emit(11)
            return
        self.role = res[0][3]
        # 黑名单拦截：仅普通用户（role=1），管理员（role=0）即便信用低也允许登录处理事务
        if self.role == 1:
            try:
                in_black, row = is_user_in_blacklist(username)
                if in_black:
                    self._blacklist_end = str(row[4]) if row else ''
                    self.login_done_signal.emit(12)
                    return
            except Exception:
                pass  # 黑名单查询失败不阻塞登录
        self.login_done_signal.emit(111)

    # def login_face(self, username):
    #     """
    #     登陆子线程用户验证
    #     :param username: 需要验证的用户名
    #     :param password: 匹配的密码
    #     :return: 验证出错返回,并发射相应TAG的信号
    #     """
    #     db = DBHelp()
    #     count, res = db.query_super(table_name='user', column_name='username', condition=username)
    #     if count == 0:
    #         self.login_done_signal.emit(1)
    #         return
    #     self.role = res
    #     self.login_done_signal.emit(1111)

    def handle_login(self, login_result):
        """
        执行登陆结果
        :param login_result: 登陆处理TAG
        :return: 登陆出错返回
        """
        if login_result == 1:
            msg_box(self, '提示', '用户名不存在,请重试!')
            return

        if login_result == 11:
            msg_box(self, '提示', '用户名或密码错误!')
            return

        if login_result == 12:
            end = getattr(self, '_blacklist_end', '') or ''
            self._blacklist_end = ''
            tip = '该账号因违约信用分过低已被加入黑名单，暂时无法登录。'
            if end:
                tip += f'\n解封时间：{end}'
            msg_box(self, '账号已封禁', tip)
            return

        if login_result == 111:
            print("登录成功")
            username = self.username_lineEdit.text()
            self.main_window = MainWindow(login=self, username=username, role=self.role)
            self.main_window.show()
            self.close()


    def keyPressEvent(self, QKeyEvent):
        """
        监听键盘触发事件,通过判断是否按下的按键为Enter或者Return键
        :param QKeyEvent: 键盘触发事件
        """
        if QKeyEvent.key() == Qt.Key_Enter or QKeyEvent.key() == Qt.Key_Return:
            self.login_pushButton.click()


    # def face_login(self):
    #     # self.face_window = FaceWindow()
    #     self.face_window.show()
    #     self.face_window.face_don_signal.connect(self.face_logein_sucess)

    # def face_logein_sucess(self,username):
    #     db = DBHelp()
    #     count, res = db.query_super(table_name='user', column_name='username', condition=username)
    #     if count == 0:
    #         self.login_done_signal.emit(1)
    #         return
    #     self.role = res[0][3]
    #     self.main_window = MainWindow(login=self, username=username, role=self.role)
    #     self.main_window.show()
    #     self.close()

    # def face_register(self):
    #     self.face_register_window = Face_register_Window(self)
    #     self.hide()  # 新增一行，这些修改达到注册时隐藏登录窗口的效果，注册完成后再恢复显示
    #     self.face_register_window.show()




if __name__ == '__main__':
    app = QApplication(sys.argv)  # 创建QT Application对象
    win = LoginWindow()           # 创建登录窗口
    win.show()
    sys.exit(app.exec_())         # 运行主循环，开始事件处理，当退出应用程序时将状态码返回给父进程