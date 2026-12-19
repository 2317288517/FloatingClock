"""Clock appearance presets and user-owned theme snapshots."""
from uuid import uuid4

DEFAULT_APPEARANCE = {
    'font': 'Segoe UI', 'size': 64, 'color': '#FFFFFF', 'opacity': 100,
    'seconds': False, 'bold': True, 'shadow': True,
}


def preset(key, name, **overrides):
    return {'id': 'preset:' + key, 'name': name, 'appearance': {**DEFAULT_APPEARANCE, **overrides}}


PRESETS = [
    preset('classic', '经典纯白'),
    preset('mint', '清新薄荷', color='#65D6C3', size=60, opacity=95),
    preset('gold', '暖金时刻', color='#FFD48A', size=64, opacity=95),
    preset('violet', '霓虹紫', font='Consolas', color='#C9A7FF', size=62, seconds=True),
    preset('minimal', '极简细字', font='Segoe UI', color='#D9E3EF', size=48, opacity=80, bold=False),
]


def snapshot(settings):
    return {field: getattr(settings, field) for field in DEFAULT_APPEARANCE}


def valid_appearance(data):
    if not isinstance(data, dict):
        return None
    if any(type(data.get(key)) is not type(value) for key, value in DEFAULT_APPEARANCE.items()):
        return None
    if not data['font'].strip() or len(data['font']) > 128:
        return None
    if not 20 <= data['size'] <= 180 or not 10 <= data['opacity'] <= 100:
        return None
    color = data['color']
    if len(color) != 7 or not color.startswith('#') or any(c not in '0123456789abcdefABCDEF' for c in color[1:]):
        return None
    try:
        int(color[1:], 16)
    except ValueError:
        return None
    return {key: data[key] for key in DEFAULT_APPEARANCE} | {'color': color.upper()}


def clean_custom_themes(data):
    result = []
    ids = set()
    names = {item['name'].casefold() for item in PRESETS}
    if not isinstance(data, list):
        return result
    for item in data:
        if not isinstance(item, dict):
            continue
        key, name = item.get('id'), item.get('name')
        if not isinstance(key, str) or len(key) != 32 or any(c not in '0123456789abcdef' for c in key) or key in ids:
            continue
        if not isinstance(name, str):
            continue
        name = name.strip()
        if not name or len(name) > 32 or any(ord(c) < 32 for c in name) or name.casefold() in names:
            continue
        appearance = valid_appearance(item.get('appearance'))
        if appearance is None:
            continue
        ids.add(key)
        names.add(name.casefold())
        result.append({'id': key, 'name': name, 'appearance': appearance})
    return result


def all_themes(settings):
    return PRESETS + [dict(theme, id='custom:' + theme['id']) for theme in settings.custom_themes]


def find_theme(settings, key):
    return next((item for item in all_themes(settings) if item['id'] == key), None)


def apply_theme(settings, key):
    theme = find_theme(settings, key)
    if theme is None:
        raise ValueError('主题不存在，请重新选择。')
    for field, value in theme['appearance'].items():
        setattr(settings, field, value)
    settings.theme_id = key


def checked_name(settings, name, exclude=None):
    name = name.strip()
    if not name or len(name) > 32 or any(ord(c) < 32 for c in name):
        raise ValueError('主题名称需要 1–32 个字符，不能包含换行等控制字符。')
    if any(item['name'].casefold() == name.casefold() and item['id'] != exclude for item in all_themes(settings)):
        raise ValueError('已有同名主题，请使用其他名称。')
    return name


def save_custom(settings, name):
    name = checked_name(settings, name)
    key = uuid4().hex
    settings.custom_themes.append({'id': key, 'name': name, 'appearance': snapshot(settings)})
    settings.theme_id = 'custom:' + key
    return settings.theme_id


def custom_theme(settings, key):
    if not key.startswith('custom:'):
        raise ValueError('预设主题只读，请另存为自定义主题。')
    theme = next((item for item in settings.custom_themes if 'custom:' + item['id'] == key), None)
    if theme is None:
        raise ValueError('自定义主题不存在。')
    return theme


def update_custom(settings, key):
    custom_theme(settings, key)['appearance'] = snapshot(settings)


def rename_custom(settings, key, name):
    theme = custom_theme(settings, key)
    theme['name'] = checked_name(settings, name, exclude=key)


def delete_custom(settings, key):
    theme = custom_theme(settings, key)
    settings.custom_themes.remove(theme)
    if settings.theme_id == key:
        settings.theme_id = ''
