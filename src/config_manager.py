import json
import os
import copy
import tempfile
from typing import Any, Dict

APP_DIR = os.path.join(os.getenv("APPDATA", os.path.expanduser("~")), "MaintenanceGoblin")
CONFIG_DIR = os.path.join(APP_DIR, "config")
LOAD_ERRORS = {}
MAX_CONFIG_BYTES = 65536


def _validated(name, data, default):
    if not isinstance(data, dict):
        raise ValueError('Configuration must be an object')
    result = copy.deepcopy(default)
    if name == 'settings.json':
        for key in ('autostart','companion','activity_motion'):
            if type(data.get(key)) is bool:
                result[key] = data[key]
        if data.get('theme') in ('superhero','darkly','flatly'):
            result['theme'] = data['theme']
    elif name == 'achievements.json':
        result['counts'] = {key:value for key,value in data.get('counts',{}).items()
                            if isinstance(key,str) and type(value) is int and value >= 0} if isinstance(data.get('counts'),dict) else {}
        result['unlocked'] = [value for value in data.get('unlocked',[]) if isinstance(value,str)] if isinstance(data.get('unlocked'),list) else []
        for key in ('total_runs','sound'):
            value = data.get(key)
            if (key == 'sound' and type(value) is bool) or (key == 'total_runs' and type(value) is int and value >= 0):
                result[key] = value
    else:
        result.update(data)
    return result


def load_json(name: str, default: Dict[str, Any]) -> Dict[str, Any]:
    """Load ``name`` from ``CONFIG_DIR`` returning ``default`` on error."""

    path = os.path.join(CONFIG_DIR, name)
    try:
        with open(path, "rb") as fh:
            content = fh.read(MAX_CONFIG_BYTES+1)
        if len(content) > MAX_CONFIG_BYTES:
            raise ValueError('Configuration exceeds size limit')
        data = _validated(name,json.loads(content),default)
        LOAD_ERRORS.pop(name,None)
        return data
    except FileNotFoundError:
        return copy.deepcopy(default)
    except (OSError, ValueError, RecursionError) as exc:
        LOAD_ERRORS[name] = f'{name} unavailable; using defaults. Existing file left unchanged. {exc}'
        return copy.deepcopy(default)


def save_json(name: str, data: Dict[str, Any]) -> None:
    """Persist ``data`` as JSON under ``CONFIG_DIR``."""

    os.makedirs(CONFIG_DIR, exist_ok=True)
    path = os.path.join(CONFIG_DIR, name)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=CONFIG_DIR,prefix='.config-',delete=False) as fh:
            temporary = fh.name
            json.dump(data, fh, indent=2,allow_nan=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(temporary,path)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
