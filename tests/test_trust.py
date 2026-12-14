"""Permissions, update and production packaging regression checks."""
import io
import json
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import maintenance_goblin as app
import updater


class TrustTests(unittest.TestCase):
    def setUp(self):
        lock = patch.object(app,'DashboardLock')
        lock.start()
        self.addCleanup(lock.stop)

    def test_semver_precedence(self):
        for older, newer in [('0.2.0', '0.10.0'), ('1.0.0-rc.2', '1.0.0-rc.10'),
                             ('1.0.0-alpha', '1.0.0'), ('1.0.0-1', '1.0.0-alpha')]:
            self.assertGreater(updater.compare_versions(newer, older), 0)
            self.assertLess(updater.compare_versions(older, newer), 0)
        self.assertEqual(updater.compare_versions('v1.0.0+build.1', '1.0.0+build.2'), 0)
        with self.assertRaises(ValueError):
            updater.compare_versions('1.0.0-01', '1.0.0')

    def test_updates_ignore_older_and_offline(self):
        for latest in ['0.1.0', '0.2.0', 'bad']:
            callback = MagicMock()
            with patch.object(updater, 'fetch_latest_version', return_value=(latest, '', '')), \
                 patch.object(updater.threading, 'Thread', side_effect=lambda target, daemon: SimpleNamespace(start=target)):
                updater.check_async('0.2.0', callback)
            callback.assert_called_once_with(None, '', '')
        with patch.object(updater, 'fetch_latest_version', side_effect=OSError('offline')), \
             patch.object(updater.threading, 'Thread', side_effect=lambda target, daemon: SimpleNamespace(start=target)):
            callback = MagicMock()
            updater.check_async('0.2.0', callback)
            callback.assert_called_once_with(None, '', '')

    def test_official_release_link_only(self):
        data = {'tag_name': 'v0.3.0', 'body': 'notes', 'html_url': 'https://untrusted.invalid'}
        with patch.object(updater.urllib.request, 'urlopen', return_value=io.StringIO(json.dumps(data))):
            version, _, url = updater.fetch_latest_version()
        self.assertEqual(version, '0.3.0')
        self.assertEqual(url, 'https://github.com/uxillary/maintenance-goblin/releases')
        with patch.object(updater.webbrowser, 'open') as browser:
            updater.open_download('https://untrusted.invalid')
            browser.assert_not_called()

    def test_elevation_cancel_and_quoted_selection(self):
        shell = MagicMock()
        with patch.object(app.ctypes, 'windll', SimpleNamespace(shell32=shell), create=True):
            shell.ShellExecuteW.return_value = 5
            self.assertFalse(app.request_elevation(['--selected-task', 'SFC Scan']))
            shell.ShellExecuteW.return_value = 42
            self.assertTrue(app.request_elevation(['--selected-task', 'SFC Scan']))
        self.assertIn('"SFC Scan"', shell.ShellExecuteW.call_args.args[3])

    def test_dashboard_does_not_request_elevation_on_open(self):
        with patch.object(sys, 'argv', ['maintenance_goblin.py']), \
             patch.object(app, 'request_elevation') as elevate, \
             patch.object(app, 'show_splash'), patch.object(app, 'create_gui'), \
             patch.object(app, 'GoblinWindow'), patch.object(app.os, 'makedirs'), \
             patch.object(app.autostart, 'is_enabled', return_value=False):
            app.main()
        elevate.assert_not_called()

    def test_frozen_handoff_uses_independent_extraction_and_restores_environment(self):
        key = 'PYINSTALLER_RESET_ENVIRONMENT'
        for previous in (None, '0'):
            for result in (42, 5, OSError('launch failed')):
                with self.subTest(previous=previous, result=result), \
                     patch.dict(os.environ), patch.object(sys, 'frozen', True, create=True):
                    if previous is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = previous
                    shell = MagicMock()
                    def execute(*args):
                        self.assertEqual(os.environ.get(key), '1')
                        self.assertEqual(args[3], '--selected-task "SFC Scan"')
                        if isinstance(result, OSError):
                            raise result
                        return result
                    shell.ShellExecuteW.side_effect = execute
                    with patch.object(app.ctypes, 'windll', SimpleNamespace(shell32=shell), create=True):
                        self.assertEqual(app.request_elevation(['--selected-task', 'SFC Scan']), result == 42)
                    self.assertEqual(os.environ.get(key), previous)

    def test_resume_rejects_changed_plan_or_missing_administrator_rights(self):
        task = app.TASKS[0]
        variables = {t.label: MagicMock() for t in app.TASKS}
        for t in app.TASKS:
            variables[t.label].get.return_value = t == task
        ui = {'task_vars': variables, 'status_var': MagicMock(), 'confirm_plan': MagicMock()}
        for admin, simulation, plan in ((False, False, (task.label,)),
                                        (True, False, (app.TASKS[1].label,)),
                                        (True, True, (task.label,))):
            with self.subTest(admin=admin, simulation=simulation, plan=plan), \
                 patch.object(app, 'is_admin', return_value=admin), \
                 patch.object(app, 'TEST_MODE', simulation), patch.object(app, 'run_task') as run:
                app.run_selected_tasks(ui, approved_plan=plan)
                self.assertIn('No tasks started', ui['status_var'].set.call_args.args[0])
                ui['confirm_plan'].assert_not_called()
                run.assert_not_called()

    def test_cancelled_gui_elevation_preserves_selection(self):
        task = app.TASKS[0]
        variables = {t.label: MagicMock() for t in app.TASKS}
        for t in app.TASKS:
            variables[t.label].get.return_value = t == task
        ui = {"task_vars": variables, "status_var": MagicMock(), "root": MagicMock()}
        with patch.object(app, "needs_elevation", return_value=True), \
             patch.object(app, "request_elevation", return_value=False) as elevate:
            app.run_selected_tasks(ui)
        elevate.assert_called_once_with(["--continue-approved-plan", "--selected-task", task.label])
        ui["root"].destroy.assert_not_called()
        self.assertIn("cancelled", ui["status_var"].set.call_args.args[0])
        for variable in variables.values():
            variable.set.assert_not_called()

    def test_cleanup_and_simulation_do_not_need_elevation(self):
        cleanup = [t for t in app.TASKS if t.label in {"Clear Temp", "Disk Cleanup"}]
        with patch.object(app, "TEST_MODE", False), patch.object(app, "is_admin", return_value=False):
            self.assertFalse(app.needs_elevation(cleanup))
        with patch.object(app, "TEST_MODE", True), patch.object(app, "is_admin", return_value=False):
            self.assertFalse(app.needs_elevation(app.TASKS))

    def test_startup_never_runs_cli_or_silent_tasks(self):
        with patch.object(sys, 'argv', ['maintenance_goblin.py', '--startup', '--silent', '--cli', '--test']), \
             patch.object(app, 'run_tasks_cli') as cli, patch.object(app, 'run_tasks_silent') as silent, \
             patch.object(app, 'request_elevation') as elevate, patch.object(app, 'create_gui'), \
             patch.object(app, 'GoblinWindow'), patch.object(app.os, 'makedirs'):
            app.main()
        cli.assert_not_called()
        silent.assert_not_called()
        elevate.assert_not_called()

    def test_packaging_contract(self):
        manifest = (ROOT / 'app.manifest').read_text()
        self.assertIn('level="asInvoker"', manifest)
        self.assertIn('PerMonitorV2', manifest)
        workflow = (ROOT / '.github/workflows/release.yml').read_text()
        self.assertLess(workflow.index('Sign and verify'), workflow.index('Create SHA-256'))
        self.assertLess(workflow.index('Verify downloaded'), workflow.index('Create GitHub Release'))
        self.assertIn('SIGNING_PFX_BASE64', workflow)
        self.assertIn('--manifest', (ROOT / 'build.bat').read_text())
        self.assertTrue((ROOT / 'goblin.ico').is_file())


if __name__ == '__main__':
    unittest.main()
