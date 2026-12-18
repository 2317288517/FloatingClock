"""Verify real registry integration and single-instance packaged startup."""
import json
import ctypes
from ctypes import wintypes
import subprocess
import sys
import time
import winreg
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import QCoreApplication
from PySide6.QtNetwork import QLocalSocket

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from overlay_clock.config import RUN_KEY, RUN_VALUE, set_startup, startup_enabled

root = Path(__file__).resolve().parents[1]
exe = root / 'delivery' / 'FloatingClock.exe'
checks = []
with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
    try:
        previous = winreg.QueryValueEx(key, RUN_VALUE)
    except FileNotFoundError:
        previous = None
    try:
        with patch.object(sys, 'frozen', True, create=True), patch.object(sys, 'executable', str(exe)):
            set_startup(True)
        assert startup_enabled()
        assert winreg.QueryValueEx(key, RUN_VALUE)[0] == f'"{exe}" --startup'
        set_startup(False)
        assert not startup_enabled()
        checks.append('real HKCU startup enable / disable, quoted EXE path')
    finally:
        if previous:
            winreg.SetValueEx(key, RUN_VALUE, 0, previous[1], previous[0])
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass
checks.append('previous startup preference restored')

app = QCoreApplication([])

def assert_clock_only():
    user32 = ctypes.windll.user32
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    found = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    @callback_type
    def inspect(hwnd, param):
        if user32.IsWindowVisible(hwnd):
            title = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, title, 256)
            if title.value == '浮光时钟 · 设置':
                found.append(('settings', 0))
            if title.value == '浮光时钟 · 悬浮窗':
                found.append(('clock', user32.GetWindowLongPtrW(hwnd, -20)))
        return True
    user32.EnumWindows(inspect, 0)
    assert not any(name == 'settings' for name, style in found), found
    clocks = [style for name, style in found if name == 'clock']
    assert len(clocks) == 1 and not clocks[0] & 0x20, found

first = subprocess.Popen([str(exe)])
for _ in range(100):
    probe = QLocalSocket()
    probe.connectToServer('FloatingClock.Local.v1')
    if probe.waitForConnected(100):
        probe.disconnectFromServer()
        break
    assert first.poll() is None, 'Packaged app exited before becoming ready'
    time.sleep(0.1)
else:
    raise AssertionError('Packaged app did not open its local server')
time.sleep(0.3)
assert_clock_only()
checks.append('fresh EXE launch shows an unpinned clock and no settings window')
second = subprocess.run([str(exe)], timeout=20)
assert second.returncode == 0
assert first.poll() is None
time.sleep(0.3)
assert_clock_only()
checks.append('packaged app starts and duplicate EXE exits successfully')
checks.append('duplicate launch keeps settings hidden and clock unpinned')
report = root / 'artifacts' / 'runtime-test.json'
report.write_text(json.dumps({'passed': True, 'checks': checks, 'left_running_pid': first.pid}, indent=2), encoding='utf-8')
print(report.read_text(encoding='utf-8'))
