"""Startup mode regression tests."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import maintenance_goblin as app


class StartupTests(unittest.TestCase):
    def setUp(self):
        lock = patch.object(app,'DashboardLock')
        lock.start()
        self.addCleanup(lock.stop)

    def test_window_icon_uses_bundled_icon(self) -> None:
        window = MagicMock()
        with patch.object(app.os.path, "isfile", return_value=True):
            app.set_window_icon(window)

        window.iconbitmap.assert_called_once_with(app.ICON_PATH)

    def test_missing_window_icon_is_non_fatal(self) -> None:
        window = MagicMock()
        with patch.object(app.os.path, "isfile", return_value=False):
            app.set_window_icon(window)

        window.iconbitmap.assert_not_called()

    def test_test_mode_skips_splash_and_opens_dashboard(self) -> None:
        root = MagicMock()
        with (
            patch.object(sys, "argv", ["maintenance_goblin.py", "--test"]),
            patch.object(app, "show_splash") as show_splash,
            patch.object(app, "GoblinWindow", return_value=root) as window,
            patch.object(app, "create_gui") as create_gui,
            patch.object(app.os, "makedirs"),
        ):
            app.main()

        show_splash.assert_not_called()
        window.assert_called_once()
        self.assertEqual(window.call_args.kwargs['iconphoto'], app.ICON_PATH)
        root.iconbitmap.assert_called_once_with(app.ICON_PATH)
        create_gui.assert_called_once_with(root)
        root.mainloop.assert_called_once_with()

    def test_ctrl_c_closes_console_launched_gui_cleanly(self) -> None:
        root = MagicMock()
        root.mainloop.side_effect = KeyboardInterrupt
        with (
            patch.object(sys, "argv", ["maintenance_goblin.py", "--test"]),
            patch.object(app, "GoblinWindow", return_value=root),
            patch.object(app, "create_gui"),
            patch.object(app.os, "makedirs"),
        ):
            app.main()

        root.destroy.assert_called_once_with()

    def test_normal_startup_builds_one_dashboard_before_showing_it(self) -> None:
        root = MagicMock()
        sequence = []
        root.update_idletasks.side_effect = lambda: sequence.append('layout')
        root.deiconify.side_effect = lambda: sequence.append('show')
        root.mainloop.side_effect = lambda: sequence.append('loop')
        with patch.object(sys,'argv',['maintenance_goblin.py']), \
             patch.object(app,'GoblinWindow',return_value=root) as window, \
             patch.object(app,'create_gui',side_effect=lambda _root:sequence.append('compose')), \
             patch.object(app,'show_splash') as splash, patch.object(app.os,'makedirs'), \
             patch.object(app.autostart,'is_enabled',return_value=False):
            app.main()
        window.assert_called_once()
        splash.assert_not_called()
        self.assertEqual(sequence,['compose','layout','show','loop'])

    def test_windows_taskbar_identity_belongs_to_goblin(self) -> None:
        with patch.object(app.sys, 'platform', 'win32'), \
             patch.object(app.ctypes, 'windll', create=True) as libraries:
            app.GoblinWindow._set_app_user_model_id()
        libraries.shell32.SetCurrentProcessExplicitAppUserModelID.assert_called_once_with(
            'Uxillary.MaintenanceGoblin')

    def test_only_explicit_elevated_handoff_schedules_approved_plan(self) -> None:
        task = app.TASKS[0].label
        for flags, admin, resumed in (
            (['--selected-task', task], True, False),
            (['--continue-approved-plan', '--selected-task', task], True, True),
            (['--continue-approved-plan', '--selected-task', task], False, False),
            (['--continue-approved-plan'], True, False),
            (['--continue-approved-plan', '--selected-task', task, '--test'], True, False),
            (['--continue-approved-plan', '--selected-task', task, '--startup'], True, False),
        ):
            with self.subTest(flags=flags, admin=admin):
                root = MagicMock()
                root.maintenance_ui = {'status_var': MagicMock()}
                with patch.object(sys, 'argv', ['maintenance_goblin.py', *flags]), \
                     patch.object(app, 'GoblinWindow', return_value=root), \
                     patch.object(app, 'create_gui'), patch.object(app.os, 'makedirs'), \
                     patch.object(app.autostart, 'is_enabled', return_value=False), \
                     patch.object(app, 'is_admin', return_value=admin), \
                     patch.object(app, 'run_selected_tasks') as run:
                    app.main()
                    run.assert_not_called()
                    if resumed:
                        root.after.assert_called_once()
                        self.assertEqual(root.after.call_args.args[0], 0)
                        root.after.call_args.args[1]()
                        run.assert_called_once_with(root.maintenance_ui, approved_plan=(task,))
                    else:
                        root.after.assert_not_called()


if __name__ == "__main__":
    unittest.main()
