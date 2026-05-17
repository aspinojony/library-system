# -*- coding: utf-8 -*-

from PyQt5 import QtCore, QtWidgets


class Ui_Form(object):
    def setupUi(self, Form):
        Form.setObjectName("Form")
        Form.resize(900, 520)
        self.gridLayout = QtWidgets.QGridLayout(Form)
        self.gridLayout.setObjectName("gridLayout")
        self.verticalLayout = QtWidgets.QVBoxLayout()

        self.topLayout = QtWidgets.QHBoxLayout()
        self.total_label = QtWidgets.QLabel(Form)
        self.total_label.setStyleSheet('font: 12pt "宋体";')
        self.total_label.setObjectName("total_label")
        self.topLayout.addWidget(self.total_label)
        self.topLayout.addItem(QtWidgets.QSpacerItem(
            40, 20, QtWidgets.QSizePolicy.Expanding, QtWidgets.QSizePolicy.Minimum))
        self.filter_comboBox = QtWidgets.QComboBox(Form)
        self.filter_comboBox.setStyleSheet('font: 12pt "宋体";')
        self.filter_comboBox.setObjectName("filter_comboBox")
        for txt in ['全部', '待签到', '使用中', '暂离中', '已完成', '已取消', '违约']:
            self.filter_comboBox.addItem(txt)
        self.topLayout.addWidget(self.filter_comboBox)
        self.refresh_pushButton = QtWidgets.QPushButton(Form)
        self.refresh_pushButton.setStyleSheet('font: 12pt "宋体";')
        self.refresh_pushButton.setObjectName("refresh_pushButton")
        self.topLayout.addWidget(self.refresh_pushButton)
        self.verticalLayout.addLayout(self.topLayout)

        self.tableWidget = QtWidgets.QTableWidget(Form)
        self.tableWidget.setStyleSheet('font: 12pt "宋体";')
        self.tableWidget.setObjectName("tableWidget")
        self.tableWidget.setColumnCount(8)
        self.tableWidget.setRowCount(0)
        for i in range(8):
            item = QtWidgets.QTableWidgetItem()
            self.tableWidget.setHorizontalHeaderItem(i, item)
        self.verticalLayout.addWidget(self.tableWidget)

        self.gridLayout.addLayout(self.verticalLayout, 0, 0, 1, 1)

        self.retranslateUi(Form)
        QtCore.QMetaObject.connectSlotsByName(Form)

    def retranslateUi(self, Form):
        _translate = QtCore.QCoreApplication.translate
        Form.setWindowTitle(_translate("Form", "预约记录"))
        self.total_label.setText(_translate("Form", "共 0 条记录"))
        self.refresh_pushButton.setText(_translate("Form", "刷新"))
        headers = ['用户', '阅览室', '座位', '开始', '结束', '签到', '签退', '状态']
        for i, h in enumerate(headers):
            self.tableWidget.horizontalHeaderItem(i).setText(_translate("Form", h))
