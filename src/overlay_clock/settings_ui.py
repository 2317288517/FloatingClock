from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QFont, QKeySequence, QGuiApplication
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QFontComboBox,
    QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget, QKeySequenceEdit, QScrollArea)

from .hotkeys import DEFAULT_PIN, DEFAULT_VISIBILITY

STYLE = '''
QWidget { background:#111722; color:#e8edf7; font-family:"Microsoft YaHei UI"; font-size:13px; }
QLabel#eyebrow {color:#66d5c4;font-size:11px;font-weight:bold;}
QLabel#title {font-size:28px;font-weight:bold;}
QLabel#muted {color:#8e9cb2;font-size:12px;}
QFrame#card {background:#1a2332;border:1px solid #2b374a;border-radius:12px;}
QFrame#card QLabel,QFrame#card QCheckBox {background:transparent;}
QPushButton {background:#27354a;border:1px solid #3a4c65;border-radius:7px;padding:9px 14px;}
QPushButton:hover {background:#344964;}
QPushButton#primary {background:#65d6c3;color:#10212b;border:0;font-weight:bold;}
QPushButton#primary:hover {background:#86ead9;}
QFontComboBox,QComboBox {background:#27354a;border:1px solid #3a4c65;border-radius:6px;padding:7px;}
QAbstractItemView {background:#202c3e;color:white;selection-background-color:#3c627b;}
QScrollArea {border:0;}
QScrollBar:vertical {background:#111722;width:10px;margin:2px;}
QScrollBar::handle:vertical {background:#40536b;min-height:32px;border-radius:3px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QKeySequenceEdit {background:#27354a;border:1px solid #3a4c65;border-radius:6px;padding:5px;}
QKeySequenceEdit QLineEdit {background:transparent;border:0;}
QSlider::groove:horizontal {height:5px;background:#36445a;border-radius:2px;}
QSlider::sub-page:horizontal {background:#65d6c3;border-radius:2px;}
QSlider::handle:horizontal {background:#e5fff9;width:16px;margin:-6px 0;border-radius:8px;}
QCheckBox {spacing:9px;}
QCheckBox::indicator {width:16px;height:16px;border:1px solid #64758c;border-radius:4px;background:#222f42;}
QCheckBox::indicator:checked {background:#65d6c3;border:2px solid #9df1e4;}
'''


class SettingsWindow(QWidget):
    changed = Signal()
    pin_requested = Signal()
    startup_requested = Signal(bool)
    reset_requested = Signal()
    visibility_requested = Signal()
    shortcuts_requested = Signal(str, str)

    def __init__(self, settings, startup):
        super().__init__()
        self.settings = settings
        self.setWindowTitle('浮光时钟 · 设置')
        self.setMinimumWidth(460)
        self.setStyleSheet(STYLE)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        surface = QWidget()
        scroll.setWidget(surface)
        outer.addWidget(scroll)
        self.resize(500, min(820, QGuiApplication.primaryScreen().availableGeometry().height() - 60))
        layout = QVBoxLayout(surface)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(14)
        tag = QLabel('FLOATING CLOCK   /   01')
        tag.setObjectName('eyebrow')
        layout.addWidget(tag)
        title = QLabel('让时间，留在视线里。')
        title.setObjectName('title')
        layout.addWidget(title)
        subtitle = QLabel('轻量悬浮 · 实时预览 · 自动保存')
        subtitle.setObjectName('muted')
        layout.addWidget(subtitle)

        card = QFrame()
        card.setObjectName('card')
        content = QVBoxLayout(card)
        content.setContentsMargins(18, 16, 18, 16)
        content.setSpacing(16)
        content.addWidget(QLabel('时钟外观'))
        self.font_select = QFontComboBox()
        self.font_select.setCurrentFont(QFont(settings.font))
        self.font_select.currentFontChanged.connect(lambda font: self.change('font', font.family()))
        content.addWidget(self.font_select)
        self.size_slider = self.slider(content, '文字大小', 20, 180, settings.size, 'size', ' px')
        self.opacity_slider = self.slider(content, '文字不透明度', 10, 100, settings.opacity, 'opacity', '%')
        color_row = QHBoxLayout()
        color_row.addWidget(QLabel('文字颜色'))
        color_row.addStretch()
        self.color_button = QPushButton(settings.color)
        self.color_button.clicked.connect(self.choose_color)
        color_row.addWidget(self.color_button)
        content.addLayout(color_row)
        for label, name in [('粗体数字', 'bold'), ('显示秒数', 'seconds'), ('柔和阴影（提高背景上的辨识度）', 'shadow')]:
            box = QCheckBox(label)
            box.setChecked(getattr(settings, name))
            box.toggled.connect(lambda value, name=name: self.change(name, value))
            content.addWidget(box)
        layout.addWidget(card)

        self.pin_button = QPushButton()
        self.pin_button.setObjectName('primary')
        self.pin_button.clicked.connect(self.pin_requested.emit)
        layout.addWidget(self.pin_button)
        self.state_label = QLabel()
        self.state_label.setObjectName('muted')
        self.state_label.setWordWrap(True)
        layout.addWidget(self.state_label)
        self.startup = QCheckBox('登录 Windows 后自动启动')
        self.startup.setChecked(startup)
        self.startup.toggled.connect(self.startup_requested.emit)
        layout.addWidget(self.startup)
        actions = QHBoxLayout()
        show_button = QPushButton('显示 / 隐藏时钟')
        show_button.clicked.connect(self.visibility_requested.emit)
        reset_button = QPushButton('找回屏幕内')
        reset_button.clicked.connect(self.reset_requested.emit)
        actions.addWidget(show_button)
        actions.addWidget(reset_button)
        layout.addLayout(actions)
        shortcut_card = QFrame()
        shortcut_card.setObjectName('card')
        shortcuts = QVBoxLayout(shortcut_card)
        shortcuts.setContentsMargins(18, 16, 18, 16)
        shortcuts.addWidget(QLabel('全局快捷键'))
        self.pin_shortcut = QKeySequenceEdit(QKeySequence(settings.hotkey_pin))
        self.visibility_shortcut = QKeySequenceEdit(QKeySequence(settings.hotkey_visibility))
        for label, editor in [('固定 / 解锁', self.pin_shortcut), ('显示 / 隐藏', self.visibility_shortcut)]:
            editor.setMaximumSequenceLength(1)
            editor.setClearButtonEnabled(True)
            editor.setFinishingKeyCombinations([])
            editor.setAccessibleName(label + '快捷键')
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            row.addWidget(editor, 1)
            shortcuts.addLayout(row)
        shortcut_buttons = QHBoxLayout()
        self.apply_shortcuts_button = QPushButton('应用快捷键')
        self.apply_shortcuts_button.clicked.connect(self.request_shortcuts)
        reset_shortcuts = QPushButton('恢复默认')
        reset_shortcuts.clicked.connect(self.reset_shortcuts)
        shortcut_buttons.addWidget(self.apply_shortcuts_button)
        shortcut_buttons.addWidget(reset_shortcuts)
        shortcuts.addLayout(shortcut_buttons)
        self.shortcut_status = QLabel('点击输入框后按下组合键，再点击“应用快捷键”。')
        self.shortcut_status.setObjectName('muted')
        self.shortcut_status.setWordWrap(True)
        shortcuts.addWidget(self.shortcut_status)
        layout.addWidget(shortcut_card)
        self.help_text = help_text = QLabel()
        help_text.setObjectName('muted')
        help_text.setWordWrap(True)
        layout.addWidget(help_text)
        self.update_state()
        self.update_shortcut_hint()

    def request_shortcuts(self):
        self.apply_shortcuts_button.setFocus()
        self.shortcuts_requested.emit(self.pin_shortcut.keySequence().toString(QKeySequence.PortableText), self.visibility_shortcut.keySequence().toString(QKeySequence.PortableText))

    def reset_shortcuts(self):
        self.pin_shortcut.setKeySequence(QKeySequence(DEFAULT_PIN))
        self.visibility_shortcut.setKeySequence(QKeySequence(DEFAULT_VISIBILITY))
        self.request_shortcuts()

    def is_recording_shortcut(self, widget):
        return widget is not None and any(widget == editor or editor.isAncestorOf(widget) for editor in [self.pin_shortcut, self.visibility_shortcut])

    def shortcut_result(self, message, success):
        self.shortcut_status.setText(message)
        self.shortcut_status.setStyleSheet('color:#65d6c3;' if success else 'color:#ffaf96;')
        if success:
            self.pin_shortcut.setKeySequence(QKeySequence(self.settings.hotkey_pin))
            self.visibility_shortcut.setKeySequence(QKeySequence(self.settings.hotkey_visibility))
        self.update_shortcut_hint()

    def update_shortcut_hint(self):
        self.help_text.setText(f'{self.settings.hotkey_pin}  固定 / 解锁\n{self.settings.hotkey_visibility}  显示 / 隐藏\n关闭设置后仍在托盘运行；右键托盘图标可退出。\n游戏建议使用无边框窗口或窗口模式。')

    def slider(self, layout, label, minimum, maximum, value, field, suffix):
        row = QHBoxLayout()
        row.addWidget(QLabel(label))
        row.addStretch()
        amount = QLabel(f'{value}{suffix}')
        row.addWidget(amount)
        layout.addLayout(row)
        control = QSlider(Qt.Horizontal)
        control.setRange(minimum, maximum)
        control.setValue(value)
        def changed(value):
            amount.setText(f'{value}{suffix}')
            self.change(field, value)
        control.valueChanged.connect(changed)
        layout.addWidget(control)
        return control

    def change(self, name, value):
        setattr(self.settings, name, value)
        self.changed.emit()

    def choose_color(self):
        color = QColorDialog.getColor(QColor(self.settings.color), self, '选择时钟文字颜色')
        if color.isValid():
            self.color_button.setText(color.name().upper())
            self.change('color', color.name().upper())

    def update_state(self):
        self.pin_button.setText('解锁时钟 · 恢复拖动' if self.settings.pinned else '📌  固定时钟 · 只显示时间')
        self.state_label.setText('已固定：背景透明，鼠标可穿透。时间持续更新。' if self.settings.pinned else '编辑中：拖动时钟调整位置，点击图钉固定。')

    def closeEvent(self, event):
        event.ignore()
        self.hide()
