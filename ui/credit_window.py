# -*- coding: utf-8 -*-

from PyQt5 import QtCore, QtWidgets


class Ui_Form(object):
    def setupUi(self, Form):
        Form.setObjectName("Form")
        Form.resize(800, 520)
        self.gridLayout = QtWidgets.QGridLayout(Form)
        self.gridLayout.setObjectName("gridLayout")
        self.verticalLayout = QtWidgets.QVBoxLayout()

        self.header_label = QtWidgets.QLabel(Form)
        self.header_label.setStyleSheet('font: 14pt "宋体"; padding: 8px;')
        self.header_label.setObjectName("header_label")
        self.verticalLayout.addWidget(self.header_label)

        self.tabWidget = QtWidgets.QTabWidget(Form)
        self.tabWidget.setObjectName("tabWidget")
        # tab 1：信用流水
        self.credit_tab = QtWidgets.QWidget()
        tab1_layout = QtWidgets.QVBoxLayout(self.credit_tab)
        self.credit_tableWidget = QtWidgets.QTableWidget(self.credit_tab)
        self.credit_tableWidget.setColumnCount(4)
        self.credit_tableWidget.setStyleSheet('font: 12pt "宋体";')
        for i, h in enumerate(['变化分值', '原因', '变化后分值', '时间']):
            item = QtWidgets.QTableWidgetItem(h)
            self.credit_tableWidget.setHorizontalHeaderItem(i, item)
        tab1_layout.addWidget(self.credit_tableWidget)
        self.tabWidget.addTab(self.credit_tab, '信用流水')

        # tab 2：违约记录
        self.violation_tab = QtWidgets.QWidget()
        tab2_layout = QtWidgets.QVBoxLayout(self.violation_tab)
        self.violation_tableWidget = QtWidgets.QTableWidget(self.violation_tab)
        self.violation_tableWidget.setColumnCount(4)
        self.violation_tableWidget.setStyleSheet('font: 12pt "宋体";')
        for i, h in enumerate(['类型', '扣分', '说明', '时间']):
            item = QtWidgets.QTableWidgetItem(h)
            self.violation_tableWidget.setHorizontalHeaderItem(i, item)
        tab2_layout.addWidget(self.violation_tableWidget)
        self.tabWidget.addTab(self.violation_tab, '违约记录')

        self.verticalLayout.addWidget(self.tabWidget)
        self.gridLayout.addLayout(self.verticalLayout, 0, 0, 1, 1)

        self.retranslateUi(Form)
        QtCore.QMetaObject.connectSlotsByName(Form)

    def retranslateUi(self, Form):
        _translate = QtCore.QCoreApplication.translate
        Form.setWindowTitle(_translate("Form", "信用与违约"))
        self.header_label.setText(_translate("Form", "当前信用分: ---"))
