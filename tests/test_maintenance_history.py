"""Persistent history, recovery and local export regressions (no maintenance)."""
import copy
import csv
import json
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_goblin as app
import maintenance_history as history


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.store = history.HistoryStore(root=self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def recorder(self, store=None, labels=('Check Disk',)):
        return history.SessionRecorder(store or self.store, labels)

    def completed(self, store=None, message='No problems found.'):
        recorder = self.recorder(store)
        recorder.begin_task('Check Disk')
        recorder.complete_task('Check Disk',app.TaskResult('successful',message,0,'scan output','warning',True,
                                {'deleted_files':2,'skipped_entries':1,'removed_bytes':123}),1.25)
        recorder.finish()
        return recorder

    def test_roundtrip_atomic_checkpoints_do_not_duplicate(self):
        recorder = self.completed()
        recorder.checkpoint()
        record = history.HistoryStore(root=self.temp.name).list()[0]
        self.assertEqual(record['id'],recorder.record['id'])
        self.assertEqual(record['status'],'completed')
        self.assertEqual(record['tasks'][0]['exit_code'],0)
        self.assertEqual(record['tasks'][0]['duration_seconds'],1.25)
        self.assertEqual(record['tasks'][0]['stdout'],'scan output')
        self.assertEqual(record['tasks'][0]['cleanup']['removed_bytes'],123)
        self.assertEqual(len(list(self.store.path.glob('*.json'))),1)

    def test_corrupt_primary_recovers_last_valid_backup(self):
        recorder = self.completed()
        path = self.store.path / (recorder.record['id']+'.json')
        path.write_text('{incomplete',encoding='utf-8')
        records = self.store.list()
        self.assertEqual(len(records),1)
        self.assertTrue(self.store.warnings)
        self.assertTrue(path.with_suffix('.corrupt').exists())
        history.validate(json.loads(path.read_text(encoding='utf-8')))

    def test_unreadable_and_future_records_do_not_hide_good_records(self):
        good = self.completed()
        bad = copy.deepcopy(good.record)
        import uuid
        bad['id'] = str(uuid.uuid4())
        bad['tasks'] = 'invalid'
        (self.store.path / (bad['id']+'.json')).write_text(json.dumps(bad),encoding='utf-8')
        future = copy.deepcopy(good.record)
        future['id'],future['version'] = str(uuid.uuid4()),99
        path = self.store.path / (future['id']+'.json')
        path.write_text(json.dumps(future),encoding='utf-8')
        self.assertEqual(len(self.store.list()),1)
        self.assertEqual(len(self.store.warnings),2)
        self.assertEqual(json.loads(path.read_text())['version'],99)

    def test_dead_owner_recovers_interrupted_and_active_owner_is_preserved(self):
        recorder = self.recorder(labels=('One','Two','Three'))
        recorder.begin_task('One')
        recorder.complete_task('One',app.TaskResult('successful','done',0),2)
        recorder.begin_task('Two')
        self.assertEqual(self.store.list()[0]['status'],'running')
        with patch.object(history,'alive',return_value=False):
            record = self.store.list()[0]
        self.assertEqual(record['status'],'interrupted')
        self.assertIsNone(record['ended_at'])
        self.assertIsNone(record['duration_seconds'])
        self.assertEqual([t['status'] for t in record['tasks']],['successful','indeterminate','skipped'])
        self.assertIsNone(record['tasks'][1]['exit_code'])
        self.assertTrue(history.needs_attention(record))
        self.assertEqual(len(self.store.list()),1)

    def test_interrupted_task_retains_periodic_output_checkpoint(self):
        recorder = self.recorder()
        recorder.begin_task('Check Disk')
        with patch.object(history.time,'monotonic',return_value=recorder.output_checkpoint+6):
            recorder.observe_output('stdout','Partial scan output')
        with patch.object(history,'alive',return_value=False):
            record = self.store.list()[0]
        self.assertEqual(record['status'],'interrupted')
        self.assertEqual(record['tasks'][0]['stdout'],'Partial scan output')
        self.assertIsNone(record['tasks'][0]['exit_code'])

    def test_failed_replace_preserves_previous_record(self):
        recorder = self.completed()
        before = self.store.list()[0]
        changed = copy.deepcopy(before)
        changed['tasks'][0]['message']='new checkpoint'
        with patch.object(history.os,'replace',side_effect=OSError('disk unavailable')):
            with self.assertRaises(OSError):
                self.store.save(changed)
        self.assertEqual(self.store.list()[0],before)
        self.assertFalse(list(self.store.path.glob('.checkpoint-*')))

    def test_simulation_retention_and_deletion_are_isolated(self):
        sim = history.HistoryStore(simulation=True,root=self.temp.name,retention=2)
        self.completed(sim)
        self.completed(sim)
        last = self.completed(sim)
        real = self.completed()
        self.assertEqual(len(sim.list()),2)
        self.assertEqual(len(self.store.list()),1)
        with self.assertRaises(ValueError):
            self.store.save(last.record)
        sim.delete(last.record['id'])
        self.assertEqual(len(sim.list()),1)
        sim.clear()
        self.assertEqual(sim.list(),[])
        self.assertEqual(self.store.list()[0]['id'],real.record['id'])

    def test_running_records_cannot_be_deleted_or_cleared(self):
        recorder = self.recorder()
        with self.assertRaises(ValueError):
            self.store.delete(recorder.record['id'])
        with self.assertRaises(ValueError):
            self.store.clear()
        recorder.finish(interrupted=True)
        self.store.delete(recorder.record['id'])
        self.assertEqual(self.store.list(),[])

    def test_filters_aggregate_reports_and_csv(self):
        recorder = self.completed(message='=unsafe spreadsheet formula')
        record = self.store.list()[0]
        self.assertEqual(history.filtered([record],'check DISK','Needs attention'),[record])
        self.assertEqual(history.filtered([record],'missing'),[])
        self.assertEqual(history.filtered([record],selection='Failed'),[])
        self.assertEqual(history.aggregate([record])['removed_bytes'],123)
        text = history.report(record)
        self.assertIn('ATTENTION',text)
        self.assertIn('scan output',text)
        self.assertIn('not an independent confirmation',text)
        path = Path(self.temp.name)/'export.csv'
        history.export_csv([record],path)
        with path.open(encoding='utf-8-sig',newline='') as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(rows[0]['exit_code'],'0')
        self.assertEqual(rows[0]['removed_bytes'],'123')
        self.assertEqual(rows[0]['message'],"'=unsafe spreadsheet formula")

    def test_partial_session_and_log_retention(self):
        recorder = self.recorder(labels=('One','Two'))
        recorder.begin_task('One')
        recorder.complete_task('One',app.TaskResult('successful','done',stdout='x'*(history.LOG_LIMIT+1)),1)
        recorder.finish(stopped=True)
        record = self.store.list()[0]
        self.assertEqual(record['status'],'partially_completed')
        self.assertEqual(record['tasks'][1]['status'],'skipped')
        self.assertEqual(history.filtered([record],selection='Partially completed'),[record])
        self.assertIn('truncated',history.report(record))
        self.assertEqual(len(record['tasks'][0]['stdout']),history.LOG_LIMIT)

    def test_concurrent_instances_preserve_distinct_sessions(self):
        def work(_):
            return self.completed(history.HistoryStore(root=self.temp.name)).record['id']
        with ThreadPoolExecutor(max_workers=3) as pool:
            identities = list(pool.map(work,range(6)))
        self.assertEqual({r['id'] for r in self.store.list()},set(identities))


class HistoryInterfaceTests(unittest.TestCase):
    def test_history_details_exports_confirmed_deletion_and_simulation(self):
        import time
        import history_view
        root = app.ttkb.Window(themename='superhero')
        temporary = TemporaryDirectory()
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        try:
            with patch.object(history,'ROOT',Path(temporary.name)), patch.object(app,'TEST_MODE',True), \
                 patch.object(app.updater,'check_async'), patch.object(app,'stream_command') as command, \
                 patch.object(app.achievements,'record') as achievement:
                app.create_gui(root)
                ui = root.maintenance_ui
                view = ui['history_view']
                self.assertEqual(view.records,[])
                self.assertIn('No sessions',view.message.get())
                app.run_selected_tasks(ui)
                deadline = time.monotonic()+5
                while ui['session_active'] and time.monotonic()<deadline:
                    root.update()
                    time.sleep(.01)
                self.assertFalse(ui['session_active'])
                self.assertEqual(len(view.records),1)
                self.assertTrue(view.records[0]['simulation'])
                self.assertEqual(history.HistoryStore(False).list(),[])
                identity = view.records[0]['id']
                view.open_record(identity,simulation=True)
                for theme in app.THEME_CYCLE:
                    app.apply_theme(root.style,theme,root,persist=False)
                    root.geometry('760x660')
                    root.update()
                    button = view.export_button
                    self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),root.winfo_rooty()+root.winfo_height())
                self.assertIn('SIMULATION',view.text.get('1.0','end'))
                self.assertIn('SFC Scan',view.text.get('1.0','end'))
                view.query.set('nonexistent')
                self.assertEqual(view.visible,[])
                view.query.set('SFC')
                self.assertEqual(len(view.visible),1)
                view.tree.selection_set(identity)
                view.show_selected()
                report = Path(temporary.name)/'session.txt'
                csv = Path(temporary.name)/'history.csv'
                with patch.object(history_view.filedialog,'asksaveasfilename',side_effect=[str(report),str(csv)]):
                    view.export_text()
                    view.export_csv()
                self.assertIn(identity,report.read_text(encoding='utf-8'))
                self.assertIn('session_id',csv.read_text(encoding='utf-8-sig'))
                with patch.object(history_view.messagebox,'askyesno',return_value=False):
                    view.delete()
                self.assertEqual(len(view.store().list()),1)
                with patch.object(history_view.messagebox,'askyesno',return_value=True):
                    view.delete()
                self.assertEqual(view.store().list(),[])
                self.assertTrue(report.exists())
                command.assert_not_called()
                achievement.assert_not_called()
                self.assertFalse(errors)
        finally:
            root.destroy()
            app.ttkb.Style.instance = None
            temporary.cleanup()


if __name__ == '__main__':
    unittest.main()
