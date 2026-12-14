"""M05A defect regressions. No real maintenance, UAC or utility launches."""
import copy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import config_manager as config
import maintenance_goblin as app
import windows_paths
import autostart
import dashboard_lock


class ConfigurationAcceptanceTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name)
        p = patch.object(config,'CONFIG_DIR',str(self.path))
        p.start()
        self.addCleanup(p.stop)

    def test_corrupt_unreadable_and_oversized_settings_cannot_break_startup(self):
        path = self.path/'settings.json'
        for content in (b'[]',b'null',b'{broken',b'\xff',b'['*2000+b'0'+b']'*2000,b'x'*(config.MAX_CONFIG_BYTES+1)):
            path.write_bytes(content)
            self.assertEqual(config.load_json('settings.json',{'autostart':False}),{'autostart':False})
            self.assertEqual(path.read_bytes(),content)
            self.assertIn('using defaults',config.LOAD_ERRORS['settings.json'])
        with patch('builtins.open',side_effect=PermissionError('Access denied')):
            self.assertEqual(config.load_json('settings.json',{}),{})

    def test_settings_schema_and_achievement_types(self):
        (self.path/'settings.json').write_text(json.dumps({'theme':'invalid','autostart':'yes','companion':True,'activity_motion':False}))
        self.assertEqual(config.load_json('settings.json',{'autostart':False}),{'autostart':False,'companion':True,'activity_motion':False})
        (self.path/'achievements.json').write_text(json.dumps({'counts':[],'unlocked':42,'total_runs':'bad','sound':'bad'}))
        data = config.load_json('achievements.json',app.achievements.DEFAULT_DATA)
        self.assertEqual(data['counts'],{})
        self.assertEqual(data['unlocked'],[])
        self.assertEqual(data['total_runs'],0)
        before = copy.deepcopy(app.achievements.DEFAULT_DATA)
        data['counts']['anything'] = 1
        self.assertEqual(app.achievements.DEFAULT_DATA,before)

    def test_atomic_settings_persistence_and_failed_write(self):
        config.save_json('settings.json',{'theme':'darkly'})
        before = (self.path/'settings.json').read_bytes()
        self.assertEqual(config.load_json('settings.json',{})['theme'],'darkly')
        with patch.object(config.os,'replace',side_effect=PermissionError('Access denied')):
            with self.assertRaises(OSError):
                config.save_json('settings.json',{'theme':'flatly'})
        self.assertEqual((self.path/'settings.json').read_bytes(),before)
        self.assertEqual(list(self.path.glob('.config-*')),[])

    def test_settings_write_error_is_visible_without_callback_crash(self):
        status = MagicMock()
        with patch.object(app,'save_json',side_effect=PermissionError('Access denied')):
            app.persist_settings(SimpleNamespace(settings_status=status))
        self.assertIn('could not be saved',status.set.call_args.args[0])


class SecurityAcceptanceTests(unittest.TestCase):
    def test_windows_directory_comes_from_api_not_environment(self):
        def directory(buffer, size):
            buffer.value = r'C:\Windows\System32'
            return len(buffer.value)
        kernel = SimpleNamespace(GetSystemDirectoryW=directory)
        with patch.object(windows_paths.ctypes,'windll',SimpleNamespace(kernel32=kernel)), \
             patch.dict(windows_paths.os.environ,{'SystemRoot':r'C:\attacker','PATH':r'C:\attacker'}):
            self.assertEqual(windows_paths.system_directory(),Path(r'C:\Windows\System32'))
        kernel.GetSystemDirectoryW = lambda *_args:0
        with patch.object(windows_paths.ctypes,'windll',SimpleNamespace(kernel32=kernel)):
            with self.assertRaises(OSError):
                windows_paths.system_directory()

    def test_all_maintenance_executables_ignore_path_and_unknown_commands_fail(self):
        with patch.object(app,'system_directory',return_value=Path(r'C:\Windows\System32')), patch.object(app,'system_drive',return_value='D:'):
            for task in app.TASKS:
                if task.command:
                    args = app.command_args(task)
                    self.assertEqual(Path(args[0]).parent,Path(r'C:\Windows\System32'))
                    self.assertTrue(args[0].endswith('.exe'))
            with self.assertRaises(ValueError):
                app.command_args(app.Task('Untrusted',command='cmd /c anything'))

    def test_sign_in_permission_failure_is_not_reported_as_disabled(self):
        with patch.object(autostart.winreg,'OpenKey',side_effect=PermissionError('Access denied')):
            with self.assertRaises(PermissionError):
                autostart.disable_autostart()

    def test_startup_migration_permission_failure_still_opens_dashboard(self):
        with patch.object(sys,'argv',['maintenance_goblin.py']), patch.object(app.autostart,'is_enabled',return_value=True), \
             patch.object(app,'DashboardLock'), \
             patch.object(app.autostart,'enable_autostart',side_effect=PermissionError('Access denied')), \
             patch.object(app,'show_splash'), patch.object(app,'create_gui') as create, \
             patch.object(app,'GoblinWindow'),patch.object(app.os,'makedirs'):
            app.main()
        create.assert_called_once()

    def test_log_export_permission_failure_is_reported(self):
        widget = MagicMock()
        widget.get.return_value = 'example command output'
        with patch.object(app.filedialog,'asksaveasfilename',return_value='report.txt'), \
             patch.object(app,'local_export',side_effect=PermissionError('Access denied')), patch.object(app,'log_message') as log:
            app.export_report(widget)
        self.assertIn('Could not export',log.call_args.args[1])

    def test_unwritable_appdata_still_opens_dashboard(self):
        with patch.object(sys,'argv',['maintenance_goblin.py','--test']),patch.object(app,'DashboardLock'), \
             patch.object(app,'create_gui') as create,patch.object(app,'GoblinWindow'), \
             patch.object(app.os,'makedirs',side_effect=PermissionError('Access denied')):
            app.main()
        create.assert_called_once()

    def test_task_log_write_failure_does_not_replace_command_result(self):
        task = next(t for t in app.TASKS if t.label=='SFC Scan')
        with patch.object(app,'TEST_MODE',False),patch.object(app,'stream_command',return_value=(0,'Windows Resource Protection did not find any integrity violations.','')), \
             patch.object(app.os,'makedirs',side_effect=PermissionError('Access denied')),patch.object(app.achievements,'record',return_value=[]):
            result = app.run_task(task,{'log':MagicMock()})
        self.assertEqual(result.status,'successful')
        self.assertEqual(result.returncode,0)

    def test_packaging_does_not_delete_directories_or_use_upx(self):
        build = (Path(__file__).resolve().parents[1]/'build.bat').read_text()
        self.assertIn('--noupx',build)
        self.assertNotIn('rmdir ',build.lower())

    def test_cleanup_rejects_windows_system_directories_without_enumeration(self):
        with patch.dict(app.os.environ,{'TEMP':r'C:\Windows\System32','SystemRoot':r'C:\Windows'}), \
             patch.object(app,'TEST_MODE',False), patch.object(app.os,'scandir') as scan:
            self.assertEqual(app.clear_temp(MagicMock()).status,'skipped')
        scan.assert_not_called()


class DashboardExclusionTests(unittest.TestCase):
    def libraries(self, result=0):
        kernel,advapi = MagicMock(),MagicMock()
        def username(buffer, _length):
            buffer.value = 'acceptance-user'
            return 1
        advapi.GetUserNameW.side_effect = username
        kernel.CreateMutexW.return_value = 42
        kernel.WaitForSingleObject.return_value = result
        return SimpleNamespace(kernel32=kernel,advapi32=advapi)

    def test_mutex_released_once_and_abandoned_owner_recovered(self):
        for result in (0,0x80):
            libraries = self.libraries(result)
            with patch.object(dashboard_lock.ctypes,'windll',libraries):
                lock = dashboard_lock.DashboardLock()
                lock.close()
                lock.close()
            libraries.kernel32.ReleaseMutex.assert_called_once_with(42)
            libraries.kernel32.CloseHandle.assert_called_once_with(42)

    def test_duplicate_dashboard_does_not_acquire_and_closes_handle(self):
        libraries = self.libraries(258)
        with patch.object(dashboard_lock.ctypes,'windll',libraries):
            with self.assertRaisesRegex(OSError,'already open'):
                dashboard_lock.DashboardLock()
        libraries.kernel32.ReleaseMutex.assert_not_called()
        libraries.kernel32.CloseHandle.assert_called_once_with(42)

    def test_lock_failure_does_not_open_a_second_dashboard(self):
        with patch.object(app,'DashboardLock',side_effect=OSError('Already open')), \
             patch.object(sys,'argv',['maintenance_goblin.py','--test']),patch.object(app,'create_gui') as create, \
             patch.object(app.os,'makedirs'),patch('tkinter.messagebox.showerror') as error:
            app.main()
        create.assert_not_called()
        error.assert_called_once()


if __name__ == '__main__':
    unittest.main()
