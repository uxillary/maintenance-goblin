"""Manual Windows diagnostic snapshots within the shared themed notebook."""
from datetime import datetime
import threading
import tkinter as tk
from tkinter import filedialog
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ScrolledText

import diagnostics
from ui_accessibility import publish_name, readonly_text


class DiagnosticsView:
    def __init__(self, notebook, root, post):
        self.notebook, self.root, self.post = notebook, root, post
        self.snapshot, self.busy, self.closed = None, False, False
        self.items = {}
        self.frame = ttk.Frame(notebook, padding=(12,14))
        notebook.add(self.frame, text=' Diagnostics ')
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(3, weight=3)
        self.frame.rowconfigure(5, weight=2)
        ttk.Label(self.frame, text='System & storage diagnostics', font=('Segoe UI',16,'bold')).grid(row=0, column=0, sticky='w')
        self.intro = ttk.Label(self.frame, text='Read-only Windows findings. No scans, repairs or health score.\nSelect a finding for its source and explanation.', style='Caption.TLabel')
        self.intro.grid(row=1, column=0, sticky='w', pady=(4,10))
        controls = ttk.Frame(self.frame)
        controls.grid(row=2, column=0, sticky='ew', pady=(0,10))
        controls.columnconfigure(1, weight=1)
        self.group = tk.StringVar(value='All groups')
        groups = ttk.Combobox(controls, textvariable=self.group, values=['All groups', *diagnostics.GROUPS], width=14, state='readonly')
        groups.grid(row=0, column=0, sticky='w')
        publish_name(groups, 'Filter diagnostic findings by group')
        groups.bind('<<ComboboxSelected>>', lambda _event: self.render())
        self.refresh_button = ttk.Button(controls, text='Refresh', command=self.refresh, bootstyle='secondary-outline')
        self.refresh_button.grid(row=0, column=2, padx=(8,8))
        self.export_button = ttk.Button(controls, text='Export report', command=self.export, state='disabled', bootstyle='secondary-outline')
        self.export_button.grid(row=0, column=3)
        listing = ttk.Frame(self.frame)
        listing.grid(row=3, column=0, sticky='nsew')
        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(listing, columns=('state','value'), show='tree headings', selectmode='browse', height=8)
        for column, title, width in [('#0','Group / finding',220), ('state','Status',150), ('value','Windows-reported value',400)]:
            self.tree.heading(column, text=title)
            self.tree.column(column, width=width, minwidth=90, stretch=True)
        self.tree.grid(row=0, column=0, sticky='nsew')
        publish_name(self.tree, 'Diagnostic findings')
        scroll = ttk.Scrollbar(listing, command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>', lambda _event: self.show_selected())
        self.message = tk.StringVar(value='Not collected yet. Open Diagnostics or choose Refresh.')
        self.message_label = ttk.Label(self.frame, textvariable=self.message, style='Caption.TLabel')
        self.message_label.grid(row=4, column=0, sticky='w', pady=8)
        details = ScrolledText(self.frame, wrap='word', font=('Segoe UI',10), height=6)
        details.grid(row=5, column=0, sticky='nsew')
        self.text = details.text
        self.text.configure(state='disabled', padx=12, pady=8)
        self.text.bind('<Control-a>', self.select_all)
        readonly_text(self.text, 'Selected diagnostic finding, explanation and source')
        self.tool_button = ttk.Button(self.frame,text='Related Windows tool →',state='disabled',command=self.related_tool,bootstyle='secondary-link',padding=0)
        self.tool_button.grid(row=6,column=0,sticky='w',pady=(4,0))
        self.footer = ttk.Label(self.frame, text='Findings describe this snapshot. Maintenance tasks remain a separate, explicit choice on Overview.\nData stays in memory until refreshed or closed; Export saves a local text report.', style='Caption.TLabel')
        self.footer.grid(row=7, column=0, sticky='w', pady=(10,0))
        self.frame.bind('<Configure>', self.resize)
        notebook.bind('<<NotebookTabChanged>>', self.on_selected, add='+')
        self.show_selected()

    def resize(self, event):
        width = max(240, event.width-28)
        for label in (self.intro, self.message_label, self.footer):
            label.configure(wraplength=width)

    def select_all(self, _event):
        self.text.tag_add('sel', '1.0', 'end-1c')
        return 'break'

    def on_selected(self, _event=None):
        if not self.closed and self.notebook.select() == str(self.frame) and self.snapshot is None:
            self.refresh()

    def refresh(self):
        if self.busy or self.closed:
            return
        self.busy = True
        self.snapshot = None
        self.refresh_button.configure(state='disabled')
        self.export_button.configure(state='disabled')
        self.message.set('Collecting read-only Windows information… Each query has an 8-second timeout.')
        self.render()
        def work():
            try:
                snapshot = diagnostics.collect()
            except Exception:
                # A collector failure must not leave controls permanently disabled.
                snapshot = diagnostics.normalize({name: diagnostics.QueryResult(error='Diagnostic collection unavailable; refresh to retry.') for name in diagnostics.QUERIES})
            if not self.closed:
                self.post(lambda: self.complete(snapshot))
        threading.Thread(target=work, daemon=True, name='diagnostic-snapshot').start()

    def complete(self, snapshot):
        if self.closed:
            return
        self.snapshot, self.busy = snapshot, False
        self.refresh_button.configure(state='normal')
        self.export_button.configure(state='normal')
        local = datetime.fromisoformat(snapshot.collected_at).astimezone().strftime('%d %b %Y · %H:%M:%S %Z')
        self.message.set(f'Last collected: {local} · Snapshot only; choose Refresh for current information.')
        self.render()

    def render(self):
        self.tree.delete(*self.tree.get_children())
        self.items = {}
        if self.snapshot:
            for group in diagnostics.GROUPS:
                if self.group.get() not in ('All groups', group):
                    continue
                parent = self.tree.insert('', 'end', text=group, open=True)
                for finding in self.snapshot.findings:
                    if finding.group != group:
                        continue
                    identity = self.tree.insert(parent, 'end', text=finding.label,
                        values=(f'{diagnostics.SYMBOLS[finding.state]} {diagnostics.STATES[finding.state]}', finding.value), tags=(finding.state,))
                    self.items[identity] = finding
        self.show_selected()

    def show_selected(self):
        selection = self.tree.selection()
        f = self.items.get(selection[0]) if selection else None
        content = (f'{f.group} / {f.label}\n{diagnostics.SYMBOLS[f.state]} {diagnostics.STATES[f.state]}: {f.value}\n\n{f.detail}\n\nSource: {f.source}' if f else
                   'Select a finding above to read its full value, source and context.\n\nReported = Windows supplied a value; it is not a system-health verdict.\n! Attention required = a specific reported condition warrants review.\n? Unknown = data does not establish the status.\n– Unavailable = the source could not supply information, including permission failures or timeouts.\n\nNo maintenance task is selected or recommended by these findings.')
        self.text.configure(state='normal')
        self.text.delete('1.0','end')
        self.text.insert('end', content)
        if f:
            self.text.tag_add(f.state, '2.0', '2.end')
        self.text.configure(state='disabled')
        self.related_key = None
        if f:
            self.related_key = ('memory' if f.label == 'Installed memory' else
                'updates' if 'update' in f.label.lower() else
                'disks' if f.group == 'Storage' and ('status' in f.label.lower() or f.label.startswith('Physical disk')) else
                'storage' if f.group == 'Storage' else 'events' if f.group == 'Windows' else 'system')
        from windows_toolbox import BY_KEY
        self.tool_button.configure(state='normal' if self.related_key else 'disabled',
            text=f'Toolbox: {BY_KEY[self.related_key].name} →' if self.related_key else 'Related Windows tool →')

    def related_tool(self):
        callback = getattr(self,'open_toolbox',None)
        if self.related_key and callback:
            callback(self.related_key)  # Select guidance only; never launch here.

    def export(self):
        if self.snapshot is None or self.busy:
            return
        snapshot = self.snapshot
        path = filedialog.asksaveasfilename(parent=self.root, title='Export local diagnostic report', defaultextension='.txt',
            initialfile='goblin-diagnostics-'+datetime.fromisoformat(snapshot.collected_at).strftime('%Y%m%d-%H%M%S')+'.txt', filetypes=[('Text report','*.txt')])
        if path:
            try:
                diagnostics.export_report(snapshot, path)
                self.message.set('Diagnostic report exported locally. Snapshot collected: '+snapshot.collected_at+' (UTC).')
            except OSError as exc:
                self.message.set(f'Could not export diagnostic report: {exc}. Snapshot collected: {snapshot.collected_at} (UTC).')

    def refresh_theme(self, style):
        warning = '#805100' if style.theme_use() == 'flatly' else '#f1c16e'
        self.tree.tag_configure('attention', foreground=warning)
        self.text.tag_configure('attention', foreground=warning)
        self.text.configure(background=style.colors.inputbg, foreground=style.colors.fg,
                            selectbackground=style.colors.selectbg, selectforeground=style.colors.selectfg)

    def close(self):
        # Workers only post through the host queue, whose teardown drops callbacks.
        self.closed = True
