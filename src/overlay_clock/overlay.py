from datetime import datetime

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen, QCursor
from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton, QLabel, QApplication


class OverlayButton(QPushButton):
    """Use the same vector strokes for all overlay actions, independent of fonts."""
    def __init__(self, action, tooltip, parent=None):
        super().__init__(parent)
        self.action = action
        self.hover_suppressed = False
        self.keyboard_focus = False
        self.setFixedSize(30, 30)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)

    def enterEvent(self, event):
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.update()
        super().leaveEvent(event)

    def focusInEvent(self, event):
        self.keyboard_focus = event.reason() in (Qt.TabFocusReason, Qt.BacktabFocusReason, Qt.ShortcutFocusReason)
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event):
        self.keyboard_focus = False
        super().focusOutEvent(event)
        self.update()

    def hover_active(self):
        if self.hover_suppressed:
            return False
        mouse_hover = self.underMouse() and self.rect().contains(self.mapFromGlobal(QCursor.pos()))
        return self.keyboard_focus or (mouse_hover and not QApplication.mouseButtons() & Qt.LeftButton)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        hover = self.hover_active()
        pressed = self.isDown() and not self.hover_suppressed
        if hover or pressed:
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor('#33475b') if pressed else QColor('#26374a'))
            painter.drawRoundedRect(QRectF(1, 1, self.width()-2, self.height()-2), 7, 7)
        color = '#ffaaa6' if hover and self.action == 'hide' else '#79e5d2' if hover else '#a8b9cf'
        painter.setPen(QPen(QColor(color), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        painter.setBrush(Qt.NoBrush)
        painter.translate((self.width()-20)/2, (self.height()-20)/2)
        if self.action == 'settings':
            for y, x in [(4, 7), (10, 14), (16, 8)]:
                painter.drawLine(2, y, 18, y)
                painter.setBrush(QColor('#26374a') if hover else QColor('#121925'))
                painter.drawEllipse(QRectF(x-2, y-2, 4, 4))
        elif self.action == 'pin':
            painter.drawLine(7, 3, 13, 3)
            painter.drawLine(8, 3, 8, 10)
            painter.drawLine(12, 3, 12, 10)
            painter.drawLine(8, 10, 5, 13)
            painter.drawLine(5, 13, 15, 13)
            painter.drawLine(15, 13, 12, 10)
            painter.drawLine(10, 13, 10, 18)
        else:
            painter.drawLine(5, 5, 15, 15)
            painter.drawLine(15, 5, 5, 15)


class ClockOverlay(QWidget):
    settings_requested = Signal()
    pin_requested = Signal()
    hide_requested = Signal()
    position_changed = Signal(int, int)

    def __init__(self, settings):
        super().__init__()
        self.settings = settings
        self.drag_offset = None
        self.setWindowTitle('浮光时钟 · 悬浮窗')
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.toolbar = QWidget(self)
        row = QHBoxLayout(self.toolbar)
        row.setContentsMargins(10, 4, 8, 4)
        row.setSpacing(3)
        title = QLabel('浮光时钟')
        title.setStyleSheet('color:#8395ae;background:transparent;font-family:"Microsoft YaHei UI";font-size:10px;')
        row.addWidget(title)
        row.addStretch()
        self.settings_button = OverlayButton('settings', '打开设置', self.toolbar)
        self.settings_button.setObjectName('overlaySettingsButton')
        self.pin_button = OverlayButton('pin', '固定时钟', self.toolbar)
        self.hide_button = OverlayButton('hide', '隐藏时钟 · 可从托盘恢复', self.toolbar)
        self.settings_button.clicked.connect(lambda checked=False: self.settings_requested.emit())
        self.pin_button.clicked.connect(lambda checked=False: self.pin_requested.emit())
        self.hide_button.clicked.connect(lambda checked=False: self.hide_requested.emit())
        for button in [self.settings_button, self.pin_button, self.hide_button]:
            row.addWidget(button)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(250)
        self.apply()

    def update_shortcut_hint(self):
        hint = '固定位置并开启鼠标穿透 · ' + self.settings.hotkey_pin + ' 解锁'
        self.pin_button.setToolTip(hint)
        self.pin_button.setAccessibleName(hint)

    def clock_font(self):
        font = QFont(self.settings.font)
        font.setPixelSize(self.settings.size)
        font.setBold(self.settings.bold)
        return font

    def time_text(self):
        return datetime.now().strftime('%H:%M:%S' if self.settings.seconds else '%H:%M')

    def apply(self):
        pos = self.pos()
        flags = Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        if self.settings.pinned:
            flags |= Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus
        if self.windowFlags() != flags:
            self.setWindowFlags(flags)
        metrics = QFontMetrics(self.clock_font())
        # Reserve the widest digit, keeping the overlay still as seconds change.
        digit = max('0123456789', key=metrics.horizontalAdvance)
        sample = f'{digit}{digit}:{digit}{digit}' + (f':{digit}{digit}' if self.settings.seconds else '')
        self.text_height = metrics.height() + 16
        self.setFixedSize(max(190, metrics.horizontalAdvance(sample) + 36), self.text_height + (44 if not self.settings.pinned else 0))
        self.toolbar.setGeometry(0, 0, self.width(), 40)
        self.toolbar.setVisible(not self.settings.pinned)
        self.move(pos)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        top = 0 if self.settings.pinned else 40
        if not self.settings.pinned:
            painter.setPen(QPen(QColor('#344258'), 1))
            painter.setBrush(QColor(18, 25, 37, 240))
            painter.drawRoundedRect(QRectF(1, 1, self.width()-2, self.height()-2), 14, 14)
        font = self.clock_font()
        metrics = QFontMetrics(font)
        text = self.time_text()
        x = (self.width() - metrics.horizontalAdvance(text)) / 2
        baseline = top + 8 + metrics.ascent()
        path = QPainterPath()
        path.addText(x, baseline, font, text)
        painter.setOpacity(self.settings.opacity / 100)
        if self.settings.shadow:
            painter.setPen(QPen(QColor(0, 0, 0, 130), 3))
            painter.setBrush(QColor(0, 0, 0, 160))
            painter.drawPath(path.translated(1, 2))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(self.settings.color))
        painter.drawPath(path)

    def set_dragging(self, dragging):
        for button in [self.settings_button, self.pin_button, self.hide_button]:
            button.hover_suppressed = dragging
            if dragging:
                button.clearFocus()
            button.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.settings.pinned:
            self.drag_offset = event.globalPosition().toPoint() - self.pos()
            self.set_dragging(True)

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        if self.drag_offset is not None:
            self.drag_offset = None
            self.set_dragging(False)
            self.position_changed.emit(self.x(), self.y())

    def hideEvent(self, event):
        self.drag_offset = None
        self.set_dragging(False)
        super().hideEvent(event)

    def mouseDoubleClickEvent(self, event):
        self.settings_requested.emit()
