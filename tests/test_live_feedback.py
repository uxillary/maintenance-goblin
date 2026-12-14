"""History, findings, safe stopping and lifecycle regressions."""
import math
import io
import sys
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_goblin as app
from live_feedback import MetricHistory, session_state
from tk_test_case import TkTestCase


class FeedbackTests(TkTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        history_root = patch.object(app.maintenance_history,'ROOT',Path(temporary.name))
        history_root.start()
        self.addCleanup(history_root.stop)

    def test_history_is_bounded_in_time_and_count_and_keeps_gaps(self):
        history = MetricHistory()
        for timestamp in range(200):
            history.add(timestamp, 30)
        self.assertLessEqual(len(history.samples), 64)
        self.assertEqual(history.samples[0][0], 139)
        history.add(201, None)
        history.add(202, math.nan)
        history.add(203, 101)
        self.assertEqual([value for _, value in list(history.samples)[-3:]], [None]*3)
        history.add(1000, 42)
        self.assertEqual(list(history.samples), [(1000,42)])

    def test_terminal_progress_uses_gui_without_losing_full_logs(self):
        root=app.GoblinWindow(themename='superhero',iconphoto=app.ICON_PATH)
        try:
            with patch.object(app,'TEST_MODE',True), patch.object(app.updater,'check_async'):
                app.create_gui(root)
                root.deiconify()
                root.update()
                ui=root.maintenance_ui
                task=app.TASKS[0]
                process=SimpleNamespace(stdout=io.BytesIO(b'[================69.7%==========]\r\n'),
                                        stderr=io.BytesIO(b''),wait=lambda:0)
                with patch.object(app.subprocess,'Popen',return_value=process):
                    app.stream_command(task,ui['log'],ui)
                deadline=time.monotonic()+2
                while ui['task_progress_var'].get()!='69.7%' and time.monotonic()<deadline:
                    root.update()
                    time.sleep(.01)
                self.assertEqual(ui['task_progress_var'].get(),'69.7%')
                self.assertEqual(ui['activity'].cget('mode'),'determinate')
                self.assertEqual(ui['activity'].value,69.7)
                self.assertIn('================69.7%',ui['log_text'].get('1.0','end'))
                self.assertNotIn('=======',ui['preview'].get('1.0','end'))
                # An unknown-duration task uses activity, never a fabricated percent.
                ui['activity'].configure(mode='indeterminate',value=0)
                ui['activity'].start()
                self.assertIsNotNone(ui['activity']._job)
                ui['activity'].stop()
                self.assertIsNone(ui['activity']._job)
        finally:
            root.destroy()
            app.ttkb.Style.instance=None

    def test_unavailable_metrics_do_not_hide_other_sources(self):
        with patch.object(app.psutil, 'cpu_percent', side_effect=OSError('missing')), \
             patch.object(app.psutil, 'virtual_memory', return_value=SimpleNamespace(percent=50, used=5, total=10)), \
             patch.object(app, 'system_drive', side_effect=OSError('drive')):
            info = app.get_system_info()
        self.assertIsNone(info['cpu_percent'])
        self.assertIsNone(info['storage_percent'])
        self.assertEqual(info['ram_percent'],50)
        self.assertEqual(info['cpu'], 'Unavailable')

    def test_scan_success_can_require_attention(self):
        disk = next(t for t in app.TASKS if t.label == 'Check Disk')
        result = app.interpret_command_result(disk, 1, 'Windows has found problems with the file system.', '')
        self.assertEqual(result.status,'successful')
        self.assertTrue(result.attention)
        self.assertEqual(session_state([result]),'attention')
        self.assertEqual(session_state([app.TaskResult('successful','executed')]),'finished')
        self.assertEqual(session_state([app.TaskResult('failed','failure')]),'attention')
        self.assertEqual(session_state([app.TaskResult('indeterminate','unknown')]),'attention')
        self.assertEqual(session_state([app.TaskResult('skipped','stopped')], True),'stopped')

    def test_close_during_work_defers_window_destruction(self):
        from unittest.mock import MagicMock
        ui = {"session_active":True, "stop_event":threading.Event(),
              "status_var":MagicMock(), "root":MagicMock()}
        app.close_dashboard(ui)
        self.assertTrue(ui['close_requested'])
        self.assertTrue(ui['stop_event'].is_set())
        ui['root'].destroy.assert_not_called()

    def test_stop_waits_for_current_task_and_completion_keeps_findings(self):
        root = app.ttkb.Window(themename='superhero')
        entered, release = threading.Event(), threading.Event()
        def current_task(task, ui):
            app.log_message(ui['log'], 'Simulated command output\nline two\nline three\nline four')
            entered.set()
            release.wait(3)
            return app.TaskResult('successful','Simulated scan findings', attention=True)
        try:
            with patch.object(app, 'TEST_MODE', True), patch.object(app.updater, 'check_async'), \
                 patch.object(app, 'reduced_motion', return_value=True), \
                 patch.object(app, 'run_task', side_effect=current_task) as runner, \
                 patch.object(app, 'stream_command') as command, patch.object(app.achievements, 'record') as record:
                app.create_gui(root)
                ui = root.maintenance_ui
                app.run_selected_tasks(ui)
                self.assertTrue(entered.wait(1))
                root.update()
                self.assertEqual(ui['phase'],'working')
                self.assertTrue(ui['console_frame'].winfo_ismapped())
                self.assertTrue(ui['stop_button'].winfo_ismapped())
                self.assertFalse(ui['motion'])
                app.stop_after_current(ui)
                self.assertTrue(ui['session_active'])
                self.assertEqual(runner.call_count,1)
                release.set()
                deadline = time.monotonic()+3
                while ui['session_active'] and time.monotonic()<deadline:
                    root.update()
                    time.sleep(.01)
                self.assertFalse(ui['session_active'])
                self.assertEqual(ui['phase'],'attention')
                self.assertIn('Stopped',ui['status_var'].get())
                self.assertIn('1 result(s) need review',ui['status_var'].get())
                self.assertEqual(runner.call_count,1)
                self.assertEqual(len(ui['results']),6)
                self.assertTrue(all(result.status=='skipped' for result in ui['results'][1:]))
                self.assertIn('findings',ui['task_status_vars'][app.TASKS[0].label].get())
                self.assertLessEqual(int(ui['preview'].index('end-1c').split('.')[0]),3)
                self.assertIn('Simulated scan findings',ui['log_text'].get('1.0','end'))
                command.assert_not_called()
                record.assert_not_called()
                self.assertNotIn('timer_job',ui)
                app.close_dashboard(ui)
                self.assertTrue(ui['closed'])
                self.assertNotIn('sample_job',ui)
                self.assertNotIn('events_job',ui)
                app.post_ui(ui, lambda: self.fail('posted after close'))
                self.assertTrue(ui['events'].empty())
        finally:
            release.set()
            if not getattr(root,'maintenance_ui',{}).get('closed'):
                root.destroy()
            app.ttkb.Style.instance = None


if __name__ == '__main__':
    unittest.main()
