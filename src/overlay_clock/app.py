import logging
import sys

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .config import APP_NAME, Store, set_startup, startup_enabled
from .overlay import ClockOverlay
from .settings_ui import SettingsWindow
from .hotkeys import Hotkeys


def clock_icon():
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor('#182536'))
    painter.drawRoundedRect(0, 0, 64, 64, 16, 16)
    painter.setPen(QPen(QColor('#79e5d2'), 4, Qt.SolidLine, Qt.RoundCap))
    painter.drawEllipse(12, 12, 40, 40)
    painter.drawLine(32, 21, 32, 33)
    painter.drawLine(32, 33, 42, 38)
    painter.end()
    return QIcon(pixmap)


class Controller:
    def __init__(self, app, store=None, test=False):
        self.app = app
        self.store = store or Store()
        self.settings = self.store.load()
        # Pinning is a session choice; every fresh launch starts editable.
        self.settings.pinned = False
        self.overlay = ClockOverlay(self.settings)
        self.panel = SettingsWindow(self.settings, startup_enabled())
        self.panel.setWindowIcon(app.windowIcon())
        self.overlay.settings_requested.connect(lambda: QTimer.singleShot(0, self.show_settings))
        self.overlay.pin_requested.connect(self.toggle_pin)
        self.overlay.hide_requested.connect(self.toggle_visible)
        self.overlay.position_changed.connect(self.moved)
        self.panel.changed.connect(self.apply)
        self.panel.pin_requested.connect(self.toggle_pin)
        self.panel.startup_requested.connect(self.startup)
        self.panel.reset_requested.connect(self.reset_position)
        self.panel.visibility_requested.connect(self.toggle_visible)
        self.panel.shortcuts_requested.connect(self.set_shortcuts)
        self.save_timer = QTimer()
        self.save_timer.setSingleShot(True)
        self.save_timer.timeout.connect(self.save)
        self.panel.page_changed.connect(lambda page: self.save_timer.start(300))
        self.tray = QSystemTrayIcon(app.windowIcon(), app)
        self.tray.setToolTip('浮光时钟 · 双击打开设置')
        self.menu = QMenu()
        self.menu.addAction('打开设置', self.show_settings)
        self.pin_action = self.menu.addAction('', self.toggle_pin)
        self.visibility_action = self.menu.addAction('', self.toggle_visible)
        self.menu.addAction('找回时钟到屏幕内', self.reset_position)
        self.update_shortcut_labels()
        self.menu.addSeparator()
        self.menu.addAction('退出浮光时钟', self.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self.tray_activated)
        self.hotkeys = None
        if not test:
            self.tray.show()
            self.hotkeys = Hotkeys(self)
            app.installNativeEventFilter(self.hotkeys)
        app.focusChanged.connect(self.focus_changed)
        self.restore_position()
        self.overlay.show()
        app.screenRemoved.connect(lambda screen: QTimer.singleShot(0, self.restore_position))
        app.aboutToQuit.connect(self.cleanup)

    def tray_activated(self, reason):
        if reason == QSystemTrayIcon.DoubleClick:
            self.show_settings()

    def show_settings(self):
        # The clock and borderless games may be topmost. The settings must be
        # visible above them, and recover if a previously used monitor is gone.
        self.panel.showNormal()
        screens = self.app.screens()
        frame = self.panel.frameGeometry()
        screen = next((screen for screen in screens if screen.availableGeometry().contains(frame)), None)
        if screen is None:
            screen = self.app.screenAt(self.overlay.frameGeometry().center()) or self.app.primaryScreen()
            area = screen.availableGeometry()
            self.panel.resize(min(self.panel.width(), area.width()), min(self.panel.height(), area.height()))
            frame = self.panel.frameGeometry()
            self.panel.move(area.left() + max(0, (area.width()-frame.width())//2),
                            area.top() + max(0, (area.height()-frame.height())//2))
        self.panel.raise_()
        self.panel.activateWindow()
        if self.panel.windowHandle():
            self.panel.windowHandle().requestActivate()

    def focus_changed(self, old, current):
        if self.hotkeys:
            was_suspended = self.hotkeys.suspended
            self.hotkeys.set_suspended(self.panel.is_recording_shortcut(current))
            if was_suspended and not self.hotkeys.suspended and self.hotkeys.failed:
                self.panel.shortcut_result('以下快捷键暂不可用：' + '、'.join(self.hotkeys.failed) + '。请更换后应用。', False)

    def update_shortcut_labels(self):
        self.pin_action.setText('固定 / 解锁    ' + self.settings.hotkey_pin)
        self.visibility_action.setText('显示 / 隐藏    ' + self.settings.hotkey_visibility)
        self.overlay.update_shortcut_hint()

    def set_shortcuts(self, pin, visibility):
        try:
            pin, visibility = self.hotkeys.configure(pin, visibility)
        except ValueError as error:
            self.panel.shortcut_result(str(error), False)
            return
        self.settings.hotkey_pin, self.settings.hotkey_visibility = pin, visibility
        self.update_shortcut_labels()
        self.panel.shortcut_result('快捷键已生效并保存。', True)
        self.save()

    def activate_clock(self):
        self.settings.pinned = False
        self.apply()
        self.overlay.show()
        self.panel.hide()

    def save(self):
        try:
            self.store.save(self.settings)
        except OSError:
            logging.exception('Could not save settings')
            self.tray.showMessage(APP_NAME, '设置保存失败，请检查用户目录的写入权限。')

    def apply(self):
        visible = self.overlay.isVisible()
        self.overlay.apply()
        self.restore_position()
        if visible:
            self.overlay.show()
        self.panel.update_state()
        self.save_timer.start(300)

    def toggle_pin(self):
        self.settings.pinned = not self.settings.pinned
        self.apply()
        self.overlay.show()

    def toggle_visible(self):
        self.overlay.setVisible(not self.overlay.isVisible())

    def moved(self, x, y):
        self.settings.x, self.settings.y = x, y
        self.restore_position()
        self.save_timer.start(300)

    def restore_position(self):
        target = QPoint(self.settings.x, self.settings.y)
        screens = self.app.screens()
        screen = next((s for s in screens if s.availableGeometry().contains(target)), self.app.primaryScreen())
        rect = screen.availableGeometry()
        x = max(rect.left(), min(self.settings.x, rect.right() - self.overlay.width() + 1))
        y = max(rect.top(), min(self.settings.y, rect.bottom() - self.overlay.height() + 1))
        self.overlay.move(x, y)
        self.settings.x, self.settings.y = x, y

    def reset_position(self):
        rect = self.app.primaryScreen().availableGeometry()
        self.settings.x, self.settings.y = rect.left() + 60, rect.top() + 60
        self.restore_position()
        self.overlay.show()
        self.save()

    def startup(self, enabled):
        try:
            set_startup(enabled)
        except OSError as error:
            self.panel.startup.blockSignals(True)
            self.panel.startup.setChecked(startup_enabled())
            self.panel.startup.blockSignals(False)
            QMessageBox.warning(self.panel, '开机启动设置失败', str(error))

    def cleanup(self):
        self.save_timer.stop()
        self.save()
        if self.hotkeys:
            self.app.focusChanged.disconnect(self.focus_changed)
            self.app.removeNativeEventFilter(self.hotkeys)
            self.hotkeys.close()
        self.tray.hide()

    def quit(self):
        self.app.quit()


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(clock_icon())
    if '--self-test' in sys.argv:
        from .self_test import run
        return run(app)
    log_dir = Store().path.parent
    log_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(filename=log_dir / 'clock.log', level=logging.WARNING, encoding='utf-8')
    socket = QLocalSocket()
    socket.connectToServer('FloatingClock.Local.v1')
    if socket.waitForConnected(500):
        socket.write(b'activate')
        socket.flush()
        socket.waitForBytesWritten(500)
        return 0
    server = QLocalServer()
    QLocalServer.removeServer('FloatingClock.Local.v1')
    if not server.listen('FloatingClock.Local.v1'):
        QMessageBox.warning(None, APP_NAME, '无法建立单实例服务，请稍后重试。')
        return 1
    controller = Controller(app)
    def activate():
        client = server.nextPendingConnection()
        if client:
            client.disconnectFromServer()
            client.deleteLater()
        controller.activate_clock()
    server.newConnection.connect(activate)
    if controller.hotkeys.failed:
        controller.tray.showMessage(APP_NAME, '快捷键被占用：' + '、'.join(controller.hotkeys.failed) + '。可从托盘解锁。')
    return app.exec()
