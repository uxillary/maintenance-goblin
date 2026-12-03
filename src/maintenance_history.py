"""Local, versioned session records; atomic checkpoints and process-safe updates."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import csv
import json
import os
import tempfile
import threading
import time
import uuid

import psutil

VERSION = 1
RETENTION = 100
LOG_LIMIT = 32768
MAX_RECORD_BYTES = 16 * 1024 * 1024
ROOT = Path(os.getenv('APPDATA', Path.home())) / 'MaintenanceGoblin' / 'history'
_LOCK = threading.RLock()
TASK_STATES = {'queued', 'running', 'successful', 'failed', 'skipped', 'indeterminate'}


class FutureVersion(ValueError):
    """Preserve data written by a newer application without attempting recovery."""


def now():
    return datetime.now(timezone.utc).isoformat()


def alive(record):
    try:
        return abs(psutil.Process(record['owner_pid']).create_time() - record['owner_created']) < .01
    except psutil.NoSuchProcess:
        return False
    except (psutil.AccessDenied, OSError):
        return True  # Inability to inspect another process does not establish a crash.


def needs_attention(record):
    return record['status'] == 'interrupted' or any(
        t.get('attention') or t['status'] in {'failed', 'indeterminate'} for t in record['tasks'])


def outcome(record):
    if any(t['status'] == 'failed' for t in record['tasks']):
        return 'failed'
    if needs_attention(record):
        return 'attention'
    if record['status'] == 'running':
        return 'running'
    if record['status'] == 'partially_completed':
        return 'partial'
    return 'successful' if any(t['status'] == 'successful' for t in record['tasks']) else 'skipped'


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError('Timestamp has no timezone')
    return parsed.astimezone(timezone.utc)


def validate(record):
    if not isinstance(record, dict) or type(record.get('version')) is not int or record['version'] != VERSION:
        raise ValueError('Unsupported or invalid history version')
    if str(uuid.UUID(record['id'])) != record['id']:
        raise ValueError('Invalid session identity')
    timestamp(record['started_at'])
    for key in ('ended_at', 'checkpoint_at', 'recovered_at'):
        if record.get(key) is not None:
            timestamp(record[key])
    if record['status'] not in {'running', 'completed', 'partially_completed', 'interrupted'}:
        raise ValueError('Invalid session status')
    if not isinstance(record['simulation'], bool) or not isinstance(record['tasks'], list) or len(record['tasks']) > 32:
        raise ValueError('Invalid session tasks')
    if not record['tasks'] or any(not isinstance(t, dict) for t in record['tasks']):
        raise ValueError('Invalid session tasks')
    if not isinstance(record['selected_tasks'], list) or [t['label'] for t in record['tasks']] != record['selected_tasks']:
        raise ValueError('Invalid selection')
    labels = record['selected_tasks']
    if any(not isinstance(label, str) or not label or len(label) > 256 for label in labels) or len(set(labels)) != len(labels):
        raise ValueError('Invalid or duplicate task labels')
    for task in record['tasks']:
        if task['status'] not in TASK_STATES or not isinstance(task['label'], str) or not isinstance(task.get('message', ''), str):
            raise ValueError('Invalid task result')
        for key in ('stdout', 'stderr'):
            if not isinstance(task.get(key, ''), str):
                raise ValueError('Invalid log')
        for value in (task.get('duration_seconds'), record.get('duration_seconds')):
            if value is not None and (type(value) not in (int, float) or not 0 <= value < 1e12):
                raise ValueError('Invalid duration')
        for key in ('started_at', 'ended_at'):
            if task.get(key) is not None:
                timestamp(task[key])
        if record['status'] != 'running' and task['status'] in {'queued', 'running'}:
            raise ValueError('Finished session contains unfinished tasks')
        if not isinstance(task.get('attention', False), bool):
            raise ValueError('Invalid diagnostic flag')
        if task.get('exit_code') is not None and type(task['exit_code']) is not int:
            raise ValueError('Invalid exit code')
        stats = task.get('cleanup')
        if stats is not None and (not isinstance(stats, dict) or any(
            type(stats.get(k)) is not int or stats[k] < 0 for k in ('deleted_files', 'skipped_entries', 'removed_bytes'))):
            raise ValueError('Invalid cleanup statistics')
    if (type(record.get('owner_pid')) is not int or not 0 < record['owner_pid'] <= 0xffffffff
            or type(record.get('owner_created')) not in (float, int)
            or not 0 <= record['owner_created'] < 1e12):
        raise ValueError('Invalid session owner')
    return record


def clipped(output):
    if len(output) <= LOG_LIMIT:
        return output
    marker = '\n[...middle omitted from history...]\n'
    half = LOG_LIMIT//2
    return output[:half] + marker + output[-(LOG_LIMIT-half-len(marker)):]


class HistoryStore:
    def __init__(self, simulation=False, root=None, retention=RETENTION):
        self.simulation = simulation
        self.path = Path(root if root is not None else ROOT) / ('simulation' if simulation else 'maintenance')
        self.retention = retention
        if type(retention) is not int or not 1 <= retention <= RETENTION:
            raise ValueError(f'History retention must be between 1 and {RETENTION}.')
        self.warnings = []

    @contextmanager
    def locked(self):
        with _LOCK:
            self.path.mkdir(parents=True, exist_ok=True)
            with (self.path / '.lock').open('a+b') as handle:
                handle.seek(0, 2)
                if handle.tell() == 0:
                    handle.write(b'0')
                    handle.flush()
                deadline = time.monotonic()+2
                while True:
                    try:
                        handle.seek(0)
                        if os.name == 'nt':
                            import msvcrt
                            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                        else:
                            import fcntl
                            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            raise OSError('Maintenance history is busy; try again.')
                        time.sleep(.02)
                try:
                    for temporary in self.path.glob(".checkpoint-*"):
                        temporary.unlink(missing_ok=True)
                    yield
                finally:
                    handle.seek(0)
                    if os.name == 'nt':
                        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        fcntl.flock(handle, fcntl.LOCK_UN)

    def _atomic(self, path, record):
        name = None
        try:
            with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', dir=self.path, prefix='.checkpoint-', delete=False) as handle:
                name = handle.name
                json.dump(record, handle, ensure_ascii=False, allow_nan=False)
                if handle.tell() > MAX_RECORD_BYTES:
                    raise ValueError('History record exceeds the storage limit')
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(name, path)
        finally:
            if name and os.path.exists(name):
                os.unlink(name)

    def _load(self, path, identity):
        with path.open('rb') as handle:
            content = handle.read(MAX_RECORD_BYTES + 1)
        if len(content) > MAX_RECORD_BYTES:
            raise ValueError('History record exceeds the storage limit')
        raw = json.loads(content.decode('utf-8'))
        if isinstance(raw, dict) and raw.get('version') not in (None, VERSION):
            raise FutureVersion('Unsupported history version; preserved unchanged.')
        data = validate(raw)
        if data['id'] != identity or data['simulation'] != self.simulation:
            raise ValueError('History identity mismatch')
        return data

    def _read(self, path):
        try:
            return self._load(path, path.stem)
        except FutureVersion as exc:
            self.warnings.append(f'Unavailable record {path.stem}: {exc}')
            return None
        except (ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError, FileNotFoundError) as exc:
            backup = path.with_suffix('.bak')
            try:
                data = self._load(backup, path.stem)
            except FutureVersion as version_error:
                self.warnings.append(f'Unavailable record {path.stem}: {version_error}')
                return None
            except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
                if path.exists():
                    os.replace(path, path.with_suffix('.corrupt'))
                elif backup.exists():
                    os.replace(backup, path.with_suffix('.corrupt'))
                self.warnings.append(f'Unavailable record {path.stem}: {exc}; preserved as a recovery copy.')
                return None
            if path.exists():
                os.replace(path, path.with_suffix('.corrupt'))
            self._atomic(path, data)
            self.warnings.append(f'Recovered record {path.stem} from its previous checkpoint.')
            return data

    def _write(self, record):
        validate(record)
        if record['simulation'] != self.simulation:
            raise ValueError('Simulation cannot write maintenance history')
        path = self.path / (record['id'] + '.json')
        if path.exists():
            previous = self._read(path)
            if previous:
                self._atomic(path.with_suffix('.bak'), previous)
            elif path.exists():
                raise ValueError('An unavailable history record cannot be overwritten.')
        self._atomic(path, record)

    def _records(self):
        records = []
        # A crash can leave only the backup after quarantining a damaged primary.
        paths = set(self.path.glob('*.json')) | {p.with_suffix('.json') for p in self.path.glob('*.bak')}
        for path in sorted(paths):
            try:
                record = self._read(path)
            except OSError as exc:
                self.warnings.append(f'Unavailable record {path.stem}: {exc}; left unchanged.')
                continue
            if record is None:
                continue
            if record['status'] == 'running' and not alive(record):
                record.update(status='interrupted', ended_at=None, duration_seconds=None, recovered_at=now())
                for task in record['tasks']:
                    if task['status'] == 'running':
                        task.update(status='indeterminate', attention=True,
                                    message='Application ended before a result was recorded. The Windows tool may have continued; its result is unknown.')
                    elif task['status'] == 'queued':
                        task.update(status='skipped', message='No recorded execution before interruption.')
                try:
                    self._write(record)
                except (OSError, ValueError) as exc:
                    self.warnings.append(f'Interrupted record {path.stem} could not be checkpointed: {exc}')
            records.append(record)
        for path in self.path.glob('*.corrupt'):
            if not path.with_suffix('.json').exists() and not any(path.stem in warning for warning in self.warnings):
                self.warnings.append(f'Unavailable record {path.stem}: recovery copy retained.')
        return sorted(records, key=lambda r: timestamp(r['started_at']), reverse=True)

    def _retain(self, records):
        finished = [r for r in records if r['status'] != 'running']
        evicted = {r['id'] for r in finished[self.retention:]}
        for identity in evicted:
            self._delete(identity)
        quarantined = sorted((p for p in self.path.glob('*.corrupt') if not p.with_suffix('.json').exists()),
                             key=lambda p:p.stat().st_mtime,reverse=True)
        for path in quarantined[self.retention:]:
            path.unlink()
            path.with_suffix('.bak').unlink(missing_ok=True)
        return [r for r in records if r['id'] not in evicted]

    def list(self):
        if not self.path.exists():
            self.warnings = []
            return []
        with self.locked():
            self.warnings = []
            return self._retain(self._records())

    def save(self, record):
        with self.locked():
            self._write(record)
            self._retain(self._records())

    def _delete(self, identity):
        identity = str(uuid.UUID(identity))
        # Remove recovery copies first so a crash cannot resurrect a deleted primary.
        for extension in ('.bak', '.corrupt', '.json'):
            (self.path / (identity + extension)).unlink(missing_ok=True)

    def delete(self, identity):
        identity = str(uuid.UUID(identity))
        with self.locked():
            records = self._records()
            if any(r['id'] == identity and r['status'] == 'running' for r in records):
                raise ValueError('A running session cannot be deleted.')
            self._delete(identity)

    def clear(self):
        with self.locked():
            records = self._records()
            if any(r['status'] == 'running' for r in records):
                raise ValueError('Finish active sessions before clearing history.')
            # Include unreadable records and their recovery copies, preserving the lock file.
            for path in sorted(self.path.iterdir(), key=lambda p: p.suffix == '.json'):
                if path.suffix in {'.json', '.bak', '.corrupt'}:
                    path.unlink()


class SessionRecorder:
    def __init__(self, store, labels, warning=lambda message: None):
        self.store, self.warning = store, warning
        self.started = time.monotonic()
        self.record = {'version': VERSION, 'id': str(uuid.uuid4()), 'simulation': store.simulation,
                       'started_at': now(), 'ended_at': None, 'duration_seconds': None,
                       'status': 'running', 'selected_tasks': list(labels),
                       'owner_pid': os.getpid(), 'owner_created': psutil.Process().create_time(),
                       'tasks': [{'label': label, 'status': 'queued', 'message': '', 'duration_seconds': None,
                                  'exit_code': None, 'attention': False, 'cleanup': None,
                                  'stdout': '', 'stderr': ''} for label in labels]}
        self.checkpoint()

    def checkpoint(self):
        self.record['checkpoint_at'] = now()
        try:
            self.store.save(self.record)
        except (OSError, ValueError) as exc:
            self.warning(f'History could not be saved: {exc}')

    def begin_task(self, label):
        task = next(t for t in self.record['tasks'] if t['label'] == label)
        task.update(status='running', started_at=now())
        self.current_label = label
        self.output_checkpoint = time.monotonic()
        self.checkpoint()

    def observe_output(self, stream, value):
        # Called by the pipe-draining worker, never by Tk or the reader threads.
        task = next(t for t in self.record['tasks'] if t['label'] == self.current_label)
        combined = task[stream]+value
        task[stream] = clipped(combined)
        task[stream+'_truncated'] = task.get(stream+'_truncated',False) or len(combined)>LOG_LIMIT
        if time.monotonic()-self.output_checkpoint >= 5:
            self.checkpoint()
            self.output_checkpoint = time.monotonic()

    def complete_task(self, label, result, seconds):
        task = next(t for t in self.record['tasks'] if t['label'] == label)
        task.update(status=result.status, message=result.message, attention=result.attention,
                    duration_seconds=seconds, exit_code=result.returncode, ended_at=now(),
                    cleanup=result.cleanup)
        for key in ('stdout', 'stderr'):
            output = getattr(result, key)
            task[key] = clipped(output)
            task[key+'_truncated'] = len(output) > LOG_LIMIT
        self.checkpoint()

    def finish(self, interrupted=False, stopped=False):
        pending = [t for t in self.record['tasks'] if t['status'] in {'queued', 'running'}]
        for task in pending:
            was_running = task['status'] == 'running'
            task.update(status='indeterminate' if was_running else 'skipped', attention=was_running,
                        message='Execution interrupted; result unavailable.' if was_running else 'Stopped before this task started.')
        self.record.update(status='interrupted' if interrupted else ('partially_completed' if pending or stopped else 'completed'),
                           ended_at=now(), duration_seconds=time.monotonic()-self.started)
        self.checkpoint()


def filtered(records, query='', selection='All'):
    def matches(record):
        state = outcome(record)
        options = {'Successful': state == 'successful' and record['status'] == 'completed', 'Needs attention': needs_attention(record),
                   'Failed': state == 'failed', 'Interrupted': record['status'] == 'interrupted',
                   'Partially completed': record['status'] == 'partially_completed'}
        return (selection == 'All' or options.get(selection, False)) and query.strip().casefold() in (
            record['started_at']+' '+record['status'].replace('_', ' ')+' '+state+' '+' '.join(t['label']+' '+t.get('message','') for t in record['tasks'])).casefold()
    return [record for record in records if matches(record)]


def aggregate(records):
    tasks = [t for r in records for t in r['tasks']]
    return {'sessions': len(records), 'tasks_executed': sum(t['status'] not in {'queued','running','skipped'} for t in tasks),
            'needs_review': sum(needs_attention(r) for r in records),
            'removed_bytes': sum((t.get('cleanup') or {}).get('removed_bytes', 0) for t in tasks),
            'cleanup_measurements': sum(t.get('cleanup') is not None for t in tasks)}


def report(record):
    lines = ['Maintenance Goblin — Session report', 'SIMULATION' if record['simulation'] else 'MAINTENANCE',
             f"Session: {record['id']}", f"Started (UTC): {record['started_at']}",
             f"Ended (UTC): {record.get('ended_at') or 'Unknown — interrupted or still running'}",
             f"Last checkpoint (UTC): {record.get('checkpoint_at', 'Unavailable')}",
             f"Status: {record['status'].replace('_', ' ')} · {outcome(record)}",
             f"Duration: {record['duration_seconds']:.1f} seconds" if record.get('duration_seconds') is not None else 'Duration: unavailable',
             'Successful execution is not an independent confirmation of system health.', '']
    for task in record['tasks']:
        lines.extend([f"{task['label']} — {task['status']}",
                      f"Started (UTC): {task.get('started_at') or 'Unavailable — no recorded start'}",
                      f"Ended (UTC): {task.get('ended_at') or 'Unavailable — no recorded finish'}",
                      (f"Duration: {task['duration_seconds']:.1f} seconds" if task.get('duration_seconds') is not None else 'Duration: unavailable') + f" · Exit code: {task.get('exit_code') if task.get('exit_code') is not None else 'Unavailable'}",
                      ('ATTENTION: ' if task.get('attention') or task['status'] in {'failed','indeterminate'} else '')+task.get('message','')])
        if task['status'] == 'failed':
            lines.append('The operation reported failure. Review its output before considering another run.')
        if task['status'] == 'indeterminate':
            lines.append('The available information did not confirm the result. Do not assume a repair succeeded.')
        if task.get('cleanup'):
            stats = task['cleanup']
            lines.append(f"Cleanup: {stats['deleted_files']} files deleted; {stats['skipped_entries']} entries skipped; {stats['removed_bytes']} file bytes removed (not recovered disk space).")
        for stream in ('stdout','stderr'):
            if task.get(stream):
                lines.extend([f'[{stream}]', task[stream]])
            if task.get(stream+'_truncated'):
                lines.append(f'[{stream} truncated to {LOG_LIMIT} characters in history]')
        lines.append('')
    return '\n'.join(lines)


@contextmanager
def local_export(path, encoding='utf-8'):
    """Replace an export only when its complete contents have reached disk."""
    path = Path(path)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding=encoding, newline='', dir=path.parent,
                                         prefix='.goblin-export-', delete=False) as handle:
            name = handle.name
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)


def export_text(record, path):
    with local_export(path) as handle:
        handle.write(report(record))


def export_csv(records, path):
    # Prevent spreadsheet formula interpretation of recorded command text.
    def safe(value):
        return "'"+value if isinstance(value,str) and value.lstrip().startswith(('=','+','-','@')) else value
    with local_export(path, encoding='utf-8-sig') as handle:
        writer = csv.writer(handle)
        writer.writerow(['session_id','simulation','started_utc','session_status','session_outcome','session_seconds',
                         'task','task_outcome','task_seconds','exit_code','attention','message','deleted_files','skipped_entries','removed_bytes',
                         'ended_utc','task_started_utc','task_ended_utc'])
        for r in records:
            for t in r['tasks']:
                stats = t.get('cleanup') or {}
                writer.writerow([safe(v) for v in [r['id'],r['simulation'],r['started_at'],r['status'],outcome(r),r.get('duration_seconds'),
                    t['label'],t['status'],t.get('duration_seconds'),t.get('exit_code'),t.get('attention'),t.get('message',''),
                    stats.get('deleted_files'),stats.get('skipped_entries'),stats.get('removed_bytes'),
                    r.get('ended_at'),t.get('started_at'),t.get('ended_at')]])
