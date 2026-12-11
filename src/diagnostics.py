"""Bounded, read-only Windows snapshots. No maintenance, network search or scoring.

PowerShell is only a transport for fixed local queries; its exit code is never a
health finding. Normalization and report rendering are independent of Windows/Tk.
"""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
import base64
import json
import os
import subprocess
from report_export import local_export
from windows_paths import system_directory


QUERY_TIMEOUT = 8
GROUPS = ('System', 'Hardware', 'Storage', 'Windows')
STATES = {'reported': 'Reported', 'attention': 'Attention required',
          'unknown': 'Unknown', 'unavailable': 'Unavailable'}
SYMBOLS = {'reported': 'i', 'attention': '!', 'unknown': '?', 'unavailable': '–'}

# Fixed scripts only. CIM timeouts supplement the outer process deadline. Do not
# add update searches, SMART self-tests, filesystem walks or corrective commands.
QUERIES = {
    'os': r"""
$o = Get-CimInstance Win32_OperatingSystem -OperationTimeoutSec 3
$v = $null
try { $v = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' } catch {}
[pscustomobject]@{Caption=$o.Caption; Version=$o.Version; BuildNumber=$o.BuildNumber;
 OSArchitecture=$o.OSArchitecture; DisplayVersion=$v.DisplayVersion; UBR=$v.UBR;
 UptimeSeconds=if ($o.LastBootUpTime) { ((Get-Date).ToUniversalTime()-$o.LastBootUpTime.ToUniversalTime()).TotalSeconds } else { $null }}
""",
    'cpu': 'Get-CimInstance Win32_Processor -OperationTimeoutSec 3 | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors',
    'memory': 'Get-CimInstance Win32_PhysicalMemory -OperationTimeoutSec 3 | Select-Object Capacity',
    'gpu': 'Get-CimInstance Win32_VideoController -OperationTimeoutSec 3 | Select-Object Name,DriverVersion',
    'volumes': "Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' -OperationTimeoutSec 3 | Select-Object DeviceID,VolumeName,Size,FreeSpace,FileSystem,DriveType",
    'disks': r"Get-CimInstance -Namespace root\Microsoft\Windows\Storage -ClassName MSFT_PhysicalDisk -OperationTimeoutSec 3 | Select-Object DeviceId,FriendlyName,MediaType,BusType,Size,HealthStatus,OperationalStatus",
    'restart': r"""
$base = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine','Registry64')
try {
 foreach ($check in @(
  @{Name='Component servicing'; Path='SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\RebootPending'; Values=@()},
  @{Name='Windows Update'; Path='SOFTWARE\Microsoft\Windows\CurrentVersion\WindowsUpdate\Auto Update\RebootRequired'; Values=@()},
  @{Name='Pending file renames'; Path='SYSTEM\CurrentControlSet\Control\Session Manager'; Values=@('PendingFileRenameOperations','PendingFileRenameOperations2')}
 )) {
  $key=$null
  try {
   $key=$base.OpenSubKey($check.Path,$false)
   $pending=$false
   if ($key) {
    if ($check.Values.Count -eq 0) { $pending=$true }
    foreach ($value in $check.Values) {
     if (@($key.GetValue($value) | Where-Object { $_ }).Count -gt 0) { $pending=$true }
    }
   }
   [pscustomobject]@{Name=$check.Name; Pending=$pending; Error=$null}
  } catch { [pscustomobject]@{Name=$check.Name; Pending=$null; Error='Registry indicator inaccessible'} }
  finally { if ($key) { $key.Dispose() } }
 }
} finally { $base.Dispose() }
""",
    'defender': r"""
Get-MpComputerStatus | Select-Object AMRunningMode,AMServiceEnabled,AntivirusEnabled,RealTimeProtectionEnabled,
 @{n='SignatureUpdated';e={if ($_.AntivirusSignatureLastUpdated) {$_.AntivirusSignatureLastUpdated.ToUniversalTime().ToString('o')}}}
""",
    # Only names: SecurityCenter productState encodings aren't a supported basis
    # for declaring third-party protection active or signatures current.
    'antivirus': r'Get-CimInstance -Namespace root\SecurityCenter2 -ClassName AntiVirusProduct -OperationTimeoutSec 3 | Select-Object displayName',
    'firewall': 'Get-NetFirewallProfile | Select-Object Name,Enabled',
    'updates': r"""
$r = (New-Object -ComObject Microsoft.Update.AutoUpdate).Results
[pscustomobject]@{
 LastSearch=if ($r.LastSearchSuccessDate -and $r.LastSearchSuccessDate.Year -ge 2000) {$r.LastSearchSuccessDate.ToString("yyyy-MM-ddTHH:mm:ss'Z'")} else {$null};
 LastInstall=if ($r.LastInstallationSuccessDate -and $r.LastInstallationSuccessDate.Year -ge 2000) {$r.LastInstallationSuccessDate.ToString("yyyy-MM-ddTHH:mm:ss'Z'")} else {$null}
}
""",
}


@dataclass(frozen=True)
class QueryResult:
    data: object = None
    error: str = ''


@dataclass(frozen=True)
class Finding:
    group: str
    label: str
    value: str
    state: str = 'reported'
    detail: str = ''
    source: str = ''


@dataclass(frozen=True)
class Snapshot:
    started_at: str
    collected_at: str
    findings: tuple


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def query(name):
    """Run an allowlisted query without elevation; kill/reap on timeout."""
    if os.name != 'nt':
        return QueryResult(error='Windows APIs are unavailable on this platform.')
    script = r"""
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
try {
 $data=@(& { SCRIPT })
 @{data=$data; error=$null} | ConvertTo-Json -Depth 6 -Compress
} catch {
 $reason=if ($_.CategoryInfo.Category -eq 'PermissionDenied' -or $_.Exception.HResult -eq -2147024891) {
  'Permission denied; this information is inaccessible to the current account.'
 } else { 'Windows provider unavailable: ' + $_.Exception.Message }
 @{data=$null; error=$reason} | ConvertTo-Json -Compress
}
""".replace('SCRIPT', QUERIES[name])
    encoded = base64.b64encode(script.encode('utf-16le')).decode('ascii')
    try:
        executable = system_directory() / 'WindowsPowerShell/v1.0/powershell.exe'
        result = subprocess.run([str(executable), '-NoLogo', '-NoProfile', '-NonInteractive',
                                 '-EncodedCommand', encoded], capture_output=True,
                                encoding='utf-8-sig', errors='replace', timeout=QUERY_TIMEOUT,
                                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            return QueryResult(error=f'Windows query failed (exit {result.returncode}); no status inferred.')
        payload = json.loads(result.stdout)
        if not isinstance(payload, dict) or 'data' not in payload:
            raise ValueError('Invalid query envelope')
        error = payload.get('error')
        return QueryResult(payload['data'], str(error) if error else '')
    except subprocess.TimeoutExpired:
        return QueryResult(error=f'Query timed out after {QUERY_TIMEOUT} seconds. Refresh to retry.')
    except PermissionError:
        return QueryResult(error='Permission denied; this information is inaccessible to the current account.')
    except (OSError, ValueError) as exc:
        return QueryResult(error=f'Query unavailable: {exc}')


def collect(runner=None):
    """One manual snapshot, at most three bounded subprocesses at a time."""
    runner = runner or query
    started = utc_now()
    def safe(name):
        try:
            return runner(name)
        except Exception as exc:
            return QueryResult(error=f'Provider unavailable: {exc}')
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix='diagnostics') as pool:
        results = dict(zip(QUERIES, pool.map(safe, QUERIES)))
    return normalize(results, started, utc_now())


def rows(result):
    if result.error:
        return []
    value = result.data
    return [r for r in (value if isinstance(value, list) else [value]) if isinstance(r, dict)]


def number(value):
    try:
        result = float(value)
        return result if 0 <= result < float('inf') and not isinstance(value, bool) else None
    except (ValueError, TypeError, OverflowError):
        return None


def gib(value):
    size = number(value)
    return f'{size / 1024**3:,.1f} GiB' if size is not None else 'Unavailable'


def text(value, default='Unavailable'):
    return str(value).strip() if value is not None and str(value).strip() else default


def normalize(results, started_at=None, collected_at=None):
    """Convert provider facts into explicit, contextual findings, without a score."""
    findings = []
    def data(key):
        return rows(results.get(key, QueryResult(error='Provider did not return information.')))
    def reason(key):
        return results.get(key, QueryResult()).error or 'Windows returned no information.'
    def add(group, label, value, state='reported', detail='', source=''):
        findings.append(Finding(group, label, value, state, detail, source))
    def missing(group, label, key):
        add(group, label, 'Unavailable', 'unavailable', reason(key), key)
    def field(group, label, value, source, detail=''):
        add(group, label, text(value), 'reported' if text(value) != 'Unavailable' else 'unavailable', detail, source)

    operating = data('os')
    o = operating[0] if operating else {}
    for label, key in [('Windows edition','Caption'), ('Windows version','Version'),
                       ('Feature version','DisplayVersion'), ('Architecture','OSArchitecture')]:
        field('System', label, o.get(key), 'Win32_OperatingSystem / CurrentVersion', reason('os') if not o else '')
    build = text(o.get('BuildNumber'))
    if build != 'Unavailable' and o.get('UBR') is not None:
        build += '.' + str(o['UBR'])
    field('System', 'Windows build', build, 'Win32_OperatingSystem / CurrentVersion', reason('os') if not o else '')
    uptime = number(o.get('UptimeSeconds'))
    field('System', 'System uptime', f'{int(uptime)//86400}d {int(uptime)//3600%24}h {int(uptime)//60%60}m' if uptime is not None else None,
          'Win32_OperatingSystem.LastBootUpTime', ('Time since Windows last booted; Fast Startup may preserve the kernel session.' if uptime is not None else reason('os')))

    for key, label, source in [('cpu','Processor','Win32_Processor'), ('gpu','Graphics adapter','Win32_VideoController')]:
        if not data(key):
            missing('Hardware', label, key)
        for index, row in enumerate(data(key), 1):
            detail = (f"Cores: {text(row.get('NumberOfCores'))}; logical processors: {text(row.get('NumberOfLogicalProcessors'))}." if key == 'cpu'
                      else f"Driver: {text(row.get('DriverVersion'))}. Adapter inventory does not measure graphics performance.")
            field('Hardware', f'{label} {index}', row.get('Name'), source, detail)
    modules = [number(r.get('Capacity')) for r in data('memory')]
    if modules and all(m is not None and m > 0 for m in modules):
        add('Hardware', 'Installed memory', gib(sum(modules)), detail='Sum of Windows-reported physical module capacities; usable memory may be lower.', source='Win32_PhysicalMemory')
    else:
        missing('Hardware', 'Installed memory', 'memory')

    volumes = data('volumes')
    if not volumes:
        missing('Storage', 'Local fixed drives', 'volumes')
    for volume in volumes:
        if volume.get('DriveType') != 3:
            continue
        label = text(volume.get('DeviceID'), 'Unnamed fixed drive')
        total, free = number(volume.get('Size')), number(volume.get('FreeSpace'))
        valid = total is not None and total > 0 and free is not None and free <= total
        state = 'reported' if valid else 'unavailable'
        summary = f'{gib(total-free)} used · {gib(free)} free / {gib(total)}' if valid else 'Capacity unavailable'
        detail = f"Label: {text(volume.get('VolumeName'), 'Not reported')}. Filesystem: {text(volume.get('FileSystem'))}. Drive type: local fixed."
        if valid:
            detail += f' Free: {100*free/total:.1f}%; used: {100*(total-free)/total:.1f}%.'
            if free/total < .1:
                state = 'attention'
                detail += ' Less than 10% free: limited working space can affect updates and applications. This is a capacity warning, not evidence of disk failure.'
        else:
            detail += ' Windows did not supply usable capacity figures; the volume may be locked or inaccessible. No files were scanned.'
        detail += ' Physical disks are listed separately; no volume-to-disk mapping is inferred.'
        add('Storage', label, summary, state, detail, 'Win32_LogicalDisk (DriveType=3)')

    if not data('disks'):
        missing('Storage', 'Physical disk status', 'disks')
    health_names = {0:'Healthy (Windows-reported)', 1:'Warning', 2:'Unhealthy', 5:'Unknown'}
    op_names = {0:'Unknown', 1:'Other', 2:'OK', 3:'Degraded', 4:'Stressed', 5:'Predictive failure',
                6:'Error', 7:'Non-recoverable error', 8:'Starting', 9:'Stopping', 10:'Stopped',
                11:'In service', 12:'No contact', 13:'Lost communication', 14:'Aborted',
                15:'Dormant', 16:'Supporting entity in error', 17:'Completed', 18:'Power mode'}
    for disk in data('disks'):
        label = f"Physical disk {text(disk.get('DeviceId'), '?')} · {text(disk.get('FriendlyName'), 'Name unavailable')}"
        media = {3:'HDD', 4:'SSD', 5:'SCM'}.get(disk.get('MediaType'), 'Unknown media')
        bus = {1:'SCSI', 2:'ATAPI', 3:'ATA', 7:'USB', 8:'RAID', 10:'SAS', 11:'SATA',
               15:'File-backed virtual', 16:'Storage Spaces', 17:'NVMe'}.get(disk.get('BusType'), 'Unknown bus')
        add('Storage', label, f'{media} · {bus} · {gib(disk.get("Size"))}',
            'unknown' if 'Unknown' in (media + bus) else 'reported',
            'Media and bus are provider-reported characteristics. NVMe identifies a bus, not a measured health result.', 'MSFT_PhysicalDisk')
        health = disk.get('HealthStatus')
        ops = disk.get('OperationalStatus')
        ops = ops if isinstance(ops, list) else ([] if ops is None else [ops])
        attention = health in (1,2) or any(op in (3,4,5,6,7,10,12,13,14,16) for op in ops)
        state = 'attention' if attention else ('reported' if health == 0 and ops and all(op == 2 for op in ops) else 'unknown')
        detail = 'Windows storage-provider status only. SMART attributes, wear and self-test data are unavailable in this snapshot; absence of such data does not establish a healthy drive.'
        if attention:
            detail += ' Windows reports a warning or abnormal operation. Review backups and the device/vendor diagnostics; this app has not verified a failure or performed a repair.'
        add('Storage', f'Disk {text(disk.get("DeviceId"), "?")} status',
            health_names.get(health, f'Unknown health ({health})' if health is not None else 'Health unavailable') + ' · ' +
            (', '.join(op_names.get(op, f'Unknown operation ({op})') for op in ops) or 'Operation unavailable'), state, detail, 'MSFT_PhysicalDisk.HealthStatus / OperationalStatus')

    checks = data('restart')
    if not checks:
        missing('Windows', 'Pending restart', 'restart')
    else:
        pending = [text(r.get('Name')) for r in checks if r.get('Pending') is True]
        incomplete = len(checks) != 3 or any(type(r.get('Pending')) is not bool for r in checks)
        add('Windows', 'Pending restart', ', '.join(pending) if pending else ('Some indicators inaccessible' if incomplete else 'No checked indicators found'),
            'attention' if pending else ('unknown' if incomplete else 'reported'),
            'Checks component servicing, Windows Update and pending file renames. Indicators can be stale and are not an exhaustive restart test.' +
            (' Some registry indicators could not be read.' if incomplete else ''), 'Read-only HKLM registry indicators')
    if not data('antivirus'):
        missing('Windows', 'Registered antivirus', 'antivirus')
    else:
        add('Windows', 'Registered antivirus', ', '.join(text(r.get('displayName'), 'Unknown product') for r in data('antivirus')), 'unknown',
            'Registered product names only. Registration does not establish active protection or current signatures. Review Windows Security for third-party protection status.', 'SecurityCenter2.AntiVirusProduct')
    if not data('defender'):
        missing('Windows', 'Microsoft Defender', 'defender')
    else:
        d = data('defender')[0]
        field('Windows', 'Defender running mode', d.get('AMRunningMode'), 'Get-MpComputerStatus')
        for key, label in [('AMServiceEnabled','Defender service'), ('AntivirusEnabled','Defender antivirus'), ('RealTimeProtectionEnabled','Defender real-time protection')]:
            flag = d.get(key)
            state = 'reported' if flag is True else ('attention' if flag is False and d.get('AMRunningMode') == 'Normal' else 'unknown')
            add('Windows', label, 'Enabled' if flag is True else ('Disabled' if flag is False else 'Not reported'), state,
                'Defender-specific state. Passive/disabled Defender may be expected with another antivirus; this does not determine overall protection. Verify Windows Security if unexpected.', 'Get-MpComputerStatus')
        field('Windows', 'Defender signature updated (UTC)', d.get('SignatureUpdated'), 'Get-MpComputerStatus', 'Reported timestamp only; signature freshness is not independently verified.')
    if not data('firewall'):
        missing('Windows', 'Windows Firewall profiles', 'firewall')
    for profile in data('firewall'):
        enabled = profile.get('Enabled')
        # NetSecurity's Enabled enum serializes as 0/1/2 (NotConfigured).
        known = enabled in (0,1) and enabled is not None
        add('Windows', f"Firewall · {text(profile.get('Name'), 'Unknown profile')}",
            ('Enabled' if enabled == 1 else 'Disabled') if known else 'Not configured / unknown',
            ('reported' if enabled == 1 else 'attention') if known else 'unknown',
            'Configured Windows Firewall profile state; this may not be the active network profile and does not measure all firewall products. A disabled profile warrants review if used by your network.', 'Get-NetFirewallProfile')
    if not data('updates'):
        missing('Windows', 'Windows Update records', 'updates')
    else:
        u = data('updates')[0]
        for key, label in [('LastSearch','Last successful update search (UTC)'), ('LastInstall','Last successful update installation (UTC)')]:
            value = u.get(key)
            add('Windows', label, text(value, 'No timestamp reported'), 'reported' if value else 'unknown',
                'Windows Automatic Updates recorded timestamp. Installation can include partial failures; these records do not establish that Windows is up to date. No search, download or installation was initiated.', 'IAutomaticUpdatesResults')
    return Snapshot(started_at or utc_now(), collected_at or utc_now(), tuple(findings))


def report(snapshot):
    lines = ['Maintenance Goblin — Diagnostic findings',
             f'Collection started (UTC): {snapshot.started_at}', f'Last collected (UTC): {snapshot.collected_at}',
             'Read-only snapshot; findings are not maintenance recommendations or a health score.',
             'Unavailable data and successful queries do not establish overall system health.',
             'Local report; volume labels and hardware names may be identifying. Review before sharing.', '']
    for group in GROUPS:
        lines.append(group.upper())
        for f in snapshot.findings:
            if f.group == group:
                lines.extend([f'[{STATES[f.state]}] {f.label}: {f.value}', f'  {f.detail}', f'  Source: {f.source}'])
        lines.append('')
    return '\n'.join(lines)


def export_report(snapshot, path):
    with local_export(path) as handle:
        handle.write(report(snapshot))
