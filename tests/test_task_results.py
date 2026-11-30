"""Focused task outcome tests without invoking Windows maintenance tools."""

from __future__ import annotations

import subprocess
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
        self.log = LogWidget()
        self.ui = {"log": self.log}

    def run_command(self, label: str, code: int, stdout: str = "", stderr: str = ""):
        task = next(task for task in app.TASKS if task.label == label)
        with TemporaryDirectory() as directory, patch.object(app, "LOG_DIR", directory), \
                patch.object(app, "TEST_MODE", False), \
                patch.object(app.subprocess, "run", return_value=subprocess.CompletedProcess(
                    task.command, code, stdout, stderr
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
        with patch.object(app, "TEST_MODE", False), patch.object(app.subprocess, "run", side_effect=OSError("missing")), \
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
