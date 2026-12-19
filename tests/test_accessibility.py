"""Keyboard and native-name regressions; does not assert screen-reader support."""
import ctypes
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import maintenance_goblin as app
import diagnostics
import ui_accessibility as a11y
from tk_test_case import TkTestCase


class AccessibilityTests(TkTestCase):
    def test_native_names_do_not_change_tk_text_or_entry_values(self):
        root = app.tk.Tk()
        try:
            button = app.ttk.Button(root,text='Run selected tasks')
            entry = app.ttk.Entry(root)
            button.pack()
            entry.pack()
            entry.insert(0,'Keep this query')
            root.update()
            a11y.install_names(root)
            a11y.publish_name(entry,'Search maintenance history')
            a11y.publish_name(button)
            self.assertEqual(entry.get(),'Keep this query')
            self.assertEqual(button.cget('text'),'Run selected tasks')
            if os.name == 'nt':
                getter = ctypes.windll.user32.GetWindowTextW
                getter.argtypes = [ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_int]
                buffer = ctypes.create_unicode_buffer(256)
                getter(entry.winfo_id(),buffer,len(buffer))
                self.assertEqual(buffer.value,'Search maintenance history')
                getter(button.winfo_id(),buffer,len(buffer))
                self.assertEqual(buffer.value,'Run selected tasks')
        finally:
            root.destroy()
            app.ttkb.Style.instance = None

    def test_fallback_failure_or_non_windows_is_nonfatal(self):
        from unittest.mock import MagicMock
        widget = MagicMock()
        with patch.object(a11y.os,'name','posix'):
            self.assertFalse(a11y.publish_name(widget,'Search'))
        widget.winfo_id.assert_not_called()
        with patch.object(a11y.os,'name','nt'), patch.object(a11y.ctypes,'windll') as libraries:
            libraries.user32.SetWindowTextW.side_effect = OSError('Unavailable')
            self.assertFalse(a11y.publish_name(widget,'Search'))

    def test_readonly_output_can_be_selected_and_left_with_tab(self):
        root = app.tk.Tk()
        try:
            before = app.ttk.Button(root,text='Before')
            text = app.tk.Text(root)
            after = app.ttk.Button(root,text='After')
            for widget in (before,text,after):
                widget.pack()
            text.insert('1.0','Retained output\nsecond line')
            text.configure(state='disabled')
            a11y.readonly_text(text,'Session report')
            if root.tk.call('tk', 'windowingsystem') == 'win32':
                self.assertFalse(any('ISO_Left_Tab' in event for event in text.bind()))
            root.update()
            root.focus_force()
            text.focus_set()
            root.update()
            text.event_generate('<Control-a>')
            root.update()
            self.assertEqual(text.get('sel.first','sel.last'),'Retained output\nsecond line')
            text.event_generate('<Tab>')
            root.update()
            self.assertEqual(root.focus_get(),after)
            text.focus_set()
            root.update()
            text.event_generate('<Shift-Tab>')
            root.update()
            self.assertEqual(root.focus_get(),before)
            self.assertEqual(text.get('1.0','end-1c'),'Retained output\nsecond line')
        finally:
            root.destroy()
            app.ttkb.Style.instance = None

    def test_navigation_names_and_profile_focus_order_in_all_themes(self):
        root = app.ttkb.Window(themename='superhero')
        try:
            with TemporaryDirectory() as temporary, patch.object(app,'TEST_MODE',True), \
                 patch.object(app.maintenance_history,'ROOT',Path(temporary)), patch.object(app.updater,'check_async'):
                app.create_gui(root)
                ui = root.maintenance_ui
                root.update()
                book = ui['notebook']
                # Avoid collecting diagnostics: existing collector tests cover it.
                ui['diagnostics_view'].snapshot = diagnostics.normalize({})
                for theme in app.THEME_CYCLE:
                    app.apply_theme(root.style,theme,root,persist=False)
                    root.focus_force()
                    for number in (4,1,2,3,5,6):
                        root.event_generate(f'<Alt-Key-{number}>')
                        root.update()
                        self.assertEqual(book.index(book.select()),number-1)
                        self.assertEqual(root.focus_get(),book)
                    book.select(0)
                    root.update()
                    ui['run_button'].focus_set()
                    book.select(1)  # Same path as the Overview "Full logs" link.
                    root.update()
                    self.assertEqual(root.focus_get(),book)
                    ui['log_text'].focus_set()
                    root.update()
                    book.select(1)  # Staying on a page must preserve reading focus.
                    root.update()
                    self.assertEqual(root.focus_get(),ui['log_text'])
                    ui['toolbox_view'].open_tool('events')
                    root.update()
                    self.assertEqual(root.focus_get(),ui['toolbox_view'].tree)
                    self.assertEqual(ui['toolbox_view'].tree.focus(),'events')
                    book.select(0)
                    root.update()
                    children = ui['profile_controls'].frame.master.winfo_children()
                    self.assertEqual(children[0],ui['profile_controls'].frame)
                    for text in (ui['preview'],ui['log_text'],ui['history_view'].text,
                                 ui['diagnostics_view'].text,ui['toolbox_view'].text):
                        self.assertEqual(str(text.cget('takefocus')),'1')
                    names = []
                    pending = [root]
                    while pending:
                        widget = pending.pop()
                        names.append(getattr(widget,'accessibility_label',''))
                        pending.extend(widget.winfo_children())
                    for task in app.TASKS:
                        self.assertIn('Select '+task.label,names)
                    self.assertIn('Search maintenance history',names)
                    self.assertIn('Maintenance profile',names)
                    self.assertIn('Open the dashboard when you sign in',names)
        finally:
            root.destroy()
            app.ttkb.Style.instance = None
