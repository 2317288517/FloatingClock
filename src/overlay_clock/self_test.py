"""Integration checks, also runnable inside the frozen EXE without changing user settings."""
import ctypes
import json
import sys
import tempfile
import traceback
import threading
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QPushButton, QWidget, QScrollArea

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
            store.path.write_text('{"font":"Arial","hotkey_pin":"A","hotkey_visibility":"Ctrl+F12"}', encoding='utf-8')
            migrated = store.load()
            assert migrated.font == 'Arial' and migrated.hotkey_pin == Settings().hotkey_pin
            assert migrated.hotkey_visibility == Settings().hotkey_visibility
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
            panel = controller.panel
            from .settings_ui import SettingsWindow, PAGES
            for index, (key, _, title, _) in enumerate(PAGES):
                QTest.mouseClick(panel.nav_buttons[key], Qt.LeftButton)
                app.processEvents()
                assert panel.stack.currentIndex() == index
                assert panel.page_title.text() == title
                assert panel.nav_buttons[key].isChecked()
                assert sum(button.isChecked() for button in panel.nav_buttons.values()) == 1
                panel.grab().save(str(out / ('settings-' + key + '.png')))
            controller.save()
            remembered = SettingsWindow(store.load(), False)
            assert remembered.stack.currentIndex() == 3
            assert not remembered.isVisible()
            remembered.deleteLater()
            checks.append('four sidebar pages select exclusively and persist across settings restarts')
            panel.select_page('system')
            QTest.mouseClick(panel.pin_button, Qt.LeftButton)
            assert controller.settings.pinned
            QTest.mouseClick(panel.pin_button, Qt.LeftButton)
            assert not controller.settings.pinned
            QTest.mouseClick(panel.show_button, Qt.LeftButton)
            assert not controller.overlay.isVisible()
            QTest.mouseClick(panel.show_button, Qt.LeftButton)
            assert controller.overlay.isVisible()
            QTest.mouseClick(panel.reset_button, Qt.LeftButton)
            checks.append('system page buttons control clock pin, visibility and position')
            panel.select_page('appearance')
            panel.resize(760, 500)
            app.processEvents()
            sidebar_geometry = panel.sidebar.geometry()
            scroll = panel.page_scrolls['appearance']
            scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
            assert panel.sidebar.geometry() == sidebar_geometry
            assert scroll.verticalScrollBar().maximum() > 0
            assert scroll.horizontalScrollBar().maximum() == 0
            panel.grab().save(str(out / 'settings-small-window.png'))
            panel.resize(900, 650)
            scroll.verticalScrollBar().setValue(0)
            app.processEvents()
            checks.append('small window scrolls only right-side content without horizontal overflow')
            controller.panel.size_slider.setValue(84)
            controller.panel.opacity_slider.setValue(75)
            app.processEvents()
            assert controller.settings.size == 84 and controller.settings.opacity == 75
            assert controller.overlay.isVisible()
            assert panel.preview.preview_font().pixelSize() == 84
            assert panel.preview.settings.opacity == 75
            panel.option_checks['seconds'].setChecked(True)
            assert len(panel.preview.preview_text()) == 8
            panel.option_checks['seconds'].setChecked(False)
            panel.option_checks['bold'].setChecked(False)
            assert not panel.preview.preview_font().bold()
            panel.option_checks['bold'].setChecked(True)
            checks.append('appearance controls update overlay and live preview including seconds and bold')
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
            controller.hotkeys = hotkeys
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
            # Apply through the same controls used by a person, with a rare
            # combination to avoid interfering with the running release.
            panel = controller.panel
            panel.show()
            panel.select_page('shortcuts')
            panel.apply_shortcuts_button.setFocus()
            panel.pin_shortcut.setKeySequence(QKeySequence('Ctrl+Alt+Shift+F20'))
            panel.visibility_shortcut.setKeySequence(QKeySequence('Ctrl+Alt+Shift+F21'))
            QTest.mouseClick(panel.apply_shortcuts_button, Qt.LeftButton)
            app.processEvents()
            assert controller.settings.hotkey_pin == 'Ctrl+Alt+Shift+F20'
            assert controller.settings.hotkey_visibility == 'Ctrl+Alt+Shift+F21'
            assert store.load().hotkey_pin == controller.settings.hotkey_pin
            assert controller.settings.hotkey_pin in controller.pin_action.text()
            assert controller.settings.hotkey_pin in controller.overlay.pin_button.toolTip()
            checks.append('custom shortcuts apply immediately, persist and update tray / tooltips')
            controller.overlay.show()
            old_pin = controller.settings.pinned
            old_visible = controller.overlay.isVisible()
            for key_id in hotkeys.registered:
                ctypes.windll.user32.PostMessageW(int(controller.overlay.winId()), 0x312, key_id, 0)
                QTest.qWait(40)
            assert controller.settings.pinned != old_pin
            assert controller.overlay.isVisible() != old_visible
            checks.append('custom Windows hotkeys dispatch both clock actions')
            old_bindings = dict(hotkeys.bindings)
            controller.set_shortcuts('Ctrl+Alt+Shift+F20', 'Ctrl+Alt+Shift+F20')
            assert hotkeys.bindings == old_bindings and '相同' in panel.shortcut_status.text()
            for invalid in ['', 'A', 'Ctrl+F12', 'Ctrl+K, Ctrl+C']:
                controller.set_shortcuts(invalid, 'Ctrl+Alt+Shift+F21')
                assert hotkeys.bindings == old_bindings
            checks.append('duplicate, empty, bare, reserved and multi-step shortcuts rejected')
            ready, done = threading.Event(), threading.Event()
            occupied = []
            def reserve_key():
                occupied.append(bool(ctypes.windll.user32.RegisterHotKey(None, 700, 0x4007, 0x85)))
                ready.set()
                done.wait(10)
                if occupied[0]:
                    ctypes.windll.user32.UnregisterHotKey(None, 700)
            thread = threading.Thread(target=reserve_key)
            thread.start()
            assert ready.wait(3) and occupied[0]
            try:
                # First new shortcut succeeds, second fails: both must roll back.
                controller.set_shortcuts('Ctrl+Alt+Shift+F23', 'Ctrl+Alt+Shift+F22')
                assert hotkeys.bindings == old_bindings
                assert store.load().hotkey_pin == 'Ctrl+Alt+Shift+F20'
                assert '占用' in panel.shortcut_status.text()
            finally:
                done.set()
                thread.join()
            checks.append('real competing-thread conflict rolls back the whole shortcut update')
            controller.set_shortcuts('Ctrl+Alt+Shift+F21', 'Ctrl+Alt+Shift+F20')
            assert set(hotkeys.bindings) == set(old_bindings)
            assert controller.settings.hotkey_pin == 'Ctrl+Alt+Shift+F21'
            checks.append('two shortcuts can be swapped without self-conflict')
            panel.activateWindow()
            panel.pin_shortcut.setFocus()
            app.processEvents()
            assert hotkeys.suspended and not hotkeys.registered
            QTest.keyClick(panel.pin_shortcut, Qt.Key_F10, Qt.ControlModifier | Qt.ShiftModifier)
            app.processEvents()
            assert panel.pin_shortcut.keySequence().toString(QKeySequence.PortableText) == 'Ctrl+Shift+F10'
            panel.apply_shortcuts_button.setFocus()
            app.processEvents()
            assert not hotkeys.suspended and len(hotkeys.registered) == 2
            panel.request_shortcuts()
            assert controller.settings.hotkey_pin == 'Ctrl+Shift+F10'
            checks.append('keyboard recording suspends global shortcuts and resumes after editing')
            panel.pin_shortcut.setFocus()
            app.processEvents()
            assert hotkeys.suspended
            QTest.mouseClick(panel.nav_buttons['system'], Qt.LeftButton)
            app.processEvents()
            assert not hotkeys.suspended and len(hotkeys.registered) == 2
            QTest.mouseClick(panel.nav_buttons['shortcuts'], Qt.LeftButton)
            checks.append('changing sidebar page ends shortcut recording and restores global actions')
            panel.reset_shortcuts()
            assert controller.settings.hotkey_pin == 'Ctrl+Alt+F8'
            assert controller.settings.hotkey_visibility == 'Ctrl+Alt+F9'
            checks.append('restore defaults registers and persists original shortcuts')
            panel.pin_shortcut.clearFocus()
            panel.apply_shortcuts_button.setFocus()
            app.processEvents()
            scroll = panel.page_scrolls['shortcuts']
            scroll.verticalScrollBar().setValue(scroll.verticalScrollBar().maximum())
            panel.grab().save(str(out / 'settings-custom-shortcuts.png'))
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
