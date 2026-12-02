"""Local, validated task selections. Profiles never contain executable commands."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import tempfile
import unicodedata

from config_manager import CONFIG_DIR


TASK_LABELS = ('DISM Health Restore', 'SFC Scan', 'Check Disk', 'Clear Temp', 'Disk Cleanup', 'Drive Optimization')
MAX_PROFILES = 20
MAX_BYTES = 65536


@dataclass(frozen=True)
class Profile:
    name: str
    tasks: tuple
    purpose: str
    diagnostics: bool = False


BUILTINS = (
    Profile('Quick Check', (), 'Collect a read-only System, Hardware, Storage and Windows snapshot.', True),
    Profile('Windows Repair', TASK_LABELS[:2], 'Repair the Windows component store, then protected system files.'),
    Profile('Storage Maintenance', TASK_LABELS[2:], 'Check the system drive, clear available temp files, open Disk Cleanup and optimize the system drive.'),
    Profile('Full Maintenance', TASK_LABELS, 'Run all six existing maintenance operations, with DISM before SFC.'),
    Profile('Custom', (), 'Choose individual operations below. Only checked tasks will run.'),
)


def validate_name(name):
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 48 or any(unicodedata.category(c).startswith('C') for c in name):
        raise ValueError('Use a profile name of 1–48 characters without control characters.')
    return name.strip()


def validate_tasks(tasks):
    if not isinstance(tasks, (list, tuple)) or not tasks or any(not isinstance(t,str) or t not in TASK_LABELS for t in tasks):
        raise ValueError('A saved profile must select at least one known maintenance task.')
    if len(tasks) != len(set(tasks)):
        raise ValueError('A saved profile cannot repeat tasks.')
    # Always use the established execution order, never JSON ordering.
    return tuple(t for t in TASK_LABELS if t in tasks)


class ProfileStore:
    def __init__(self, path=None):
        self.path = Path(path) if path is not None else Path(CONFIG_DIR) / 'profiles.json'

    def load(self):
        try:
            with self.path.open('rb') as handle:
                content = handle.read(MAX_BYTES+1)
        except FileNotFoundError:
            return []
        if len(content) > MAX_BYTES:
            raise ValueError('Saved profiles exceed the local size limit; file left unchanged.')
        try:
            data = json.loads(content)
            if not isinstance(data,dict) or type(data.get('version')) is not int or data['version'] != 1:
                raise ValueError('Unsupported profile format; file left unchanged.')
            records = data.get('profiles')
            if not isinstance(records,list) or len(records) > MAX_PROFILES:
                raise ValueError('Invalid saved profile list.')
            profiles, names = [], set()
            for item in records:
                if not isinstance(item,dict):
                    raise ValueError('Invalid saved profile.')
                name = validate_name(item.get('name'))
                if name.casefold() in names:
                    raise ValueError('Duplicate saved profile names.')
                names.add(name.casefold())
                profiles.append(Profile(name, validate_tasks(item.get('tasks')), 'Your locally saved task selection.'))
            return profiles
        except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
            raise ValueError('Saved profiles are unreadable; file left unchanged.') from exc

    def save(self, name, tasks, replace=False):
        name, tasks = validate_name(name), validate_tasks(tasks)
        profiles = self.load()  # Never overwrite a corrupt/future file.
        existing = next((p for p in profiles if p.name.casefold() == name.casefold()), None)
        if existing and not replace:
            raise ValueError('A profile with this name already exists.')
        profiles = [p for p in profiles if p is not existing]
        if len(profiles) >= MAX_PROFILES:
            raise ValueError(f'At most {MAX_PROFILES} custom profiles can be saved.')
        profiles.append(Profile(name,tasks,'Your locally saved task selection.'))
        content = json.dumps({'version':1,'profiles':[{'name':p.name,'tasks':list(p.tasks)} for p in profiles]}, ensure_ascii=False, indent=2)
        if len(content.encode('utf-8')) > MAX_BYTES:
            raise ValueError('Saved profiles exceed the local size limit.')
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=self.path.parent,prefix='.profiles-',suffix='.tmp',delete=False) as handle:
                temporary = handle.name
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary,self.path)
        finally:
            if temporary and os.path.exists(temporary):
                os.unlink(temporary)
        return profiles[-1]
