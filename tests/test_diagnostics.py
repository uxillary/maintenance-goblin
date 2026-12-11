"""Read-only collection contracts and unavailable states; no real Windows queries."""
import base64
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import diagnostics as d


def sample():
    return {key: d.QueryResult(value) for key, value in {
        'os': [{'Caption':'Windows 11 Pro','Version':'10.0.26100','DisplayVersion':'24H2','BuildNumber':'26100','UBR':321,
                'OSArchitecture':'64-bit','UptimeSeconds':90061}],
        'cpu': [{'Name':'Example CPU','NumberOfCores':8,'NumberOfLogicalProcessors':16}],
        'memory': [{'Capacity':8*1024**3},{'Capacity':8*1024**3}],
        'gpu': [{'Name':'Adapter one','DriverVersion':'1.2'},{'Name':'Adapter two'}],
        'volumes': [{'DeviceID':'C:','VolumeName':'Windows','DriveType':3,'Size':100*1024**3,'FreeSpace':5*1024**3,'FileSystem':'NTFS'},
                    {'DeviceID':'D:','VolumeName':'Data','DriveType':3,'Size':200*1024**3,'FreeSpace':100*1024**3,'FileSystem':'ReFS'}],
        'disks': [{'DeviceId':'0','FriendlyName':'Example NVMe','MediaType':4,'BusType':17,'Size':300*1024**3,'HealthStatus':0,'OperationalStatus':[2]},
                  {'DeviceId':'1','FriendlyName':'Example HDD','MediaType':3,'BusType':11,'HealthStatus':1,'OperationalStatus':[2,5]}],
        'restart': [{'Name':n,'Pending':False} for n in ('Component servicing','Windows Update','Pending file renames')],
        'defender': [{'AMRunningMode':'Normal','AMServiceEnabled':True,'AntivirusEnabled':True,'RealTimeProtectionEnabled':True,'SignatureUpdated':'2026-12-01T12:00:00Z'}],
        'antivirus': [{'displayName':'Registered AV'}],
        'firewall': [{'Name':'Domain','Enabled':1},{'Name':'Private','Enabled':0},{'Name':'Public','Enabled':2}],
        'updates': [{'LastSearch':'2026-12-01T00:00:00Z','LastInstall':None}],
    }.items()}


def finding(snapshot, label):
    return next(f for f in snapshot.findings if f.label == label)


class DiagnosticsTests(unittest.TestCase):
    def test_system_hardware_and_multiple_fixed_drives(self):
        snapshot = d.normalize(sample())
        self.assertEqual(finding(snapshot,'Windows edition').value,'Windows 11 Pro')
        self.assertEqual(finding(snapshot,'Windows build').value,'26100.321')
        self.assertEqual(finding(snapshot,'System uptime').value,'1d 1h 1m')
        self.assertEqual(finding(snapshot,'Installed memory').value,'16.0 GiB')
        self.assertIn('Driver:',finding(snapshot,'Graphics adapter 1').detail)
        self.assertEqual(finding(snapshot,'Graphics adapter 2').value,'Adapter two')
        c, data = finding(snapshot,'C:'), finding(snapshot,'D:')
        self.assertEqual(c.state,'attention')
        self.assertIn('95.0 GiB used',c.value)
        self.assertIn('5.0%',c.detail)
        self.assertIn('not evidence of disk failure',c.detail)
        self.assertIn('NTFS',c.detail)
        self.assertIn('Windows',c.detail)
        self.assertEqual(data.state,'reported')
        self.assertIn('100.0 GiB free',data.value)
        self.assertIn('ReFS',data.detail)

    def test_missing_permissions_are_not_healthy(self):
        results = {name:d.QueryResult(error='Permission denied') for name in d.QUERIES}
        snapshot = d.normalize(results)
        self.assertTrue(snapshot.findings)
        self.assertTrue(all(f.state == 'unavailable' for f in snapshot.findings))
        self.assertIn('Permission denied',finding(snapshot,'Physical disk status').detail)
        self.assertIn('Permission denied',finding(snapshot,'Microsoft Defender').detail)
        self.assertNotIn('Healthy', d.report(snapshot))

    def test_empty_and_missing_fields_remain_unavailable_or_unknown(self):
        snapshot = d.normalize({name:d.QueryResult([{}]) for name in d.QUERIES})
        self.assertEqual(finding(snapshot,'Windows edition').state,'unavailable')
        self.assertEqual(finding(snapshot,'Installed memory').state,'unavailable')
        self.assertEqual(finding(snapshot,'Pending restart').state,'unknown')
        self.assertEqual(finding(snapshot,'Disk ? status').state,'unknown')
        self.assertEqual(finding(snapshot,'Last successful update search (UTC)').state,'unknown')

    def test_storage_status_does_not_infer_smart_or_volume_mapping(self):
        snapshot = d.normalize(sample())
        disk = finding(snapshot,'Physical disk 0 · Example NVMe')
        self.assertIn('SSD · NVMe',disk.value)
        status = finding(snapshot,'Disk 0 status')
        self.assertEqual(status.state,'reported')
        self.assertIn('Windows-reported',status.value)
        self.assertIn('SMART',status.detail)
        self.assertIn('does not establish a healthy drive',status.detail)
        self.assertIn('no volume-to-disk mapping',finding(snapshot,'C:').detail)
        self.assertEqual(finding(snapshot,'Disk 1 status').state,'attention')
        self.assertIn('Predictive failure',finding(snapshot,'Disk 1 status').value)

    def test_unknown_health_media_and_operational_status_stay_unknown(self):
        for health, ops in [(5,[2]), (None,None), (0,[999]), (0,[0]), (99,[2])]:
            results = sample()
            results['disks'] = d.QueryResult([{'DeviceId':'x','MediaType':0,'BusType':0,'HealthStatus':health,'OperationalStatus':ops}])
            snapshot = d.normalize(results)
            self.assertEqual(finding(snapshot,'Physical disk x · Name unavailable').state,'unknown')
            self.assertEqual(finding(snapshot,'Disk x status').state,'unknown')

    def test_inaccessible_volume_and_invalid_capacity_never_show_zero_usage(self):
        for free, size in [(None,None), (500,100), (None,100), (0,0), (-1,100), ('NaN',100)]:
            results = sample()
            results['volumes'] = d.QueryResult([{'DriveType':3,'DeviceID':'E:','FreeSpace':free,'Size':size}])
            row = finding(d.normalize(results),'E:')
            self.assertEqual(row.state,'unavailable')
            self.assertIn('locked or inaccessible',row.detail)
        results['volumes'] = d.QueryResult([{'DriveType':3,'DeviceID':'E:','FreeSpace':0,'Size':100}])
        self.assertEqual(finding(d.normalize(results),'E:').state,'attention')

    def test_restart_indicators_partial_and_detected(self):
        results = sample()
        self.assertEqual(finding(d.normalize(results),'Pending restart').value,'No checked indicators found')
        results['restart'] = d.QueryResult([{'Name':'Component servicing','Pending':True},{'Name':'Windows Update','Pending':None}])
        row = finding(d.normalize(results),'Pending restart')
        self.assertEqual(row.state,'attention')
        self.assertIn('Component servicing',row.value)
        self.assertIn('could not be read',row.detail)
        results['restart'] = d.QueryResult([{'Name':'Pending file renames','Pending':False}])
        self.assertEqual(finding(d.normalize(results),'Pending restart').state,'unknown')

    def test_security_and_update_uncertainty(self):
        results = sample()
        results['defender'] = d.QueryResult([{'AMRunningMode':'Passive','AntivirusEnabled':False}])
        snapshot = d.normalize(results)
        self.assertEqual(finding(snapshot,'Defender antivirus').state,'unknown')
        self.assertEqual(finding(snapshot,'Registered antivirus').state,'unknown')
        self.assertEqual(finding(snapshot,'Firewall · Private').state,'attention')
        self.assertEqual(finding(snapshot,'Firewall · Public').state,'unknown')
        self.assertIn('may not be the active',finding(snapshot,'Firewall · Private').detail)
        self.assertEqual(finding(snapshot,'Last successful update installation (UTC)').state,'unknown')
        self.assertIn('do not establish',finding(snapshot,'Last successful update search (UTC)').detail)
        results['defender'] = d.QueryResult([{'AMRunningMode':'Normal','AntivirusEnabled':False}])
        self.assertEqual(finding(d.normalize(results),'Defender antivirus').state,'attention')

    def test_process_contract_and_json_unicode(self):
        payload = {'data':[{'Name':'Example — unité'}],'error':None}
        with patch.object(d.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout=json.dumps(payload))) as run:
            result = d.query('cpu')
        self.assertEqual(result.data[0]['Name'],'Example — unité')
        args, kwargs = run.call_args
        self.assertEqual(kwargs['timeout'],8)
        self.assertFalse(kwargs.get('shell',False))
        self.assertIn('-NonInteractive',args[0])
        self.assertIn('-NoProfile',args[0])
        script = base64.b64decode(args[0][-1]).decode('utf-16le')
        self.assertIn('Win32_Processor',script)
        self.assertNotIn('SCRIPT',script)

    def test_process_timeout_permission_failure_malformed_and_nonzero(self):
        failures = [(subprocess.TimeoutExpired('query',8),'timed out'), (PermissionError(),'Permission denied'),
                    (FileNotFoundError('PowerShell missing'),'unavailable')]
        for error, expected in failures:
            with patch.object(d.subprocess,'run',side_effect=error):
                self.assertIn(expected,d.query('cpu').error)
        for code, stdout in [(0,'not JSON'),(0,'[]'),(0,'{}'),(1,'{"data": [{"HealthStatus":0}]}')]:
            with patch.object(d.subprocess,'run',return_value=SimpleNamespace(returncode=code,stdout=stdout)):
                result = d.query('disks')
            self.assertTrue(result.error)
            self.assertIsNone(result.data)
        with patch.object(d.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='{"data":null,"error":"Permission denied"}')):
            self.assertIn('Permission denied',d.query('cpu').error)

    def test_non_windows_is_unavailable(self):
        with patch.object(d.os,'name','posix'), patch.object(d.subprocess,'run') as run:
            self.assertIn('platform',d.query('cpu').error)
        run.assert_not_called()

    def test_collection_isolates_failures_and_bounds_parallelism(self):
        lock = threading.Lock()
        active = peak = 0
        called = []
        def runner(name):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak,active)
                called.append(name)
            time.sleep(.01)
            with lock:
                active -= 1
            if name == 'disks':
                raise PermissionError('Access denied')
            return sample()[name]
        snapshot = d.collect(runner)
        self.assertEqual(set(called),set(d.QUERIES))
        self.assertLessEqual(peak,3)
        self.assertGreater(peak,1)
        self.assertEqual(finding(snapshot,'Physical disk status').state,'unavailable')
        self.assertEqual(finding(snapshot,'Windows edition').state,'reported')
        self.assertLessEqual(snapshot.started_at,snapshot.collected_at)

    def test_local_report_export_contains_context_and_unavailability(self):
        results = sample()
        results['disks'] = d.QueryResult(error='Query timed out after 8 seconds.')
        snapshot = d.normalize(results,'2026-12-02T01:00:00+00:00','2026-12-02T01:00:04+00:00')
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'diagnostics.txt'
            d.export_report(snapshot,path)
            exported = path.read_text(encoding='utf-8')
            self.assertEqual(exported,d.report(snapshot))
            for group in d.GROUPS:
                self.assertIn(group.upper(),exported)
            self.assertIn(snapshot.collected_at,exported)
            self.assertIn('Attention required',exported)
            self.assertIn('timed out',exported)
            self.assertIn('not maintenance recommendations',exported)
            self.assertIn('successful queries do not establish',exported)
            with patch('report_export.os.replace',side_effect=PermissionError('Access denied')):
                with self.assertRaises(PermissionError):
                    d.export_report(d.normalize({}),path)
            self.assertEqual(path.read_text(encoding='utf-8'),exported)
            self.assertEqual(list(Path(tmp).iterdir()),[path])


if __name__ == '__main__':
    unittest.main()
