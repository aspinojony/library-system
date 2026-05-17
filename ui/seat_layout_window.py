# -*- coding: utf-8 -*-

# Form implementation generated from reading ui file 'seat_layout_window.ui'
# Manually written to match pyuic5 output style.

from PyQt5 import QtCore, QtWidgets


class Ui_Form(object):
    def setupUi(self, Form):
        Form.setObjectName("Form")
        Form.resize(900, 620)
        self.gridLayout = QtWidgets.QGridLayout(Form)
        self.gridLayout.setObjectName("gridLayout")
        self.verticalLayout = QtWidgets.QVBoxLayout()
        self.verticalLayout.setObjectName("verticalLayout")

        # 顶部条件栏
        self.topLayout = QtWidgets.QHBoxLayout()
        self.topLayout.setObjectName("topLayout")
        self.room_label = QtWidgets.QLabel(Form)
        self.room_label.setStyleSheet('font: 12pt "宋体";')
        self.room_label.setObjectName("room_label")
        self.topLayout.addWidget(self.room_label)
        self.room_comboBox = QtWidgets.QComboBox(Form)
        self.room_comboBox.setStyleSheet('font: 12pt "宋体";')
        self.room_comboBox.setObjectName("room_comboBox")
        self.topLayout.addWidget(self.room_comboBox)
        self.start_label = QtWidgets.QLabel(Form)
        self.start_label.setStyleSheet('font: 12pt "宋体";')
        self.start_label.setObjectName("start_label")
        self.topLayout.addWidget(self.start_label)
        self.start_dateTimeEdit = QtWidgets.QDateTimeEdit(Form)
        self.start_dateTimeEdit.setStyleSheet('font: 12pt "宋体";')
        self.start_dateTimeEdit.setCalendarPopup(True)
        self.start_dateTimeEdit.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.start_dateTimeEdit.setObjectName("start_dateTimeEdit")
        self.topLayout.addWidget(self.start_dateTimeEdit)
        self.end_label = QtWidgets.QLabel(Form)
        self.end_label.setStyleSheet('font: 12pt "宋体";')
        self.end_label.setObjectName("end_label")
        self.topLayout.addWidget(self.end_label)
        self.end_dateTimeEdit = QtWidgets.QDateTimeEdit(Form)
        self.end_dateTimeEdit.setStyleSheet('font: 12pt "宋体";')
        self.end_dateTimeEdit.setCalendarPopup(True)
        self.end_dateTimeEdit.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.end_dateTimeEdit.setObjectName("end_dateTimeEdit")
        self.topLayout.addWidget(self.end_dateTimeEdit)
        self.refresh_pushButton = QtWidgets.QPushButton(Form)
        self.refresh_pushButton.setStyleSheet('font: 12pt "宋体";')
        self.refresh_pushButton.setObjectName("refresh_pushButton")
        self.topLayout.addWidget(self.refresh_pushButton)
        self.verticalLayout.addLayout(self.topLayout)

        # 图例
        self.legend_label = QtWidgets.QLabel(Form)
        self.legend_label.setStyleSheet('font: 11pt "宋体";')
        self.legend_label.setObjectName("legend_label")
        self.verticalLayout.addWidget(self.legend_label)

        # 滚动容器，里面放座位网格
        self.scrollArea = QtWidgets.QScrollArea(Form)
        self.scrollArea.setWidgetResizable(True)
        self.scrollArea.setObjectName("scrollArea")
        self.seat_container = QtWidgets.QWidget()
        self.seat_container.setObjectName("seat_container")
        self.scrollArea.setWidget(self.seat_container)
        self.verticalLayout.addWidget(self.scrollArea)

        # 底部提示
        self.status_label = QtWidgets.QLabel(Form)
        self.status_label.setStyleSheet('font: 11pt "宋体"; color: #666;')
        self.status_label.setObjectName("status_label")
        self.verticalLayout.addWidget(self.status_label)

        self.gridLayout.addLayout(self.verticalLayout, 0, 0, 1, 1)

        self.retranslateUi(Form)
        QtCore.QMetaObject.connectSlotsByName(Form)

    def retranslateUi(self, Form):
        _translate = QtCore.QCoreApplication.translate
        Form.setWindowTitle(_translate("Form", "选座"))
        self.room_label.setText(_translate("Form", "阅览室:"))
        self.start_label.setText(_translate("Form", "开始:"))
        self.end_label.setText(_translate("Form", "结束:"))
        self.refresh_pushButton.setText(_translate("Form", "刷新"))
        self.legend_label.setText(_translate(
            "Form", "图例:  ▇ 空闲    ▇ 已预约    ▇ 使用中    ▇ 暂离    ▇ 维修"))
        self.status_label.setText(_translate(
            "Form", "提示:点击空闲座位即可预约"))
