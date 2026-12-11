"""History view and local export controls, using the existing desktop styles."""
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ScrolledText

import maintenance_history as history
from ui_accessibility import focus_when_mapped, publish_name, readonly_text


SYMBOLS = {'successful':'✓', 'failed':'!', 'attention':'!', 'skipped':'–', 'running':'▶', 'partial':'◐'}


def date_label(record):
    try:
        return datetime.fromisoformat(record['started_at']).astimezone().strftime('%d %b %Y · %H:%M')
    except (OverflowError, OSError, ValueError):
        return record['started_at']  # Extreme dates may exceed the platform's local-time range.


def duration_label(seconds):
    if seconds is None:
        return 'Unavailable'
    return f'{int(seconds)//60}m {int(seconds)%60:02d}s'


class HistoryView:
    def __init__(self, notebook, root, simulation=False):
        self.root, self.notebook = root, notebook
        self.frame = ttk.Frame(notebook, padding=(12,14))
        notebook.add(self.frame, text='  History  ')
        self.frame.columnconfigure(0,weight=1)
        self.frame.rowconfigure(2,weight=1)
        self.frame.rowconfigure(4,weight=2)
        self.records, self.visible, self.stores = [], [], {}
        self.mode = tk.StringVar(value='Simulation' if simulation else 'Maintenance')
        self.query = tk.StringVar()
        self.selection = tk.StringVar(value='All')
        self.summary = tk.StringVar()
        self.message = tk.StringVar()
        header = ttk.Frame(self.frame)
        header.grid(row=0,column=0,sticky='ew')
        header.columnconfigure(0,weight=1)
        ttk.Label(header,text='Maintenance history',font=('Segoe UI',16,'bold')).grid(row=0,column=0,sticky='w')
        ttk.Label(header,textvariable=self.summary,style='Caption.TLabel',wraplength=660).grid(row=1,column=0,columnspan=3,sticky='w',pady=(4,10))
        mode = ttk.Combobox(header,textvariable=self.mode,values=['Maintenance','Simulation'],state='readonly',width=14)
        mode.grid(row=0,column=1,padx=(8,8))
        publish_name(mode, 'History store: Maintenance or Simulation')
        mode.bind('<<ComboboxSelected>>',lambda _event:self.refresh())
        ttk.Button(header,text='Refresh',command=self.refresh,bootstyle='secondary-link').grid(row=0,column=2)
        filters = ttk.Frame(self.frame)
        filters.grid(row=1,column=0,sticky='ew',pady=(0,8))
        filters.columnconfigure(1,weight=1)
        ttk.Label(filters,text='Search',style='Caption.TLabel').grid(row=0,column=0,padx=(0,8))
        self.search = ttk.Entry(filters,textvariable=self.query)
        self.search.grid(row=0,column=1,sticky='ew')
        publish_name(self.search, 'Search maintenance history')
        ttk.Label(filters,text='Outcome',style='Caption.TLabel').grid(row=0,column=2,padx=(12,8))
        outcomes = ttk.Combobox(filters,textvariable=self.selection,values=['All','Successful','Needs attention','Failed','Interrupted','Partially completed'],state='readonly',width=20)
        outcomes.grid(row=0,column=3)
        publish_name(outcomes, 'Filter history by outcome')
        listing = ttk.Frame(self.frame)
        listing.grid(row=2,column=0,sticky='nsew')
        listing.columnconfigure(0,weight=1)
        listing.rowconfigure(0,weight=1)
        self.tree = ttk.Treeview(listing,columns=('date','result','duration','tasks'),show='headings',selectmode='browse',height=5)
        for name,title,width in [('date','Session · local time',180),('result','Result / session state',230),('duration','Duration',100),('tasks','Tasks',60)]:
            self.tree.heading(name,text=title)
            self.tree.column(name,width=width,minwidth=50,stretch=True)
        self.tree.grid(row=0,column=0,sticky='nsew')
        publish_name(self.tree, 'Recorded maintenance sessions')
        scroll = ttk.Scrollbar(listing,command=self.tree.yview)
        scroll.grid(row=0,column=1,sticky='ns')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>',lambda _event:self.show_selected())
        ttk.Label(self.frame,textvariable=self.message,style='Caption.TLabel',wraplength=680).grid(row=3,column=0,sticky='w',pady=8)
        details = ScrolledText(self.frame,wrap='word',font=('Cascadia Mono',10),height=6)
        details.grid(row=4,column=0,sticky='nsew')
        self.text = details.text
        self.text.configure(state='disabled',padx=12,pady=8)
        readonly_text(self.text, 'Selected session report and retained output')
        footer = ttk.Frame(self.frame)
        footer.grid(row=5,column=0,sticky='ew',pady=(10,0))
        footer.columnconfigure(1,weight=1)
        self.export_button = ttk.Button(footer,text='Export session report',command=self.export_text,bootstyle='secondary-outline')
        self.export_button.grid(row=0,column=0,sticky='w')
        self.csv_button = ttk.Button(footer,text='Export filtered CSV',command=self.export_csv,bootstyle='secondary-link')
        self.csv_button.grid(row=0,column=1,sticky='w',padx=8)
        self.delete_button = ttk.Button(footer,text='Delete session',command=self.delete,bootstyle='secondary-link')
        self.delete_button.grid(row=0,column=2)
        ttk.Button(footer,text='Clear history',command=self.clear,bootstyle='secondary-link').grid(row=0,column=3)
        for variable in (self.query,self.selection):
            variable.trace_add('write',lambda *_args:self.apply_filter())
        self.refresh()

    def store(self, simulation=None):
        if simulation is None:
            simulation = self.mode.get() == 'Simulation'
        if simulation not in self.stores:
            self.stores[simulation] = history.HistoryStore(simulation)
        return self.stores[simulation]

    def refresh(self):
        try:
            store = self.store()
            self.records = store.list()
            self.warning = ' '.join(store.warnings[:2])
        except (OSError,ValueError) as exc:
            self.records = []
            self.warning = f'History unavailable: {exc}. No maintenance is required to resolve this view.'
        self.apply_filter()
        callback = getattr(self, "on_change", None)
        if callback:
            callback()

    def apply_filter(self):
        previous = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.visible = history.filtered(self.records,self.query.get(),self.selection.get())
        self.csv_button.configure(state='normal' if self.visible else 'disabled')
        stats = history.aggregate(self.records)
        cleanup = f"{stats['removed_bytes']} file bytes removed" if stats['cleanup_measurements'] else "Cleanup bytes: unavailable"
        self.summary.set(f"{self.mode.get()} only · {stats['sessions']} sessions · {stats['tasks_executed']} task results · {stats['needs_review']} sessions need review · {cleanup}")
        for record in self.visible:
            outcome = history.outcome(record)
            state = record['status'].replace('_',' ')
            self.tree.insert('', 'end', iid=record['id'], values=(date_label(record),f'{SYMBOLS[outcome]} {outcome} · {state}',duration_label(record.get('duration_seconds')),len(record['tasks'])), tags=(outcome,))
        self.message.set(self.warning or (f'{len(self.visible)} sessions · Select a session for its report.' if self.visible else (
            'No matching sessions. Change the search or outcome filter.' if self.records else 'No sessions recorded here yet. History appears after you choose to run maintenance; there is no need to run a repair just to fill this view.')))
        if previous and any(r['id']==previous[0] for r in self.visible):
            self.tree.selection_set(previous[0])
            self.tree.focus(previous[0])
            self.tree.see(previous[0])
        self.show_selected()

    def selected(self):
        ids = self.tree.selection()
        return next((r for r in self.records if ids and r['id']==ids[0]),None)

    def show_selected(self):
        record = self.selected()
        self.text.configure(state='normal')
        self.text.delete('1.0','end')
        self.text.insert('end',history.report(record) if record else 'Select a session above to see individual outcomes, findings and retained command output.\n\nHistory and report exports stay on this computer.')
        for index,line in enumerate(self.text.get('1.0','end').splitlines(),start=1):
            if line.startswith('ATTENTION:'):
                self.text.tag_add('attention',f'{index}.0',f'{index}.end')
        self.text.configure(state='disabled')
        self.export_button.configure(state='normal' if record else 'disabled')
        self.delete_button.configure(state='normal' if record and record['status']!='running' else 'disabled')

    def open_record(self, identity, simulation=False):
        self.mode.set('Simulation' if simulation else 'Maintenance')
        self.query.set('')
        self.selection.set('All')
        self.refresh()
        self.notebook.select(self.frame)
        if self.tree.exists(identity):
            self.tree.selection_set(identity)
            self.tree.focus(identity)
            self.tree.see(identity)
            self.show_selected()
        focus_when_mapped(self.tree)

    def export_text(self):
        record = self.selected()
        if not record:
            return
        path = filedialog.asksaveasfilename(parent=self.root,title='Export session report',defaultextension='.txt',initialfile=f"goblin-session-{record['id']}.txt",filetypes=[('Text report','*.txt')])
        if path:
            try:
                history.export_text(record, path)
                self.message.set('Session report exported locally.')
            except OSError as exc:
                self.message.set(f'Could not export report: {exc}')

    def export_csv(self):
        if not self.visible:
            return
        path = filedialog.asksaveasfilename(parent=self.root,title='Export filtered history',defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:
            try:
                history.export_csv(self.visible,path)
                self.message.set('Filtered history exported locally; one row per selected task.')
            except OSError as exc:
                self.message.set(f'Could not export CSV: {exc}')

    def delete(self):
        record = self.selected()
        if record and record['status'] != 'running' and messagebox.askyesno('Delete session?', 'Permanently delete this local session and its recovery copies? Exported files are unaffected.',parent=self.root,default=messagebox.NO):
            try:
                self.store().delete(record['id'])
                self.refresh()
            except (OSError,ValueError) as exc:
                self.message.set(f'Could not delete session: {exc}')

    def clear(self):
        if messagebox.askyesno('Clear history?',f'Permanently clear all {self.mode.get().lower()} history and recovery copies? The other history store and exported files are unaffected.',parent=self.root,default=messagebox.NO):
            try:
                self.store().clear()
                self.refresh()
            except (OSError,ValueError) as exc:
                self.message.set(f'Could not clear history: {exc}')

    def refresh_theme(self, style):
        color = '#805100' if style.theme_use() == 'flatly' else '#f1c16e'
        for tag in ('attention','failed'):
            self.tree.tag_configure(tag,foreground=color)
        self.tree.tag_configure('running',foreground=style.colors.success)
        self.text.tag_configure('attention',foreground=color)
        self.text.configure(background=style.colors.inputbg,foreground=style.colors.fg,
                            selectbackground=style.colors.selectbg,selectforeground=style.colors.selectfg)
