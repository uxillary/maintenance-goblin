"""Maintenance Goblin
=====================

A playful Windows maintenance utility with a cheeky personality.  This
module contains the core logic and GUI for the Maintenance Goblin
application.  It now offers a more featureful interface with task
selection, system information, log exporting and a lightweight testing
mode.
"""

from __future__ import annotations

import argparse
import ctypes
import datetime as dt
import os
import platform
import queue
import subprocess
import ntpath
import re
import stat
import codecs
import locale
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog
from dataclasses import dataclass
from typing import Callable, Dict, Literal, Optional

import psutil
import ttkbootstrap as ttkb
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ScrolledText

import achievements
import autostart
import updater
import ui_visuals
import ui_accessibility
import live_feedback
import maintenance_history
from history_view import HistoryView
from diagnostics_view import DiagnosticsView
from profiles_view import ProfileControls
from toolbox_view import ToolboxView
from windows_paths import system_directory
from dashboard_lock import DashboardLock
from report_export import local_export
from ttkbootstrap.widgets import ToolTip

ui_visuals.install_palettes()
ttkb.install_legacy_themes()
from config_manager import load_json, save_json

__all__ = ["__version__", "main"]

# When packaged with PyInstaller using the ``--windowed`` flag, ``sys.stdout``
# and ``sys.stderr`` are ``None`` because there is no attached console.  The
# :mod:`argparse` module expects these streams to be writable when displaying
# usage or error messages.  If either stream is ``None`` it will raise
# ``AttributeError`` when attempting to call ``write``.  To avoid crashing when
# the application is executed as a GUI-only program, provide dummy file objects
# that safely discard any output.
if sys.stdout is None:  # pragma: no cover - relies on PyInstaller behaviour
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:  # pragma: no cover - relies on PyInstaller behaviour
    sys.stderr = open(os.devnull, "w")


# Semantic version of the application
__version__ = "0.3.0"

APP_NAME = "Maintenance Goblin"
APP_USER_MODEL_ID = "Uxillary.MaintenanceGoblin"
BASE_DIR = getattr(sys, "_MEIPASS", os.path.abspath(os.path.dirname(__file__)))
ICON_PATH = os.path.join(BASE_DIR, "goblin.ico")

# Resolve user-specific application directory
APP_DIR = os.path.join(
    os.getenv("APPDATA", os.path.expanduser("~")), "MaintenanceGoblin"
)
LOG_DIR = os.path.join(APP_DIR, "logs")

SETTINGS = load_json("settings.json", {"autostart": False})

INITIAL_SELECTION: list[str] = []
TEST_MODE = False
DEBUG_MODE = False
SILENT_MODE = False
THEME_CYCLE = ("superhero", "darkly", "flatly")
THEME_NAMES = {
    "superhero": "Slate",
    "darkly": "Charcoal",
    "flatly": "Daylight",
}


class GoblinWindow(ttkb.Window):
    """Keep toolkit defaults from replacing our Windows taskbar identity."""

    def _loadtk(self) -> None:
        super()._loadtk()
        # Theme/image initialization may service events before composition.
        # Withdraw at Tk creation so a blank default-sized window never flashes.
        self.withdraw()

    @staticmethod
    def _set_app_user_model_id() -> None:
        # Window invokes this hook before creating the native Tk window.
        if sys.platform == 'win32':
            try:
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
            except (AttributeError, OSError):
                pass


def set_window_icon(window: tk.Misc) -> None:
    """Apply the application icon when the platform and Tk support it."""

    if not os.path.isfile(ICON_PATH):
        return
    try:
        if isinstance(window, tk.Tk):
            window.iconbitmap(default=ICON_PATH)
        window.iconbitmap(ICON_PATH)  # type: ignore[attr-defined]
    except (AttributeError, tk.TclError):
        # ``.ico`` window icons are Windows-specific. Packaging should still
        # remain usable if Tk cannot load one on another platform.
        pass

@dataclass
class Task:
    """Container describing an executable task."""

    label: str
    command: Optional[str] = None
    log_file: Optional[str] = None
    func: Optional[Callable[[tk.Text], Optional[TaskResult]]] = None
    parser: Optional[Callable[[str], str]] = None


@dataclass(frozen=True)
class TaskResult:
    status: Literal["successful", "failed", "skipped", "indeterminate"]
    message: str
    returncode: Optional[int] = None
    stdout: str = ""
    stderr: str = ""
    attention: bool = False
    cleanup: Optional[dict] = None


def is_admin() -> bool:
    """Return ``True`` if the current process has administrative rights."""

    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except Exception:  # pragma: no cover - platform specific
        return False


ADMIN_TASKS = {"SFC Scan", "DISM Health Restore", "Check Disk", "Drive Optimization"}


def request_elevation(arguments: list[str]) -> bool:
    """Relaunch this application only; ShellExecute <=32 includes UAC cancellation."""
    args = list(arguments)
    frozen = getattr(sys, "frozen", False)
    if not frozen:
        args.insert(0, os.path.abspath(__file__))
    reset_key = "PYINSTALLER_RESET_ENVIRONMENT"
    previous_reset = os.environ.get(reset_key)
    try:
        if frozen:
            # This replacement outlives the original one-file process. Give it
            # its own extraction directory before the original cleans up its
            # temporary files (PyInstaller 6.9+ restart protocol).
            os.environ[reset_key] = "1"
        execute = ctypes.windll.shell32.ShellExecuteW
        execute.restype = ctypes.c_void_p
        execute.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                            ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
        result = execute(
            None, "runas", sys.executable, subprocess.list2cmdline(args), None, 1
        )
        return bool(result and result > 32)
    except OSError:
        return False
    finally:
        if frozen:
            if previous_reset is None:
                os.environ.pop(reset_key, None)
            else:
                os.environ[reset_key] = previous_reset


def needs_elevation(tasks) -> bool:
    return os.name == "nt" and not TEST_MODE and not is_admin() and any(
        task.label in ADMIN_TASKS for task in tasks
    )


def log_message(widget: tk.Text, message: str) -> None:
    """Append ``message`` to ``widget`` and optionally echo to console."""

    if DEBUG_MODE:
        print(message)

    target = getattr(widget, "text", widget)
    target.configure(state="normal")
    target.insert("end", f"{message}\n")
    target.see("end")
    target.configure(state="disabled")


# ---------------------------------------------------------------------------
# Task helpers
# ---------------------------------------------------------------------------


def parse_sfc(output: str) -> str:
    """Return a short status message based on ``sfc`` output."""

    lower = output.lower()
    if "no integrity violations" in lower or "did not find any integrity violations" in lower:
        return "SFC: No integrity violations found."
    if "successfully repaired" in lower:
        return "SFC: Corrupted files repaired."
    return "SFC: Review log for details."


def parse_dism(output: str) -> str:
    """Return a short status message based on ``dism`` output."""

    lower = output.lower()
    if "restore operation completed successfully" in lower:
        return "DISM: Restore operation completed successfully."
    return "DISM: Review log for details."


def parse_chkdsk(output: str) -> str:
    """Return a short status message based on ``chkdsk`` output."""

    lower = output.lower()
    if "found no problems" in lower or "no problems found" in lower:
        return "CHKDSK: No problems found."
    return "CHKDSK: Review log for findings."


def interpret_command_result(task: Task, returncode: int, stdout: str, stderr: str) -> TaskResult:
    """Interpret tool output conservatively; a command exit alone is not a repair result."""

    output = f"{stdout}\n{stderr}".lower()
    attention = False
    if task.label == "SFC Scan":
        if "unable to fix some" in output or "could not perform the requested operation" in output:
            status, message = "failed", "SFC could not complete the repair."
        elif "no integrity violations" in output or "did not find any integrity violations" in output or "successfully repaired" in output:
            status, message = ("successful", parse_sfc(output)) if returncode == 0 else (
                "indeterminate", "SFC reported success but returned a nonzero exit code. Review the log."
            )
        elif returncode != 0:
            status, message = "failed", "SFC exited without a confirmed result. Review the log."
        else:
            status, message = "indeterminate", "SFC result could not be confirmed. Review the log."
    elif task.label == "DISM Health Restore":
        if "restore operation completed successfully" in output and returncode == 0:
            status, message = "successful", parse_dism(output)
        elif "restore operation completed successfully" in output:
            status, message = "indeterminate", "DISM reported success but returned a nonzero exit code. Review the log."
        elif returncode != 0:
            status, message = "failed", "DISM restore failed. Review the log."
        else:
            status, message = "indeterminate", "DISM result could not be confirmed. Review the log."
    elif task.label == "Check Disk":
        if "found no problems" in output or "no problems found" in output:
            status, message = ("successful", parse_chkdsk(output)) if returncode == 0 else (
                "indeterminate", "CHKDSK reported no problems but returned a nonzero exit code. Review the log."
            )
        elif returncode in (0, 1) and (
            "found problems" in output or "found errors" in output or "errors found" in output
        ):
            status, message = "successful", "CHKDSK completed the read-only scan and found problems. Review the log."
            attention = True
        elif returncode != 0:
            status, message = "failed", "CHKDSK could not confirm a completed scan. Review the log."
        else:
            status, message = "indeterminate", "CHKDSK result could not be confirmed. Review the log."
    elif task.label == "Disk Cleanup" and returncode == 0:
        status, message = "indeterminate", "Disk Cleanup exited; cleanup results are not available."
    elif returncode == 0:
        status, message = "successful", f"{task.label} completed."
    else:
        status, message = "failed", f"{task.label} exited with code {returncode}."
    return TaskResult(status, message, returncode, stdout, stderr, attention)


def system_drive() -> str:
    """Resolve the Windows installation drive without guessing C:."""
    if os.name == "nt":
        buffer = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.kernel32.GetWindowsDirectoryW(buffer, len(buffer)):
            drive = ntpath.splitdrive(buffer.value)[0]
            if drive:
                return drive
    drive = os.environ.get("SystemDrive", "")
    if re.fullmatch(r"[A-Za-z]:", drive):
        return drive
    raise OSError("Cannot resolve the Windows system drive")


def clear_temp(log_widget: tk.Text) -> TaskResult:
    """Delete regular files only, without traversing links or reparse points."""
    if TEST_MODE:
        return TaskResult("skipped", "Cleanup disabled in simulation.")
    root = os.environ.get("TEMP", "")
    if not root or not os.path.isabs(root):
        return TaskResult("skipped", "Temporary directory is unavailable.")
    root = os.path.abspath(root)
    deleted = skipped = removed = 0
    def safe(path):
        info = os.lstat(path)
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            return False
        return True
    # Reject a drive root, protected directories, and any linked ancestor.
    try:
        protected = [os.path.abspath(x) for x in (os.environ.get("SystemRoot", ""), os.path.expanduser("~"),
                     os.environ.get('APPDATA',''),os.environ.get('LOCALAPPDATA',''),os.environ.get('ProgramFiles','')) if x]
        if os.path.dirname(root) == root or any(
            os.path.commonpath([root, path]) == root for path in protected
            if os.path.splitdrive(root)[0].lower() == os.path.splitdrive(path)[0].lower()
        ):
            raise OSError("Unsafe temporary directory")
        windows = os.environ.get('SystemRoot')
        if windows:
            windows = os.path.normcase(os.path.abspath(windows))
            candidate = os.path.normcase(root)
            if os.path.splitdrive(candidate)[0] == os.path.splitdrive(windows)[0] and os.path.commonpath([candidate,windows]) == windows:
                if candidate != os.path.join(windows,'temp'):
                    raise OSError('Only the Windows Temp directory may be cleaned inside the Windows installation.')
        current = root
        while True:
            if not safe(current):
                raise OSError("Linked temporary directory")
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
        def visit(directory):
            nonlocal deleted, skipped, removed
            try:
                with os.scandir(directory) as entries:
                    for entry in entries:
                        try:
                            # Recheck ancestry immediately before each operation.
                            ancestor = entry.path
                            while ancestor != root:
                                if not safe(ancestor):
                                    raise OSError("Reparse point")
                                ancestor = os.path.dirname(ancestor)
                            if not safe(root):
                                raise OSError("Reparse point")
                            info = entry.stat(follow_symlinks=False)
                            if stat.S_ISDIR(info.st_mode):
                                visit(entry.path)
                            elif stat.S_ISREG(info.st_mode):
                                os.remove(entry.path)
                                deleted += 1
                                removed += info.st_size
                            else:
                                skipped += 1
                        except OSError:
                            skipped += 1
            except OSError:
                skipped += 1
        visit(root)
    except OSError as exc:
        return TaskResult("skipped", f"Cleanup refused: {exc}")
    message = f"Deleted {deleted} files; skipped {skipped} entries; removed {removed} bytes (file sizes)."
    log_message(log_widget, message)
    return TaskResult("indeterminate" if skipped else "successful", message, cleanup={
        "deleted_files": deleted, "skipped_entries": skipped, "removed_bytes": removed})


TASKS: list[Task] = [
    Task(
        "DISM Health Restore",
        "DISM /Online /Cleanup-Image /RestoreHealth",
        "dism_log.txt",
        parser=parse_dism,
    ),
    Task(
        "SFC Scan",
        "sfc /scannow",
        "sfc_log.txt",
        parser=parse_sfc,
    ),
    Task("Check Disk", "chkdsk", "chkdsk_log.txt", parser=parse_chkdsk),
    Task("Clear Temp", func=clear_temp),
    Task("Disk Cleanup", "cleanmgr"),
    Task("Drive Optimization", "defrag", "defrag_log.txt"),
]

TASK_DURATION_GUIDANCE = {
    "SFC Scan": "usually 5–15 min",
    "DISM Health Restore": "usually 5–20 min",
    "Check Disk": "usually 1–10 min",
    "Clear Temp": "usually under 1 min",
    "Disk Cleanup": "varies; may wait for Windows",
    "Drive Optimization": "usually under 5 min; varies by drive",
}

TASK_READY_GUIDANCE = {
    "SFC Scan": "Typical: 5–15 min",
    "DISM Health Restore": "Typical: 5–20 min",
    "Check Disk": "Typical: 1–10 min",
    "Clear Temp": "Typical: under 1 min",
    "Disk Cleanup": "Typical: varies",
    "Drive Optimization": "Typical: under 5 min",
}

TASK_ESTIMATE_MINUTES = {
    "SFC Scan": (5, 15),
    "DISM Health Restore": (5, 20),
    "Check Disk": (1, 10),
    "Clear Temp": (0, 1),
    "Drive Optimization": (0, 5),
}


def format_duration(seconds: float) -> str:
    """Return an elapsed duration in a compact, human-readable form."""

    total_seconds = max(0, int(seconds))
    if total_seconds < 60:
        return f"{total_seconds}s"
    minutes, remaining_seconds = divmod(total_seconds, 60)
    if minutes < 60:
        return f"{minutes}m {remaining_seconds:02d}s"
    hours, remaining_minutes = divmod(minutes, 60)
    return f"{hours}h {remaining_minutes:02d}m"


def estimate_total_duration(task_labels: list[str]) -> str:
    """Return concise approximate guidance for the selected maintenance plan."""

    if not task_labels:
        return "—"
    if len(task_labels) == len(TASKS):
        return "roughly 15–40+ min"
    if len(task_labels) == 1:
        return TASK_DURATION_GUIDANCE[task_labels[0]].replace("usually ", "")
    if "Disk Cleanup" in task_labels:
        return "varies with Disk Cleanup"
    estimates = [TASK_ESTIMATE_MINUTES[label] for label in task_labels]
    minimum = max(1, sum(item[0] for item in estimates))
    maximum = sum(item[1] for item in estimates)
    return f"roughly {minimum}–{maximum} min"


def command_args(task: Task) -> list[str]:
    args = task.command.split()
    executable = {'sfc':'sfc.exe','dism':'Dism.exe','chkdsk':'chkdsk.exe',
                  'cleanmgr':'cleanmgr.exe','defrag':'defrag.exe'}.get(args[0].lower())
    if not executable:
        raise ValueError('Unknown maintenance command')
    args[0] = str(system_directory() / executable)
    if task.label in {"Check Disk", "Drive Optimization"}:
        args.append(system_drive())
        if task.label == "Drive Optimization":
            args.append("/O")
    return args


def stream_command(task: Task, log_widget, ui) -> tuple[int, str, str]:
    """Drain both pipes concurrently; preserve decoded output and the exit code."""
    process = subprocess.Popen(command_args(task), shell=False,
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    chunks = queue.Queue()
    def read_pipe(pipe, name):
        try:
            first = pipe.read(2)
            encoding = "utf-16" if first in (b"\xff\xfe", b"\xfe\xff") else (
                "utf-16-le" if len(first) == 2 and first[1] == 0 else locale.getpreferredencoding(False)
            )
            decoder = codecs.getincrementaldecoder(encoding)(errors="replace")
            pending = decoder.decode(first)
            while True:
                data = pipe.read(1)
                if not data:
                    pending += decoder.decode(b"", final=True)
                    if pending:
                        chunks.put((name, pending))
                    break
                value = decoder.decode(data)
                pending += value
                if value in ("\r", "\n"):
                    chunks.put((name, pending))
                    pending = ""
        finally:
            pipe.close()
            chunks.put((name, None))
    readers = [threading.Thread(target=read_pipe, args=(pipe, name), daemon=True)
               for pipe, name in ((process.stdout, "stdout"), (process.stderr, "stderr"))]
    for reader in readers:
        reader.start()
    captured = {"stdout": [], "stderr": []}
    finished = 0
    while finished < 2:
        name, value = chunks.get()
        if value is None:
            finished += 1
            continue
        captured[name].append(value)
        recorder = ui.get("session_recorder")
        if recorder:
            recorder.observe_output(name, value)
        if value.strip():
            log_message(log_widget, ("[stderr] " if name == "stderr" else "") + value.strip())
        # Only SFC and DISM have a single scan/restore percentage we can display.
        match = re.search(r"(?<![\d.,])(\d{1,3}(?:[.,]\d+)?)\s*%", value)
        if match and task.label in {"SFC Scan", "DISM Health Restore"}:
            percent = float(match.group(1).replace(",", "."))
            if 0 <= percent <= 100 and "activity" in ui:
                def update(percent=percent):
                    ui["activity"].stop()
                    ui["activity"].configure(mode="determinate", maximum=100, value=percent)
                    if 'task_progress_var' in ui:
                        ui['task_progress_var'].set(f'{percent:g}%')
                    ui["task_status_vars"][task.label].set(f"Running · {percent:g}%")
                post_ui(ui, update)
    return process.wait(), "".join(captured["stdout"]), "".join(captured["stderr"])


def run_task(task: Task, ui: Dict[str, tk.Widget]) -> TaskResult:
    """Execute ``task`` and display output in the log widget."""

    log_widget: tk.Text = ui["log"]
    log_message(log_widget, f"\n▶ {task.label} started...")

    if TEST_MODE:
        # Simulated output for demonstration or tests
        time.sleep(0.2)
        fake_output = f"[Simulated output for {task.label}]"
        log_message(log_widget, fake_output)
        outcome = TaskResult("successful", f"{task.label} completed (simulated).")

    else:
        try:
            if task.func:
                outcome = task.func(log_widget) or TaskResult(
                    "successful", f"{task.label} completed."
                )
            else:
                code, stdout, stderr = stream_command(task, log_widget, ui)
                outcome = interpret_command_result(task, code, stdout, stderr)
                if task.log_file:
                    try:
                        os.makedirs(LOG_DIR, exist_ok=True)
                        with open(os.path.join(LOG_DIR, task.log_file), "w", encoding="utf-8") as fh:
                            fh.write(stdout)
                            if stderr:
                                fh.write(f"\n[stderr]\n{stderr}")
                    except OSError as exc:
                        log_message(log_widget, f'Could not save task log: {exc}. Command result is unchanged.')

        except Exception as exc:  # pragma: no cover - defensive
            outcome = TaskResult("failed", f"Error during {task.label}: {exc}")

    icon = {"successful": "✅", "failed": "❌", "skipped": "⏭", "indeterminate": "⚠"}[outcome.status]
    code = f" (exit code {outcome.returncode})" if outcome.returncode is not None else ""
    log_message(log_widget, f"{icon} {task.label}: {outcome.status}{code}. {outcome.message}")
    if outcome.status == "successful" and not TEST_MODE:
        try:
            for name in achievements.record(task.label):
                log_message(log_widget, f"Achievement unlocked: {name}")
        except Exception as exc:  # pragma: no cover - defensive
            log_message(log_widget, f"Could not record achievement for {task.label}: {exc}")
    return outcome


def start_history(tasks, ui):
    try:
        store = ui.get("history_store") or maintenance_history.HistoryStore(TEST_MODE)
        return maintenance_history.SessionRecorder(store, [task.label for task in tasks],
            warning=lambda message: log_message(ui["log"], message))
    except (OSError, ValueError) as exc:
        log_message(ui["log"], f"History unavailable: {exc}")
        return None


def run_recorded_tasks(tasks, ui):
    """CLI/silent sessions share the same checkpoints as dashboard sessions."""
    recorder = start_history(tasks, ui)
    ui["session_recorder"] = recorder
    interrupted = True
    try:
        for task in tasks:
            if recorder:
                recorder.begin_task(task.label)
            started = time.monotonic()
            result = run_task(task, ui)
            if recorder:
                recorder.complete_task(task.label, result, time.monotonic()-started)
        interrupted = False
    finally:
        if recorder:
            recorder.finish(interrupted=interrupted)
        ui.pop("session_recorder", None)


def run_tasks_silent() -> None:
    """Run all tasks sequentially without launching the GUI."""

    class DummyWidget:
        def configure(self, **_: object) -> None:
            pass

        def insert(self, *args: object, **kwargs: object) -> None:
            pass

        def see(self, *args: object, **kwargs: object) -> None:
            pass

    ui: Dict[str, tk.Widget] = {"log": DummyWidget()}
    run_recorded_tasks(TASKS, ui)


class CLILogger:
    """Lightweight logger used for CLI mode output."""

    def __init__(self, path: Optional[str] = None) -> None:
        self.path = path
        if self.path:
            os.makedirs(os.path.dirname(self.path) or ".", exist_ok=True)

    def configure(self, **_: object) -> None:  # pragma: no cover - trivial
        """Compatibility shim for ``tk.Text`` widget."""

    def insert(self, _index: str, message: str) -> None:
        encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
        console_message = message.encode(encoding, errors="replace").decode(encoding)
        print(console_message, end="")
        if self.path:
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(message)

    def see(self, *args: object, **kwargs: object) -> None:  # pragma: no cover - noop
        pass


def run_tasks_cli(tasks: list[Task], export_log: Optional[str] = None) -> None:
    """Run ``tasks`` in a simple command-line interface."""

    ui: Dict[str, tk.Widget] = {"log": CLILogger(export_log)}
    run_recorded_tasks(tasks, ui)


# ---------------------------------------------------------------------------
# UI helpers
# ---------------------------------------------------------------------------


class UIThreadLogger:
    """Mirror output on the Tk thread; keep only a small Overview tail."""
    def __init__(self, events, text, preview=None, ui=None):
        self.events, self._text, self.preview, self.ui = events, text, preview, ui

    def _post(self, action):
        if not self.ui or not self.ui.get("closed"):
            self.events.put(action)

    def configure(self, **kwargs):
        self._post(lambda: self._text.configure(**kwargs))

    def insert(self, index, message):
        def append():
            self._text.insert(index, message)
            readable = live_feedback.preview_text(message)
            if self.preview is not None and readable.strip():
                self.preview.configure(state="normal")
                self.preview.insert("end", readable[-2000:])
                lines = int(self.preview.index("end-1c").split(".")[0])
                if lines > 3:
                    self.preview.delete("1.0", f"{lines-2}.0")
                self.preview.see("end")
                self.preview.configure(state="disabled")
        self._post(append)

    def see(self, index):
        self._post(lambda: self._text.see(index))


def post_ui(ui, callback):
    if not ui.get("closed"):
        ui["events"].put(callback)


def process_ui_events(ui):
    if ui.get("closed"):
        return
    for _ in range(200):
        try:
            callback = ui["events"].get_nowait()
        except queue.Empty:
            break
        callback()
        if ui.get("closed"):
            return
    ui["events_job"] = ui["root"].after(50, lambda: process_ui_events(ui))


def reduced_motion():
    if os.name == "nt":
        try:
            enabled = ctypes.c_int(1)
            if ctypes.windll.user32.SystemParametersInfoW(0x1042, 0, ctypes.byref(enabled), 0):
                return not bool(enabled.value)
        except (OSError, AttributeError):
            pass
    return False


def start_activity(ui):
    if ui.get("motion", True):
        ui["activity"].start(12)


def set_session_phase(ui, phase):
    ui["phase"] = phase
    if "action_frame" in ui:
        panel = ui.get('session_panel')
        ui["action_frame"].configure(style="Surface.TFrame")
        if panel:
            panel.set_active(phase == 'working')
        if 'task_progress_var' in ui:
            ui['task_progress_var'].set('Working…' if phase == 'working' else
                                      {'finished':'Finished','attention':'Needs review','stopped':'Stopped'}.get(phase,''))
            if phase != 'working':
                ui['activity'].configure(mode='determinate',value=0)
        if 'session_notice_var' in ui:
            ui['session_notice_var'].set(('Simulation is running. No Windows maintenance is performed.' if TEST_MODE
                                         else 'Maintenance is running in the background. Progress is shown in Live activity.') if phase == 'working'
                                         else 'Simulation only. No changes.' if TEST_MODE
                                         else 'Review the selected plan before running maintenance.')
        if 'run_button' in ui:
            quick = ui.get('profile_controls') and ui['profile_controls'].quick
            ui['run_button'].configure(text='Maintenance running…' if phase == 'working' else
                                       'Collect Quick Check →' if quick else 'Run selected tasks  →')
        ui["stop_button"].configure(state="normal" if phase == "working" else "disabled")
        if phase == "working":
            ui["stop_button"].grid()
            ui["console_frame"].grid()
        else:
            ui["stop_button"].grid_remove()
        ui["companion_var"].set({"idle": "Goblin standing by", "working": "Goblin on duty", "finished": "Goblin finished · review results", "attention": "Goblin needs your attention", "stopped": "Goblin stopped after current task"}[phase])
        for control in ui["selection_controls"] + ui.get('plan_controls', []):
            control.configure(state="disabled" if phase == "working" else "normal")
        if "profile_controls" in ui:
            ui["profile_controls"].set_running(phase == "working")
        if phase != "working":
            job = ui.pop("timer_job", None)
            if job:
                ui["root"].after_cancel(job)


def stop_after_current(ui):
    if ui.get("session_active"):
        ui["stop_event"].set()
        ui["status_var"].set("Stopping after the current task · Windows operations will finish normally.")
        if "stop_button" in ui:
            ui["stop_button"].configure(state="disabled")


def close_dashboard(ui):
    if ui.get("session_active"):
        ui["close_requested"] = True
        stop_after_current(ui)
        return
    ui["closed"] = True
    for key in ("sample_job", "events_job", "timer_job"):
        job = ui.pop(key, None)
        if job:
            ui["root"].after_cancel(job)
    ui["activity"].stop()
    ui["root"].destroy()


def configure_readability_styles(style: ttkb.Style) -> None:
    """Apply legible supporting-text styles for the active theme."""

    bg, surface, fg, muted, accent = ui_visuals.PALETTES[style.theme_use()]
    style.configure(".", font=("Segoe UI", 10))
    style.configure("TNotebook", borderwidth=0, bordercolor=bg, lightcolor=bg, darkcolor=bg, tabmargins=(0, 0, 0, 8))
    style.map("TNotebook.Tab", foreground=[("selected", fg), ("!selected", muted)],
              background=[("selected", surface), ("!selected", bg)])
    style.configure("success.Horizontal.TProgressbar", troughcolor=surface, background=accent,
                    lightcolor=accent, darkcolor=accent, bordercolor=surface, thickness=4)
    style.configure("Vertical.TScrollbar", arrowsize=10, width=10)
    style.configure("TNotebook.Tab", padding=(12, 10), font=("Segoe UI", 10, "bold"))
    style.configure("Surface.TFrame", background=surface)
    style.configure("Surface.TLabel", background=surface, foreground=fg)
    style.configure("Metric.TLabel", background=surface, foreground=fg, font=("Segoe UI", 22, "bold"))
    style.configure("Caption.TLabel", foreground=muted, font=("Segoe UI", 9))
    style.configure("SurfaceMuted.TLabel", background=surface, foreground=muted, font=("Segoe UI", 9))
    style.configure("DashboardMuted.TLabel", foreground=muted, font=("Segoe UI", 10))
    style.configure("DashboardStatus.TLabel", foreground=fg, font=("Segoe UI", 9, "bold"))
    style.configure("Title.TLabel", foreground=fg, font=("Segoe UI", 20, "bold"))
    style.configure("success.TButton", foreground="#15220f" if style.theme_use() != "flatly" else "#ffffff", font=("Segoe UI", 10, "bold"))
    from dashboard_widgets import tokens
    colors = tokens(style.theme_use())
    style.configure('tooltip.TLabel',background=surface,foreground=fg,font=('Segoe UI',9),
                    borderwidth=1,relief='solid',bordercolor=colors['border'])
    style.layout('Dashboard.TNotebook.Tab', [])
    style.configure('Dashboard.TNotebook',borderwidth=0,tabmargins=0)
    style.configure('Rail.TFrame',background=colors['rail'])
    style.configure('RailHeading.TLabel',background=colors['rail'],foreground=fg,font=('Segoe UI Semibold',12))
    style.configure('RailCaption.TLabel',background=colors['rail'],foreground=muted,font=('Segoe UI',8))
    style.configure('Brand.TLabel',background=colors['rail'],foreground=accent,font=('Segoe UI',25,'bold'))
    style.configure('Eyebrow.TLabel',foreground=muted,font=('Segoe UI',9))
    style.configure('PageTitle.TLabel',foreground=fg,font=('Segoe UI Semibold',24))
    style.configure('Badge.TLabel',background=colors['selected'],foreground=accent,font=('Segoe UI',9))
    style.configure('Hero.TLabel',background=surface,foreground=fg,font=('Segoe UI Semibold',17))
    style.configure('SurfaceHeading.TLabel',background=surface,foreground=fg,font=('Segoe UI',12,'bold'))
    style.configure('SurfaceEyebrow.TLabel',background=surface,foreground=accent,font=('Segoe UI',8,'bold'))
    style.configure('Metric.TLabel',background=surface,foreground=fg,font=('Segoe UI Semibold',28))
    style.configure('Nav.TButton',background=colors['rail'],foreground=muted,borderwidth=0,
                    bordercolor=colors['rail'],anchor='w',font=('Segoe UI',10))
    style.map('Nav.TButton',background=[('active',surface)],foreground=[('active',fg)])
    style.configure('NavActive.TButton',background=colors['selected'],foreground=accent,borderwidth=0,
                    bordercolor=colors['selected'],anchor='w',font=('Segoe UI',10,'bold'))
    style.map('NavActive.TButton',background=[('active',colors['selected'])],foreground=[('active',accent)])
    style.configure('Treeview',rowheight=32,borderwidth=0,background=surface,fieldbackground=surface)
    style.configure('Treeview.Heading',font=('Segoe UI',9,'bold'),padding=(10,12))
    style.map('Treeview',background=[('selected',colors['selected'])],foreground=[('selected',fg)])
    style.configure('Toolbox.Treeview',rowheight=48)
    style.configure('Browse.Treeview',rowheight=40)
    ui_visuals.soft_button_styles(style,colors)


def apply_theme(style, name, root=None, persist=True):
    if name not in THEME_CYCLE:
        name = THEME_CYCLE[0]
    style.theme_use(name)
    configure_readability_styles(style)
    if root is not None:
        pending = list(root.winfo_children())
        while pending:
            widget = pending.pop()
            pending.extend(widget.winfo_children())
            if widget.winfo_class() == "Canvas":
                widget.configure(background=style.colors.bg)
        refresh = getattr(root, "refresh_visuals", None)
        if refresh:
            refresh()
    if persist and not TEST_MODE:
        SETTINGS["theme"] = name
        persist_settings(root)
    return name


def persist_settings(root=None):
    try:
        save_json('settings.json', SETTINGS)
        message = 'Settings saved locally.'
    except OSError as exc:
        message = f'Settings could not be saved: {exc}. Changes apply to this window only.'
    status = getattr(root, 'settings_status', None) if root is not None else None
    if status is not None:
        status.set(message)
    return message


def toggle_theme(style: ttkb.Style, root: Optional[tk.Misc] = None) -> str:
    """Advance to the next supported application theme and return its name."""

    current = style.theme_use()
    try:
        next_theme = THEME_CYCLE[(THEME_CYCLE.index(current) + 1) % len(THEME_CYCLE)]
    except ValueError:
        next_theme = THEME_CYCLE[0]
    style.theme_use(next_theme)
    configure_readability_styles(style)
    if root is not None:
        pending = list(root.winfo_children())
        while pending:
            widget = pending.pop()
            pending.extend(widget.winfo_children())
            if widget.winfo_class() == "Canvas":
                widget.configure(background=style.colors.bg)
    return next_theme


def get_system_info() -> dict:
    """Sample independent metrics; one unavailable source must not hide the others."""
    info = {"os": platform.platform()}
    for key in ("cpu", "ram", "storage"):
        info.update({key: "Unavailable", key+"_detail": "Measurement unavailable", key+"_percent": None})
    try:
        cpu = psutil.cpu_percent(interval=None)
        if not 0 <= cpu <= 100:
            raise ValueError("Invalid CPU reading")
        info.update(cpu=f"{cpu:.0f}%", cpu_detail="Last 60 seconds", cpu_percent=cpu)
    except (OSError, RuntimeError, ValueError, TypeError):
        pass
    try:
        memory = psutil.virtual_memory()
        if not 0 <= memory.percent <= 100:
            raise ValueError("Invalid memory reading")
        info.update(ram=f"{memory.percent:.0f}%", ram_detail=f"{memory.used / 1024**3:.1f} / {memory.total / 1024**3:.1f} GiB used", ram_percent=memory.percent)
    except (OSError, RuntimeError, ValueError, TypeError):
        pass
    try:
        drive_root = system_drive() + "\\"
        disk = psutil.disk_usage(drive_root)
        if not 0 <= disk.percent <= 100:
            raise ValueError("Invalid storage reading")
        info.update(storage=f"{disk.free / 1024**3:.0f} GiB free",
                    storage_detail=f"{drive_root} · {(disk.total-disk.free) / 1024**3:.0f} used / {disk.total / 1024**3:.0f} GiB",
                    storage_percent=disk.percent)
    except (OSError, RuntimeError, ValueError, TypeError):
        pass
    return info


def update_system_info(ui: Dict[str, object]) -> None:
    if ui.get("closed"):
        return
    info = get_system_info()
    # psutil's first nonblocking CPU observation is a baseline, not a sample.
    if not ui.get("cpu_warmed"):
        ui["cpu_warmed"] = info["cpu_percent"] is not None
        if ui["cpu_warmed"]:
            info.update(cpu="Sampling…", cpu_percent=None)
    now = time.monotonic()
    for key in ("cpu", "ram", "storage"):
        value = info[key+"_percent"]
        ui[key+"_var"].set(info[key])
        ui[key+"_detail_var"].set(info[key+"_detail"])
        ui[key+"_meter"].configure(value=value if value is not None else 0)
        if key in ui.get('metric_rings', {}):
            ui['metric_rings'][key].update_value(value)
        if key in ui.get("histories", {}):
            ui["histories"][key].add(now, value)
            ui["sparklines"][key].redraw()
    if "storage_split_var" in ui:
        percent = info["storage_percent"]
        ui["storage_split_var"].set(f"Used {percent:.0f}% · Free {100-percent:.0f}%" if percent is not None else "Used / free unavailable")
    if not ui["os_var"].get():
        ui["os_var"].set(info["os"])
    ui["sample_job"] = ui["root"].after(2000, lambda: update_system_info(ui))


def export_report(log_widget: tk.Text) -> None:
    """Save the full log output to a user-chosen local text report."""

    text = log_widget.get("1.0", "end").strip()
    if not text:
        return
    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = filedialog.asksaveasfilename(
        parent=log_widget.winfo_toplevel(), title='Export maintenance log',
        defaultextension='.txt', initialfile=f'goblin-log-{ts}.txt',
        filetypes=[('Text report', '*.txt')],
    )
    if not path:
        return
    try:
        with local_export(path) as fh:
            fh.write(text)
    except OSError as exc:
        log_message(log_widget, f'Could not export report: {exc}')
        return
    log_message(log_widget, f"Report exported to {path}")


def show_update_dialog(ui: Dict[str, tk.Widget], latest: str, notes: str, url: str) -> None:
    """Display release notes and a download link for an update."""

    win = tk.Toplevel(ui["root"])
    win.title("Update Available")
    set_window_icon(win)
    ttk.Label(win, text=f"Version {latest} is available", font=("Segoe UI", 11, "bold")).pack(
        padx=10, pady=10
    )
    txt = ScrolledText(win, width=60, height=10)
    txt.text.insert("end", notes or "No release notes")
    txt.text.configure(state="disabled")
    txt.pack(padx=10, pady=5)
    ttk.Button(win, text="Download", command=lambda: updater.open_download(url)).pack(
        pady=5
    )


def show_splash() -> None:
    """Display a simple splash screen on startup."""
    try:
        splash = tk.Tk()
    except tk.TclError:  # pragma: no cover - headless environments
        return
    set_window_icon(splash)
    splash.overrideredirect(True)
    tk.Label(splash, text="Summoning Goblin...", padx=20, pady=20).pack()
    splash.after(1500, splash.destroy)
    try:
        splash.mainloop()
    except KeyboardInterrupt:
        # Closing a console-launched GUI with Ctrl+C is a normal cancellation,
        # so do not turn it into a traceback that looks like an application error.
        try:
            splash.destroy()
        except tk.TclError:
            pass


def run_selected_tasks(ui: Dict[str, object], *, approved_plan=None) -> None:
    """Run selected dashboard tasks sequentially in a worker thread."""

    if ui.get("session_active"):
        return
    profiles = ui.get("profile_controls")
    if profiles and profiles.quick:
        ui["diagnostics_view"].refresh()
        ui["notebook"].select(ui["diagnostics_view"].frame)
        ui["status_var"].set("Quick Check collects read-only diagnostics. Review findings in Diagnostics; no maintenance started.")
        return
    selected = [t for t in TASKS if ui["task_vars"][t.label].get()]
    if not selected:
        ui["status_var"].set("Select at least one maintenance task.")
        return

    if approved_plan is not None and (
        TEST_MODE or not is_admin() or tuple(t.label for t in selected) != tuple(approved_plan)
    ):
        ui["status_var"].set("The approved plan could not be resumed. No tasks started; review your selection and press Run.")
        return

    if approved_plan is None and not TEST_MODE and "confirm_plan" in ui and not ui["confirm_plan"](selected):
        ui["status_var"].set("Maintenance cancelled. No tasks started; selection preserved.")
        return

    if needs_elevation(selected):
        ui["status_var"].set("Administrator access required. Your confirmed plan will continue after approval.")
        arguments = ["--continue-approved-plan"]
        for task in selected:
            arguments.extend(["--selected-task", task.label])
        if request_elevation(arguments):
            ui["root"].destroy()
        else:
            ui["status_var"].set("Elevation cancelled or unavailable. No tasks started; selection preserved.")
        return

    ui["run_button"].configure(state="disabled")
    ui["progress"]["maximum"] = len(selected)
    ui["progress"]["value"] = 0

    ui["summary_var"].set(f"0 of {len(selected)} tasks finished")
    ui["status_var"].set("Preparing maintenance…")
    session_started = time.monotonic()
    ui["session_started"] = session_started
    ui["session_active"] = True
    ui["stop_event"] = threading.Event()
    ui["results"] = []
    set_session_phase(ui, "working")
    ui["current_task"] = None
    ui["current_task_started"] = None
    ui["session_elapsed_var"].set("Session elapsed: 0s")
    ui["current_elapsed_var"].set("Preparing selected tasks…")
    ui["activity_section"].grid()
    start_activity(ui)

    def update_timers() -> None:
        if not ui.get("session_active"):
            return
        now = time.monotonic()
        ui["session_elapsed_var"].set(
            f"Session elapsed: {format_duration(now - ui['session_started'])}"
        )
        task = ui.get("current_task")
        task_started = ui.get("current_task_started")
        if task is not None and task_started is not None:
            guidance = TASK_DURATION_GUIDANCE[task.label]
            ui["current_elapsed_var"].set(
                f"{task.label}: {format_duration(now - task_started)} elapsed · {guidance}"
            )
        ui["timer_job"] = ui["root"].after(1000, update_timers)

    update_timers()
    for task in TASKS:
        ui["task_status_vars"][task.label].set(
            "Queued" if task in selected else "Skipped"
        )

    try:
        before = psutil.disk_usage(system_drive() + "\\").free if not TEST_MODE else None
    except OSError:
        before = None

    def execute_worker(recorder) -> None:
        started = session_started
        counts = {"successful": 0, "failed": 0, "skipped": 0, "indeterminate": 0}
        results = []
        stopped = False
        for index, task in enumerate(selected, start=1):
            if ui["stop_event"].is_set():
                stopped = True
                remaining = list(selected[index-1:])
                counts["skipped"] += len(remaining)
                for pending in remaining:
                    result = TaskResult("skipped", "Stopped before this task started.")
                    results.append(result)
                    if recorder:
                        recorder.complete_task(pending.label, result, None)
                    log_message(ui["log"], f"{pending.label}: skipped. {result.message}")
                    post_ui(ui, lambda pending=pending: ui["task_status_vars"][pending.label].set("Skipped · stop requested"))
                break
            task_started = time.monotonic()
            if recorder:
                recorder.begin_task(task.label)
            post_ui(
                ui,
                lambda task=task, task_started=task_started: (
                    ui.__setitem__("current_task", task),
                    ui.__setitem__("current_task_started", task_started),
                    ui["task_status_vars"][task.label].set("Running · 0s"),
                    ui["activity"].stop(),
                    ui["activity"].configure(mode="indeterminate", value=0),
                    ui['task_progress_var'].set('Working…') if 'task_progress_var' in ui else None,
                    start_activity(ui),
                    ui["status_var"].set(f"Running {task.label}…"),
                ),
            )
            try:
                outcome = run_task(task, ui)
            except Exception as exc:
                outcome = TaskResult("failed", f"Worker error: {exc}")
                log_message(ui["log"], outcome.message)
            results.append(outcome)
            counts[outcome.status] += 1
            task_elapsed = time.monotonic() - task_started
            if recorder:
                recorder.complete_task(task.label, outcome, task_elapsed)
            progress_summary = f"{index}/{len(selected)} finished · {counts['successful']} successful · {counts['failed']} failed · {counts['indeterminate']} indeterminate · {counts['skipped']} skipped"
            post_ui(
                ui,
                lambda task=task, index=index, task_elapsed=task_elapsed, outcome=outcome, progress_summary=progress_summary: (
                    ui["task_status_vars"][task.label].set(
                        f"{outcome.status.capitalize()}{' · findings' if outcome.attention else ''} · {format_duration(task_elapsed)}"
                    ),
                    ui["progress"].configure(value=index),
                    ui["summary_var"].set(progress_summary),
                ),
            )
        try:
            after = psutil.disk_usage(system_drive() + "\\").free if not TEST_MODE else None
        except OSError:
            after = None
        if before is not None and after is not None:
            diff = (after - before) / (1024 ** 3)
            log_message(ui["log"], f"Free space change: {diff:.2f} GiB (includes other system activity)")
        else:
            log_message(ui["log"], "[Simulation] No space changes made." if TEST_MODE else "Free space change unavailable.")
        elapsed = time.monotonic() - started
        if recorder:
            recorder.finish(stopped=stopped)
        phase = live_feedback.session_state(results, stopped)
        findings = [result.message for result in results if live_feedback.attention_required(result)]
        final_message = ("Simulation finished" if TEST_MODE else "Maintenance finished")
        if stopped:
            final_message = "Stopped after current task"
        final_message += f" · {len(findings)} result(s) need review." if findings else " · execution results ready."
        log_message(ui["log"], final_message)
        for finding in findings:
            log_message(ui["log"], f"Attention: {finding}")
        post_ui(
            ui,
            lambda: (
                ui.__setitem__("session_active", False),
                ui.__setitem__("results", results),
                set_session_phase(ui, phase),
                ui.__setitem__("current_task", None),
                ui.__setitem__("current_task_started", None),
                ui["activity"].stop(),
                ui["activity_section"].grid_remove(),
                ui["status_var"].set(final_message),
                ui["current_elapsed_var"].set("Some tasks skipped" if stopped else "All selected tasks finished"),
                ui["session_elapsed_var"].set(
                    f"Session elapsed: {format_duration(elapsed)}"
                ),
                ui["summary_var"].set(
                    f"{counts['successful']} successful, {counts['failed']} failed, {counts['indeterminate']} indeterminate, {counts['skipped']} skipped · {format_duration(elapsed)}"
                ),
                ui["run_button"].configure(state="normal"),
                ui["refresh_history"]() if "refresh_history" in ui else None,
                close_dashboard(ui) if ui.get("close_requested") else None,
            ),
        )

    def worker():
        recorder = None
        try:
            recorder = start_history(selected, ui)
            ui["session_recorder"] = recorder
            execute_worker(recorder)
        except Exception as exc:
            if recorder and recorder.record["status"] == "running":
                recorder.finish(interrupted=True)
            message = f"Session interrupted: {exc}. Review recorded results before another run."
            log_message(ui["log"], message)
            def failed(message=message):
                ui["session_active"] = False
                ui["current_task"] = None
                ui["current_task_started"] = None
                ui["activity"].stop()
                ui["activity_section"].grid_remove()
                set_session_phase(ui, "attention")
                ui["status_var"].set(message)
                ui["run_button"].configure(state="normal")
                if recorder:
                    for task in recorder.record["tasks"]:
                        ui["task_status_vars"][task["label"]].set(task["status"].capitalize())
                if "refresh_history" in ui:
                    ui["refresh_history"]()
                if ui.get("close_requested"):
                    close_dashboard(ui)
            post_ui(ui, failed)
        finally:
            ui.pop("session_recorder", None)

    try:
        threading.Thread(target=worker, daemon=True).start()
    except Exception as exc:
        ui["session_active"] = False
        set_session_phase(ui, "attention")
        ui["activity"].stop()
        ui["run_button"].configure(state="normal")
        ui["status_var"].set(f"Could not start maintenance: {exc}")


def create_gui(root: ttkb.Window) -> None:
    """Compose the dashboard around the existing maintenance engine."""
    from dashboard import build_dashboard
    build_dashboard(root, sys.modules[__name__])


def main() -> None:
    """Entry point for running the GUI application."""

    parser = argparse.ArgumentParser(description=APP_NAME)
    parser.add_argument(
        "--test", action="store_true", help="Run in test mode without making changes"
    )
    parser.add_argument(
        "--debug", action="store_true", help="Print debug logs to the console"
    )
    parser.add_argument(
        "--silent", action="store_true", help="Run all tasks without the GUI"
    )
    parser.add_argument(
        "--cli", action="store_true", help="Run in command-line mode"
    )
    parser.add_argument(
        "--run-all", action="store_true", help="Run all tasks in CLI mode"
    )
    parser.add_argument(
        "--sfc-only", action="store_true", help="Run only the SFC scan"
    )
    parser.add_argument(
        "--cleanup-only", action="store_true", help="Run cleanup tasks only"
    )
    parser.add_argument(
        "--export-log", metavar="PATH", help="Save CLI log output to PATH"
    )
    parser.add_argument("--startup", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--selected-task", action="append", choices=[t.label for t in TASKS], default=[], help=argparse.SUPPRESS)
    parser.add_argument("--continue-approved-plan", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.startup:
        args.silent = args.cli = False
    global TEST_MODE, DEBUG_MODE, SILENT_MODE, INITIAL_SELECTION
    INITIAL_SELECTION = [] if args.startup else args.selected_task
    TEST_MODE = args.test
    DEBUG_MODE = args.debug
    SILENT_MODE = args.silent

    if not TEST_MODE and autostart.is_enabled():
        try:
            autostart.enable_autostart()  # Migrate legacy --silent login entries.
        except OSError as exc:
            from config_manager import LOAD_ERRORS
            LOAD_ERRORS['settings.json'] = f'Sign-in startup could not be refreshed: {exc}'
    try:
        os.makedirs(APP_DIR, exist_ok=True)
        os.makedirs(LOG_DIR, exist_ok=True)
    except OSError as exc:
        from config_manager import LOAD_ERRORS
        LOAD_ERRORS['settings.json'] = f'Local storage unavailable: {exc}. Reports/settings may not be saved.'
    if args.cli:
        if args.run_all or (not args.sfc_only and not args.cleanup_only):
            selected = TASKS
        elif args.sfc_only:
            selected = [t for t in TASKS if t.label == "SFC Scan"]
        elif args.cleanup_only:
            selected = [
                t
                for t in TASKS
                if t.label in {"Clear Temp", "Disk Cleanup", "Drive Optimization"}
            ]
        else:
            selected = TASKS
        if needs_elevation(selected):
            if not request_elevation(sys.argv[1:]):
                print("Elevation cancelled or unavailable; no tasks started.")
            return
        run_tasks_cli(selected, args.export_log)
        return

    if SILENT_MODE:
        if needs_elevation(TASKS):
            if not request_elevation(sys.argv[1:]):
                print("Elevation cancelled or unavailable; no tasks started.")
            return
        run_tasks_silent()
        return

    try:
        dashboard_lock = DashboardLock()
    except OSError as exc:
        from tkinter import messagebox
        messagebox.showerror(APP_NAME,str(exc))
        return
    try:
        root = GoblinWindow(title=APP_NAME, iconphoto=ICON_PATH,
                            themename=SETTINGS.get("theme") if SETTINGS.get("theme") in THEME_CYCLE else THEME_CYCLE[0])
        set_window_icon(root)
        create_gui(root)
        root.update_idletasks()
        root.deiconify()
        if args.continue_approved_plan and not args.startup:
            ui = root.maintenance_ui
            if args.selected_task and not TEST_MODE and is_admin():
                # Resume only the exact, allowlisted selection already reviewed
                # before UAC. Ordinary launches/selection arguments start nothing.
                approved = tuple(args.selected_task)
                root.after(0, lambda: run_selected_tasks(ui, approved_plan=approved))
            else:
                ui["status_var"].set("The approved plan could not be resumed. No tasks started; review your selection and press Run.")
        while True:
            try:
                root.mainloop()
                break
            except KeyboardInterrupt:
                ui = getattr(root, "maintenance_ui", None)
                if isinstance(ui, dict):
                    close_dashboard(ui)
                    if ui.get("closed"):
                        break
                    # Service worker output until the current operation finishes.
                else:
                    try:
                        root.destroy()
                    except tk.TclError:
                        pass
                    break
    finally:
        dashboard_lock.close()



if __name__ == "__main__":  # pragma: no cover
    main()

