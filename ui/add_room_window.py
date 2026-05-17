# -*- coding: utf-8 -*-

from PyQt5 import QtCore, QtWidgets


class Ui_Form(object):
    def setupUi(self, Form):
        Form.setObjectName("Form")
        Form.resize(420, 320)
        self.formLayout = QtWidgets.QFormLayout(Form)
        self.formLayout.setObjectName("formLayout")

        self.name_label = QtWidgets.QLabel(Form)
        self.formLayout.setWidget(0, QtWidgets.QFormLayout.LabelRole, self.name_label)
        self.name_lineEdit = QtWidgets.QLineEdit(Form)
        self.formLayout.setWidget(0, QtWidgets.QFormLayout.FieldRole, self.name_lineEdit)

        self.location_label = QtWidgets.QLabel(Form)
        self.formLayout.setWidget(1, QtWidgets.QFormLayout.LabelRole, self.location_label)
        self.location_lineEdit = QtWidgets.QLineEdit(Form)
        self.formLayout.setWidget(1, QtWidgets.QFormLayout.FieldRole, self.location_lineEdit)

        self.row_label = QtWidgets.QLabel(Form)
        self.formLayout.setWidget(2, QtWidgets.QFormLayout.LabelRole, self.row_label)
        self.row_spinBox = QtWidgets.QSpinBox(Form)
        self.row_spinBox.setMinimum(1)
        self.row_spinBox.setMaximum(20)
        self.row_spinBox.setValue(5)
        self.formLayout.setWidget(2, QtWidgets.QFormLayout.FieldRole, self.row_spinBox)

        self.col_label = QtWidgets.QLabel(Form)
        self.formLayout.setWidget(3, QtWidgets.QFormLayout.LabelRole, self.col_label)
        self.col_spinBox = QtWidgets.QSpinBox(Form)
        self.col_spinBox.setMinimum(1)
        self.col_spinBox.setMaximum(20)
        self.col_spinBox.setValue(8)
        self.formLayout.setWidget(3, QtWidgets.QFormLayout.FieldRole, self.col_spinBox)

        self.open_label = QtWidgets.QLabel(Form)
        self.formLayout.setWidget(4, QtWidgets.QFormLayout.LabelRole, self.open_label)
        self.open_lineEdit = QtWidgets.QLineEdit(Form)
        self.open_lineEdit.setText('08:00')
        self.formLayout.setWidget(4, QtWidgets.QFormLayout.FieldRole, self.open_lineEdit)

        self.close_label = QtWidgets.QLabel(Form)
        self.formLayout.setWidget(5, QtWidgets.QFormLayout.LabelRole, self.close_label)
        self.close_lineEdit = QtWidgets.QLineEdit(Form)
        self.close_lineEdit.setText('22:00')
        self.formLayout.setWidget(5, QtWidgets.QFormLayout.FieldRole, self.close_lineEdit)

        self.confirm_pushButton = QtWidgets.QPushButton(Form)
        self.formLayout.setWidget(6, QtWidgets.QFormLayout.SpanningRole, self.confirm_pushButton)

        self.retranslateUi(Form)
        QtCore.QMetaObject.connectSlotsByName(Form)

    def retranslateUi(self, Form):
        _translate = QtCore.QCoreApplication.translate
        Form.setWindowTitle(_translate("Form", "新建阅览室"))
        self.name_label.setText(_translate("Form", "名称:"))
        self.location_label.setText(_translate("Form", "位置:"))
        self.row_label.setText(_translate("Form", "行数:"))
        self.col_label.setText(_translate("Form", "列数:"))
        self.open_label.setText(_translate("Form", "开放:"))
        self.close_label.setText(_translate("Form", "结束:"))
        self.confirm_pushButton.setText(_translate("Form", "创建"))
