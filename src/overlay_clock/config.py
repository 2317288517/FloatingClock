import json
import os
import sys
import winreg
from dataclasses import asdict, dataclass
from pathlib import Path

APP_NAME = '浮光时钟'
RUN_KEY = r'Software\Microsoft\Windows\CurrentVersion\Run'
RUN_VALUE = 'FloatingClock'


@dataclass
class Settings:
    font: str = 'Segoe UI'
    size: int = 64
    color: str = '#FFFFFF'
    opacity: int = 100
    seconds: bool = False
    bold: bool = True
    shadow: bool = True
    pinned: bool = False
    x: int = 80
    y: int = 80


class Store:
    def __init__(self, path=None):
        self.path = Path(path) if path else Path(os.getenv('APPDATA', str(Path.home()))) / 'FloatingClock' / 'settings.json'

    def load(self):
        try:
            data = json.loads(self.path.read_text(encoding='utf-8'))
            defaults = asdict(Settings())
            clean = {k: v for k, v in data.items() if k in defaults and type(v) is type(defaults[k])}
            result = Settings(**clean)
            result.size = max(20, min(180, result.size))
            result.opacity = max(10, min(100, result.opacity))
            if len(result.color) != 7 or result.color[0] != '#':
                result.color = '#FFFFFF'
            else:
                int(result.color[1:], 16)
            return result
        except (OSError, ValueError, TypeError, AttributeError):
            return Settings()

    def save(self, settings):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_suffix('.tmp')
        temp.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=2), encoding='utf-8')
        temp.replace(self.path)


def startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, RUN_VALUE)
            return True
    except OSError:
        return False


def set_startup(enabled):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
        if enabled:
            if getattr(sys, 'frozen', False):
                command = f'"{sys.executable}" --startup'
            else:
                command = f'"{sys.executable}" "{Path(sys.argv[0]).resolve()}" --startup'
            winreg.SetValueEx(key, RUN_VALUE, 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, RUN_VALUE)
            except FileNotFoundError:
                pass
