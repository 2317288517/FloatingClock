"""Windows global shortcuts with transactional re-registration."""
import ctypes
from ctypes import wintypes
from dataclasses import dataclass

from PySide6.QtCore import QAbstractNativeEventFilter, QTimer, Qt
from PySide6.QtGui import QKeySequence

DEFAULT_PIN = 'Ctrl+Alt+F8'
DEFAULT_VISIBILITY = 'Ctrl+Alt+F9'


@dataclass(frozen=True)
class Shortcut:
    text: str
    modifiers: int
    vk: int


def parse_shortcut(text):
    sequence = QKeySequence.fromString(text, QKeySequence.PortableText)
    if sequence.count() != 1 or sequence.isEmpty():
        raise ValueError('请输入一个组合键。')
    combination = sequence[0]
    key = combination.key().value
    modifiers = combination.keyboardModifiers()
    if modifiers & (Qt.MetaModifier | Qt.KeypadModifier | Qt.GroupSwitchModifier):
        raise ValueError('请使用 Ctrl、Alt、Shift 组合，不支持 Windows 键或数字小键盘。')
    mask = sum(value for flag, value in [(Qt.AltModifier, 1), (Qt.ControlModifier, 2), (Qt.ShiftModifier, 4)] if modifiers & flag)
    if Qt.Key_F1.value <= key <= Qt.Key_F24.value:
        vk = 0x70 + key - Qt.Key_F1.value
        if key == Qt.Key_F12.value:
            raise ValueError('F12 为系统调试保留键，请换一个键。')
    elif ord('A') <= key <= ord('Z') or ord('0') <= key <= ord('9'):
        vk = key
    else:
        named = {Qt.Key_Space: 0x20, Qt.Key_Tab: 0x09, Qt.Key_Backtab: 0x09,
                 Qt.Key_Backspace: 0x08, Qt.Key_Return: 0x0D, Qt.Key_Enter: 0x0D,
                 Qt.Key_Escape: 0x1B, Qt.Key_Insert: 0x2D, Qt.Key_Delete: 0x2E,
                 Qt.Key_Home: 0x24, Qt.Key_End: 0x23, Qt.Key_PageUp: 0x21,
                 Qt.Key_PageDown: 0x22, Qt.Key_Left: 0x25, Qt.Key_Up: 0x26,
                 Qt.Key_Right: 0x27, Qt.Key_Down: 0x28}
        vk = next((value for name, value in named.items() if name.value == key), None)
        if vk is None:
            raise ValueError('支持字母、数字、F1–F24 及方向/导航键，不支持此按键。')
        if key == Qt.Key_Backtab.value:
            mask |= 4
    if not mask and not Qt.Key_F1.value <= key <= Qt.Key_F24.value:
        raise ValueError('请至少加上 Ctrl、Alt 或 Shift，避免影响日常输入。')
    # Normalize aliases (Enter/Return, Backtab/Shift+Tab) to the same binding.
    qt_key = Qt.Key_Tab.value if vk == 9 else Qt.Key_Return.value if vk == 13 else key
    qt_mod = Qt.NoModifier
    for flag, value in [(Qt.AltModifier, 1), (Qt.ControlModifier, 2), (Qt.ShiftModifier, 4)]:
        if mask & value:
            qt_mod |= flag
    canonical = QKeySequence(qt_mod.value | qt_key).toString(QKeySequence.PortableText)
    return Shortcut(canonical, mask, vk)


class Hotkeys(QAbstractNativeEventFilter):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.bindings = {}
        self.actions = {}
        self.failed = []
        self.suspended = False
        self.next_id = 100
        self.configure(controller.settings.hotkey_pin, controller.settings.hotkey_visibility, partial=True)

    @property
    def registered(self):
        return list(self.bindings)

    def configure(self, pin, visibility, partial=False):
        shortcuts = [parse_shortcut(pin), parse_shortcut(visibility)]
        if shortcuts[0] == shortcuts[1]:
            raise ValueError('两个操作不能使用相同的快捷键。')
        if self.suspended:
            raise ValueError('请结束快捷键录入后再应用。')
        reusable = {binding: key_id for key_id, binding in self.bindings.items()}
        pending = {}
        actions = {}
        failures = []
        for binding, action in zip(shortcuts, ['pin', 'visibility']):
            key_id = reusable.get(binding)
            if key_id is None:
                key_id = self.next_id
                self.next_id += 1
                if not ctypes.windll.user32.RegisterHotKey(None, key_id, binding.modifiers | 0x4000, binding.vk):
                    failures.append(binding.text)
                    continue
                pending[key_id] = binding
            actions[key_id] = action
        if failures and not partial:
            for key_id in pending:
                ctypes.windll.user32.UnregisterHotKey(None, key_id)
            raise ValueError('快捷键被系统或其他程序占用：' + '、'.join(failures) + '。原快捷键保持不变。')
        for key_id in list(self.bindings):
            if key_id not in actions:
                ctypes.windll.user32.UnregisterHotKey(None, key_id)
        self.bindings = {key_id: (pending.get(key_id) or self.bindings[key_id]) for key_id in actions}
        self.actions = actions
        self.failed = failures
        return tuple(binding.text for binding in shortcuts)

    def set_suspended(self, suspended):
        if suspended == self.suspended:
            return
        self.suspended = suspended
        if suspended:
            self.close()
        else:
            self.configure(self.controller.settings.hotkey_pin, self.controller.settings.hotkey_visibility, partial=True)

    def nativeEventFilter(self, event_type, message):
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == 0x0312 and msg.wParam in self.actions and not self.suspended:
            callback = self.controller.toggle_pin if self.actions[msg.wParam] == 'pin' else self.controller.toggle_visible
            QTimer.singleShot(0, callback)
            return True, 0
        return False, 0

    def close(self):
        for key_id in self.bindings:
            ctypes.windll.user32.UnregisterHotKey(None, key_id)
        self.bindings.clear()
        self.actions.clear()
