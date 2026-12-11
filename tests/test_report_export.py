"""Local exports preserve previous reports when a write cannot complete."""
from contextlib import nullcontext
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import maintenance_goblin as app
import report_export


class ReportExportTests(unittest.TestCase):
    def test_log_save_dialog_exports_complete_unicode_output(self):
        widget = MagicMock()
        widget.get.return_value = 'DISM · successful\nC:\\Users\\José\n'
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / 'chosen report.txt'
            path.write_text('Previous report', encoding='utf-8')
            with patch.object(app.filedialog, 'asksaveasfilename', return_value=str(path)) as dialog, \
                 patch.object(app, 'log_message') as log:
                app.export_report(widget)
            self.assertEqual(path.read_text(encoding='utf-8'), widget.get.return_value.strip())
            self.assertEqual(dialog.call_args.kwargs['parent'], widget.winfo_toplevel())
            self.assertEqual(dialog.call_args.kwargs['defaultextension'], '.txt')
            self.assertIn(str(path), log.call_args.args[1])
            self.assertEqual(list(Path(temporary).iterdir()), [path])

    def test_cancel_and_empty_output_create_no_report(self):
        widget = MagicMock()
        for output in ('', 'Retained output'):
            with self.subTest(output=output), \
                 patch.object(app.filedialog, 'asksaveasfilename', return_value='') as dialog, \
                 patch.object(app, 'local_export') as writer, patch.object(app, 'log_message') as log:
                widget.get.return_value = output
                app.export_report(widget)
                writer.assert_not_called()
                log.assert_not_called()
                self.assertEqual(dialog.call_count, bool(output))

    def test_write_flush_and_replace_failure_preserve_previous_report(self):
        with TemporaryDirectory() as temporary:
            path = Path(temporary) / 'report.txt'
            path.write_bytes(b'Previous report')
            for operation in ('write', 'fsync', 'replace'):
                with self.subTest(operation=operation):
                    failure = (nullcontext() if operation == 'write' else
                               patch('report_export.os.' + operation, side_effect=OSError('Disk unavailable')))
                    with failure:
                        with self.assertRaises(OSError):
                            with report_export.local_export(path) as handle:
                                handle.write('New report')
                                if operation == 'write':
                                    raise OSError('Write interrupted')
                    self.assertEqual(path.read_bytes(), b'Previous report')
                    self.assertEqual(list(Path(temporary).iterdir()), [path])
