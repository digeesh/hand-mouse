"""Local preferences. Mouse control is never enabled from saved settings."""
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from gestures import valid_bounds


def settings_path():
    base = Path(os.environ.get('LOCALAPPDATA', Path.home() / 'AppData' / 'Local'))
    return base / 'HandMouse' / 'settings.json'


def load_settings(path=None):
    defaults = dict(smoothing=.65, margin=.12, adaptive=True, dwell=False,
                    camera='0', bounds=None, profile='palm')
    try:
        data = json.loads((path or settings_path()).read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            return defaults
        for name, low, high in [('smoothing', .1, .88), ('margin', .04, .30)]:
            value = data.get(name)
            if isinstance(value, (int, float)) and low <= value <= high:
                defaults[name] = value
        for name in ('adaptive', 'dwell'):
            if isinstance(data.get(name), bool):
                defaults[name] = data[name]
        if data.get('camera') in ('0', '1', '2', '3'):
            defaults['camera'] = data['camera']
        if data.get('profile') in ('palm', 'classic'):
            defaults['profile'] = data['profile']
        if valid_bounds(data.get('bounds')):
            defaults['bounds'] = data['bounds']
    except (OSError, ValueError, TypeError):
        pass
    return defaults


def save_settings(data, path=None):
    path = path or settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Replace atomically so a partial write cannot damage the preferences.
    temp = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                                delete=False) as f:
            temp = Path(f.name)
            json.dump(data, f, indent=2)
        temp.replace(path)
    finally:
        if temp and temp.exists():
            temp.unlink()
