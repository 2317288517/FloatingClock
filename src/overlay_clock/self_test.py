"""Integration checks, also runnable inside the frozen EXE without changing user settings."""
import ctypes
import json
import sys
import tempfile
import traceback
import threading
from copy import deepcopy
from dataclasses import asdict
from unittest.mock import patch
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest, QSignalSpy
from PySide6.QtGui import QKeySequence, QColor, QPalette
from PySide6.QtWidgets import QPushButton, QWidget, QScrollArea, QInputDialog, QMessageBox, QColorDialog, QAbstractItemView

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
            entry = controller.overlay.settings_button
            for state in ['hidden', 'closed', 'minimized', 'offscreen']:
                controller.panel.hide()
                if state == 'closed':
                    controller.panel.close()
                elif state == 'minimized':
                    controller.panel.showMinimized()
                elif state == 'offscreen':
                    controller.panel.move(-20000, -20000)
                QTest.mouseClick(entry, Qt.LeftButton)
                QTest.qWait(40)
                assert controller.panel.isVisible() and not controller.panel.isMinimized(), state
                assert controller.panel.windowFlags() & Qt.WindowStaysOnTopHint
                assert any(screen.availableGeometry().contains(controller.panel.frameGeometry()) for screen in app.screens()), state
            checks.append('overlay settings button opens hidden / closed settings, restores minimization and recovers off-screen windows')
            controller.panel.hide()
            controller.toggle_pin()
            controller.toggle_pin()
            controller.panel.theme_select.setCurrentIndex(controller.panel.theme_select.findData('preset:mint'))
            app.processEvents()
            # A real Windows mouse message must hit the child button as well as
            # synthetic Qt events; this catches input / hit-testing regressions.
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            point = entry.mapTo(controller.overlay, entry.rect().center())
            rect = wintypes.RECT()
            user32.GetClientRect(int(controller.overlay.winId()), ctypes.byref(rect))
            scale = rect.right / controller.overlay.width()
            x, y = round(point.x() * scale), round(point.y() * scale)
            position = x | (y << 16)
            user32.PostMessageW(int(controller.overlay.winId()), 0x201, 1, position)
            user32.PostMessageW(int(controller.overlay.winId()), 0x202, 0, position)
            QTest.qWait(100)
            assert controller.panel.isVisible()
            getter = user32.GetWindowLongPtrW
            getter.argtypes = [ctypes.c_void_p, ctypes.c_int]
            getter.restype = ctypes.c_ssize_t
            assert getter(int(controller.panel.winId()), -20) & 0x8
            controller.overlay.grab().save(str(out / 'clock-toolbar.png'))
            checks.append('native Windows click opens settings after pin toggling and theme changes; settings is topmost')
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
            def luminance(color):
                channels = [color.redF(), color.greenF(), color.blueF()]
                channels = [value/12.92 if value <= .04045 else ((value+.055)/1.055)**2.4 for value in channels]
                return sum(a*b for a,b in zip(channels, [.2126,.7152,.0722]))
            for name, combo in [('theme', panel.theme_select), ('font', panel.font_select)]:
                panel.page_scrolls['appearance'].ensureWidgetVisible(combo)
                combo.showPopup()
                QTest.qWait(50)
                view = combo.view()
                first = view.model().index(0, 0)
                view.scrollTo(first, QAbstractItemView.ScrollHint.PositionAtTop)
                QTest.qWait(30)
                image = view.viewport().grab().toImage()
                row_rect = view.visualRect(first)
                background = image.pixelColor(max(1, image.width()-12), max(1, round(row_rect.center().y()*image.devicePixelRatio())))
                foreground = view.palette().color(QPalette.Text)
                contrast = (max(luminance(background),luminance(foreground))+.05)/(min(luminance(background),luminance(foreground))+.05)
                assert luminance(background) < .3 and contrast >= 4.5, (name, background.name(), contrast)
                highlight = view.palette().color(QPalette.Highlight)
                selected_text = view.palette().color(QPalette.HighlightedText)
                assert (luminance(selected_text)+.05)/(luminance(highlight)+.05) >= 4.5
                view.window().grab().save(str(out / ('popup-' + name + '.png')))
                combo.hidePopup()
            panel.page_scrolls['appearance'].verticalScrollBar().setValue(0)
            checks.append('theme and font popups render dark backgrounds with readable normal and selected text')
            from .themes import PRESETS, snapshot
            preset_backup = deepcopy(PRESETS)
            untouched = (controller.settings.x, controller.settings.y, controller.settings.hotkey_pin,
                         controller.settings.hotkey_visibility, controller.settings.settings_page, controller.settings.pinned)
            for theme in PRESETS:
                panel.theme_select.setCurrentIndex(panel.theme_select.findData(theme['id']))
                app.processEvents()
                assert snapshot(controller.settings) == theme['appearance']
                assert panel.preview.preview_font().pixelSize() == theme['appearance']['size']
                assert panel.size_slider.value() == theme['appearance']['size']
                assert panel.opacity_slider.value() == theme['appearance']['opacity']
                assert panel.color_button.text() == theme['appearance']['color']
                assert not panel.rename_theme_button.isEnabled() and not panel.delete_theme_button.isEnabled()
                assert all(box.isChecked() == theme['appearance'][field] for field, box in panel.option_checks.items())
            assert untouched == (controller.settings.x, controller.settings.y, controller.settings.hotkey_pin,
                                 controller.settings.hotkey_visibility, controller.settings.settings_page, controller.settings.pinned)
            checks.append('all five presets update clock, preview and controls without changing non-appearance settings')
            panel.theme_select.setCurrentIndex(panel.theme_select.findData('preset:classic'))
            with patch.object(QColorDialog, 'getColor', return_value=QColor('#123456')):
                panel.choose_color()
            panel.size_slider.setValue(77)
            assert not panel.update_theme_button.isEnabled() and '已修改' in panel.theme_status.text()
            with patch.object(QInputDialog, 'getText', return_value=('游戏主题', True)):
                QTest.mouseClick(panel.save_theme_button, Qt.LeftButton)
            saved_key = controller.settings.theme_id
            assert saved_key.startswith('custom:') and len(controller.settings.custom_themes) == 1
            expected = snapshot(controller.settings)
            controller.save()
            assert store.load().custom_themes == controller.settings.custom_themes
            assert store.load().theme_id == saved_key
            panel.theme_select.setCurrentIndex(panel.theme_select.findData('preset:gold'))
            panel.theme_select.setCurrentIndex(panel.theme_select.findData(saved_key))
            assert snapshot(controller.settings) == expected
            assert panel.size_slider.value() == 77 and panel.color_button.text() == '#123456'
            checks.append('custom theme save, reload and reapplication restore every appearance field')
            panel.size_slider.setValue(92)
            assert panel.update_theme_button.isEnabled()
            QTest.mouseClick(panel.update_theme_button, Qt.LeftButton)
            assert controller.settings.custom_themes[0]['appearance']['size'] == 92
            with patch.object(QInputDialog, 'getText', return_value=('我的游戏时钟', True)):
                QTest.mouseClick(panel.rename_theme_button, Qt.LeftButton)
            assert controller.settings.custom_themes[0]['name'] == '我的游戏时钟'
            assert controller.settings.theme_id == saved_key
            controller.save()
            restored_panel = SettingsWindow(store.load(), False)
            assert restored_panel.theme_select.currentData() == saved_key
            assert restored_panel.size_slider.value() == 92
            restored_panel.settings.custom_themes[0]['name'] = '长' * 32
            restored_panel.refresh_theme_choices()
            restored_panel.resize(760, 500)
            restored_panel.show()
            app.processEvents()
            assert restored_panel.page_scrolls['appearance'].horizontalScrollBar().maximum() == 0
            restored_panel.hide()
            restored_panel.deleteLater()
            checks.append('custom update and rename persist with stable identity across settings restart')
            for name in [' ', '经典纯白', '我的游戏时钟', 'x' * 33]:
                with patch.object(QInputDialog, 'getText', return_value=(name, True)):
                    panel.save_theme_as()
                assert len(controller.settings.custom_themes) == 1
            with patch.object(QInputDialog, 'getText', return_value=('unused', False)):
                panel.save_theme_as()
                panel.rename_saved_theme()
            assert controller.settings.custom_themes[0]['name'] == '我的游戏时钟'
            checks.append('blank, duplicate and oversized theme names rejected; cancelled dialogs preserve data')
            panel.size_slider.setValue(99)
            QTest.mouseClick(panel.apply_theme_button, Qt.LeftButton)
            assert panel.size_slider.value() == 92
            expected = snapshot(controller.settings)
            with patch.object(QMessageBox, 'question', return_value=QMessageBox.No):
                panel.delete_saved_theme()
            assert len(controller.settings.custom_themes) == 1
            with patch.object(QMessageBox, 'question', return_value=QMessageBox.Yes):
                QTest.mouseClick(panel.delete_theme_button, Qt.LeftButton)
            assert not controller.settings.custom_themes and not controller.settings.theme_id
            assert snapshot(controller.settings) == expected
            assert PRESETS == preset_backup
            checks.append('reapply discards unsaved edits; delete confirmation preserves current clock appearance')
            bad_store = Store(Path(directory) / 'invalid-themes.json')
            malformed = asdict(controller.settings)
            malformed.update(font='Arial', theme_id='custom:missing', custom_themes=[None, {'id':'bad'},
                {'id':'a'*32,'name':'broken','appearance':dict(expected, color='#GGGGGG')},
                {'id':'b'*32,'name':'保留主题','appearance':expected}])
            bad_store.path.write_text(json.dumps(malformed), encoding='utf-8')
            cleaned = bad_store.load()
            assert cleaned.font == 'Arial' and len(cleaned.custom_themes) == 1 and cleaned.theme_id == ''
            assert cleaned.custom_themes[0]['name'] == '保留主题'
            checks.append('malformed custom themes are removed without resetting valid settings')
            panel.theme_select.setCurrentIndex(panel.theme_select.findData('preset:mint'))
            app.processEvents()
            panel.page_scrolls['appearance'].verticalScrollBar().setValue(0)
            panel.grab().save(str(out / 'settings-themes.png'))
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
            app.setActiveWindow(controller.overlay)
            controller.overlay.settings_button.clearFocus()
            controller.overlay.settings_button.setFocus(Qt.TabFocusReason)
            app.processEvents()
            assert controller.overlay.settings_button.hover_active()
            opened_from_drag = QSignalSpy(controller.overlay.settings_requested)
            start = controller.overlay.pos()
            QTest.mousePress(controller.overlay, Qt.LeftButton, pos=QPoint(30, 60))
            assert all(button.hover_suppressed and not button.hover_active() for button in [controller.overlay.settings_button, controller.overlay.pin_button, controller.overlay.hide_button])
            QTest.mouseMove(controller.overlay, QPoint(70, 90))
            QTest.mouseRelease(controller.overlay, Qt.LeftButton, pos=QPoint(70, 90))
            assert controller.overlay.pos() != start
            assert controller.settings.x == controller.overlay.x()
            assert all(not button.hover_suppressed for button in [controller.overlay.settings_button, controller.overlay.pin_button, controller.overlay.hide_button])
            assert not controller.overlay.settings_button.keyboard_focus
            assert opened_from_drag.count() == 0
            controller.overlay.grab().save(str(out / 'clock-after-drag.png'))
            checks.append('drag moves and saves position without highlighting buttons or opening settings; hover resumes after release')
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
