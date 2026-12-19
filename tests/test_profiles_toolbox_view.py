"""Safe real-Tk integration checks; maintenance and native launches are mocked."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_goblin as app
import maintenance_profiles as profiles
import profiles_view
import windows_toolbox as toolbox
import toolbox_view
import diagnostics
from test_diagnostics import sample
from tk_test_case import TkTestCase


class ProfilesToolboxViewTests(TkTestCase):
    def make_ui(self, simulation=True, initial=()):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        path = Path(temporary.name)
        store = profiles.ProfileStore(path/'config'/'profiles.json')
        patches = [patch.object(app.maintenance_history,'ROOT',path/'history'),
                   patch.object(app,'TEST_MODE',simulation), patch.object(app,'INITIAL_SELECTION',list(initial)),
                   patch.object(app.updater,'check_async'), patch.object(profiles_view,'ProfileStore',return_value=store),
                   patch.object(app,'stream_command'), patch.object(app.achievements,'record')]
        mocks = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)
        root = app.ttkb.Window(themename='superhero')
        self.addCleanup(lambda:setattr(app.ttkb.Style,'instance',None))
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda *args:errors.append(args)
        app.create_gui(root)
        root.update()
        return root,root.maintenance_ui,mocks,errors,store

    def wait(self, root, condition):
        deadline = time.monotonic()+5
        while not condition() and time.monotonic()<deadline:
            root.update()
            time.sleep(.01)
        self.assertTrue(condition())

    def choose(self, ui, name):
        controls = ui['profile_controls']
        controls.mode.set(name)
        controls.choose()
        return controls

    def test_profile_selection_never_executes_and_quick_check_is_diagnostics_only(self):
        root,ui,mocks,errors,store = self.make_ui()
        with patch.object(app,'request_elevation') as elevate, patch.object(app,'run_task') as run, \
             patch.object(diagnostics,'collect',return_value=diagnostics.normalize(sample())) as collect:
            for profile in profiles.BUILTINS:
                controls = self.choose(ui,profile.name)
                if profile.name != 'Custom':
                    self.assertEqual(controls.selected(),profile.tasks)
                self.assertIn(profile.purpose,controls.description.get())
                root.update()
            run.assert_not_called()
            elevate.assert_not_called()
            collect.assert_not_called()
            controls = self.choose(ui,'Quick Check')
            self.assertIn('Collect Quick Check',ui['run_button'].cget('text'))
            app.run_selected_tasks(ui)
            self.wait(root,lambda:ui['diagnostics_view'].snapshot is not None)
            collect.assert_called_once()
            run.assert_not_called()
            elevate.assert_not_called()
            self.assertEqual(ui['history_view'].records,[])
            self.assertFalse(store.path.exists())
            ui['task_vars']['Clear Temp'].set(True)
            self.assertEqual(controls.mode.get(),'Custom')
            self.assertEqual(controls.selected(),('Clear Temp',))
            self.assertIn('No application elevation',controls.description.get())
            self.assertIn('Run selected tasks',ui['run_button'].cget('text'))
            ui['plan_controls'][0].invoke()
            self.assertEqual(controls.mode.get(),'Custom')
            self.assertEqual(controls.selected(),('Clear Temp',))
            self.assertEqual(ui['notebook'].select(),str(ui['diagnostics_view'].frame))
            self.wait(root,lambda:not ui['diagnostics_view'].busy)
            self.assertEqual(collect.call_count,2)
            run.assert_not_called()
        mocks[-2].assert_not_called()
        mocks[-1].assert_not_called()
        self.assertFalse(errors)

    def test_confirmation_cancel_and_elevation_handoff_preserve_plan(self):
        root,ui,_,errors,_ = self.make_ui(simulation=False)
        controls = self.choose(ui,'Windows Repair')
        with patch.object(app,'request_elevation',return_value=False) as elevate, \
             patch.object(app,'needs_elevation',return_value=True), patch.object(app,'run_task') as run, \
             patch.object(profiles_view.messagebox,'askyesno',return_value=False) as confirm:
            app.run_selected_tasks(ui)
            self.assertIn('No tasks started',ui['status_var'].get())
            elevate.assert_not_called()
            run.assert_not_called()
            self.assertLess(confirm.call_args.args[1].index('• DISM'),confirm.call_args.args[1].index('• SFC'))
            self.assertIn('close and reopen',confirm.call_args.args[1])
            self.assertIn('Your confirmed plan will start',confirm.call_args.args[1])
            confirm.return_value = True
            app.run_selected_tasks(ui)
            elevate.assert_called_once_with(['--continue-approved-plan','--selected-task','DISM Health Restore','--selected-task','SFC Scan'])
            run.assert_not_called()
            self.assertEqual(controls.selected(),('DISM Health Restore','SFC Scan'))
            self.assertIn('Elevation cancelled',ui['status_var'].get())
            self.assertEqual(ui['history_view'].records,[])
        self.assertFalse(errors)

    def test_approved_handoff_starts_exact_plan_once_without_second_confirmation(self):
        plan = ('DISM Health Restore', 'SFC Scan')
        root,ui,_,errors,_ = self.make_ui(simulation=False, initial=plan)
        with patch.object(app,'is_admin',return_value=True), \
             patch.object(app,'needs_elevation',return_value=False), \
             patch.object(app,'run_task',return_value=app.TaskResult('successful','Mocked result; no command run.')) as run, \
             patch.object(profiles_view.messagebox,'askyesno') as confirm, \
             patch.object(app,'request_elevation') as elevate:
            app.run_selected_tasks(ui, approved_plan=plan)
            app.run_selected_tasks(ui, approved_plan=plan)  # Active-session guard.
            self.wait(root,lambda:not ui['session_active'])
            self.assertEqual([call.args[0].label for call in run.call_args_list],list(plan))
            confirm.assert_not_called()
            elevate.assert_not_called()
            self.assertEqual(len(ui['history_view'].records),1)
        self.assertFalse(errors)

    def test_simulated_profile_execution_keeps_order_locks_controls_and_isolates_history(self):
        root,ui,mocks,errors,_ = self.make_ui()
        controls = self.choose(ui,'Windows Repair')
        with patch.object(app,'run_task',wraps=app.run_task) as run:
            app.run_selected_tasks(ui)
            self.assertTrue(controls.selector.instate(['disabled']))
            controls.mode.set('Full Maintenance')
            controls.choose()
            self.assertEqual(controls.mode.get(),'Windows Repair')
            self.wait(root,lambda:not ui['session_active'])
            self.assertEqual([c.args[0].label for c in run.call_args_list],['DISM Health Restore','SFC Scan'])
        self.assertEqual(str(controls.selector.cget('state')),'readonly')
        self.assertEqual(len(ui['history_view'].records),1)
        self.assertTrue(ui['history_view'].records[0]['simulation'])
        self.assertEqual(ui['history_view'].store(False).list(),[])
        mocks[-2].assert_not_called()
        mocks[-1].assert_not_called()
        self.assertFalse(errors)

    def test_saved_custom_selection_replace_cancellation_corruption_and_simulation(self):
        root,ui,_,errors,store = self.make_ui(simulation=False)
        controls = self.choose(ui,'Custom')
        ui['select_tasks'](False)
        ui['task_vars']['Clear Temp'].set(True)
        with patch.object(profiles_view.simpledialog,'askstring',return_value='Local cleanup'):
            controls.save()
        self.assertEqual(controls.mode.get(),'Saved: Local cleanup')
        self.assertEqual(store.load()[0].tasks,('Clear Temp',))
        self.choose(ui,'Full Maintenance')
        self.choose(ui,'Saved: Local cleanup')
        self.assertEqual(controls.selected(),('Clear Temp',))
        ui['task_vars']['SFC Scan'].set(True)
        self.assertEqual(controls.mode.get(),'Custom')
        with patch.object(profiles_view.simpledialog,'askstring',return_value='Local cleanup'), \
             patch.object(profiles_view.messagebox,'askyesno',return_value=False):
            controls.save()
        self.assertEqual(store.load()[0].tasks,('Clear Temp',))
        with patch.object(profiles_view.simpledialog,'askstring',return_value='Local cleanup'), \
             patch.object(profiles_view.messagebox,'askyesno',return_value=True):
            controls.save()
        self.assertEqual(store.load()[0].tasks,('SFC Scan','Clear Temp'))
        store.path.write_text('{broken',encoding='utf-8')
        controls.reload()
        self.choose(ui,'Quick Check')
        self.assertIn('Custom profiles unavailable',controls.description.get())
        self.assertTrue(controls.quick)
        controls.simulation = True
        with patch.object(profiles_view.simpledialog,'askstring') as prompt, patch.object(profiles_view.messagebox,'showinfo'), \
             patch.object(store,'save') as save:
            controls.save()
        save.assert_not_called()
        prompt.assert_not_called()
        self.assertEqual(store.path.read_text(),'{broken')
        self.assertFalse(errors)

    def test_toolbox_guidance_diagnostic_links_and_restart_cancel(self):
        root,ui,_,errors,_ = self.make_ui(simulation=False)
        view = ui['toolbox_view']
        with patch.object(toolbox,'launch',return_value=toolbox.LaunchResult('failed','Launch unavailable')) as launch:
            for tool in toolbox.TOOLS:
                view.open_tool(tool.key)
                self.assertIn(tool.guidance,view.text.get('1.0','end'))
            launch.assert_not_called()
            diagnostic = ui['diagnostics_view']
            diagnostic.complete(diagnostics.normalize(sample()))
            identity = next(k for k,f in diagnostic.items.items() if f.label=='Installed memory')
            diagnostic.tree.selection_set(identity)
            diagnostic.show_selected()
            diagnostic.related_tool()
            self.assertEqual(view.selected().key,'memory')
            launch.assert_not_called()
            with patch.object(toolbox_view.messagebox,'askyesno',return_value=False) as warning:
                view.launch()
            self.assertIn('restart',warning.call_args.args[1].lower())
            launch.assert_not_called()
            with patch.object(toolbox_view.messagebox,'askyesno',return_value=True):
                view.launch()
                self.wait(root,lambda:not view.busy)
            launch.assert_called_once_with('memory',simulation=False,restart_confirmed=True)
            self.assertIn('unavailable',view.message.get())
        self.assertFalse(errors)

    def test_toolbox_simulation_launches_no_external_processes(self):
        root,ui,_,errors,_ = self.make_ui()
        view = ui['toolbox_view']
        with patch.object(toolbox.ctypes.windll.shell32,'ShellExecuteW') as shell, \
             patch.object(toolbox_view.messagebox,'askyesno') as confirm:
            for tool in toolbox.TOOLS:
                view.open_tool(tool.key)
                view.launch()
                self.wait(root,lambda:not view.busy)
                self.assertIn('Simulation:',view.message.get())
        shell.assert_not_called()
        confirm.assert_not_called()
        self.assertEqual(ui['history_view'].records,[])
        self.assertFalse(errors)

    def test_all_themes_compact_controls_and_alt_six(self):
        root,ui,_,errors,_ = self.make_ui(initial=('Clear Temp',))
        self.assertEqual(ui['profile_controls'].mode.get(),'Custom')
        self.assertEqual(ui['profile_controls'].selected(),('Clear Temp',))
        for theme in app.THEME_CYCLE:
            app.apply_theme(root.style,theme,root,persist=False)
            for size in ('1040x850','760x660'):
                root.geometry(size)
                ui['notebook'].select(0)
                root.update()
                for profile in profiles.BUILTINS:
                    self.choose(ui,profile.name)
                    root.update()
                    for control in (ui['profile_controls'].selector,ui['profile_controls'].save_button,ui['run_button']):
                        self.assertLessEqual(control.winfo_rootx()+control.winfo_width(),root.winfo_rootx()+root.winfo_width())
                        self.assertLessEqual(control.winfo_rooty()+control.winfo_height(),root.winfo_rooty()+root.winfo_height())
                    self.assertGreater(ui['task_canvas'].winfo_height(),40)
                root.focus_force()
                root.update()
                ui['task_canvas'].event_generate('<MouseWheel>',delta=-360)
                root.update()
                canvas = ui['task_canvas']
                content_height = canvas.bbox('all')[3]
                if content_height > canvas.winfo_height():
                    self.assertGreater(canvas.canvasy(0),0)
                last_task = ui['selection_controls'][-1]
                last_task.focus_force()
                root.update()
                canvas = ui['task_canvas']
                if content_height > canvas.winfo_height():
                    self.assertGreater(canvas.yview()[0],0)
                self.assertGreaterEqual(last_task.winfo_rooty(),canvas.winfo_rooty())
                self.assertLessEqual(last_task.winfo_rooty()+last_task.winfo_height(),canvas.winfo_rooty()+canvas.winfo_height())
                ui['profile_controls'].selector.focus_force()
                root.update()
                self.assertLess(canvas.yview()[0],.01)
                root.event_generate('<Alt-Key-6>')
                root.update()
                self.assertEqual(ui['notebook'].select(),str(ui['toolbox_view'].frame))
                button = ui['toolbox_view'].open_button
                self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),root.winfo_rooty()+root.winfo_height())
        self.assertFalse(errors)


if __name__ == '__main__':
    unittest.main()
