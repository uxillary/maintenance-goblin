"""Allowlisted native Windows launch targets; never operate inside utilities."""
from dataclasses import dataclass
import ctypes
import os
from pathlib import Path
import subprocess


@dataclass(frozen=True)
class Tool:
    key: str
    name: str
    icon: str
    description: str
    guidance: str
    command: tuple = ()
    uri: str = ''
    restart: bool = False


TOOLS = (
    Tool('reliability','Reliability Monitor','history','Review crashes and reliability events over time.',
         'Useful after recurring crashes or a recent installation. Recorded events do not by themselves identify a root cause.', ('perfmon.exe','/rel')),
    Tool('events','Event Viewer','logs','Inspect Windows application and system event logs.',
         'Use event time, source and ID to investigate a specific problem. Isolated warnings are common; do not treat every event as a repair requirement.', ('eventvwr.msc',)),
    Tool('tasks','Task Manager','tasks','Inspect running applications and resource usage.',
         'Useful when an app stops responding or uses excessive resources. Ending a process can lose work; this app does not end processes.', ('Taskmgr.exe',)),
    Tool('disks','Disk Management','disk','Inspect volumes, partitions and connected disks.',
         'Useful for understanding disk layout. Formatting or changing partitions can destroy data; opening this utility makes no changes. Windows may request administrator access.', ('diskmgmt.msc',)),
    Tool('resources','Resource Monitor','diagnostics','Explore CPU, memory, disk and network activity.',
         'Useful for identifying which process is busy. Activity is not a health score. Maintenance Goblin does not create data collector sets or record its readings.', ('perfmon.exe','/res')),
    Tool('updates','Windows Update settings','updates','Review updates and Windows Update messages.',
         'Useful when update timestamps are missing or you want current Windows guidance. Windows controls its normal update activity; this app does not request a search, download or installation.', uri='ms-settings:windowsupdate'),
    Tool('storage','Storage Settings','disk','Review Windows storage categories and available space.',
         'Useful for investigating low free space. Cleanup and Storage Sense options require your choices in Settings; this app does not enable them.', uri='ms-settings:storagesense'),
    Tool('system','System Information','info','Inspect detailed hardware and Windows configuration.',
         'Useful for identifying hardware and drivers when troubleshooting or contacting support. Review identifying information before sharing exports from that utility.', ('msinfo32.exe',)),
    Tool('memory','Windows Memory Diagnostic','memory','Open Windows options for a memory test at restart.',
         'Save your work first. Windows offers to restart now or test at the next restart. The test runs outside the desktop and interrupts use of the PC. Opening the dialog does not schedule a test; you must choose in Windows.', ('mdsched.exe',), restart=True),
)
BY_KEY = {tool.key:tool for tool in TOOLS}


@dataclass(frozen=True)
class LaunchResult:
    state: str
    message: str


def launch(key, simulation=False, restart_confirmed=False):
    """Launch only fixed targets. Native UAC/prompts are left to Windows."""
    tool = BY_KEY.get(key)
    if tool is None:
        return LaunchResult('unavailable','Unknown Windows utility; nothing opened.')
    if simulation:
        return LaunchResult('simulation',f'Simulation: {tool.name} would open. No external utility was launched.')
    if tool.restart and not restart_confirmed:
        return LaunchResult('confirmation','Review the restart implications before opening Windows Memory Diagnostic.')
    if os.name != 'nt':
        return LaunchResult('unavailable','Windows utilities are unavailable on this platform.')
    try:
        if tool.uri:
            target, arguments = tool.uri, []
        else:
            system = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32'
            target = system / tool.command[0]
            if not target.is_file():
                return LaunchResult('unavailable',f'{tool.name} is not available in this Windows installation.')
            if target.suffix.lower() == '.msc':
                mmc = system / 'mmc.exe'
                if not mmc.is_file():
                    return LaunchResult('unavailable','Windows Management Console is unavailable.')
                arguments, target = [str(target)], mmc
            else:
                arguments = list(tool.command[1:])
        # Normal open preserves native manifest/UAC behavior, and works on Python
        # 3.9 too. Never request runas, pass a shell command or bypass a prompt.
        # Settings URI handlers may delegate through COM. Each launcher worker
        # owns and balances its STA initialization, including error paths.
        ole = ctypes.windll.ole32
        initialize = ole.CoInitializeEx
        initialize.restype = ctypes.c_long
        initialized = initialize(None, 0x2 | 0x4)
        if initialized < 0:
            return LaunchResult('failed','Windows shell initialization failed; no utility launch was requested.')
        try:
            execute = ctypes.windll.shell32.ShellExecuteW
            execute.restype = ctypes.c_ssize_t
            status = execute(None, 'open', str(target),
                        subprocess.list2cmdline(arguments), None, 1)
        finally:
            ole.CoUninitialize()
        if status <= 32:
            if status in (2,3):
                return LaunchResult('unavailable',f'{tool.name} or its Windows handler is unavailable.')
            return LaunchResult('failed',f'Windows declined the launch of {tool.name} (code {status}); access may be restricted or cancelled.')
        return LaunchResult('requested',f'Opening requested: {tool.name}. Continue in Windows; no diagnostic or maintenance result is inferred.')
    except FileNotFoundError:
        return LaunchResult('unavailable',f'{tool.name} or its Windows handler is unavailable.')
    except OSError as exc:
        return LaunchResult('failed',f'Could not open {tool.name}: {exc}. Windows may restrict access or the launch may have been cancelled.')
