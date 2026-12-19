"""Compact profile controls above the existing Overview task plan."""
import tkinter as tk
from tkinter import messagebox, simpledialog
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ToolTip

from maintenance_profiles import BUILTINS, ProfileStore
from ui_accessibility import publish_name


class ProfileControls:
    def __init__(self, parent, ui, describe_duration, admin_tasks, simulation=False, initial_selection=False):
        self.ui, self.duration, self.admin_tasks = ui, describe_duration, admin_tasks
        self.simulation, self.applying = simulation, False
        self.store = ProfileStore()
        self.saved, self.error = [], ''
        self.mode = tk.StringVar(value='Custom' if initial_selection else 'Full Maintenance')
        self.running_mode = self.mode.get()
        self.description = tk.StringVar()
        self.frame = ttk.Frame(parent)
        self.frame.grid(row=0,column=0,sticky='ew',pady=(0,8))
        self.frame.columnconfigure(1,weight=1)
        ttk.Label(self.frame,text='Profile',style='Caption.TLabel').grid(row=0,column=0,padx=(0,8))
        self.selector = ttk.Combobox(self.frame,textvariable=self.mode,state='readonly',width=24)
        self.selector.grid(row=0,column=1,sticky='w')
        publish_name(self.selector, 'Maintenance profile')
        self.selector.bind('<<ComboboxSelected>>',lambda _event:self.choose())
        self.details_button = ttk.Button(self.frame,text='Plan details',command=self.details,bootstyle='secondary-link')
        self.details_button.grid(row=0,column=2,padx=8)
        self.details_tip = ToolTip(self.details_button,text='',delay=450)
        ui['tooltips'].append(self.details_tip)
        self.save_button = ttk.Button(self.frame,text='Save custom…',command=self.save,style='Quiet.TButton',padding=(10,0))
        self.save_button.grid(row=0,column=3)
        self.label = ttk.Label(self.frame,style='Caption.TLabel',wraplength=900)
        self.label.grid(row=1,column=0,columnspan=4,sticky='w',pady=(6,0))
        self.frame.bind('<Configure>',lambda event:self.label.configure(wraplength=max(260,event.width)))
        self.reload()
        self.describe()

    def reload(self):
        try:
            self.saved = self.store.load()
            self.error = ''
        except (OSError,ValueError) as exc:
            self.saved = []
            self.error = f'Custom profiles unavailable: {exc}'
        self.selector.configure(values=[p.name for p in BUILTINS]+['Saved: '+p.name for p in self.saved])

    @property
    def quick(self):
        return self.mode.get() == 'Quick Check'

    def selected(self):
        return tuple(label for label,var in self.ui['task_vars'].items() if var.get())

    def current(self):
        return next((p for p in BUILTINS if p.name == self.mode.get()),None) or next((p for p in self.saved if 'Saved: '+p.name == self.mode.get()),None)

    def choose(self):
        if self.ui.get('session_active'):
            self.mode.set(self.running_mode)
            return
        profile = self.current()
        if profile is None:
            self.mode.set('Custom')
        elif profile.name != 'Custom' or self.mode.get().startswith('Saved: '):
            self.applying = True
            try:
                for label,var in self.ui['task_vars'].items():
                    var.set(label in profile.tasks)
            finally:
                self.applying = False
        self.applying = True
        try:
            self.ui['update_selection_summary']()
        finally:
            self.applying = False
        self.describe()

    def selection_changed(self):
        if self.applying:
            return
        self.mode.set('Custom')
        self.describe()

    def permissions(self):
        return 'Administrator access required on Run' if set(self.selected()) & self.admin_tasks else 'No application elevation required'

    def notice(self):
        if self.quick:
            return 'No repairs or administrator access required.'
        if self.simulation:
            return 'Simulation only. No changes to your PC.'
        if not self.selected():
            return 'Choose a profile or select individual tasks.'
        return ('Administrator access required' if self.admin_tasks.intersection(self.selected())
                else 'Standard access') + '  ·  Review before running'

    def describe(self):
        profile = self.current()
        purpose = profile.purpose if profile else 'Choose individual operations below.'
        if self.quick:
            summary = 'No repairs or elevation · usually under 35 seconds'
            self.ui['summary_var'].set('Usually under 35 seconds')
        else:
            summary = f'{self.permissions()} · {self.duration(list(self.selected()))}'
        self.description.set(purpose+'\n'+summary+ ('\n'+self.error if self.error else ''))
        self.details_tip.text = self.description.get()
        if self.error:
            self.label.configure(text=self.error)
            self.label.grid()
        else:
            self.label.grid_remove()
        self.ui['run_button'].configure(text='Collect Quick Check →' if self.quick else 'Run selected tasks  →')
        if 'show_plan' in self.ui:
            self.ui['show_plan']()

    def plan_text(self):
        if self.quick:
            return 'Quick Check\n\nRead-only System, Hardware, Storage and Windows diagnostics.\nNo repairs, cleanup, elevation or maintenance-history entry.\nUsually under 35 seconds; provider timeouts can make information unavailable.'
        operations = '\n'.join('• '+label for label in self.selected()) or 'No maintenance tasks selected.'
        return (f'{self.mode.get()}\n\n{(self.current().purpose if self.current() else "Your selected operations.")}\n\n'
                f'Operations, in execution order:\n{operations}\n\n{self.permissions()}.\nApproximate duration: {self.duration(list(self.selected()))}.\n'
                'Times vary with hardware and Windows. Repairs and cleanup can modify the PC. Disk Cleanup may wait for your choices in Windows.\n'
                'Selecting a profile starts nothing; you can change the checkboxes before Run.')

    def details(self):
        messagebox.showinfo('Maintenance profile',self.plan_text(),parent=self.ui['root'])

    def confirm(self, selected):
        handoff = ('\n\nIf Windows asks for administrator permission, this dashboard will close and reopen '
                   'with your selection. Your confirmed plan will start in the administrator dashboard '
                   'after you approve Windows’ prompt. You do not need to press Run again.'
                   if any(task.label in self.admin_tasks for task in selected) else '')
        return messagebox.askyesno('Run this maintenance plan?',self.plan_text()+handoff+'\n\nRun these selected tasks?',parent=self.ui['root'],default='no')

    def save(self):
        if self.ui.get('session_active'):
            return
        if self.simulation:
            messagebox.showinfo('Simulation','Simulation does not save custom profiles.',parent=self.ui['root'])
            return
        if self.quick or not self.selected():
            messagebox.showinfo('Save custom profile','Select at least one maintenance operation to save. Quick Check is already available as a built-in profile.',parent=self.ui['root'])
            return
        name = simpledialog.askstring('Save custom profile','Profile name (1–48 characters):',parent=self.ui['root'])
        if name is None:
            return
        try:
            latest = self.store.load()
            existing = next((p for p in latest if p.name.casefold() == name.strip().casefold()),None)
            if existing and not messagebox.askyesno('Replace custom profile?',f'Replace the locally saved selection “{existing.name}”?',parent=self.ui['root'],default='no'):
                return
            saved = self.store.save(name,self.selected(),replace=existing is not None)
            self.reload()
            self.mode.set('Saved: '+saved.name)
            self.describe()
        except (OSError,ValueError) as exc:
            self.error = f'Could not save custom profile: {exc}'
            self.describe()

    def set_running(self, running):
        if running:
            self.running_mode = self.mode.get()
        self.selector.configure(state='disabled' if running else 'readonly')
        for button in (self.details_button,self.save_button):
            button.configure(state='disabled' if running else 'normal')
