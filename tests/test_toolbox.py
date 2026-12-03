"""Mock every native launch: no Windows utilities are opened by these tests."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock,patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1] / 'src'))
import windows_toolbox as toolbox


class ToolboxTests(unittest.TestCase):
    def shell(self, result=42):
        shell = MagicMock()
        shell.ShellExecuteW.return_value = result
        return shell

    def libraries(self, shell):
        ole = MagicMock()
        ole.CoInitializeEx.return_value = 0
        kernel = MagicMock()
        def directory(buffer, _size):
            buffer.value = r'C:\Windows\System32'
            return len(buffer.value)
        kernel.GetSystemDirectoryW.side_effect = directory
        return SimpleNamespace(shell32=shell,ole32=ole,kernel32=kernel)

    def test_all_expected_utilities_have_guidance_and_safe_targets(self):
        self.assertEqual(len(toolbox.TOOLS),9)
        self.assertEqual({t.key for t in toolbox.TOOLS},{'reliability','events','tasks','disks','resources','updates','storage','system','memory'})
        for tool in toolbox.TOOLS:
            self.assertTrue(tool.icon and tool.description and tool.guidance)
            self.assertTrue(bool(tool.command) != bool(tool.uri))
        self.assertEqual(toolbox.BY_KEY['reliability'].command,('perfmon.exe','/rel'))
        self.assertEqual(toolbox.BY_KEY['resources'].command,('perfmon.exe','/res'))
        self.assertEqual(toolbox.BY_KEY['updates'].uri,'ms-settings:windowsupdate')
        self.assertEqual(toolbox.BY_KEY['storage'].uri,'ms-settings:storagesense')

    def test_native_executables_mmc_and_settings_use_normal_open(self):
        shell = self.shell()
        with patch.object(toolbox.ctypes,'windll',self.libraries(shell),create=True), \
             patch.object(toolbox.Path,'is_file',return_value=True):
            for tool in toolbox.TOOLS:
                result = toolbox.launch(tool.key,restart_confirmed=True)
                self.assertEqual(result.state,'requested')
                args = shell.ShellExecuteW.call_args.args
                self.assertEqual(args[1],'open')
                self.assertNotIn('runas',args)
                if tool.uri:
                    self.assertEqual(args[2],tool.uri)
                    self.assertEqual(args[3],'')
                elif tool.command[0].endswith('.msc'):
                    self.assertEqual(Path(args[2]).name,'mmc.exe')
                    self.assertIn(tool.command[0],args[3])
                else:
                    self.assertEqual(Path(args[2]).name,tool.command[0])
                    self.assertEqual(args[3],' '.join(tool.command[1:]))
                self.assertIn('no diagnostic or maintenance result',result.message)

    def test_simulation_never_resolves_or_launches_any_utility(self):
        shell = self.shell()
        with patch.object(toolbox.ctypes,'windll',self.libraries(shell),create=True), \
             patch.object(toolbox.Path,'is_file') as exists:
            for tool in toolbox.TOOLS:
                self.assertEqual(toolbox.launch(tool.key,simulation=True).state,'simulation')
            shell.ShellExecuteW.assert_not_called()
            exists.assert_not_called()

    def test_memory_requires_restart_acknowledgement(self):
        shell = self.shell()
        with patch.object(toolbox.ctypes,'windll',self.libraries(shell),create=True):
            self.assertEqual(toolbox.launch('memory').state,'confirmation')
            shell.ShellExecuteW.assert_not_called()

    def test_missing_tools_handlers_denied_and_launch_exceptions(self):
        shell = self.shell()
        with patch.object(toolbox.ctypes,'windll',self.libraries(shell),create=True):
            with patch.object(toolbox.Path,'is_file',return_value=False):
                self.assertEqual(toolbox.launch('system').state,'unavailable')
            with patch.object(toolbox.Path,'is_file',side_effect=[True,False]):
                self.assertEqual(toolbox.launch('events').state,'unavailable')
            with patch.object(toolbox.Path,'is_file',return_value=True):
                for code,state in ((2,'unavailable'),(3,'unavailable'),(5,'failed'),(31,'failed')):
                    shell.ShellExecuteW.return_value = code
                    self.assertEqual(toolbox.launch('system').state,state)
                for exc in (PermissionError('Access denied'),OSError('cancelled')):
                    shell.ShellExecuteW.side_effect = exc
                    self.assertEqual(toolbox.launch('updates').state,'failed')
                shell.ShellExecuteW.side_effect = FileNotFoundError('Missing handler')
                self.assertEqual(toolbox.launch('storage').state,'unavailable')

    def test_unknown_targets_and_non_windows_are_unavailable(self):
        shell = self.shell()
        with patch.object(toolbox.ctypes,'windll',self.libraries(shell),create=True):
            self.assertEqual(toolbox.launch('cmd.exe /c anything').state,'unavailable')
            with patch.object(toolbox.os,'name','posix'):
                self.assertEqual(toolbox.launch('system').state,'unavailable')
            shell.ShellExecuteW.assert_not_called()

    def test_shell_com_initialization_is_balanced_and_failures_do_not_launch(self):
        shell = self.shell()
        libraries = self.libraries(shell)
        with patch.object(toolbox.ctypes,'windll',libraries,create=True):
            libraries.ole32.CoInitializeEx.return_value = 1  # S_FALSE also needs uninitialization.
            self.assertEqual(toolbox.launch('updates').state,'requested')
            libraries.ole32.CoInitializeEx.assert_called_once_with(None,6)
            libraries.ole32.CoUninitialize.assert_called_once_with()
            libraries.ole32.reset_mock()
            shell.ShellExecuteW.reset_mock()
            libraries.ole32.CoInitializeEx.return_value = -2147417850
            self.assertEqual(toolbox.launch('updates').state,'failed')
            shell.ShellExecuteW.assert_not_called()
            libraries.ole32.CoUninitialize.assert_not_called()
            libraries.ole32.CoInitializeEx.return_value = 0
            shell.ShellExecuteW.side_effect = OSError('Launch failed')
            self.assertEqual(toolbox.launch('updates').state,'failed')
            libraries.ole32.CoUninitialize.assert_called_once_with()


if __name__ == '__main__':
    unittest.main()
