from datetime import datetime

from PySide6.QtCore import Qt, Signal, QTimer, QSize, QRectF, QUrl
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QKeySequence, QGuiApplication,
    QPainter, QPainterPath, QPen, QPixmap, QIcon, QDesktopServices, QPalette)
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QFontComboBox, QFrame,
    QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget,
    QKeySequenceEdit, QScrollArea, QStackedWidget, QButtonGroup, QComboBox,
    QInputDialog, QMessageBox)
from .hotkeys import DEFAULT_PIN, DEFAULT_VISIBILITY
from .themes import (all_themes, find_theme, snapshot, apply_theme, save_custom,
                     update_custom, rename_custom, delete_custom)

VERSION = '1.3.2'
REPOSITORY = 'https://github.com/2317288517/FloatingClock'
PAGES = [
    ('system', '系统', '启动与运行', '设置启动方式，管理悬浮时钟的位置与状态。'),
    ('appearance', '时钟外观', '时钟外观', '调整数字的样式，实时预览每一次变化。'),
    ('shortcuts', '快捷键', '快捷键', '为常用操作设置顺手的全局组合键。'),
    ('about', '关于', '关于浮光时钟', '让时间，留在视线里。'),
]
STYLE = '''
QWidget {background:#111722;color:#e8edf7;font-family:"Microsoft YaHei UI";font-size:13px;}
QFrame#sidebar {background:#0c121d;border-right:1px solid #233045;}
QFrame#sidebar QLabel {background:transparent;}
QLabel#brand {font-size:20px;font-weight:bold;}
QLabel#eyebrow {color:#65d6c3;font-size:10px;}
QLabel#title {font-size:26px;font-weight:bold;}
QLabel#muted {color:#96a6bd;font-size:12px;}
QLabel#section {font-weight:bold;font-size:14px;}
QFrame#card {background:#1a2332;border:1px solid #2c394d;border-radius:12px;}
QFrame#card QLabel,QFrame#card QCheckBox {background:transparent;}
QPushButton {background:#27354a;border:1px solid #3a4c65;border-radius:7px;padding:8px 14px;}
QPushButton:hover {background:#344964;}
QPushButton:disabled {background:#202b3b;color:#65738a;border-color:#2b384b;}
QPushButton:focus {border:1px solid #65d6c3;}
QPushButton#primary {background:#65d6c3;color:#10212b;border:0;font-weight:bold;}
QPushButton#primary:hover {background:#86ead9;}
QPushButton#navigation {background:transparent;border:0;text-align:left;padding:13px 16px;font-size:14px;color:#a6b5cc;}
QPushButton#navigation:hover {background:#192638;}
QPushButton#navigation:checked {background:#203f45;color:#8ce7d8;font-weight:bold;}
QFontComboBox,QComboBox {background:#27354a;border:1px solid #3a4c65;border-radius:6px;padding:7px;}
QAbstractItemView {background:#202c3e;color:white;selection-background-color:#3c627b;}
QScrollArea {border:0;}
QScrollBar:vertical {background:#111722;width:10px;margin:2px;}
QScrollBar::handle:vertical {background:#40536b;min-height:32px;border-radius:3px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QKeySequenceEdit {background:#27354a;border:1px solid #3a4c65;border-radius:6px;padding:7px;}
QKeySequenceEdit QLineEdit {background:transparent;border:0;}
QSlider::groove:horizontal {height:5px;background:#36445a;border-radius:2px;}
QSlider::sub-page:horizontal {background:#65d6c3;border-radius:2px;}
QSlider::handle:horizontal {background:#e5fff9;width:16px;margin:-6px 0;border-radius:8px;}
QCheckBox {spacing:9px;}
QCheckBox::indicator {width:16px;height:16px;border:1px solid #64758c;border-radius:4px;background:#222f42;}
QCheckBox::indicator:checked {background:#65d6c3;border:2px solid #9df1e4;}
'''


def configure_combo_popup(combo):
    # Popup windows can pick up the Windows light palette or a parent's
    # transparent background rule. Give the actual item view its own style.
    view = combo.view()
    palette = view.palette()
    colors = {
        QPalette.Base: '#202c3e', QPalette.AlternateBase: '#202c3e',
        QPalette.Window: '#202c3e', QPalette.Button: '#202c3e',
        QPalette.Text: '#e8edf7', QPalette.WindowText: '#e8edf7',
        QPalette.ButtonText: '#e8edf7', QPalette.Highlight: '#355e72',
        QPalette.HighlightedText: '#ffffff',
    }
    for group in [QPalette.Active, QPalette.Inactive, QPalette.Disabled]:
        for role, value in colors.items():
            palette.setColor(group, role, QColor(value))
    view.setPalette(palette)
    view.viewport().setPalette(palette)
    view.viewport().setAutoFillBackground(True)
    view.setStyleSheet("""
        QAbstractItemView {background-color:#202c3e;color:#e8edf7;
            selection-background-color:#355e72;selection-color:#ffffff;
            border:1px solid #40536b;outline:0;}
        QAbstractItemView::item {background-color:#202c3e;color:#e8edf7;
            min-height:24px;padding:3px 8px;}
        QAbstractItemView::item:selected,QAbstractItemView::item:hover {
            background-color:#355e72;color:#ffffff;}
    """)


def text_label(text, style=None):
    widget = QLabel(text)
    if style:
        widget.setObjectName(style)
    widget.setWordWrap(True)
    return widget


def nav_icon(kind):
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(QColor('#8dc7c3'), 1.7, Qt.SolidLine, Qt.RoundCap))
    if kind == 'system':
        for y, x in [(6, 9), (12, 16), (18, 7)]:
            painter.drawLine(3, y, 21, y)
            painter.setBrush(QColor('#0c121d'))
            painter.drawEllipse(QRectF(x - 2, y - 2, 4, 4))
    elif kind == 'appearance':
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        painter.drawLine(12, 6, 12, 12)
        painter.drawLine(12, 12, 17, 15)
    elif kind == 'shortcuts':
        painter.drawRoundedRect(QRectF(2, 5, 20, 14), 3, 3)
        for x in [6, 10, 14, 18]:
            painter.drawPoint(x, 10)
        painter.drawLine(7, 15, 17, 15)
    else:
        painter.drawEllipse(QRectF(3, 3, 18, 18))
        painter.drawPoint(12, 8)
        painter.drawLine(12, 11, 12, 17)
    painter.end()
    return QIcon(pixmap)


class ClockPreview(QWidget):
    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.setMinimumHeight(130)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(250)

    def preview_font(self):
        font = QFont(self.settings.font)
        font.setPixelSize(self.settings.size)
        font.setBold(self.settings.bold)
        return font

    def preview_text(self):
        return datetime.now().strftime('%H:%M:%S' if self.settings.seconds else '%H:%M')

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor('#101a28'))
        painter.drawRoundedRect(QRectF(self.rect()), 9, 9)
        font = self.preview_font()
        metrics = QFontMetricsF(font)
        text = self.preview_text()
        width = metrics.horizontalAdvance(text)
        scale = min(1.0, (self.width()-40)/max(width, 1), (self.height()-28)/metrics.height())
        painter.translate(self.width()/2, self.height()/2)
        painter.scale(scale, scale)
        path = QPainterPath()
        path.addText(-width/2, (metrics.ascent()-metrics.descent())/2, font, text)
        painter.setOpacity(self.settings.opacity/100)
        if self.settings.shadow:
            painter.setPen(QPen(QColor(0, 0, 0, 130), 3))
            painter.setBrush(QColor(0, 0, 0, 160))
            painter.drawPath(path.translated(1, 2))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(self.settings.color))
        painter.drawPath(path)


class SettingsWindow(QWidget):
    changed = Signal()
    page_changed = Signal(str)
    pin_requested = Signal()
    startup_requested = Signal(bool)
    reset_requested = Signal()
    visibility_requested = Signal()
    shortcuts_requested = Signal(str, str)

    def __init__(self, settings, startup):
        super().__init__()
        self.settings = settings
        self.setWindowTitle('浮光时钟 · 设置')
        self.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        self.setMinimumSize(760, 500)
        available = QGuiApplication.primaryScreen().availableGeometry()
        self.resize(min(900, available.width()-40), min(650, available.height()-60))
        self.setStyleSheet(STYLE)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.sidebar = QFrame()
        self.sidebar.setObjectName('sidebar')
        self.sidebar.setFixedWidth(180)
        navigation = QVBoxLayout(self.sidebar)
        navigation.setContentsMargins(14, 28, 14, 20)
        navigation.setSpacing(8)
        navigation.addWidget(text_label('浮光时钟', 'brand'))
        navigation.addWidget(text_label('FLOATING CLOCK', 'eyebrow'))
        navigation.addSpacing(24)
        self.nav_group = QButtonGroup(self)
        self.nav_buttons = {}
        for index, (key, name, title, description) in enumerate(PAGES):
            button = QPushButton('  ' + name)
            button.setObjectName('navigation')
            button.setCheckable(True)
            button.setIcon(nav_icon(key))
            button.setIconSize(QSize(22, 22))
            button.setAccessibleName(name)
            self.nav_group.addButton(button, index)
            self.nav_buttons[key] = button
            navigation.addWidget(button)
        self.nav_group.idClicked.connect(lambda index: self.select_page(PAGES[index][0]))
        navigation.addStretch()
        navigation.addWidget(text_label('外观设置自动保存', 'muted'))
        navigation.addWidget(text_label('v' + VERSION, 'muted'))
        outer.addWidget(self.sidebar)
        right = QVBoxLayout()
        right.setContentsMargins(28, 26, 22, 16)
        right.setSpacing(9)
        self.page_title = text_label('', 'title')
        self.page_description = text_label('', 'muted')
        right.addWidget(self.page_title)
        right.addWidget(self.page_description)
        right.addSpacing(12)
        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        outer.addLayout(right, 1)
        self.page_scrolls = {}
        builders = [self.build_system, self.build_appearance, self.build_shortcuts, self.build_about]
        for (key, *_), build in zip(PAGES, builders):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            surface = QWidget()
            content = QVBoxLayout(surface)
            content.setContentsMargins(0, 0, 8, 4)
            content.setSpacing(16)
            build(content, startup) if key == 'system' else build(content)
            content.addStretch()
            scroll.setWidget(surface)
            self.page_scrolls[key] = scroll
            self.stack.addWidget(scroll)
        self.update_state()
        self.update_shortcut_hint()
        self.select_page(settings.settings_page)

    def select_page(self, key):
        index = next((i for i, page in enumerate(PAGES) if page[0] == key), 0)
        key, _, title, description = PAGES[index]
        self.stack.setCurrentIndex(index)
        self.nav_buttons[key].setChecked(True)
        self.page_title.setText(title)
        self.page_description.setText(description)
        if self.settings.settings_page != key:
            self.settings.settings_page = key
            self.page_changed.emit(key)

    def card(self, layout, title):
        card = QFrame()
        card.setObjectName('card')
        body = QVBoxLayout(card)
        body.setContentsMargins(20, 18, 20, 18)
        body.setSpacing(16)
        body.addWidget(text_label(title, 'section'))
        layout.addWidget(card)
        return body

    def row(self, layout, name, control):
        row = QHBoxLayout()
        row.setSpacing(18)
        text = text_label(name)
        text.setMinimumWidth(96)
        row.addWidget(text, 1)
        row.addWidget(control, 2)
        layout.addLayout(row)

    def build_system(self, layout, startup):
        card = self.card(layout, '启动与后台运行')
        self.startup = QCheckBox('登录 Windows 后自动启动')
        self.startup.setChecked(startup)
        self.startup.toggled.connect(self.startup_requested.emit)
        card.addWidget(self.startup)
        card.addWidget(text_label('每次启动只显示非固定时钟；设置窗口由齿轮或托盘打开。', 'muted'))
        card.addWidget(text_label('关闭设置后仍在托盘运行。需要退出时，请右键托盘图标选择“退出浮光时钟”。', 'muted'))
        clock = self.card(layout, '时钟操作')
        self.pin_button = QPushButton()
        self.pin_button.setObjectName('primary')
        self.pin_button.clicked.connect(self.pin_requested.emit)
        self.row(clock, '固定状态', self.pin_button)
        self.state_label = text_label('', 'muted')
        clock.addWidget(self.state_label)
        self.show_button = QPushButton('显示 / 隐藏')
        self.show_button.clicked.connect(self.visibility_requested.emit)
        self.row(clock, '时钟显示', self.show_button)
        self.reset_button = QPushButton('找回屏幕内')
        self.reset_button.clicked.connect(self.reset_requested.emit)
        self.row(clock, '时钟位置', self.reset_button)
        self.help_text = text_label('', 'muted')
        layout.addWidget(self.help_text)

    def build_appearance(self, layout):
        self.build_theme_picker(layout)
        self.slider_values = {}
        card = self.card(layout, '实时预览')
        self.preview = ClockPreview(self.settings)
        card.addWidget(self.preview)
        card.addWidget(text_label('调整后自动保存，并同步到悬浮时钟。较大的文字会在预览区域内缩放展示。', 'muted'))
        appearance = self.card(layout, '数字样式')
        self.font_select = QFontComboBox()
        configure_combo_popup(self.font_select)
        self.font_select.setCurrentFont(QFont(self.settings.font))
        self.font_select.currentFontChanged.connect(lambda font: self.change('font', font.family()))
        self.row(appearance, '字体', self.font_select)
        self.size_slider = self.slider(appearance, '文字大小', 20, 180, self.settings.size, 'size', ' px')
        self.opacity_slider = self.slider(appearance, '不透明度', 10, 100, self.settings.opacity, 'opacity', '%')
        self.color_button = QPushButton(self.settings.color)
        self.color_button.clicked.connect(self.choose_color)
        self.row(appearance, '文字颜色', self.color_button)
        self.option_checks = {}
        for name, field in [('粗体数字', 'bold'), ('显示秒数', 'seconds'), ('柔和阴影', 'shadow')]:
            box = QCheckBox('启用')
            box.setChecked(getattr(self.settings, field))
            box.toggled.connect(lambda value, field=field: self.change(field, value))
            self.option_checks[field] = box
            self.row(appearance, name, box)
        self.refresh_theme_choices()

    def build_theme_picker(self, layout):
        card = self.card(layout, '时钟配置 · 主题')
        selection = QWidget()
        selection.setObjectName('themePickerRow')
        selection.setStyleSheet('QWidget#themePickerRow {background:transparent;}')
        row = QHBoxLayout(selection)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        self.theme_select = QComboBox()
        configure_combo_popup(self.theme_select)
        self.theme_select.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.theme_select.setMinimumContentsLength(10)
        self.theme_select.setAccessibleName('时钟主题')
        self.theme_select.currentIndexChanged.connect(self.activate_theme)
        self.apply_theme_button = QPushButton('应用')
        self.apply_theme_button.clicked.connect(self.activate_theme)
        row.addWidget(self.theme_select, 1)
        row.addWidget(self.apply_theme_button)
        self.row(card, '选择主题', selection)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.save_theme_button = QPushButton('另存为主题')
        self.save_theme_button.setObjectName('primary')
        self.update_theme_button = QPushButton('更新主题')
        self.rename_theme_button = QPushButton('重命名')
        self.delete_theme_button = QPushButton('删除')
        self.save_theme_button.clicked.connect(self.save_theme_as)
        self.update_theme_button.clicked.connect(self.update_saved_theme)
        self.rename_theme_button.clicked.connect(self.rename_saved_theme)
        self.delete_theme_button.clicked.connect(self.delete_saved_theme)
        for button in [self.save_theme_button, self.update_theme_button, self.rename_theme_button, self.delete_theme_button]:
            actions.addWidget(button)
        card.addLayout(actions)
        self.theme_status = text_label('', 'muted')
        card.addWidget(self.theme_status)

    def refresh_theme_choices(self):
        previous = self.theme_select.blockSignals(True)
        try:
            self.theme_select.clear()
            self.theme_select.addItem('当前外观（未关联主题）', '')
            for theme in all_themes(self.settings):
                prefix = '预设 · ' if theme['id'].startswith('preset:') else '自定义 · '
                self.theme_select.addItem(prefix + theme['name'], theme['id'])
            index = self.theme_select.findData(self.settings.theme_id)
            self.theme_select.setCurrentIndex(max(0, index))
        finally:
            self.theme_select.blockSignals(previous)
        self.update_theme_state()

    def update_theme_state(self):
        theme = find_theme(self.settings, self.settings.theme_id)
        custom = theme is not None and theme['id'].startswith('custom:')
        dirty = theme is not None and theme['appearance'] != snapshot(self.settings)
        self.update_theme_button.setEnabled(custom and dirty)
        self.rename_theme_button.setEnabled(custom)
        self.delete_theme_button.setEnabled(custom)
        self.apply_theme_button.setEnabled(theme is not None)
        self.theme_status.setStyleSheet('color:#96a6bd;')
        if theme is None:
            self.theme_status.setText('当前外观可另存为自定义主题；选择预设主题立即应用。')
        elif dirty:
            self.theme_status.setText('当前外观已修改。' + ('可更新此主题或另存为新主题。' if custom else '预设主题只读，可另存为自定义主题。'))
        else:
            self.theme_status.setText('已应用“' + theme['name'] + '”。主题包含字体、大小、颜色、不透明度、粗体、秒数和阴影。')

    def sync_appearance_controls(self):
        controls = [self.font_select, self.size_slider, self.opacity_slider, *self.option_checks.values()]
        states = [control.blockSignals(True) for control in controls]
        try:
            self.font_select.setCurrentFont(QFont(self.settings.font))
            self.size_slider.setValue(self.settings.size)
            self.opacity_slider.setValue(self.settings.opacity)
            self.color_button.setText(self.settings.color)
            for field, box in self.option_checks.items():
                box.setChecked(getattr(self.settings, field))
            for field, (amount, suffix) in self.slider_values.items():
                amount.setText(str(getattr(self.settings, field)) + suffix)
        finally:
            for control, state in zip(controls, states):
                control.blockSignals(state)
        self.preview.update()

    def activate_theme(self, *args):
        key = self.theme_select.currentData()
        try:
            if key:
                apply_theme(self.settings, key)
                self.sync_appearance_controls()
            else:
                self.settings.theme_id = ''
            self.update_theme_state()
            self.changed.emit()
        except ValueError as error:
            self.theme_error(error)

    def theme_error(self, error):
        self.theme_status.setText(str(error))
        self.theme_status.setStyleSheet('color:#ffaf96;')

    def save_theme_as(self):
        existing = {item['name'] for item in all_themes(self.settings)}
        number = 1
        while '我的主题 ' + str(number) in existing:
            number += 1
        name, accepted = QInputDialog.getText(self, '另存为主题', '主题名称（1–32 个字符）', text='我的主题 ' + str(number))
        if accepted:
            try:
                save_custom(self.settings, name)
                self.refresh_theme_choices()
                self.changed.emit()
            except ValueError as error:
                self.theme_error(error)

    def update_saved_theme(self):
        try:
            update_custom(self.settings, self.settings.theme_id)
            self.update_theme_state()
            self.changed.emit()
        except ValueError as error:
            self.theme_error(error)

    def rename_saved_theme(self):
        theme = find_theme(self.settings, self.settings.theme_id)
        if theme is None or not theme['id'].startswith('custom:'):
            return
        name, accepted = QInputDialog.getText(self, '重命名主题', '新的主题名称（1–32 个字符）', text=theme['name'])
        if accepted:
            try:
                rename_custom(self.settings, theme['id'], name)
                self.refresh_theme_choices()
                self.changed.emit()
            except ValueError as error:
                self.theme_error(error)

    def delete_saved_theme(self):
        theme = find_theme(self.settings, self.settings.theme_id)
        if theme is None or not theme['id'].startswith('custom:'):
            return
        answer = QMessageBox.question(self, '删除自定义主题', '删除“' + theme['name'] + '”？当前时钟外观会保留。', QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if answer == QMessageBox.Yes:
            delete_custom(self.settings, theme['id'])
            self.refresh_theme_choices()
            self.changed.emit()

    def build_shortcuts(self, layout):
        card = self.card(layout, '全局快捷键')
        card.addWidget(text_label('点击输入框后直接按下组合键，再点击“应用快捷键”。', 'muted'))
        self.pin_shortcut = QKeySequenceEdit(QKeySequence(self.settings.hotkey_pin))
        self.visibility_shortcut = QKeySequenceEdit(QKeySequence(self.settings.hotkey_visibility))
        for name, editor in [('固定 / 解锁', self.pin_shortcut), ('显示 / 隐藏', self.visibility_shortcut)]:
            editor.setMaximumSequenceLength(1)
            editor.setClearButtonEnabled(True)
            editor.setFinishingKeyCombinations([])
            editor.setAccessibleName(name + '快捷键')
            self.row(card, name, editor)
        actions = QHBoxLayout()
        actions.addStretch()
        self.reset_shortcuts_button = QPushButton('恢复默认')
        self.reset_shortcuts_button.clicked.connect(self.reset_shortcuts)
        self.apply_shortcuts_button = QPushButton('应用快捷键')
        self.apply_shortcuts_button.setObjectName('primary')
        self.apply_shortcuts_button.clicked.connect(self.request_shortcuts)
        actions.addWidget(self.reset_shortcuts_button)
        actions.addWidget(self.apply_shortcuts_button)
        card.addLayout(actions)
        self.shortcut_status = text_label('应用成功后自动保存，下次启动继续使用。', 'muted')
        card.addWidget(self.shortcut_status)
        hints = self.card(layout, '组合键说明')
        hints.addWidget(text_label('支持 Ctrl、Alt、Shift 配合字母、数字、功能键、方向键和导航键。功能键也可单独使用。', 'muted'))
        hints.addWidget(text_label('两项操作不能使用相同组合。发生占用冲突时会保留原快捷键。录入期间，全局快捷键暂时停用。', 'muted'))
        hints.addWidget(text_label('F12 为系统保留键；不支持 Windows 键和数字小键盘。', 'muted'))

    def build_about(self, layout):
        product = self.card(layout, '浮光时钟')
        product.addWidget(text_label('版本 ' + VERSION))
        product.addWidget(text_label('Windows 透明悬浮时钟。支持置顶、鼠标穿透、外观调整和自定义快捷键。', 'muted'))
        product.addWidget(text_label('游戏建议使用窗口化或无边框模式，独占全屏覆盖不保证。', 'muted'))
        links = self.card(layout, '项目与更新')
        for name, caption, url in [('项目仓库', '打开 GitHub', REPOSITORY),
                                  ('下载更新', '前往发布页', REPOSITORY + '/releases/latest'),
                                  ('第三方说明', '查看说明与许可证', REPOSITORY + '/blob/main/docs/第三方说明.txt')]:
            button = QPushButton(caption)
            button.clicked.connect(lambda checked=False, url=url: QDesktopServices.openUrl(QUrl(url)))
            self.row(links, name, button)
        links.addWidget(text_label('下载更新会打开浏览器，你可以自行选择需要的版本。', 'muted'))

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
        self.help_text.setText(f'{self.settings.hotkey_pin}  固定 / 解锁\n{self.settings.hotkey_visibility}  显示 / 隐藏\n游戏建议使用无边框窗口或窗口模式。')

    def slider(self, layout, name, minimum, maximum, value, field, suffix):
        container = QWidget()
        container.setStyleSheet('background:transparent;')
        row = QHBoxLayout(container)
        row.setContentsMargins(0, 4, 0, 4)
        row.setSpacing(12)
        control = QSlider(Qt.Horizontal)
        control.setRange(minimum, maximum)
        control.setValue(value)
        amount = QLabel(f'{value}{suffix}')
        amount.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        amount.setFixedWidth(54)
        self.slider_values[field] = (amount, suffix)
        row.addWidget(control, 1)
        row.addWidget(amount)
        def changed(value):
            amount.setText(f'{value}{suffix}')
            self.change(field, value)
        control.valueChanged.connect(changed)
        self.row(layout, name, container)
        return control

    def change(self, name, value):
        setattr(self.settings, name, value)
        self.preview.update()
        self.update_theme_state()
        self.changed.emit()

    def choose_color(self):
        color = QColorDialog.getColor(QColor(self.settings.color), self, '选择时钟文字颜色')
        if color.isValid():
            self.color_button.setText(color.name().upper())
            self.change('color', color.name().upper())

    def update_state(self):
        self.pin_button.setText('解锁时钟' if self.settings.pinned else '固定时钟')
        self.state_label.setText('已固定：背景透明，鼠标可穿透。时间持续更新。' if self.settings.pinned else '未固定：拖动时钟调整位置，点击图钉固定。')

    def closeEvent(self, event):
        event.ignore()
        self.hide()
