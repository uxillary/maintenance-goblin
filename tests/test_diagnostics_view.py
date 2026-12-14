"""Safe real-Tk diagnostics checks with mocked providers and local exports."""
from pathlib import Path
import queue
import sys
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_goblin as app
import diagnostics as d
import diagnostics_view
from test_diagnostics import sample
from tk_test_case import TkTestCase


class DiagnosticsViewTests(TkTestCase):
    def make_ui(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        patches = [patch.object(app.maintenance_history,'ROOT',Path(temporary.name)),
                   patch.object(app,'TEST_MODE',True), patch.object(app.updater,'check_async'),
                   patch.object(app,'request_elevation'), patch.object(app,'stream_command'),
                   patch.object(app.achievements,'record')]
        mocks = [p.start() for p in patches]
        for p in patches:
            self.addCleanup(p.stop)
        root = app.ttkb.Window(themename='superhero')
        self.addCleanup(lambda: setattr(app.ttkb.Style,'instance',None))
        self.addCleanup(root.destroy)
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        app.create_gui(root)
        return root,root.maintenance_ui,mocks,errors,temporary.name

    def pump_until(self, root, condition):
        deadline = time.monotonic()+3
        while not condition() and time.monotonic()<deadline:
            root.update()
            time.sleep(.01)
        self.assertTrue(condition())

    def test_lazy_threaded_refresh_grouping_theme_keyboard_and_export(self):
        main_thread = threading.get_ident()
        threads = []
        release = threading.Event()
        self.addCleanup(release.set)
        def collect():
            threads.append(threading.get_ident())
            release.wait(3)
            return d.normalize(sample())
        with patch.object(d,'collect',side_effect=collect) as collector:
            root,ui,mocks,errors,tmp = self.make_ui()
            root.update()
            view = ui['diagnostics_view']
            collector.assert_not_called()
            selected_before = {k:v.get() for k,v in ui['task_vars'].items()}
            root.focus_force()
            root.update()
            for number in range(1,5):
                root.event_generate(f'<Alt-Key-{number}>')
                root.update()
                self.assertEqual(ui['notebook'].index(ui['notebook'].select()),number-1)
            root.event_generate('<Alt-Key-5>')
            self.pump_until(root,lambda:view.busy)
            self.assertEqual(ui['notebook'].select(),str(view.frame))
            self.assertTrue(view.refresh_button.instate(['disabled']))
            self.assertTrue(view.export_button.instate(['disabled']))
            self.assertIn('Collecting',view.message.get())
            view.refresh()
            release.set()
            self.pump_until(root,lambda:not view.busy)
            collector.assert_called_once()
            self.assertTrue(all(t != main_thread for t in threads))
            self.assertEqual({view.tree.item(i,'text') for i in view.tree.get_children()},set(d.GROUPS))
            self.assertIn('Last collected',view.message.get())
            for theme in app.THEME_CYCLE:
                app.apply_theme(root.style,theme,root,persist=False)
                for size in ('1040x850','760x660'):
                    root.geometry(size)
                    root.update()
                    controls=(view.refresh_button,view.export_button,view.text)
                    if view.footer.winfo_ismapped():
                        controls+= (view.footer,)
                    self.assertTrue(view.text.winfo_ismapped())
                    self.assertGreater(view.text.winfo_height(),40)
                    for control in controls:
                        self.assertLessEqual(control.winfo_rootx()+control.winfo_width(),root.winfo_rootx()+root.winfo_width())
                        self.assertLessEqual(control.winfo_rooty()+control.winfo_height(),root.winfo_rooty()+root.winfo_height())
            view.group.set('Storage')
            view.render()
            self.assertEqual(len(view.tree.get_children()),1)
            identity = next(k for k,f in view.items.items() if f.label=='C:')
            view.tree.selection_set(identity)
            view.show_selected()
            self.assertIn('capacity warning',view.text.get('1.0','end'))
            self.assertIn('Source:',view.text.get('1.0','end'))
            path = Path(tmp)/'diagnostics.txt'
            with patch.object(diagnostics_view.filedialog,'asksaveasfilename',return_value=str(path)):
                view.export()
            # Export is the complete snapshot, regardless of the current filter.
            self.assertIn('WINDOWS',path.read_text(encoding='utf-8'))
            self.assertIn('exported locally',view.message.get())
            with patch.object(diagnostics_view.filedialog,'asksaveasfilename',return_value=str(path)), \
                 patch.object(d,'export_report',side_effect=PermissionError('Access denied')):
                view.export()
            self.assertIn('Could not export',view.message.get())
            view.refresh()
            self.pump_until(root,lambda:not view.busy)
            self.assertEqual(collector.call_count,2)
            ui['notebook'].select(0)
            root.update()
            ui['notebook'].select(view.frame)
            root.update()
            self.assertEqual(collector.call_count,2)  # No polling/recollection on return.
            self.assertEqual({k:v.get() for k,v in ui['task_vars'].items()},selected_before)
            self.assertEqual(ui['history_view'].records,[])
            for mock in mocks[3:]:
                mock.assert_not_called()
            self.assertFalse(errors)

    def test_unavailable_and_collector_failure_restore_controls(self):
        root,ui,_,errors,_ = self.make_ui()
        view = ui['diagnostics_view']
        with patch.object(d,'collect',side_effect=RuntimeError('provider failed')):
            view.refresh()
            self.pump_until(root,lambda:not view.busy)
        self.assertFalse(view.refresh_button.instate(['disabled']))
        self.assertTrue(all(f.state=='unavailable' for f in view.snapshot.findings))
        identity = next(iter(view.items))
        view.tree.selection_set(identity)
        view.show_selected()
        self.assertIn('collection unavailable',view.text.get('1.0','end'))
        self.assertFalse(errors)

    def test_close_during_collection_drops_worker_callbacks(self):
        root = app.ttkb.Window(themename='superhero')
        callbacks = queue.Queue()
        book = app.ttk.Notebook(root)
        book.pack()
        view = diagnostics_view.DiagnosticsView(book,root,callbacks.put)
        started, release, finished = threading.Event(),threading.Event(),threading.Event()
        def collect():
            started.set()
            release.wait(3)
            finished.set()
            return d.normalize(sample())
        try:
            with patch.object(d,'collect',side_effect=collect):
                view.refresh()
                self.assertTrue(started.wait(1))
                root.update()
                view.close()
                root.destroy()
                release.set()
                self.assertTrue(finished.wait(1))
                self.assertTrue(callbacks.empty())
        finally:
            release.set()
            app.ttkb.Style.instance = None


if __name__ == '__main__':
    unittest.main()
