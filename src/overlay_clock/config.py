import json
import os
import sys
import winreg
from dataclasses import asdict, dataclass, field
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
    hotkey_pin: str = 'Ctrl+Alt+F8'
    hotkey_visibility: str = 'Ctrl+Alt+F9'
    settings_page: str = 'system'
    theme_id: str = ''
    custom_themes: list = field(default_factory=list)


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
            if result.settings_page not in ('system', 'appearance', 'shortcuts', 'about'):
                result.settings_page = 'system'
            if len(result.color) != 7 or result.color[0] != '#':
                result.color = '#FFFFFF'
            else:
                int(result.color[1:], 16)
            from .hotkeys import parse_shortcut, DEFAULT_PIN, DEFAULT_VISIBILITY
            for field, fallback in [('hotkey_pin', DEFAULT_PIN), ('hotkey_visibility', DEFAULT_VISIBILITY)]:
                try:
                    setattr(result, field, parse_shortcut(getattr(result, field)).text)
                except ValueError:
                    setattr(result, field, fallback)
            if result.hotkey_pin == result.hotkey_visibility:
                result.hotkey_pin, result.hotkey_visibility = DEFAULT_PIN, DEFAULT_VISIBILITY
            from .themes import clean_custom_themes, find_theme
            result.custom_themes = clean_custom_themes(result.custom_themes)
            if result.theme_id and find_theme(result, result.theme_id) is None:
                result.theme_id = ''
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
