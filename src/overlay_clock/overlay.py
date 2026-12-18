from datetime import datetime

from PySide6.QtCore import QPoint, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget, QHBoxLayout, QPushButton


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
        row.setContentsMargins(10, 0, 10, 0)
        for text, tip, signal in [('⚙', '外观与设置', self.settings_requested), ('pin', '固定位置并开启鼠标穿透 · Ctrl+Alt+F8 解锁', self.pin_requested), ('×', '隐藏时钟 · 可从托盘恢复', self.hide_requested)]:
            button = QPushButton(text)
            if text == 'pin':
                self.pin_button = button
                icon = QPixmap(24, 24)
                icon.fill(Qt.transparent)
                pen = QPainter(icon)
                pen.setRenderHint(QPainter.Antialiasing)
                pen.setPen(QPen(QColor('#bac9de'), 2, Qt.SolidLine, Qt.RoundCap))
                pen.drawLine(8, 4, 16, 4)
                pen.drawLine(9, 4, 9, 11)
                pen.drawLine(15, 4, 15, 11)
                pen.drawLine(9, 11, 6, 15)
                pen.drawLine(6, 15, 18, 15)
                pen.drawLine(18, 15, 15, 11)
                pen.drawLine(12, 15, 12, 22)
                pen.end()
                button.setText('')
                button.setIcon(QIcon(icon))
            button.setAccessibleName(tip)
            button.setToolTip(tip)
            button.setFixedSize(34, 30)
            button.clicked.connect(signal.emit)
            row.addWidget(button)
        self.toolbar.setStyleSheet('QPushButton {color:#bac9de;background:transparent;border:0;border-radius:7px;font-size:22px;} QPushButton:hover {background:#35445a;color:white;}')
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
        self.setFixedSize(max(178, metrics.horizontalAdvance(sample) + 36), self.text_height + (44 if not self.settings.pinned else 0))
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

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton and not self.settings.pinned:
            self.drag_offset = event.globalPosition().toPoint() - self.pos()

    def mouseMoveEvent(self, event):
        if self.drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self.drag_offset)

    def mouseReleaseEvent(self, event):
        if self.drag_offset is not None:
            self.drag_offset = None
            self.position_changed.emit(self.x(), self.y())

    def mouseDoubleClickEvent(self, event):
        self.settings_requested.emit()
