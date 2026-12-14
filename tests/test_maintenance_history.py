"""Persistent history, recovery and local export regressions (no maintenance)."""
import copy
import csv
import json
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_goblin as app
import maintenance_history as history
from tk_test_case import TkTestCase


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
        self.assertEqual(history.outcome(record),'partial')
        self.assertEqual(history.filtered([record],selection='Successful'),[])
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

    def test_separate_processes_share_the_per_user_store(self):
        # Exercises the OS lock, rather than just the module's thread lock.
        source = str(Path(history.__file__).parent)
        code = (
            'import sys; sys.path.insert(0, sys.argv[1]); '
            'from maintenance_history import HistoryStore, SessionRecorder; '
            'r = SessionRecorder(HistoryStore(root=sys.argv[2]), ["Check Disk"]); '
            'r.begin_task("Check Disk"); r.finish(interrupted=True)'
        )
        processes = [subprocess.Popen([sys.executable, '-c', code, source, self.temp.name],
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(3)]
        try:
            for process in processes:
                stdout, stderr = process.communicate(timeout=15)
                self.assertEqual(process.returncode,0,stderr.decode(errors='replace'))
            self.assertEqual(len(self.store.list()),3)
            self.assertTrue(all(r['status']=='interrupted' for r in self.store.list()))
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                    process.communicate()

    def test_recovery_resumes_if_process_stops_after_quarantining_primary(self):
        recorder = self.completed()
        path = self.store.path / (recorder.record['id']+'.json')
        path.replace(path.with_suffix('.corrupt'))
        self.assertTrue(path.with_suffix('.bak').exists())
        records = self.store.list()
        self.assertEqual([r['id'] for r in records],[recorder.record['id']])
        self.assertTrue(path.exists())
        self.assertIn('Recovered',self.store.warnings[0])

    def test_recovery_atomic_failure_is_retryable_without_hiding_valid_records(self):
        good, damaged = self.completed(), self.completed()
        path = self.store.path / (damaged.record['id']+'.json')
        path.write_text('{broken',encoding='utf-8')
        atomic = self.store._atomic
        def fail_restore(target, data):
            if target == path:
                raise OSError('Interrupted recovery write')
            return atomic(target,data)
        with patch.object(self.store,'_atomic',side_effect=fail_restore):
            self.assertEqual([r['id'] for r in self.store.list()],[good.record['id']])
            self.assertTrue(self.store.warnings)
        self.assertEqual(len(self.store.list()),2)

    def test_bad_schema_encoding_depth_and_size_are_isolated(self):
        import uuid
        good = self.completed()
        mutations = [
            {'ended_at':'not a date'}, {'ended_at':'2026-12-03T10:00:00'},
            {'checkpoint_at':[]}, {'owner_pid':-1}, {'owner_created':float('nan')},
            {'tasks':[],'selected_tasks':[]}, {'duration_seconds':True},
        ]
        for mutation in mutations:
            bad = copy.deepcopy(good.record)
            bad.update(mutation, id=str(uuid.uuid4()))
            (self.store.path / (bad['id']+'.json')).write_text(json.dumps(bad),encoding='utf-8')
        for content in (b'\xff', b'['*2000+b'0'+b']'*2000, b'x'*(history.MAX_RECORD_BYTES+1)):
            (self.store.path / (str(uuid.uuid4())+'.json')).write_bytes(content)
        self.assertEqual([r['id'] for r in self.store.list()],[good.record['id']])
        self.assertEqual(len(self.store.warnings),len(mutations)+3)

    def test_permission_denied_record_does_not_hide_readable_records(self):
        good, unavailable = self.completed(), self.completed()
        path = self.store.path / (unavailable.record['id']+'.json')
        load = self.store._load
        def denied(target, identity):
            if target == path:
                raise PermissionError('Access denied')
            return load(target,identity)
        before = path.read_bytes()
        with patch.object(self.store,'_load',side_effect=denied):
            self.assertEqual([r['id'] for r in self.store.list()],[good.record['id']])
            self.assertIn('Access denied',self.store.warnings[0])
        self.assertEqual(path.read_bytes(),before)

    def test_future_primary_and_backup_cannot_be_overwritten_by_checkpoint(self):
        recorder = self.completed()
        path = self.store.path / (recorder.record['id']+'.json')
        future = dict(recorder.record,version=99)
        for target in (path,path.with_suffix('.bak')):
            target.write_text(json.dumps(future),encoding='utf-8')
        before = path.read_bytes()
        with self.assertRaises(ValueError):
            self.store.save(recorder.record)
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(path.with_suffix('.bak').read_bytes(),before)
        self.assertEqual(self.store.list(),[])

    def test_chronological_order_and_retention_use_instants_not_timestamp_strings(self):
        one, two = self.completed(), self.completed()
        one.record['started_at'] = '2026-12-03T12:00:00+02:00'
        two.record['started_at'] = '2026-12-03T10:30:00+00:00'
        self.store.save(one.record)
        self.store.save(two.record)
        self.assertEqual(self.store.list()[0]['id'],two.record['id'])
        retained = history.HistoryStore(root=self.temp.name,retention=1).list()
        self.assertEqual([r['id'] for r in retained],[two.record['id']])

    def test_retention_preserves_active_sessions_and_bounds_recovery_copies(self):
        import uuid
        store = history.HistoryStore(root=self.temp.name,retention=1)
        running = self.recorder(store)
        self.completed(store)
        last = self.completed(store)
        for _ in range(3):
            (store.path / (str(uuid.uuid4())+'.corrupt')).write_text('{bad',encoding='utf-8')
        self.assertEqual({r['id'] for r in store.list()},{running.record['id'],last.record['id']})
        self.assertEqual(len(list(store.path.glob('*.corrupt'))),1)

    def test_exports_include_timestamps_and_survive_failed_replacement(self):
        recorder = self.completed()
        record = recorder.record
        text_path, csv_path = Path(self.temp.name)/'session.txt', Path(self.temp.name)/'history.csv'
        history.export_text(record,text_path)
        history.export_csv([record],csv_path)
        self.assertIn(record['tasks'][0]['started_at'],text_path.read_text(encoding='utf-8'))
        with csv_path.open(encoding='utf-8-sig',newline='') as handle:
            row = next(csv.DictReader(handle))
        self.assertEqual(row['ended_utc'],record['ended_at'])
        self.assertEqual(row['task_started_utc'],record['tasks'][0]['started_at'])
        self.assertEqual(row['task_ended_utc'],record['tasks'][0]['ended_at'])
        for exporter, path, value in ((history.export_text,text_path,record),(history.export_csv,csv_path,[record])):
            before = path.read_bytes()
            with patch.object(history.os,'replace',side_effect=PermissionError('Access denied')):
                with self.assertRaises(OSError):
                    exporter(value,path)
            self.assertEqual(path.read_bytes(),before)
        self.assertFalse(list(Path(self.temp.name).glob('.goblin-export-*')))

    def test_deletion_removes_recovery_copies_before_primary(self):
        recorder = self.completed()
        path = self.store.path / (recorder.record['id']+'.json')
        path.with_suffix('.corrupt').write_text('{broken',encoding='utf-8')
        unlink = Path.unlink
        def interrupted(target, *args, **kwargs):
            if target == path:
                raise OSError('Process stopped before deleting primary')
            return unlink(target,*args,**kwargs)
        with patch.object(Path,'unlink',interrupted):
            with self.assertRaises(OSError):
                self.store.delete(recorder.record['id'])
        self.assertTrue(path.exists())
        self.assertFalse(path.with_suffix('.bak').exists())
        self.assertFalse(path.with_suffix('.corrupt').exists())


class HistoryInterfaceTests(TkTestCase):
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
                self.assertIn('No recorded maintenance',ui['last_session_var'].get())
                identity = view.records[0]['id']
                root.focus_force()
                ui['run_button'].focus_set()
                view.open_record(identity,simulation=True)
                root.update()
                self.assertEqual(root.focus_get(),view.tree)
                self.assertEqual(view.tree.focus(),identity)
                view.refresh()
                self.assertEqual(view.tree.focus(),identity)
                for theme in app.THEME_CYCLE:
                    app.apply_theme(root.style,theme,root,persist=False)
                    root.geometry('760x660')
                    root.update()
                    button = view.export_button
                    self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),root.winfo_rooty()+root.winfo_height())
                    self.assertTrue(view.text.winfo_ismapped())
                    self.assertGreater(view.text.winfo_height(),40)
                self.assertIn('SIMULATION',view.text.get('1.0','end'))
                self.assertIn('SFC Scan',view.text.get('1.0','end'))
                self.assertNotIn('Started (UTC):',view.text.get('1.0','end'))
                view.report_view.set('Full report')
                view.show_selected()
                self.assertEqual(view.text.get('1.0','end-1c'),history.report(view.selected()))
                view.report_view.set('Results')
                view.show_selected()
                view.query.set('nonexistent')
                self.assertEqual(view.visible,[])
                self.assertEqual(str(view.csv_button['state']),'disabled')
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
                with patch.object(history_view.filedialog,'asksaveasfilename',return_value=str(report)), \
                     patch.object(history,'export_text',side_effect=PermissionError('Access denied')):
                    view.export_text()
                self.assertIn('Could not export report',view.message.get())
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

    def test_dashboard_attention_unavailable_states_and_confirmed_clear(self):
        import history_view
        root = app.ttkb.Window(themename='superhero')
        errors = []
        root.report_callback_exception = lambda *args: errors.append(args)
        try:
            with TemporaryDirectory() as temporary, patch.object(history,'ROOT',Path(temporary)), \
                 patch.object(app,'TEST_MODE',True), patch.object(app.updater,'check_async'):
                app.create_gui(root)
                ui = root.maintenance_ui
                view = ui['history_view']
                real = history.SessionRecorder(view.store(False),['Check Disk','SFC Scan'])
                real.begin_task('Check Disk')
                real.complete_task('Check Disk',app.TaskResult('failed','Windows could not open the drive.',5,stderr='Access denied'),2)
                real.begin_task('SFC Scan')
                real.complete_task('SFC Scan',app.TaskResult('indeterminate','Output did not confirm a result.'),3)
                real.finish()
                simulation = history.SessionRecorder(view.store(True),['Simulated task'])
                simulation.finish(stopped=True)
                view.refresh()
                self.assertIn('failed',ui['last_session_var'].get())
                self.assertEqual(history.aggregate(view.records)['sessions'],1)
                self.assertEqual(history.aggregate(view.records)['tasks_executed'],0)
                view.open_record(real.record['id'])
                self.assertEqual(history.aggregate(view.records)['needs_review'],1)
                text = view.text.get('1.0','end')
                self.assertIn('Review its output',text)
                self.assertIn('Do not assume a repair succeeded',text)
                self.assertIn('Access denied',text)
                self.assertTrue(view.text.tag_ranges('attention'))
                for theme in app.THEME_CYCLE:
                    app.apply_theme(root.style,theme,root,persist=False)
                    root.update()
                    self.assertTrue(view.text.tag_cget('attention','foreground'))
                with patch.object(view.store(),'list',side_effect=PermissionError('Access denied')):
                    view.refresh()
                self.assertIn('History unavailable',view.message.get())
                self.assertEqual(str(view.export_button['state']),'disabled')
                view.refresh()
                with patch.object(history_view.messagebox,'askyesno',return_value=False) as confirm:
                    view.clear()
                self.assertEqual(confirm.call_args.kwargs['default'],history_view.messagebox.NO)
                self.assertEqual(len(view.store().list()),1)
                with patch.object(history_view.messagebox,'askyesno',return_value=True):
                    view.clear()
                self.assertEqual(view.store().list(),[])
                self.assertEqual(len(view.store(True).list()),1)
                self.assertIn('No recorded maintenance',ui['last_session_var'].get())
                # Unavailable history must not be presented as an empty maintenance log.
                import uuid
                (view.store().path / (str(uuid.uuid4())+'.json')).write_text('{broken',encoding='utf-8')
                view.refresh()
                self.assertIn('Unavailable record',view.message.get())
                self.assertIn('history unavailable',ui['last_session_var'].get())
                self.assertFalse(errors)
        finally:
            root.destroy()
            app.ttkb.Style.instance = None


if __name__ == '__main__':
    unittest.main()
