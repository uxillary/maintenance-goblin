"""One native-tool list with contextual guidance and explicit launch controls."""
import threading
import tkinter as tk
from tkinter import messagebox
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ScrolledText

import ui_visuals
from ui_accessibility import focus_when_mapped, publish_name, readonly_text
import windows_toolbox as toolbox
from dashboard_widgets import Panel


class ToolboxView:
    def __init__(self, notebook, root, post, simulation=False):
        self.notebook, self.root, self.post, self.simulation = notebook, root, post, simulation
        self.busy, self.closed, self.images = False, False, {}
        self.frame = ttk.Frame(notebook)
        notebook.add(self.frame,text=' Toolbox ')
        self.frame.columnconfigure(0,weight=1)
        self.frame.rowconfigure(2,weight=3)
        self.frame.rowconfigure(3,weight=0)
        ttk.Label(self.frame,text='NATIVE WINDOWS UTILITIES',style='Eyebrow.TLabel').grid(row=0,column=0,columnspan=2,sticky='w')
        intro = ttk.Label(self.frame,text='Open built-in Windows utilities when you need a closer look. Select a tool for guidance.',style='Caption.TLabel')
        intro.grid(row=1,column=0,columnspan=2,sticky='w',pady=(8,18))
        self.list_panel = Panel(self.frame,padding=14)
        self.list_panel.grid(row=2,column=0,sticky='nsew',padx=(0,18))
        listing = self.list_panel.body
        listing.columnconfigure(0,weight=1)
        listing.rowconfigure(0,weight=1)
        self.tree = ttk.Treeview(listing,columns=('purpose',),displaycolumns=(),show='tree',style='Toolbox.Treeview',selectmode='browse',height=9)
        self.tree.heading('#0',text='Windows utility')
        self.tree.heading('purpose',text='When it helps')
        self.tree.column('#0',width=260,minwidth=180)
        self.tree.column('purpose',width=500,minwidth=100)
        self.tree.grid(row=0,column=0,sticky='nsew')
        publish_name(self.tree, 'Windows utilities and settings')
        scroll = ttk.Scrollbar(listing,command=self.tree.yview)
        scroll.grid(row=0,column=1,sticky='ns')
        self.tree.configure(yscrollcommand=scroll.set)
        for tool in toolbox.TOOLS:
            self.tree.insert('','end',iid=tool.key,text=tool.name,values=(tool.description,))
        self.tree.bind('<<TreeviewSelect>>',lambda _event:self.show_selected())
        self.detail_panel = Panel(self.frame,padding=22)
        self.detail_panel.grid(row=2,column=1,sticky='nsew')
        self.detail_panel.body.columnconfigure(0,weight=1)
        self.detail_panel.body.rowconfigure(2,weight=1)
        self.detail_title = ttk.Label(self.detail_panel.body,text='Choose your tool.',style='Hero.TLabel',wraplength=400)
        self.detail_title.grid(row=0,column=0,sticky='w')
        ttk.Label(self.detail_panel.body,text='GUIDANCE BEFORE YOU OPEN',style='SurfaceEyebrow.TLabel').grid(row=1,column=0,sticky='w',pady=(8,18))
        details = ScrolledText(self.detail_panel.body,wrap='word',font=('Segoe UI',11),height=7)
        details.grid(row=2,column=0,sticky='nsew')
        self.text = details.text
        self.text.configure(state='disabled',padx=12,pady=8)
        readonly_text(self.text, 'Selected Windows utility guidance')
        self.message = tk.StringVar(value='Simulation: external utilities will not open.' if simulation else 'Windows controls its own security prompts. No actions inside utilities are automated.')
        status = ttk.Label(self.frame,textvariable=self.message,style='Caption.TLabel')
        status.grid(row=4,column=0,columnspan=2,sticky='w',pady=(12,0))
        self.open_button = ttk.Button(self.detail_panel.body,text='Open selected tool →',command=self.launch,state='disabled',bootstyle='success',padding=(18,12))
        self.open_button.grid(row=3,column=0,sticky='ew',pady=(18,0))
        def resize(event):
            for label in (intro,status):
                label.configure(wraplength=max(240,event.width-28))
            wide = event.width >= 880
            self.frame.columnconfigure(0,weight=2)
            self.frame.columnconfigure(1,weight=3 if wide else 0)
            self.list_panel.grid_configure(row=2,column=0,padx=(0,18) if wide else 0)
            self.detail_panel.grid_configure(row=2 if wide else 3,column=1 if wide else 0,pady=0 if wide else (12,0))
            self.frame.rowconfigure(3,weight=0 if wide else 2)
            self.tree.configure(height=9 if wide else 4)
            self.detail_title.configure(wraplength=350 if wide else max(240,event.width-60))
        self.frame.bind('<Configure>',resize)
        self.show_selected()

    def selected(self):
        ids = self.tree.selection()
        return toolbox.BY_KEY.get(ids[0]) if ids else None

    def show_selected(self):
        tool = self.selected()
        self.detail_title.configure(text=tool.name if tool else 'Choose your tool.')
        content = (f'{tool.name}\n\n{tool.description}\n\n{tool.guidance}\n\n'
                   f'Windows target: {tool.uri or " ".join(tool.command)}\n\n'
                   'Opening a utility is not a completed diagnostic or proof of system health. Maintenance Goblin does not perform operations inside it.' if tool else 'Select a Windows utility above. Opening Toolbox or selecting a row never launches anything.')
        self.text.configure(state='normal')
        self.text.delete('1.0','end')
        self.text.insert('end',content)
        self.text.configure(state='disabled')
        self.open_button.configure(state='normal' if tool and not self.busy else 'disabled',text=('Simulate opening tool →' if self.simulation else 'Open selected tool →'))

    def open_tool(self, key):
        if key in toolbox.BY_KEY:
            self.notebook.select(self.frame)
            self.tree.selection_set(key)
            self.tree.focus(key)
            self.tree.see(key)
            self.show_selected()
            focus_when_mapped(self.tree)

    def launch(self):
        tool = self.selected()
        if not tool or self.busy or self.closed:
            return
        confirmed = False
        if tool.restart and not self.simulation:
            confirmed = messagebox.askyesno('Windows Memory Diagnostic: restart required',tool.guidance+'\n\nOpen the Windows diagnostic options?',parent=self.root,default='no')
            if not confirmed:
                self.message.set('Windows Memory Diagnostic was not opened. No restart or test was requested.')
                return
        self.busy = True
        self.open_button.configure(state='disabled')
        self.message.set('Requesting '+tool.name+'…')
        def worker():
            try:
                result = toolbox.launch(tool.key,simulation=self.simulation,restart_confirmed=confirmed)
            except Exception:
                result = toolbox.LaunchResult('failed','Windows utility launch unavailable. Try again or open the utility through Windows.')
            if not self.closed:
                self.post(lambda:self.complete(result))
        try:
            threading.Thread(target=worker,daemon=True,name='windows-tool-launch').start()
        except RuntimeError:
            self.complete(toolbox.LaunchResult('failed','Could not start the Windows utility launcher.'))

    def complete(self, result):
        if not self.closed:
            self.busy = False
            self.message.set(result.message)
            self.show_selected()

    def refresh_theme(self, style):
        color = ui_visuals.PALETTES[style.theme_use()][4]
        for tool in toolbox.TOOLS:
            icon = ui_visuals.icon(tool.icon,color,size=24,master=self.root)
            self.images[tool.key] = icon
            self.tree.item(tool.key,image=icon)
        self.text.configure(background=style.colors.inputbg,foreground=style.colors.fg,
            selectbackground=style.colors.selectbg,selectforeground=style.colors.selectfg)
        self.list_panel.repaint()
        self.detail_panel.repaint()

    def close(self):
        self.closed = True
