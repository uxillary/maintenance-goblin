"""Keyboard access and best-effort HWND names, not a Tk accessibility provider.

Tk 8.6 lacks native accessible roles/patterns. Window text can supply fallback
names on Windows; it cannot supply selection, toggle, value or live-region APIs.
"""
import ctypes
import os
import tkinter as tk


def publish_name(widget, name=None):
    """Name only this application's widget; call exclusively on the Tk thread."""
    if name is not None:
        widget.accessibility_label = name
    if os.name != 'nt':
        return False
    try:
        label = getattr(widget, 'accessibility_label', '')
        if not label:
            label = widget.cget('text') if 'text' in widget.keys() else ''
        if not label:
            return False
        setter = ctypes.windll.user32.SetWindowTextW
        setter.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
        setter.restype = ctypes.c_int
        return bool(setter(widget.winfo_id(), str(label)))
    except (OSError, AttributeError, tk.TclError):
        return False  # Fallback naming must never prevent use of the application.


def install_names(root):
    # Tk's toplevel bindtag receives descendant events. Do not replace class
    # bindings, poll, or keep a global list of widgets/interpreters.
    for event in ('<Map>', '<FocusIn>', '<<ComboboxSelected>>'):
        root.bind(event, lambda event: publish_name(event.widget), add='+')


def readonly_text(widget, name):
    """Keep retained output selectable and traversable with the keyboard."""
    publish_name(widget, name)
    widget.configure(takefocus=True)
    def select_all(_event):
        widget.tag_add('sel', '1.0', 'end-1c')
        return 'break'
    def traverse(backwards=False):
        target = widget.tk_focusPrev() if backwards else widget.tk_focusNext()
        if target:
            target.focus_set()
        return 'break'
    widget.bind('<Control-a>', select_all)
    widget.bind('<Tab>', lambda _event: traverse())
    widget.bind('<Shift-Tab>', lambda _event: traverse(True))
    # X11 may emit this keysym for Shift+Tab. Older Windows Tk rejects it.
    if widget.tk.call('tk', 'windowingsystem') == 'x11':
        widget.bind('<ISO_Left_Tab>', lambda _event: traverse(True))


def keep_notebook_focus_visible(notebook):
    """Move focus out of hidden pages after links or mouse tab changes."""
    def on_changed(_event):
        focused = notebook.focus_get()
        page = focused
        while page is not None and page.master != notebook:
            page = page.master
        if page is not None and str(page) != notebook.select():
            notebook.focus_set()
    notebook.bind('<<NotebookTabChanged>>', on_changed, add='+')


def focus_when_mapped(widget):
    """Focus a link's destination after Tk has displayed its notebook page."""
    if widget.winfo_ismapped():
        widget.focus_set()
        return
    def on_map(_event):
        widget.unbind('<Map>', binding)
        widget.focus_set()
    binding = widget.bind('<Map>', on_map, add='+')
