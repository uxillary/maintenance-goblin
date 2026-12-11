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


def set_window_icon(window: tk.Misc) -> None:
    """Apply the application icon when the platform and Tk support it."""

    if not os.path.isfile(ICON_PATH):
        return
    try:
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
    if not getattr(sys, "frozen", False):
        args.insert(0, os.path.abspath(__file__))
    try:
        execute = ctypes.windll.shell32.ShellExecuteW
        execute.restype = ctypes.c_void_p
        result = execute(
            None, "runas", sys.executable, subprocess.list2cmdline(args), None, 1
        )
        return bool(result and result > 32)
    except OSError:
        return False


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
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE)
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
            if self.preview is not None:
                self.preview.configure(state="normal")
                self.preview.insert("end", message[-2000:])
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
        ui["action_frame"].configure(style="Active.TFrame" if phase == "working" else "Surface.TFrame")
        ui["stop_button"].configure(state="normal" if phase == "working" else "disabled")
        if phase == "working":
            ui["stop_button"].grid()
            ui["console_frame"].grid()
        else:
            ui["stop_button"].grid_remove()
        ui["companion_var"].set({"idle": "Goblin standing by", "working": "Goblin on duty", "finished": "Goblin finished · review results", "attention": "Goblin needs your attention", "stopped": "Goblin stopped after current task"}[phase])
        for control in ui["selection_controls"]:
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
    style.configure("Active.TFrame", background=surface, borderwidth=2, relief="solid", bordercolor=accent)
    style.configure("Surface.TLabel", background=surface, foreground=fg)
    style.configure("Metric.TLabel", background=surface, foreground=fg, font=("Segoe UI", 22, "bold"))
    style.configure("Caption.TLabel", foreground=muted, font=("Segoe UI", 9))
    style.configure("SurfaceMuted.TLabel", background=surface, foreground=muted, font=("Segoe UI", 9))
    style.configure("DashboardMuted.TLabel", foreground=muted, font=("Segoe UI", 10))
    style.configure("DashboardStatus.TLabel", foreground=fg, font=("Segoe UI", 9, "bold"))
    style.configure("Title.TLabel", foreground=fg, font=("Segoe UI", 20, "bold"))
    style.configure("success.TButton", foreground="#15220f" if style.theme_use() != "flatly" else "#ffffff", font=("Segoe UI", 10, "bold"))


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
        info.update(cpu=f"{cpu:.0f}%", cpu_detail="Processor load · last 60 seconds", cpu_percent=cpu)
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


def run_selected_tasks(ui: Dict[str, object]) -> None:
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

    if not TEST_MODE and "confirm_plan" in ui and not ui["confirm_plan"](selected):
        ui["status_var"].set("Maintenance cancelled. No tasks started; selection preserved.")
        return

    if needs_elevation(selected):
        ui["status_var"].set("Administrator access required. Approve UAC, then press Run in the elevated dashboard.")
        arguments = ["--selected-task", selected[0].label]
        for task in selected[1:]:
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
    """Build the responsive maintenance dashboard."""

    style = root.style
    ui_accessibility.install_names(root)
    configure_readability_styles(style)
    root.geometry(f"1040x{min(850, root.winfo_screenheight()-100)}")
    root.minsize(760, 660)
    root.rowconfigure(1, weight=1)
    root.columnconfigure(0, weight=1)

    ui: Dict[str, object] = {"root": root, "events": queue.Queue(), "histories": {
        key: live_feedback.MetricHistory() for key in ("cpu", "ram")}, "sparklines": {},
        "motion": SETTINGS.get("activity_motion", True) and not reduced_motion(),
        "selection_controls": [], "tooltips": [], "closed": False}

    header = ttk.Frame(root, padding=(24, 18, 24, 10))
    header.grid(row=0, column=0, sticky="ew")
    header.columnconfigure(0, weight=1)
    from PIL import Image, ImageTk
    try:
        with Image.open(ICON_PATH) as source:
            root.brand_image = ImageTk.PhotoImage(source.convert("RGBA").resize((36, 36), Image.Resampling.LANCZOS), master=root)
        ttk.Label(header, image=root.brand_image).grid(row=0, column=0, rowspan=2, sticky="w")
    except OSError:
        root.brand_image = None
    ttk.Label(
        header, text="Maintenance Goblin", style="Title.TLabel"
    ).grid(row=0, column=0, sticky="w", padx=(48,0))
    ui["companion_var"] = tk.StringVar(value="Goblin standing by")
    companion_label = ttk.Label(header, textvariable=ui["companion_var"], style="Caption.TLabel")
    companion_label.grid(row=1, column=1, sticky="e")
    ttk.Label(
        header,
        text="A little care. A quieter goblin.",
        style="DashboardMuted.TLabel",
    ).grid(row=1, column=0, sticky="w", pady=(2, 0), padx=(48,0))
    ttk.Label(
        header,
        text=f"v{__version__}  ·  {'Administrator' if is_admin() else 'Standard user'}",
        style="DashboardMuted.TLabel",
    ).grid(row=0, column=1, sticky="e")

    nb = ttk.Notebook(root, padding=(18, 0, 18, 18))
    ui_accessibility.publish_name(nb, 'Application views: Overview, Logs, Settings, History, Diagnostics, Toolbox')
    nb.grid(row=1, column=0, sticky="nsew")
    ui_accessibility.keep_notebook_focus_visible(nb)
    ui["notebook"] = nb
    root.maintenance_ui = ui
    images = {}
    ui["images"] = images
    icon_labels = []

    overview = ttk.Frame(nb, padding=(6, 8))
    nb.add(overview, text="  Overview  ")
    overview.columnconfigure(0, weight=1)
    overview.rowconfigure(3, weight=1, minsize=0)

    stats = ttk.Frame(overview)
    stats.grid(row=0, column=0, sticky="ew")
    for column in range(3):
        stats.columnconfigure(column, weight=1, uniform="stats")

    cards = (
        ("CPU USAGE", "cpu_var", "cpu_detail_var", "success"),
        ("MEMORY", "ram_var", "ram_detail_var", "success"),
        ("SYSTEM STORAGE", "storage_var", "storage_detail_var", "success"),
    )
    metric_cards = []
    for column, (title, value_key, detail_key, colour) in enumerate(cards):
        value_var = tk.StringVar(value="—")
        detail_var = tk.StringVar(value="Loading…")
        ui[value_key] = value_var
        ui[detail_key] = detail_var
        card = ttk.Frame(stats, padding=(18, 12), style="Surface.TFrame")
        metric_cards.append(card)
        ttk.Label(card, text=title, style="SurfaceMuted.TLabel").pack(anchor="w", pady=(0,4))
        card.grid(
            row=0,
            column=column,
            sticky="nsew",
            padx=(0 if column == 0 else 6, 0),
        )
        ttk.Label(
            card, textvariable=value_var, style="Metric.TLabel"
        ).pack(anchor="w")
        ttk.Label(
            card,
            textvariable=detail_var,
            style="SurfaceMuted.TLabel",
            wraplength=245,
            justify="left",
        ).pack(anchor="w", pady=(4, 0))
        meter = ttk.Progressbar(card, maximum=100, bootstyle="success", length=100)
        meter.pack(fill="x", pady=(10,0))
        ui[value_key.replace("_var", "_meter")] = meter
        key = value_key.replace("_var", "")
        if key == "storage":
            ui["storage_split_var"] = tk.StringVar(value="Used / free capacity")
            ttk.Label(card, textvariable=ui["storage_split_var"], style="SurfaceMuted.TLabel").pack(anchor="w", pady=(8,0))
        if key in ui["histories"]:
            chart = live_feedback.Sparkline(card, ui["histories"][key], background=style.colors.inputbg)
            chart.pack(fill="x", pady=(4,0))
            ui["sparklines"][key] = chart
            explanation = "Actual usage sampled every 2 seconds, up to 60 seconds. Gaps indicate unavailable measurements. Not a health score."
        else:
            explanation = "Bar shows used capacity. Free space and used / total capacity are shown in GiB. This is not a disk health diagnostic."
        tip = ToolTip(card, text=explanation, delay=500)
        ui["tooltips"].append(tip)

    os_var = tk.StringVar()
    ui["os_var"] = os_var
    os_label = ttk.Label(
        overview,
        textvariable=os_var,
        style="DashboardMuted.TLabel",
        wraplength=780,
    )
    os_label.grid(
        row=1, column=0, sticky="w", pady=(10, 14)
    )

    maintenance = ttk.Frame(overview)
    maintenance.grid(row=3, column=0, sticky="nsew")
    maintenance.columnconfigure(0, weight=1)
    maintenance.rowconfigure(0, weight=1)

    task_canvas = tk.Canvas(
        maintenance,
        highlightthickness=0,
        borderwidth=0,
        background=style.colors.bg,
    )
    task_scrollbar = ttk.Scrollbar(
        maintenance, orient="vertical", command=task_canvas.yview
    )
    def update_task_scrollbar(first: str, last: str) -> None:
        task_scrollbar.set(first, last)
        if float(first) <= 0.0 and float(last) >= 1.0:
            task_scrollbar.grid_remove()
        else:
            task_scrollbar.grid()

    task_canvas.configure(yscrollcommand=update_task_scrollbar)
    task_canvas.grid(row=0, column=0, sticky="nsew")
    task_scrollbar.grid(row=0, column=1, sticky="ns", padx=(8, 0))
    task_list = ttk.Frame(task_canvas)
    task_list.columnconfigure(0, weight=1)
    task_window = task_canvas.create_window((0, 0), window=task_list, anchor="nw")

    plan_header = ttk.Frame(task_list, padding=(0, 6, 0, 10))
    plan_header.grid(row=1, column=0, sticky="ew")
    plan_header.columnconfigure(0, weight=1)
    ttk.Label(plan_header, text="Your maintenance plan", font=("Segoe UI", 15, "bold")).grid(row=0, column=0, sticky="w")
    last_session_var = tk.StringVar(value="No recorded maintenance yet.")
    ttk.Label(plan_header, textvariable=last_session_var, style="Caption.TLabel", wraplength=430).grid(row=1,column=0,sticky="w")
    last_report = ttk.Button(plan_header, text="Last report →", state="disabled", bootstyle="secondary-link", padding=0)
    last_report.grid(row=1,column=1,columnspan=2,sticky="e")

    def resize_task_list(event: tk.Event) -> None:
        task_canvas.itemconfigure(task_window, width=event.width)
        task_canvas.after_idle(
            lambda: update_task_scrollbar(*map(str, task_canvas.yview()))
        )

    def refresh_task_scrollregion(_event: tk.Event) -> None:
        task_canvas.configure(scrollregion=task_canvas.bbox("all"))

    def scroll_tasks(event: tk.Event) -> str:
        delta = getattr(event, "delta", 0)
        direction = -1 if delta > 0 else 1
        steps = max(1, abs(delta) // 120)
        # A canvas unit is only a few pixels in a compact viewport. Use a
        # consistent distance so profiles and tasks remain practical to reach.
        task_canvas.yview_moveto((task_canvas.canvasy(0) + direction * 48 * steps)
                                / max(1, task_list.winfo_height()))
        return "break"

    ui["task_canvas"] = task_canvas
    console_frame = ttk.Frame(maintenance)
    console_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(4,0))
    console_frame.grid_remove()  # Make room for selection until activity exists.
    ui["console_frame"] = console_frame
    console_frame.columnconfigure(0, weight=1)
    ttk.Label(console_frame, text="LIVE ACTIVITY · SIMULATED" if TEST_MODE else "LIVE ACTIVITY", style="Caption.TLabel").grid(row=0, column=0, sticky="w")
    ttk.Button(console_frame, text="Full logs →", command=lambda: nb.select(1), bootstyle="secondary-link", padding=0).grid(row=0,column=1,sticky="e")
    preview = tk.Text(console_frame, height=2, font=("Cascadia Mono", 9), wrap="word", borderwidth=0, padx=8, pady=4, state="disabled", takefocus=True)
    preview.grid(row=1, column=0, columnspan=2, sticky="ew")
    ui_accessibility.readonly_text(preview, 'Recent maintenance activity')
    ui["preview"] = preview
    task_canvas.bind("<Configure>", resize_task_list)
    task_list.bind("<Configure>", refresh_task_scrollregion)
    task_canvas.bind("<MouseWheel>", scroll_tasks)

    descriptions = {
        "SFC Scan": "Check and repair protected Windows system files",
        "DISM Health Restore": "Repair the Windows component store",
        "Check Disk": "Run a read-only filesystem diagnostic",
        "Clear Temp": "Remove available files from Windows temporary storage",
        "Disk Cleanup": "Open the built-in Windows Disk Cleanup tool",
        "Drive Optimization": "Let Windows choose the correct drive optimization",
    }
    task_vars: Dict[str, tk.BooleanVar] = {}
    task_status_vars: Dict[str, tk.StringVar] = {}

    def update_selection_summary() -> None:
        if ui.get("session_active"):
            return
        selected = [label for label, var in task_vars.items() if var.get()]
        ui["summary_var"].set(
            f"{len(selected)} tasks selected · Estimated total: "
            f"{estimate_total_duration(selected)}"
        )
        if "profile_controls" in ui:
            ui["profile_controls"].selection_changed()

    for row, task in enumerate(TASKS, start=2):
        item = ttk.Frame(task_list, padding=(10, 9))
        item.grid(row=row, column=0, sticky="ew")
        item.columnconfigure(1, weight=1)
        selected_var = tk.BooleanVar(value=not INITIAL_SELECTION or task.label in INITIAL_SELECTION)
        status_var = tk.StringVar(value=TASK_READY_GUIDANCE[task.label])
        task_vars[task.label] = selected_var
        task_status_vars[task.label] = status_var
        selector = ttk.Checkbutton(
            item,
            variable=selected_var,
            command=update_selection_summary,
            bootstyle="success",
            takefocus=True,
        )
        selector.grid(row=0, column=3, rowspan=2, padx=(18, 6))
        ui_accessibility.publish_name(selector, f'Select {task.label}')
        task_icon = ttk.Label(item)
        task_icon.grid(row=0, column=0, rowspan=2, padx=(0,14))
        icon_labels.append((task_icon, ui_visuals.TASK_ICONS[task.label]))
        title_label = ttk.Label(
            item, text=task.label, font=("Segoe UI", 10, "bold")
        )
        title_label.grid(row=0, column=1, sticky="w")
        explanation = descriptions[task.label] + ". " + ("Requests administrator access." if task.label in ADMIN_TASKS else "No application elevation required.")
        if task.label == "Check Disk":
            explanation += " Read-only; a successful scan may still report problems."
        tip = ToolTip(title_label, text=explanation, delay=500)
        ui["tooltips"].append(tip)
        selector.bind("<FocusIn>", lambda event, tip=tip: tip.show_tip(), add="+")
        selector.bind("<FocusOut>", lambda event, tip=tip: tip.hide_tip(), add="+")
        ui["selection_controls"].append(selector)
        description_label = ttk.Label(
            item,
            text=descriptions[task.label],
            style="DashboardMuted.TLabel",
            wraplength=390,
        )
        description_label.grid(row=1, column=1, sticky="w")
        item.bind("<Configure>", lambda event, label=description_label: label.configure(wraplength=max(160, event.width-300)))
        selector.bind("<FocusIn>", lambda _event, item=item: task_canvas.yview_moveto(max(0, item.winfo_y()-8) / max(1, task_list.winfo_height())), add="+")
        task_status_label = ttk.Label(
            item,
            textvariable=status_var,
            style="DashboardStatus.TLabel",
            wraplength=175,
            justify="right",
        )
        display_status = tk.StringVar(value=status_var.get())
        task_status_label.configure(textvariable=display_status)
        def render_status(*_args, source=status_var, target=display_status, label=task_status_label):
            value = source.get()
            state = value.split(" ·")[0].lower()
            symbol = {"queued": "○", "running": "▶", "successful": "✓", "failed": "!", "skipped": "–", "indeterminate": "?"}.get(state, "○")
            if "findings" in value:
                state, symbol = "attention", "!"
            bg, surface, fg, muted, accent = ui_visuals.PALETTES[style.theme_use()]
            color = accent if state in ("running", "successful") else muted
            if state in ("failed", "indeterminate", "attention"):
                color = "#805100" if style.theme_use() == "flatly" else "#f1c16e"
            label.configure(foreground=color)
            target.set(f"{symbol} {value}")
        status_var.trace_add("write", render_status)
        render_status()
        ui.setdefault("status_renderers", []).append(render_status)
        task_status_label.grid(
            row=0, column=2, rowspan=2, sticky="e", padx=(12, 4)
        )
        for scroll_widget in (
            item,
            selector,
            title_label,
            description_label,
            task_status_label,
        ):
            scroll_widget.bind("<MouseWheel>", scroll_tasks)
    def select_tasks(selected):
        if ui.get("session_active"):
            return
        for variable in task_vars.values():
            variable.set(selected)
        update_selection_summary()
    ttk.Button(plan_header, text="Select all", command=lambda: select_tasks(True), bootstyle="secondary-link").grid(row=0, column=1, padx=(8,0))
    ttk.Button(plan_header, text="Deselect all", command=lambda: select_tasks(False), bootstyle="secondary-link").grid(row=0, column=2)
    ui["select_tasks"] = select_tasks
    ui["task_vars"] = task_vars
    ui["task_status_vars"] = task_status_vars
    ui["update_selection_summary"] = update_selection_summary

    action = ttk.Frame(overview, padding=(16, 12), style="Surface.TFrame")
    action.grid(row=4, column=0, sticky="ew", pady=(0, 0))
    ui["action_frame"] = action
    action.columnconfigure(0, weight=1)
    status_var = tk.StringVar(
        value="Simulation ready" if TEST_MODE else "Ready for maintenance"
    )
    summary_var = tk.StringVar(
        value=f"{len(TASKS)} tasks selected · Estimated total: roughly 15–40+ min"
    )
    current_elapsed_var = tk.StringVar(value="No task running")
    session_elapsed_var = tk.StringVar(value="Session elapsed: 0s")
    ui["status_var"] = status_var
    ui["summary_var"] = summary_var
    ui["current_elapsed_var"] = current_elapsed_var
    ui["session_elapsed_var"] = session_elapsed_var
    notice_text = (
        "SIMULATION MODE · No Windows maintenance commands will run."
        if TEST_MODE
        else "System repair and drive tasks ask for administrator access when needed."
    )
    notice = ttk.Label(
        action,
        text=notice_text,
        style="SurfaceMuted.TLabel",
        padding=(8, 4) if TEST_MODE else 0,
        wraplength=650,
    )
    notice.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
    ttk.Label(
        action, textvariable=status_var, style="Surface.TLabel", wraplength=470
    ).grid(row=1, column=0, sticky="w")
    ttk.Label(action, textvariable=summary_var, style="SurfaceMuted.TLabel", wraplength=470).grid(
        row=2, column=0, sticky="w", pady=(2, 2)
    )
    activity_section = ttk.Frame(action)
    activity_section.grid(row=3, column=0, sticky="ew", padx=(0, 18), pady=(5, 8))
    activity_section.columnconfigure(0, weight=1)
    ui["activity_section"] = activity_section
    ttk.Label(
        activity_section,
        text="CURRENT TASK",
        font=("Segoe UI", 8, "bold"),
    ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 2))
    timing = ttk.Frame(activity_section)
    timing.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 5))
    timing.columnconfigure(0, weight=1)
    ttk.Label(
        timing,
        textvariable=current_elapsed_var,
        style="DashboardMuted.TLabel",
        wraplength=550,
    ).grid(row=0, column=0, sticky="w")
    ttk.Label(
        timing, textvariable=session_elapsed_var, style="DashboardMuted.TLabel"
    ).grid(row=0, column=1, sticky="e", padx=(16, 0))
    activity = ttk.Progressbar(
        activity_section, mode="indeterminate", bootstyle="success"
    )
    activity.grid(row=2, column=0, columnspan=2, sticky="ew")
    ui["activity"] = activity
    activity_section.grid_remove()
    ttk.Label(
        action,
        text="TASKS FINISHED",
        font=("Segoe UI", 8, "bold"),
    ).grid(row=4, column=0, sticky="w", pady=(4, 2))
    progress = ttk.Progressbar(
        action, mode="determinate", bootstyle="success"
    )
    progress.grid(row=5, column=0, sticky="ew", padx=(0, 18))
    ui["progress"] = progress
    run_btn = ttk.Button(
        action,
        text="Run selected tasks  →",
        command=lambda: run_selected_tasks(ui),
        bootstyle="success",
        padding=(20, 14),
    )
    run_btn.grid(row=1, column=1, rowspan=5, sticky="e")
    ui["run_button"] = run_btn
    stop_button = ttk.Button(action, text="Stop after current task", state="disabled",
                             command=lambda: stop_after_current(ui), bootstyle="secondary-link", padding=(0,4))
    stop_button.grid(row=6, column=1, sticky="e")
    ui["stop_button"] = stop_button
    update_selection_summary()

    def resize_overview_text(event: tk.Event) -> None:
        available = max(260, event.width - 280)
        notice.configure(wraplength=available)
        os_label.configure(wraplength=max(320, event.width - 24))
        compact = root.winfo_height() < 760
        if ui.get('compact_layout') != compact:
            ui['compact_layout'] = compact
            header.configure(padding=(24,10,24,6) if compact else (24,18,24,10))
            for card in metric_cards:
                card.configure(padding=(14,4) if compact else (18,12))
            os_label.grid_configure(pady=(4,6) if compact else (10,14))
            action.configure(padding=(16,8) if compact else (16,12))
            run_btn.configure(padding=(16,10) if compact else (20,14))
            notice.grid_configure(pady=(0,4) if compact else (0,8))

    action.bind("<Configure>", resize_overview_text)
    overview.bind("<Configure>", resize_overview_text)

    log_tab = ttk.Frame(nb)
    nb.add(log_tab, text="  Logs  ")
    log_tab.rowconfigure(1, weight=1)
    log_tab.columnconfigure(0, weight=1)
    log_header = ttk.Frame(log_tab, padding=(12, 16, 12, 8))
    log_header.grid(row=0, column=0, sticky="ew")
    log_header.columnconfigure(0, weight=1)
    ttk.Label(log_header, text="Command output · results · local exports", style="Caption.TLabel").grid(row=1, column=0, sticky="w", pady=(4,6))
    ttk.Label(
        log_header, text="Maintenance log", font=("Segoe UI", 13, "bold")
    ).grid(row=0, column=0, sticky="w")
    log_widget = ScrolledText(log_tab, wrap="word", font=("Cascadia Mono", 10))
    log_widget.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
    log_text = log_widget.text
    log_text.configure(padx=16, pady=12)
    log_text.insert("end", "The goblin is standing by. Command output and results will appear here.\n")
    log_text.configure(state="disabled", takefocus=True)
    ui_accessibility.readonly_text(log_text, 'Maintenance log output')
    log_text.bind("<Control-a>", lambda _event: (log_text.tag_add("sel", "1.0", "end-1c"), "break")[-1])
    ui["log"] = UIThreadLogger(ui["events"], log_text, preview, ui)
    ttk.Button(
        log_header,
        text="Export report…",
        command=lambda: export_report(log_text),
        bootstyle="secondary-outline",
    ).grid(row=0, column=1, sticky="e")

    settings = ttk.Frame(nb, padding=24)
    nb.add(settings, text="  Settings  ")
    settings.columnconfigure(0, weight=1)
    ttk.Label(
        settings, text="Settings", font=("Segoe UI", 16, "bold")
    ).grid(row=0, column=0, sticky="w")
    from config_manager import LOAD_ERRORS
    root.settings_status = tk.StringVar(value=LOAD_ERRORS.get('settings.json', 'Appearance, startup behavior, and goblin extras.'))
    ttk.Label(
        settings,
        textvariable=root.settings_status,
        wraplength=650,
        style="DashboardMuted.TLabel",
    ).grid(row=1, column=0, sticky="w", pady=(3, 20))

    appearance = ttk.Frame(settings, padding=20, style="Surface.TFrame")
    appearance.grid(row=2, column=0, sticky="ew", pady=(0, 12))
    appearance.columnconfigure(0, weight=1)
    theme_name_var = tk.StringVar(value=THEME_NAMES.get(style.theme_use(), "Theme"))
    ttk.Label(
        appearance, text="Application theme", font=("Segoe UI", 10, "bold")
    ).grid(row=0, column=0, sticky="w")
    ttk.Label(
        appearance,
        textvariable=theme_name_var,
        style="DashboardMuted.TLabel",
    ).grid(row=1, column=0, sticky="w", pady=(2, 0))

    theme_selector = ttk.Combobox(appearance, textvariable=theme_name_var,
                                  values=list(THEME_NAMES.values()), state="readonly", width=18)
    theme_selector.grid(row=0, column=1, rowspan=2, sticky="e")
    def choose_theme(_event=None):
        name = next(name for name, title in THEME_NAMES.items() if title == theme_name_var.get())
        apply_theme(style, name, root)
    theme_selector.bind("<<ComboboxSelected>>", choose_theme)
    ui_accessibility.publish_name(theme_selector, 'Application theme')
    ui["theme_selector"] = theme_selector

    autostart_var = tk.BooleanVar(
        value=SETTINGS.get("autostart", False) or autostart.is_enabled()
    )

    def on_autostart() -> None:
        if TEST_MODE:
            return
        try:
            if autostart_var.get():
                autostart.enable_autostart()
            else:
                autostart.disable_autostart()
        except OSError as exc:
            autostart_var.set(autostart.is_enabled())
            root.settings_status.set(f'Could not change sign-in startup: {exc}')
            return
        SETTINGS["autostart"] = autostart_var.get()
        persist_settings(root)

    startup = ttk.Frame(settings, padding=20, style="Surface.TFrame")
    startup.grid(row=3, column=0, sticky="ew", pady=(0, 12))
    startup.columnconfigure(0, weight=1)
    ttk.Label(
        startup,
        text="Open the dashboard when you sign in",
        font=("Segoe UI", 10, "bold"),
    ).grid(row=0, column=0, sticky="w")
    startup_switch = ttk.Checkbutton(
        startup,
        variable=autostart_var,
        command=on_autostart,
        bootstyle="success-round-toggle",
    )
    startup_switch.grid(row=0, column=1, sticky="e")
    ui_accessibility.publish_name(startup_switch, 'Open the dashboard when you sign in')

    extras = ttk.Frame(settings, padding=20, style="Surface.TFrame")
    extras.grid(row=4, column=0, sticky="ew")
    extras.columnconfigure(0, weight=1)
    ttk.Label(
        extras, text="View unlocked achievements", font=("Segoe UI", 10, "bold")
    ).grid(row=0, column=0, sticky="w")
    ttk.Button(
        extras,
        text="Open Gallery",
        command=lambda: achievements.show_gallery(root, ICON_PATH),
        bootstyle="secondary-outline",
    ).grid(row=0, column=1, sticky="e")

    companion_var = tk.BooleanVar(value=SETTINGS.get("companion", True))
    motion_var = tk.BooleanVar(value=ui["motion"])
    def update_preferences(persist=True):
        ui["motion"] = motion_var.get() and not reduced_motion()
        if ui["motion"] and ui.get("session_active") and str(activity.cget("mode")) == "indeterminate":
            start_activity(ui)
        elif not ui["motion"]:
            activity.stop()
        companion_label.grid() if companion_var.get() else companion_label.grid_remove()
        if persist and not TEST_MODE:
            SETTINGS.update(companion=companion_var.get(), activity_motion=motion_var.get())
            persist_settings(root)
    ttk.Checkbutton(appearance, text="Show goblin status", variable=companion_var, command=update_preferences, bootstyle="success").grid(row=2,column=0,sticky="w",pady=(12,0))
    ttk.Checkbutton(appearance, text="Animate activity indicator", variable=motion_var, command=update_preferences, bootstyle="success").grid(row=3,column=0,sticky="w",pady=(6,0))
    update_preferences(persist=False)
    ui["motion_var"] = motion_var
    ui["update_preferences"] = update_preferences

    history_view = HistoryView(nb, root, simulation=TEST_MODE)
    ui["history_view"] = history_view
    ui["history_store"] = history_view.store(TEST_MODE)
    diagnostics_view = DiagnosticsView(nb, root, lambda callback: post_ui(ui, callback))
    ui["diagnostics_view"] = diagnostics_view
    toolbox_view = ToolboxView(nb, root, lambda callback: post_ui(ui, callback), simulation=TEST_MODE)
    ui["toolbox_view"] = toolbox_view
    diagnostics_view.open_toolbox = toolbox_view.open_tool
    profiles = ProfileControls(task_list, ui, estimate_total_duration, ADMIN_TASKS,
                               simulation=TEST_MODE, initial_selection=bool(INITIAL_SELECTION))
    profiles.frame.lower(plan_header)  # Match keyboard traversal to the visible plan order.
    ui["profile_controls"] = profiles
    ui["confirm_plan"] = profiles.confirm
    def reveal_plan_control(widget):
        top = widget.winfo_rooty() - task_list.winfo_rooty()
        visible_top = task_canvas.canvasy(0)
        if top < visible_top or top + widget.winfo_height() > visible_top + task_canvas.winfo_height():
            task_canvas.yview_moveto(max(0, top-8) / max(1, task_list.winfo_height()))
    header_widgets = [plan_header, profiles.frame]
    while header_widgets:
        widget = header_widgets.pop()
        header_widgets.extend(widget.winfo_children())
        widget.bind("<MouseWheel>", scroll_tasks)
        widget.bind("<FocusIn>", lambda _event, widget=widget: reveal_plan_control(widget), add="+")
    for variable in task_vars.values():
        variable.trace_add("write", lambda *_args: update_selection_summary())
    def refresh_last_session():
        try:
            store = history_view.store(False)
            records = [record for record in store.list() if record["status"] != "running"]
            if records:
                latest = records[0]
                from history_view import date_label
                last_session_var.set(f"Last maintenance: {date_label(latest)} · {latest['status'].replace('_', ' ')} · {maintenance_history.outcome(latest)}")
                last_report.configure(state="normal",command=lambda: history_view.open_record(latest["id"]))
            elif store.warnings:
                last_session_var.set("Maintenance history unavailable. See History for details.")
                last_report.configure(state="disabled")
            else:
                last_session_var.set("No recorded maintenance yet. Choose tasks when needed.")
                last_report.configure(state="disabled")
        except (OSError,ValueError):
            last_session_var.set("Maintenance history unavailable. See History for details.")
            last_report.configure(state="disabled")
    history_view.on_change = refresh_last_session
    def refresh_history():
        history_view.refresh()
    ui["refresh_history"] = refresh_history
    ui["last_session_var"] = last_session_var
    refresh_last_session()

    def refresh_visuals():
        for panel in (appearance, startup, extras):
            for widget in panel.winfo_children():
                if widget.winfo_class() == "TLabel":
                    widget.configure(style="Surface.TLabel")
        accent = ui_visuals.PALETTES[style.theme_use()][4]
        for label, name in icon_labels:
            image = ui_visuals.icon(name, accent, size=round(24 * root.winfo_fpixels("1i") / 96), master=root)
            images[name] = image
            label.configure(image=image)
        for index, name in enumerate(("overview", "logs", "settings", "history", "diagnostics", "toolbox")):
            image = ui_visuals.icon(name, accent, size=18, master=root)
            images[name] = image
            nb.tab(index, image=image, compound="left")
        for chart in ui["sparklines"].values():
            chart.configure(background=style.colors.inputbg)
            chart.stroke = accent
            chart.muted = ui_visuals.PALETTES[style.theme_use()][3]
            chart.redraw()
        for render in ui.get("status_renderers", []):
            render()
        history_view.refresh_theme(style)
        diagnostics_view.refresh_theme(style)
        toolbox_view.refresh_theme(style)
        preview.configure(background=style.colors.inputbg, foreground=style.colors.fg,
                          selectbackground=style.colors.selectbg, selectforeground=style.colors.selectfg)
        log_text.configure(background=style.colors.inputbg, foreground=style.colors.fg,
                           insertbackground=style.colors.fg, selectbackground=style.colors.selectbg,
                           selectforeground=style.colors.selectfg)
    task_canvas.yview_moveto(0)
    root.refresh_visuals = refresh_visuals
    configure_readability_styles(style)
    refresh_visuals()
    ui["log_text"] = log_text
    def navigate(index):
        nb.select(index)
        nb.focus_set()  # Never leave keyboard focus in a now-hidden view.
    for index in range(6):
        root.bind(f'<Alt-Key-{index+1}>', lambda _event, index=index: navigate(index))
    nb.enable_traversal()
    def teardown(event):
        if event.widget != root:
            return
        ui["closed"] = True
        diagnostics_view.close()
        toolbox_view.close()
        for key in ("sample_job", "events_job", "timer_job"):
            job = ui.pop(key, None)
            if job:
                root.after_cancel(job)
        while True:
            try:
                ui["events"].get_nowait()
            except queue.Empty:
                break
        for tip in ui["tooltips"]:
            tip.unschedule()
            tip.hide_tip()
    root.bind("<Destroy>", teardown, add="+")
    root.protocol("WM_DELETE_WINDOW", lambda: close_dashboard(ui))
    set_session_phase(ui, "idle")
    update_system_info(ui)
    process_ui_events(ui)

    def update_cb(latest: Optional[str], notes: str, url: str) -> None:
        if not latest:
            return
        post_ui(ui, lambda: show_update_dialog(ui, latest, notes, url))

    updater.check_async(__version__, update_cb)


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
        # Simulation skips the decorative startup delay.
        if not TEST_MODE:
            show_splash()
        root = ttkb.Window(title=APP_NAME, themename=SETTINGS.get("theme") if SETTINGS.get("theme") in THEME_CYCLE else THEME_CYCLE[0])
        set_window_icon(root)
        create_gui(root)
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

