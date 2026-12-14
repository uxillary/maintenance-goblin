"""History view and local export controls, using the existing desktop styles."""
from datetime import datetime
import tkinter as tk
from tkinter import filedialog, messagebox
import ttkbootstrap as ttk

import maintenance_history as history
from ui_accessibility import focus_when_mapped, publish_name, readonly_text
from dashboard_widgets import Panel, Inspector, EmptyState


SYMBOLS = {'successful':'✓', 'failed':'!', 'attention':'!', 'skipped':'–', 'running':'▶', 'partial':'◐'}


def date_label(record):
    try:
        return datetime.fromisoformat(record['started_at']).astimezone().strftime('%d %b %Y · %H:%M')
    except (OverflowError, OSError, ValueError):
        return record['started_at']  # Extreme dates may exceed the platform's local-time range.


def duration_label(seconds):
    if seconds is None:
        return 'Unavailable'
    if seconds<1:
        return '<1 s'
    seconds=int(seconds)
    if seconds<60:
        return f'{seconds}s'
    return f'{seconds//60}m {seconds%60:02d}s'


class HistoryView:
    def __init__(self, notebook, root, simulation=False):
        self.root, self.notebook = root, notebook
        self.frame = ttk.Frame(notebook)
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
        header.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,14))
        self.stat_panels,self.statistics=[],{}
        for column,(key,label) in enumerate((('sessions','Sessions'),('tasks_executed','Task results'),('needs_review','Need review'))):
            header.columnconfigure(column,weight=1,uniform='historystats')
            card=Panel(header,padding=10)
            card.grid(row=0,column=column,sticky='ew',padx=(0 if column==0 else 10,0))
            self.stat_panels.append(card)
            self.statistics[key]=tk.StringVar(value='—')
            ttk.Label(card.body,text=label,style='SurfaceMuted.TLabel').pack(anchor='w')
            ttk.Label(card.body,textvariable=self.statistics[key],style='SurfaceHeading.TLabel',font=('Segoe UI Semibold',23)).pack(anchor='w',pady=(5,0))
        filters = ttk.Frame(self.frame)
        filters.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(0,14))
        filters.columnconfigure(2,weight=1)
        mode = ttk.Combobox(filters,textvariable=self.mode,values=['Maintenance','Simulation'],state='readonly',width=13)
        mode.grid(row=0,column=0,sticky='w')
        publish_name(mode, 'History store: Maintenance or Simulation')
        mode.bind('<<ComboboxSelected>>',lambda _event:self.refresh())
        ttk.Label(filters,text='Search',style='Caption.TLabel').grid(row=0,column=1,padx=(12,8))
        self.search = ttk.Entry(filters,textvariable=self.query,width=12)
        self.search.grid(row=0,column=2,sticky='ew')
        publish_name(self.search, 'Search maintenance history')
        outcomes = ttk.Combobox(filters,textvariable=self.selection,values=['All','Successful','Needs attention','Failed','Interrupted','Partially completed'],state='readonly',width=17)
        outcomes.grid(row=0,column=3,padx=(12,8))
        publish_name(outcomes, 'Filter history by outcome')
        refresh_button=ttk.Button(filters,text='↻',command=self.refresh,style='Quiet.TButton',padding=(8,3))
        refresh_button.grid(row=0,column=4)
        publish_name(refresh_button,'Refresh history')
        self.list_panel = Panel(self.frame,padding=14)
        self.list_panel.configure(width=360,height=220)
        self.list_panel.pack_propagate(False)
        self.list_panel.grid(row=2,column=0,sticky='nsew')
        listing = self.list_panel.body
        listing.columnconfigure(0,weight=1)
        listing.rowconfigure(0,weight=1)
        self.tree = ttk.Treeview(listing,columns=('date','result','duration','tasks'),show='headings',style='Browse.Treeview',selectmode='browse',height=5)
        for name,title,width in [('date','Session',170),('result','Result',160),('duration','Time',72),('tasks','Tasks',50)]:
            self.tree.heading(name,text=title)
            self.tree.column(name,width=width,minwidth=50,stretch=True)
        self.tree.grid(row=0,column=0,sticky='nsew')
        publish_name(self.tree, 'Recorded maintenance sessions')
        scroll = ttk.Scrollbar(listing,command=self.tree.yview,bootstyle='secondary-round')
        scroll.grid(row=0,column=1,sticky='ns')
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind('<<TreeviewSelect>>',lambda _event:self.show_selected())
        self.empty=EmptyState(listing,'history','No sessions yet','Your recorded runs will appear here.')
        self.message_label = ttk.Label(self.frame,textvariable=self.message,style='Caption.TLabel',wraplength=680)
        self.message_label.grid(row=3,column=0,sticky='w',pady=8)
        self.detail_panel = Inspector(self.frame,'Session details','history')
        self.detail_panel.grid(row=4,column=0,sticky='nsew')
        self.text = self.detail_panel.text
        self.report_view=tk.StringVar(value='Results')
        report_selector=ttk.Combobox(self.detail_panel.header,textvariable=self.report_view,values=['Results','Full report'],state='readonly',width=11)
        report_selector.grid(row=0,column=2,rowspan=2,sticky='ne',padx=(10,0))
        report_selector.bind('<<ComboboxSelected>>',lambda _event:self.show_selected())
        publish_name(report_selector,'History report view: Results or Full report')
        readonly_text(self.text, 'Selected session report and retained output')
        footer = ttk.Frame(self.frame)
        footer.grid(row=5,column=0,columnspan=2,sticky='ew',pady=(14,0))
        footer.columnconfigure(1,weight=1)
        self.export_button = ttk.Button(footer,text='Export report…',command=self.export_text,style='Quiet.TButton',padding=(10,3))
        self.export_button.grid(row=0,column=0,sticky='w')
        self.csv_button = ttk.Button(footer,text='Export CSV…',command=self.export_csv,bootstyle='secondary-link')
        self.csv_button.grid(row=0,column=1,sticky='w',padx=8)
        self.delete_button = ttk.Button(footer,text='Delete session',command=self.delete,bootstyle='secondary-link')
        self.delete_button.grid(row=0,column=2)
        ttk.Button(footer,text='Clear history',command=self.clear,bootstyle='secondary-link').grid(row=0,column=3)
        self.summary_label=ttk.Label(self.frame,textvariable=self.summary,style='Caption.TLabel')
        self.summary_label.grid(row=6,column=0,columnspan=2,sticky='w',pady=(8,0))
        for variable in (self.query,self.selection):
            variable.trace_add('write',lambda *_args:self.apply_filter())
        self.refresh()
        self.frame.bind('<Configure>',self.resize)

    def resize(self,event):
        wide = event.width>=1000
        self.frame.columnconfigure(0,weight=1)
        self.frame.columnconfigure(1,weight=3 if wide else 0)
        self.tree.configure(displaycolumns=('date','result') if wide else ('date','result','duration','tasks'))
        self.frame.rowconfigure(2,weight=3 if wide else 2,minsize=110)
        self.frame.rowconfigure(4,weight=0 if wide else 3,minsize=0 if wide else 175)
        self.tree.configure(height=3 if event.height<600 else 6)
        self.summary_label.grid_remove() if event.height<600 else self.summary_label.grid()
        self.message_label.grid_remove() if event.height<600 and not self.warning else self.message_label.grid()
        self.list_panel.grid_configure(padx=(0,18) if wide else 0)
        self.detail_panel.grid_configure(row=2 if wide else 4,column=1 if wide else 0,rowspan=3 if wide else 1)
        self.summary_label.configure(wraplength=max(280,event.width-20))
        self.message_label.configure(wraplength=max(280,event.width*3//5-24) if wide else max(280,event.width-20))

    def store(self, simulation=None):
        if simulation is None:
            simulation = self.mode.get() == 'Simulation'
        if simulation not in self.stores:
            self.stores[simulation] = history.HistoryStore(simulation)
        return self.stores[simulation]

    def refresh(self):
        self.available=True
        try:
            store = self.store()
            self.records = store.list()
            self.warning = ' '.join(store.warnings[:2])
        except (OSError,ValueError) as exc:
            self.available=False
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
        for key,variable in self.statistics.items():
            variable.set(str(stats[key]) if self.available else '—')
        self.summary.set(f'{self.mode.get()} records · Stored on this PC')
        for record in self.visible:
            outcome = history.outcome(record)
            label={'successful':'Successful','failed':'Failed','attention':'Needs review','partial':'Partial','running':'In progress','skipped':'Skipped'}[outcome]
            if record['status']=='interrupted':
                label='Interrupted'
            self.tree.insert('', 'end', iid=record['id'], values=(date_label(record),f'{SYMBOLS[outcome]} {label}',duration_label(record.get('duration_seconds')),len(record['tasks'])), tags=(outcome,))
        self.message.set(self.warning or (f'{len(self.visible)} sessions · Select a session for its report.' if self.visible else (
            'No matching sessions. Try another filter.' if self.records else 'No sessions recorded here yet.')))
        self.message_label.grid_remove() if self.frame.winfo_height()<600 and not self.warning else self.message_label.grid()
        if previous and any(r['id']==previous[0] for r in self.visible):
            self.tree.selection_set(previous[0])
            self.tree.focus(previous[0])
            self.tree.see(previous[0])
        elif self.visible:
            self.tree.selection_set(self.visible[0]['id'])
            self.tree.focus(self.visible[0]['id'])
        if self.visible:
            self.empty.place_forget()
        else:
            self.empty.title_text.set('History needs attention' if self.warning else 'No matching sessions' if self.records else 'No sessions yet')
            self.empty.message_text.set('See the message below for details.' if self.warning else 'Try another search or outcome.' if self.records else 'Your recorded runs will appear here.')
            self.empty.place(relx=.5,rely=.5,anchor='center')
        self.show_selected()

    def selected(self):
        ids = self.tree.selection()
        return next((r for r in self.records if ids and r['id']==ids[0]),None)

    def show_selected(self):
        record = self.selected()
        self.text.configure(state='normal')
        self.text.delete('1.0','end')
        self.detail_panel.title.set(date_label(record) if record else 'Session details')
        if record:
            label=history.outcome(record).replace('attention','Needs review').capitalize()
            self.detail_panel.subtitle.set(f"{label} · {duration_label(record.get('duration_seconds'))} · {len(record['tasks'])} tasks")
            if self.report_view.get()=='Full report':
                self.text.insert('end',history.report(record))
            else:
                self.text.insert('end','SIMULATION\n' if record['simulation'] else 'MAINTENANCE\n','muted')
                for task in record['tasks']:
                    self.text.insert('end',task['label']+'\n','heading')
                    self.text.insert('end',f"{task['status'].capitalize()} · {duration_label(task.get('duration_seconds'))}\n",'muted')
                    attention=task.get('attention') or task['status'] in ('failed','indeterminate')
                    self.text.insert('end',('ATTENTION: ' if attention else '')+task.get('message','')+'\n','attention' if attention else ())
                    if task['status']=='failed':
                        self.text.insert('end','Review its output before considering another run.\n','attention')
                    elif task['status']=='indeterminate':
                        self.text.insert('end','Do not assume a repair succeeded.\n','attention')
                    for stream in ('stdout','stderr'):
                        if attention and task.get(stream):
                            excerpt=task[stream][:1200]
                            self.text.insert('end',f"\n[{stream}]\n{excerpt}\n",'code')
                            if task.get(stream+'_truncated') or len(task[stream])>len(excerpt):
                                self.text.insert('end','[More retained output in Full report]\n','muted')
                self.text.insert('end','\nTiming, exit codes and retained output are in Full report.','muted')
        else:
            self.detail_panel.subtitle.set('Choose a session to explore it.')
            self.text.insert('end','Every run, in one place.\n','heading')
            self.text.insert('end','Select a session for its task results and retained output.\n\nReports stay on this computer.','muted')
        for index,line in enumerate(self.text.get('1.0','end').splitlines(),start=1):
            if line.startswith('ATTENTION:'):
                self.text.tag_add('attention',f'{index}.0',f'{index}.end')
            if record and any(line.startswith(task['label']+' — ') for task in record['tasks']):
                self.text.tag_add('heading',f'{index}.0',f'{index}.end')
            if line.startswith(('Started (UTC):','Ended (UTC):','Duration:','[stdout]','[stderr]')):
                self.text.tag_add('code',f'{index}.0',f'{index}.end')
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
        self.detail_panel.refresh_theme(style)
        self.empty.refresh_theme(style)
        self.list_panel.repaint()
        self.detail_panel.repaint()
