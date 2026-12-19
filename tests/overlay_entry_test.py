"""Native mouse-message smoke test for the running packaged clock."""
import ctypes
import json
import os
import sys
from ctypes import wintypes
from pathlib import Path

from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'src'))
from overlay_clock.config import Store
from overlay_clock.overlay import ClockOverlay

app = QApplication([])
pids = {int(value) for value in os.environ['FLOATING_CLOCK_TEST_PIDS'].split(',') if value}
assert pids
user32 = ctypes.windll.user32
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def windows():
    result = {}
    @callback_type
    def inspect(hwnd, unused):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids:
            title = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, title, 256)
            if title.value in ['浮光时钟 · 设置', '浮光时钟 · 悬浮窗']:
                result[title.value] = (hwnd, bool(user32.IsWindowVisible(hwnd)))
        return True
    user32.EnumWindows(inspect, 0)
    return result


for _ in range(50):
    found = windows()
    if found.get('浮光时钟 · 悬浮窗', (None, False))[1]:
        break
    QTest.qWait(100)
else:
    raise AssertionError('Clock did not become visible')
assert not found.get('浮光时钟 · 设置', (None, False))[1]
clock = found['浮光时钟 · 悬浮窗'][0]
assert not user32.GetWindowLongPtrW(clock, -20) & 0x20
settings = Store().load()
settings.pinned = False
template = ClockOverlay(settings)
template.show()
app.processEvents()
point = template.settings_button.mapTo(template, template.settings_button.rect().center())
template.hide()
rect = wintypes.RECT()
user32.GetClientRect(clock, ctypes.byref(rect))
scale = rect.right / template.width()
position = round(point.x() * scale) | (round(point.y() * scale) << 16)
checks = ['packaged startup shows only an unpinned clock']
for state in ['hidden', 'minimized', 'offscreen']:
    existing = windows().get('浮光时钟 · 设置')
    if existing and state == 'minimized':
        user32.ShowWindow(existing[0], 6)
    if existing and state == 'offscreen':
        user32.SetWindowPos(existing[0], None, -20000, -20000, 0, 0, 0x15)
    old_cursor = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(old_cursor))
    target = wintypes.POINT(round(point.x() * scale), round(point.y() * scale))
    user32.ClientToScreen(clock, ctypes.byref(target))
    try:
        positioned = bool(user32.SetCursorPos(target.x, target.y))
        actual_cursor = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(actual_cursor))
        user32.WindowFromPoint.argtypes = [wintypes.POINT]
        user32.WindowFromPoint.restype = wintypes.HWND
        hit = user32.WindowFromPoint(actual_cursor)
        assert positioned and (actual_cursor.x, actual_cursor.y) == (target.x, target.y), 'Pointer could not reach clock'
        assert hit == clock, 'Pointer did not hit the clock window'
        user32.SetForegroundWindow(clock)
        QTest.qWait(40)
        user32.mouse_event(0x0002, 0, 0, 0, 0)
        QTest.qWait(40)
        user32.mouse_event(0x0004, 0, 0, 0, 0)
    finally:
        user32.SetCursorPos(old_cursor.x, old_cursor.y)
    opened = None
    for _ in range(60):
        QTest.qWait(50)
        opened = windows().get('浮光时钟 · 设置')
        if opened and opened[1] and not user32.IsIconic(opened[0]):
            break
    assert opened and opened[1], (state, found, windows(), (point.x(), point.y()), scale, (template.width(), template.height()), (rect.right, rect.bottom))
    hwnd = opened[0]
    assert not user32.IsIconic(hwnd), state
    assert user32.GetWindowLongPtrW(hwnd, -20) & 0x8, state
    frame = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(frame))
    assert frame.left > -10000 and frame.top > -10000, state
    checks.append('native click opens topmost, onscreen settings from ' + state)
    if state != 'hidden':
        user32.PostMessageW(hwnd, 0x10, 0, 0)
        QTest.qWait(80)
report = {'passed': True, 'checks': checks}
(root / 'artifacts/overlay-entry-test.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
