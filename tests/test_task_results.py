"""Focused task outcome tests without invoking Windows maintenance tools."""

from __future__ import annotations

import subprocess
import io
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import maintenance_goblin as app


class LogWidget:
    def __init__(self) -> None:
        self.messages = []

    def configure(self, **_kwargs) -> None:
        pass

    def insert(self, _index, message) -> None:
        self.messages.append(message)

    def see(self, _index) -> None:
        pass


class Value:
    def __init__(self, value=None) -> None:
        self.value = value

    def get(self):
        return self.value

    def set(self, value) -> None:
        self.value = value


class Control:
    def __init__(self) -> None:
        self.values = {}

    def configure(self, **values) -> None:
        self.values.update(values)

    def __setitem__(self, key, value) -> None:
        self.values[key] = value

    def start(self, *_args) -> None:
        pass

    def stop(self) -> None:
        pass

    def grid(self) -> None:
        pass

    def grid_remove(self) -> None:
        pass


class TaskResultTests(unittest.TestCase):
    def setUp(self) -> None:
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        history_root = patch.object(app.maintenance_history,'ROOT',Path(temporary.name))
        history_root.start()
        self.addCleanup(history_root.stop)
        self.log = LogWidget()
        self.ui = {"log": self.log}

    def run_command(self, label: str, code: int, stdout: str = "", stderr: str = ""):
        task = next(task for task in app.TASKS if task.label == label)
        with TemporaryDirectory() as directory, patch.object(app, "LOG_DIR", directory), \
                patch.object(app, "TEST_MODE", False), \
                patch.object(app, "stream_command", side_effect=lambda task, log, ui: (
                    app.log_message(log, stdout + stderr) or (code, stdout, stderr)
                )), patch.object(app.achievements, "record", return_value=[]) as record:
            outcome = app.run_task(task, self.ui)
            log_text = (Path(directory) / task.log_file).read_text(encoding="utf-8") if task.log_file else ""
            return outcome, log_text, record.call_count

    def test_sfc_success_and_unrepaired_files(self) -> None:
        good, _, recorded = self.run_command("SFC Scan", 0, "Windows Resource Protection did not find any integrity violations.")
        self.assertEqual((good.status, recorded), ("successful", 1))
        bad, _, recorded = self.run_command("SFC Scan", 0, "Windows Resource Protection found corrupt files but was unable to fix some of them.")
        self.assertEqual((bad.status, recorded), ("failed", 0))

    def test_dism_failure_captures_stderr(self) -> None:
        outcome, log_text, recorded = self.run_command("DISM Health Restore", 50, "partial output", "Error: source files missing")
        self.assertEqual((outcome.status, outcome.returncode, recorded), ("failed", 50, 0))
        self.assertIn("partial output", log_text)
        self.assertIn("[stderr]", log_text)
        self.assertIn("Error: source files missing", log_text)
        self.assertIn("Error: source files missing", "".join(self.log.messages))
        contradictory, _, recorded = self.run_command(
            "DISM Health Restore", 1, "The restore operation completed successfully."
        )
        self.assertEqual((contradictory.status, recorded), ("indeterminate", 0))

    def test_chkdsk_findings_and_uncertain_result(self) -> None:
        findings, _, recorded = self.run_command("Check Disk", 1, "Windows has found problems with the file system.")
        self.assertEqual((findings.status, recorded), ("successful", 1))
        self.assertIn("found problems", findings.message)
        unknown, _, recorded = self.run_command("Check Disk", 0, "Checking disk...")
        self.assertEqual((unknown.status, recorded), ("indeterminate", 0))
        failed, _, recorded = self.run_command("Check Disk", 3, stderr="Cannot open volume")
        self.assertEqual((failed.status, recorded), ("failed", 0))

    def test_command_exception_and_skipped_temp(self) -> None:
        task = next(task for task in app.TASKS if task.label == "Drive Optimization")
        with patch.object(app, "TEST_MODE", False), patch.object(app, "stream_command", side_effect=OSError("missing")), \
                patch.object(app.achievements, "record") as record:
            self.assertEqual(app.run_task(task, self.ui).status, "failed")
            record.assert_not_called()
        with patch.dict(app.os.environ, {"TEMP": ""}), patch.object(app, "TEST_MODE", False), \
                patch.object(app.achievements, "record") as record:
            task = next(task for task in app.TASKS if task.label == "Clear Temp")
            self.assertEqual(app.run_task(task, self.ui).status, "skipped")
            record.assert_not_called()

    def test_disk_cleanup_cannot_confirm_cleanup(self) -> None:
        outcome, _, recorded = self.run_command("Disk Cleanup", 0)
        self.assertEqual((outcome.status, recorded), ("indeterminate", 0))

    def test_simulation_does_not_run_command(self) -> None:
        task = next(task for task in app.TASKS if task.label == "SFC Scan")
        with patch.object(app, "TEST_MODE", True), patch.object(app.time, "sleep"), \
                patch.object(app.subprocess, "run") as run, patch.object(app.achievements, "record", return_value=[]):
            self.assertEqual(app.run_task(task, self.ui).status, "successful")
            run.assert_not_called()

    def test_streams_both_pipes_and_utf16_progress(self) -> None:
        task = next(t for t in app.TASKS if t.label == "SFC Scan")
        process = SimpleNamespace(stdout=io.BytesIO("50%\r100%\n".encode("utf-16")),
                                  stderr=io.BytesIO(b"warning\n"), wait=lambda: 7)
        with patch.object(app.subprocess, "Popen", return_value=process) as popen:
            code, out, err = app.stream_command(task, self.log, {})
        self.assertEqual((code, out, err), (7, "50%\r100%\n", "warning\n"))
        self.assertFalse(popen.call_args.kwargs["shell"])
        self.assertEqual(popen.call_args.kwargs['creationflags'],getattr(subprocess,'CREATE_NO_WINDOW',0))
        self.assertIn("50%", "".join(self.log.messages))

    @unittest.skipUnless(sys.platform == 'win32', 'Windows console behavior')
    def test_hidden_console_preserves_live_stdout_and_stderr(self):
        task = next(t for t in app.TASKS if t.label == 'DISM Health Restore')
        # Only a benign Python child runs, never a maintenance executable.
        command = [sys.executable,'-c',
                   "import ctypes,sys; print('console='+str(ctypes.windll.kernel32.GetConsoleWindow())); "
                   "print('captured output'); print('captured error',file=sys.stderr)"]
        with patch.object(app,'command_args',return_value=command):
            code, stdout, stderr = app.stream_command(task,self.log,{})
        self.assertEqual(code,0)
        self.assertIn('console=0',stdout)
        self.assertIn('captured output',stdout)
        self.assertIn('captured error',stderr)
        self.assertIn('[stderr] captured error',''.join(self.log.messages))

    def test_dynamic_drive_and_order(self) -> None:
        with patch.object(app, "system_drive", return_value="D:"):
            disk = next(t for t in app.TASKS if t.label == "Check Disk")
            self.assertEqual(app.command_args(disk), [str(app.system_directory() / 'chkdsk.exe'), "D:"])
        self.assertEqual(app.TASKS[0].label, "DISM Health Restore")

    def test_simulation_blocks_cleanup_and_achievements(self) -> None:
        with patch.object(app, "TEST_MODE", True), patch.object(app.time, "sleep"), \
                patch.object(app.os, "remove") as remove, patch.object(app.achievements, "record") as record:
            task = next(t for t in app.TASKS if t.label == "Clear Temp")
            app.run_task(task, self.ui)
            app.clear_temp(self.log)
            remove.assert_not_called()
            record.assert_not_called()

    def test_unknown_localized_output_is_indeterminate(self) -> None:
        for label in ("SFC Scan", "DISM Health Restore", "Check Disk"):
            outcome, _, recorded = self.run_command(label, 0, "Vorgang beendet")
            self.assertEqual((outcome.status, recorded), ("indeterminate", 0))

    def test_cleanup_skips_reparse_entries_and_counts_bytes(self) -> None:
        with TemporaryDirectory() as root, patch.dict(app.os.environ, {"TEMP": root}), \
                patch.object(app, "TEST_MODE", False):
            target = Path(root) / "file"
            target.write_bytes(b"abc")
            outcome = app.clear_temp(self.log)
            self.assertIn("removed 3 bytes", outcome.message)
            self.assertFalse(target.exists())

    def test_cleanup_refuses_reparse_root(self) -> None:
        with TemporaryDirectory() as root, patch.dict(app.os.environ, {"TEMP": root}), \
                patch.object(app, "TEST_MODE", False), \
                patch.object(app.os, "lstat", return_value=SimpleNamespace(st_mode=0, st_file_attributes=0x400)), \
                patch.object(app.os, "remove") as remove:
            self.assertEqual(app.clear_temp(self.log).status, "skipped")
            remove.assert_not_called()

    def test_active_session_is_not_started_again(self) -> None:
        with patch.object(app.threading, "Thread") as thread:
            app.run_selected_tasks({"session_active": True})
            thread.assert_not_called()

    def test_dashboard_uses_failed_result(self) -> None:
        task = app.TASKS[0]
        ui = {
            "task_vars": {item.label: Value(item == task) for item in app.TASKS},
            "task_status_vars": {item.label: Value() for item in app.TASKS},
            "run_button": Control(), "progress": Control(),
            "summary_var": Value(), "status_var": Value(),
            "session_elapsed_var": Value(), "current_elapsed_var": Value(),
            "activity_section": Control(), "activity": Control(),
            "root": SimpleNamespace(after=lambda *_args: None), "log": self.log,
        }
        with patch.object(app, "TEST_MODE", True), \
                patch.object(app, "run_task", return_value=app.TaskResult("failed", "scan failed")), \
                patch.object(app, "post_ui", side_effect=lambda _ui, callback: callback()), \
                patch.object(app.threading, "Thread", side_effect=lambda target, daemon: SimpleNamespace(start=target)):
            app.run_selected_tasks(ui)
        self.assertIn("Failed", ui["task_status_vars"][task.label].get())
        self.assertIn("1 failed", ui["summary_var"].get())
        self.assertEqual(ui["progress"].values["value"], 1)


if __name__ == "__main__":
    unittest.main()
