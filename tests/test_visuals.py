"""UI regression checks using real Tk widgets and safe simulated execution."""
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_goblin as app
from tk_test_case import TkTestCase
import ui_visuals


class VisualTests(TkTestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        history_root = patch.object(app.maintenance_history,'ROOT',Path(temporary.name))
        history_root.start()
        self.addCleanup(history_root.stop)

    def test_theme_persistence_and_simulation_isolation(self):
        root = app.GoblinWindow(themename='superhero',iconphoto=app.ICON_PATH)
        try:
            style = root.style
            with patch.object(app, 'TEST_MODE', False), patch.object(app, 'save_json') as save, \
                 patch.dict(app.SETTINGS, {}, clear=True):
                app.apply_theme(style, 'flatly')
                self.assertEqual(app.SETTINGS['theme'], 'flatly')
                save.assert_called_once()
            with patch.object(app, 'TEST_MODE', True), patch.object(app, 'save_json') as save:
                app.apply_theme(style, 'superhero')
                save.assert_not_called()
        finally:
            root.destroy()
            app.ttkb.Style.instance = None

    def test_compact_layout_themes_selection_and_simulated_run(self):
        root = app.GoblinWindow(themename='superhero')
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        try:
            with patch.object(app, 'TEST_MODE', True), patch.object(app.updater, 'check_async'), \
                 patch.object(app.achievements, 'record') as record, \
                 patch.object(app, 'stream_command') as process:
                app.create_gui(root)
                ui = root.maintenance_ui
                root.update_idletasks()
                self.assertEqual(root.state(),'withdrawn')
                root.deiconify()
                root.update()
                self.assertLess(ui['task_canvas'].yview()[0], .02)
                for theme in app.THEME_CYCLE:
                    app.apply_theme(root.style, theme, root, persist=False)
                    for width, height in ((1360,920), (1040,850), (760,660)):
                        root.geometry(f'{width}x{height}')
                        root.update()
                        button = ui['run_button']
                        self.assertLessEqual(button.winfo_rooty()+button.winfo_height(), root.winfo_rooty()+root.winfo_height())
                        self.assertLessEqual(button.winfo_rootx()+button.winfo_width(), root.winfo_rootx()+root.winfo_width())
                        self.assertFalse(ui['console_frame'].winfo_ismapped())
                        self.assertFalse(ui['stop_button'].winfo_ismapped())
                        first_task = ui['selection_controls'][0]
                        canvas = ui['task_canvas']
                        self.assertLessEqual(first_task.winfo_rooty()+first_task.winfo_height(), canvas.winfo_rooty()+canvas.winfo_height())
                        self.assertEqual(len(ui['images']), 12)
                ui['select_tasks'](False)
                self.assertFalse(any(v.get() for v in ui['task_vars'].values()))
                self.assertIn('0 tasks selected', ui['summary_var'].get())
                self.assertTrue(ui['run_button'].instate(['disabled']))
                card_body = ui['selection_controls'][0].master
                card_body.event_generate('<ButtonRelease-1>',x=4,y=4)
                self.assertTrue(ui['task_vars'][app.TASKS[0].label].get())
                self.assertFalse(ui['run_button'].instate(['disabled']))
                self.assertIn('1 task selected',ui['summary_var'].get())
                ui['select_tasks'](True)
                self.assertTrue(all(v.get() for v in ui['task_vars'].values()))
                selector=ui['selection_controls'][0]
                self.assertEqual(selector.cget('style'),'Task.TCheckbutton')
                selector.invoke()
                self.assertFalse(ui['task_vars'][app.TASKS[0].label].get())
                selector.invoke()
                self.assertTrue(ui['task_vars'][app.TASKS[0].label].get())
                app.run_selected_tasks(ui)
                self.assertTrue(ui['session_panel'].active)
                self.assertEqual(ui['action_frame'].cget('style'),'Surface.TFrame')
                root.update()
                for size in ('760x660','1160x660'):
                    root.geometry(size)
                    root.update()
                    stop = ui['stop_button']
                    self.assertTrue(stop.winfo_ismapped())
                    self.assertLessEqual(stop.winfo_rooty()+stop.winfo_height(),root.winfo_rooty()+root.winfo_height())
                    self.assertGreater(ui['task_canvas'].winfo_height(),100)
                deadline = time.monotonic()+5
                while ui['session_active'] and time.monotonic()<deadline:
                    root.update()
                    time.sleep(.01)
                self.assertFalse(ui['session_active'])
                self.assertFalse(ui['session_panel'].active)
                root.update()
                self.assertTrue(ui['console_frame'].winfo_ismapped())
                self.assertFalse(ui['stop_button'].winfo_ismapped())
                self.assertIn('6 successful', ui['summary_var'].get())
                self.assertIn('Run selected tasks',ui['run_button'].cget('text'))
                selector.invoke()
                root.update()
                self.assertFalse(ui['progress'].winfo_ismapped())
                self.assertFalse(ui['console_frame'].winfo_ismapped())
                self.assertEqual(ui['task_status_vars'][app.TASKS[0].label].get(),app.TASK_READY_GUIDANCE[app.TASKS[0].label])
                record.assert_not_called()
                process.assert_not_called()
                self.assertFalse(errors)
        finally:
            root.destroy()

    def test_wide_session_panel_stops_reflowing_while_idle(self):
        root = app.ttkb.Window(themename='superhero')
        try:
            with patch.object(app,'TEST_MODE',True), patch.object(app.updater,'check_async'):
                app.create_gui(root)
                root.geometry('1360x920')
                root.update()
                panel = root.maintenance_ui['action_frame']
                widths = set()
                panel.bind('<Configure>',lambda event:widths.add(event.width),add='+')
                # Observe through timer/paint cycles, rather than asserting only
                # widget bounds while a width-dependent wrap loop is still running.
                deadline = time.monotonic()+.7
                while time.monotonic()<deadline:
                    root.update()
                    time.sleep(.02)
                self.assertLessEqual(len(widths),1,'Session panel repeatedly changed width while idle')
        finally:
            root.destroy()

    def test_metrics_share_measured_values(self):
        from types import SimpleNamespace
        with patch.object(app.psutil, 'cpu_percent', return_value=37.2), \
             patch.object(app.psutil, 'virtual_memory', return_value=SimpleNamespace(percent=61, used=6, total=10)), \
             patch.object(app.psutil, 'disk_usage', return_value=SimpleNamespace(percent=72, free=28, total=100)), \
             patch.object(app, 'system_drive', return_value='D:'):
            info = app.get_system_info()
        self.assertEqual(info['cpu_percent'],37.2)
        self.assertEqual(info['ram_percent'],61)
        self.assertEqual(info['storage_percent'],72)
        self.assertEqual(info['cpu'],'37%')


if __name__ == '__main__':
    unittest.main()
