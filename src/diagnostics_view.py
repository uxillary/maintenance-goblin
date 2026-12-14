"""Manual Windows diagnostic snapshots within the shared themed notebook."""
from datetime import datetime
import threading
import tkinter as tk
from tkinter import filedialog
import ttkbootstrap as ttk

import diagnostics
from ui_accessibility import publish_name, readonly_text
from dashboard_widgets import Panel, Inspector, EmptyState, tokens


class DiagnosticsView:
    def __init__(self, notebook, root, post):
        self.notebook, self.root, self.post = notebook, root, post
        self.snapshot, self.busy, self.closed = None, False, False
        self.items = {}
        self.frame = ttk.Frame(notebook)
        notebook.add(self.frame, text=' Diagnostics ')
        self.frame.columnconfigure(0, weight=1)
        self.frame.rowconfigure(3, weight=3)
        self.frame.rowconfigure(5, weight=2)
        status_strip = ttk.Frame(self.frame)
        status_strip.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,10))
        self.stat_panels,self.state_counts = [],{}
        for column,(state,title) in enumerate((('reported','Reported'),('attention','Needs review'),('unknown','Unknown'),('unavailable','Unavailable'))):
            status_strip.columnconfigure(column,weight=1,uniform='findingstates')
            card = Panel(status_strip,padding=10)
            card.grid(row=0,column=column,sticky='ew',padx=(0 if column==0 else 10,0))
            self.stat_panels.append(card)
            self.state_counts[state] = tk.StringVar(value='—')
            ttk.Label(card.body,text=title,style='SurfaceMuted.TLabel').pack(anchor='w')
            ttk.Label(card.body,textvariable=self.state_counts[state],style='SurfaceHeading.TLabel',font=('Segoe UI Semibold',23)).pack(anchor='w',pady=(5,0))
        self.intro = ttk.Label(self.frame, text='Windows snapshot · Read-only', style='Caption.TLabel')
        self.intro.grid(row=1, column=0,columnspan=2, sticky='w', pady=(4,10))
        controls = ttk.Frame(self.frame)
        controls.grid(row=2, column=0,columnspan=2, sticky='ew', pady=(0,14))
        controls.columnconfigure(1, weight=1)
        self.group = tk.StringVar(value='All groups')
        self.groups = ttk.Combobox(controls, textvariable=self.group, values=['All groups', *diagnostics.GROUPS], width=14, state='readonly')
        self.groups.grid(row=0, column=0, sticky='w')
        publish_name(self.groups, 'Filter diagnostic findings by group')
        self.groups.bind('<<ComboboxSelected>>', lambda _event: self.render())
        self.group_tabs=ttk.Frame(controls)
        self.group_buttons={}
        for index,group in enumerate(['All groups',*diagnostics.GROUPS]):
            def choose(group=group):
                self.group.set(group)
                self.render()
            button=ttk.Button(self.group_tabs,text='All' if index==0 else group,command=choose,style='Filter.TButton',padding=(9,3))
            button.grid(row=0,column=index,padx=(0,4))
            publish_name(button,'Diagnostic group: '+group)
            self.group_buttons[group]=button
        self.refresh_button = ttk.Button(controls, text='Refresh', command=self.refresh, style='Quiet.TButton',padding=(12,4))
        self.refresh_button.grid(row=0, column=2, padx=(8,8))
        self.export_button = ttk.Button(controls, text='Export…', command=self.export, state='disabled', style='Quiet.TButton',padding=(12,4))
        self.export_button.grid(row=0, column=3)
        self.list_panel = Panel(self.frame,padding=14)
        self.list_panel.grid(row=3,column=0,sticky='nsew')
        listing = self.list_panel.body
        listing.columnconfigure(0, weight=1)
        listing.rowconfigure(0, weight=1)
        self.tree = ttk.Treeview(listing, columns=('state','value'), show='tree headings',style='Browse.Treeview', selectmode='browse', height=8)
        for column, title, width in [('#0','Finding',230), ('state','State',90), ('value','Value',250)]:
            self.tree.heading(column, text=title)
            self.tree.column(column, width=width, minwidth=65 if column=='state' else 100, stretch=True)
        self.tree.grid(row=0, column=0, sticky='nsew')
        publish_name(self.tree, 'Diagnostic findings')
        scroll = ttk.Scrollbar(listing, command=self.tree.yview,bootstyle='secondary-round')
        scroll.grid(row=0, column=1, sticky='ns')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>', lambda _event: self.show_selected())
        self.empty=EmptyState(listing,'diagnostics','Your Windows snapshot','Findings appear after collection.')
        self.empty.place(relx=.5,rely=.5,anchor='center')
        self.message = tk.StringVar(value='Not collected yet. Open Diagnostics or choose Refresh.')
        self.message_label = ttk.Label(self.frame, textvariable=self.message, style='Caption.TLabel')
        self.message_label.grid(row=4, column=0, sticky='w', pady=8)
        self.detail_panel = Inspector(self.frame,'Finding details','diagnostics')
        self.detail_panel.grid(row=5,column=0,sticky='nsew')
        self.text = self.detail_panel.text
        readonly_text(self.text, 'Selected diagnostic finding, explanation and source')
        self.tool_button = ttk.Button(self.detail_panel.body,text='Related Windows tool →',state='disabled',command=self.related_tool,style='Quiet.TButton',padding=(10,0))
        self.tool_button.grid(row=3,column=0,columnspan=3,sticky='ew',pady=(10,0))
        self.footer = ttk.Label(self.frame, text='Snapshot only · Refresh for current information · Export saves a local report.', style='Caption.TLabel')
        self.footer.grid(row=7, column=0,columnspan=2, sticky='w', pady=(10,0))
        self.frame.bind('<Configure>', self.resize)
        notebook.bind('<<NotebookTabChanged>>', self.on_selected, add='+')
        self.show_selected()

    def resize(self, event):
        width = max(240, event.width-28)
        for label in (self.intro, self.message_label, self.footer):
            label.configure(wraplength=width)
        wide = event.width >= 1000
        compact=event.height<600
        self.tree.configure(height=3 if compact else 8)
        self.intro.grid_remove() if compact else self.intro.grid()
        self.footer.grid_remove() if compact else self.footer.grid()
        if event.width>=960:
            self.groups.grid_remove()
            self.group_tabs.grid(row=0,column=0,sticky='w')
        else:
            self.group_tabs.grid_remove()
            self.groups.grid()
        self.frame.columnconfigure(0,weight=3)
        self.frame.columnconfigure(1,weight=2 if wide else 0)
        self.frame.rowconfigure(3,weight=3 if wide else 2,minsize=110)
        self.frame.rowconfigure(5,weight=0 if wide else 3,minsize=0 if wide else 190)
        self.list_panel.grid_configure(padx=(0,18) if wide else 0)
        self.detail_panel.grid_configure(row=3 if wide else 5,column=1 if wide else 0,rowspan=3 if wide else 1)
        self.message_label.configure(wraplength=max(260,event.width*3//5-24) if wide else width)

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
        local = datetime.fromisoformat(snapshot.collected_at).astimezone().strftime('%d %b · %H:%M')
        self.message.set(f'Last collected: {local} · {len(snapshot.findings)} findings')
        self.render()

    def render(self):
        selected=self.tree.selection()
        previous=self.items.get(selected[0]) if selected else None
        self.tree.delete(*self.tree.get_children())
        self.items = {}
        for group,button in self.group_buttons.items():
            button.configure(style='FilterActive.TButton' if self.group.get()==group else 'Filter.TButton')
        for state,count in self.state_counts.items():
            count.set(str(sum(f.state==state for f in self.snapshot.findings)) if self.snapshot else '—')
        if self.snapshot:
            for group in diagnostics.GROUPS:
                if self.group.get() not in ('All groups', group):
                    continue
                parent = self.tree.insert('', 'end', text=group, open=True,tags=('group',))
                for finding in self.snapshot.findings:
                    if finding.group != group:
                        continue
                    identity = self.tree.insert(parent, 'end', text=finding.label,
                        values=(f"{diagnostics.SYMBOLS[finding.state]} {dict(reported='Reported',attention='Review',unknown='Unknown',unavailable='Unavailable')[finding.state]}", finding.value), tags=(finding.state,))
                    self.items[identity] = finding
        if self.items:
            self.empty.place_forget()
            identity=next((key for key,value in self.items.items() if value==previous),None)
            identity=identity or next((key for key,value in self.items.items() if value.state=='attention'),next(iter(self.items)))
            self.tree.selection_set(identity)
            self.tree.focus(identity)
            self.tree.see(identity)
        else:
            self.empty.title_text.set('Collecting your snapshot…' if self.busy else 'Your Windows snapshot')
            self.empty.message_text.set('Gathering read-only Windows information.' if self.busy else 'Findings appear after collection.')
            self.empty.place(relx=.5,rely=.5,anchor='center')
        self.show_selected()

    def show_selected(self):
        selection = self.tree.selection()
        f = self.items.get(selection[0]) if selection else None
        self.detail_panel.title.set(f.label if f else 'Finding details')
        self.detail_panel.subtitle.set(f'{f.group} · {diagnostics.SYMBOLS[f.state]} {diagnostics.STATES[f.state]}' if f else 'Select a finding to explore it.')
        self.text.configure(state='normal')
        self.text.delete('1.0','end')
        if f:
            self.text.insert('end',f.value+'\n\n','value')
            self.text.insert('end','What this means\n','heading')
            self.text.insert('end',f.detail+'\n\n','attention' if f.state=='attention' else ())
            self.text.insert('end','Source: '+f.source+'\n','code')
            self.text.insert('end','\nWindows-reported information, not a system-health verdict.','muted')
        else:
            self.text.insert('end','A clearer view of Windows.\n','heading')
            self.text.insert('end','Select a finding for its full value, explanation and source.\n\nRead-only. Nothing changes on your PC.','muted')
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
        self.tree.tag_configure('group',font=('Segoe UI Semibold',10),foreground=tokens(style.theme_use())['muted'])
        self.detail_panel.refresh_theme(style)
        self.empty.refresh_theme(style)
        for panel in [self.list_panel,self.detail_panel,*self.stat_panels]:
            panel.repaint()

    def close(self):
        # Workers only post through the host queue, whose teardown drops callbacks.
        self.closed = True
