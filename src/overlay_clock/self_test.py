"""Integration checks, also runnable inside the frozen EXE without changing user settings."""
import ctypes
import json
import sys
import tempfile
import traceback
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton, QWidget

from .config import Settings, Store


def run(app):
    from .app import Controller, Hotkeys
    out = Path(sys.argv[sys.argv.index('--self-test') + 1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    checks = []
    controller = None
    exit_code = 0
    try:
        with tempfile.TemporaryDirectory() as directory:
            store = Store(Path(directory) / 'settings.json')
            assert store.load() == Settings()
            store.path.write_text('{broken', encoding='utf-8')
            assert store.load() == Settings()
            store.path.write_text('{"size":999,"opacity":0,"color":"#ZZZZZZ"}', encoding='utf-8')
            assert store.load() == Settings()
            config = Settings(size=72, opacity=60, color='#65D6C3', pinned=True, x=-99999, y=-99999)
            store.save(config)
            assert store.load() == config
            checks.append('configuration round trip, invalid values and damaged JSON')
            controller = Controller(app, store, test=True)
            assert not controller.settings.pinned
            assert controller.overlay.isVisible() and not controller.panel.isVisible()
            checks.append('launch ignores previously saved pin state and keeps settings hidden')
            controller.toggle_pin()
            controller.show_settings()
            controller.overlay.hide()
            controller.activate_clock()
            assert not controller.settings.pinned and controller.overlay.isVisible()
            assert not controller.panel.isVisible()
            checks.append('reopening shows an unpinned clock without opening settings')
            controller.show_settings()
            app.processEvents()
            assert app.primaryScreen().availableGeometry().contains(controller.overlay.geometry())
            checks.append('off-screen position recovery')
            controller.panel.size_slider.setValue(84)
            controller.panel.opacity_slider.setValue(75)
            app.processEvents()
            assert controller.settings.size == 84 and controller.settings.opacity == 75
            assert controller.overlay.isVisible()
            checks.append('appearance controls update the visible clock')
            controller.settings.seconds = True
            controller.apply()
            before = controller.overlay.time_text()
            QTest.qWait(1150)
            assert controller.overlay.time_text() != before
            checks.append('clock ticks in real time')
            controller.settings.seconds = False
            controller.settings.size = 64
            controller.settings.color = '#FFFFFF'
            controller.settings.opacity = 100
            controller.apply()
            buttons = controller.overlay.toolbar.findChildren(QPushButton)
            QTest.mouseClick(buttons[1], Qt.LeftButton)
            app.processEvents()
            assert controller.settings.pinned and not controller.overlay.toolbar.isVisible()
            assert controller.overlay.windowFlags() & Qt.WindowTransparentForInput
            getter = ctypes.windll.user32.GetWindowLongPtrW
            getter.argtypes = [ctypes.c_void_p, ctypes.c_int]
            getter.restype = ctypes.c_ssize_t
            style = getter(int(controller.overlay.winId()), -20)
            assert style & 0x20, f'Native click-through missing: {style:x}'
            assert style & 0x80000, f'Native layered window missing: {style:x}'
            checks.append('pin button enables native Windows layered / click-through styles')
            controller.overlay.grab().save(str(out / 'clock-pinned.png'))
            controller.panel.grab().save(str(out / 'settings.png'))
            controller.toggle_pin()
            app.processEvents()
            assert controller.overlay.toolbar.isVisible()
            assert not getter(int(controller.overlay.winId()), -20) & 0x20
            checks.append('unlock restores mouse interaction')
            start = controller.overlay.pos()
            QTest.mousePress(controller.overlay, Qt.LeftButton, pos=QPoint(30, 60))
            QTest.mouseMove(controller.overlay, QPoint(70, 90))
            QTest.mouseRelease(controller.overlay, Qt.LeftButton, pos=QPoint(70, 90))
            assert controller.overlay.pos() != start
            assert controller.settings.x == controller.overlay.x()
            checks.append('drag moves the clock and saves its location')
            controller.toggle_visible()
            assert not controller.overlay.isVisible()
            controller.toggle_visible()
            assert controller.overlay.isVisible()
            controller.panel.close()
            assert not controller.panel.isVisible() and controller.overlay.isVisible()
            checks.append('hide / show and close-to-tray behavior')
            hotkeys = Hotkeys(controller)
            app.installNativeEventFilter(hotkeys)
            old_pin = controller.settings.pinned
            old_visible = controller.overlay.isVisible()
            for key_id in hotkeys.registered:
                ctypes.windll.user32.PostMessageW(int(controller.overlay.winId()), 0x312, key_id, 0)
                app.processEvents()
                QTest.qWait(40)
            if not hotkeys.failed:
                assert controller.settings.pinned != old_pin
                assert controller.overlay.isVisible() != old_visible
                checks.append('both global hotkeys register and dispatch actions successfully')
            else:
                checks.append('hotkey conflict detected: ' + ', '.join(hotkeys.failed))
            hotkeys.close()
            app.removeNativeEventFilter(hotkeys)
            controller.save()
            assert store.load() == controller.settings
            controller.cleanup()
            controller.overlay.hide()
            controller.panel.hide()
    except Exception:
        exit_code = 1
        checks.append(traceback.format_exc())
    finally:
        if controller:
            try:
                app.aboutToQuit.disconnect(controller.cleanup)
            except RuntimeError:
                pass
        (out / 'test-results.json').write_text(json.dumps({'passed': exit_code == 0, 'checks': checks}, ensure_ascii=False, indent=2), encoding='utf-8')
    return exit_code
