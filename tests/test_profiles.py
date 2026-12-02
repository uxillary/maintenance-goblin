"""Profile data validation, local persistence and safe plan boundaries."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_profiles as profiles
import maintenance_goblin as app


class ProfileTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name)/'config'/'profiles.json'
        self.store = profiles.ProfileStore(self.path)

    def test_builtins_use_existing_tasks_and_repair_order(self):
        self.assertEqual(profiles.TASK_LABELS,tuple(t.label for t in app.TASKS))
        builtins = {p.name:p for p in profiles.BUILTINS}
        self.assertEqual(set(builtins),{'Quick Check','Windows Repair','Storage Maintenance','Full Maintenance','Custom'})
        self.assertTrue(builtins['Quick Check'].diagnostics)
        self.assertEqual(builtins['Quick Check'].tasks,())
        self.assertEqual(builtins['Windows Repair'].tasks,('DISM Health Restore','SFC Scan'))
        self.assertEqual(builtins['Storage Maintenance'].tasks,profiles.TASK_LABELS[2:])
        self.assertEqual(builtins['Full Maintenance'].tasks,profiles.TASK_LABELS)

    def test_local_roundtrip_order_and_explicit_replace(self):
        self.assertEqual(self.store.load(),[])
        self.store.save(' My plan ',['SFC Scan','DISM Health Restore'])
        profile = profiles.ProfileStore(self.path).load()[0]
        self.assertEqual(profile.name,'My plan')
        self.assertEqual(profile.tasks,('DISM Health Restore','SFC Scan'))
        with self.assertRaises(ValueError):
            self.store.save('my PLAN',['Clear Temp'])
        self.store.save('my PLAN',['Clear Temp'],replace=True)
        self.assertEqual(len(self.store.load()),1)
        self.assertEqual(self.store.load()[0].tasks,('Clear Temp',))
        data = json.loads(self.path.read_text(encoding='utf-8'))
        self.assertEqual(set(data['profiles'][0]),{'name','tasks'})

    def test_invalid_saved_profiles_are_rejected_and_preserved(self):
        invalid = ['{broken','[]','null','['*2000+'0'+']'*2000,json.dumps({'version':2,'profiles':[]}),
                   json.dumps({'version':True,'profiles':[]}),json.dumps({'version':1,'profiles':'bad'}),
                   json.dumps({'version':1,'profiles':[None]}),
                   json.dumps({'version':1,'profiles':[{'name':'x','tasks':['sfc /scannow']}]}),
                   json.dumps({'version':1,'profiles':[{'name':'x','tasks':['Clear Temp','Clear Temp']}]}),
                   json.dumps({'version':1,'profiles':[{'name':'x','tasks':[]}]}),
                   json.dumps({'version':1,'profiles':[{'name':'\ud800','tasks':['Clear Temp']}]}),
                   json.dumps({'version':1,'profiles':[{'name':'x','tasks':['Clear Temp']},{'name':'X','tasks':['SFC Scan']}]}),
                   'x'*(profiles.MAX_BYTES+1)]
        self.path.parent.mkdir()
        for content in invalid:
            self.path.write_text(content,encoding='utf-8')
            with self.assertRaises(ValueError):
                self.store.load()
            with self.assertRaises(ValueError):
                self.store.save('new',['Clear Temp'])
            self.assertEqual(self.path.read_text(encoding='utf-8'),content)

    def test_names_tasks_limit_and_permissions(self):
        for name in ('', '  ', 'x'*49, 'bad\nname', '\ud800', 'bad\u202ename', None, 42):
            with self.assertRaises(ValueError):
                self.store.save(name,['Clear Temp'])
        for tasks in ([],['Unknown task'],['Clear Temp','Clear Temp'],'Clear Temp',[None]):
            with self.assertRaises(ValueError):
                self.store.save('name',tasks)
        with patch.object(profiles,'MAX_PROFILES',1):
            self.store.save('one',['Clear Temp'])
            with self.assertRaises(ValueError):
                self.store.save('two',['SFC Scan'])
        with patch.object(profiles.Path,'open',side_effect=PermissionError('Access denied')):
            with self.assertRaises(PermissionError):
                self.store.load()

    def test_atomic_failure_retains_previous_file(self):
        self.store.save('one',['Clear Temp'])
        before = self.path.read_bytes()
        with patch.object(profiles.os,'replace',side_effect=OSError('Write failed')):
            with self.assertRaises(OSError):
                self.store.save('two',['SFC Scan'])
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(list(self.path.parent.glob('.profiles-*')),[])


if __name__ == '__main__':
    unittest.main()
