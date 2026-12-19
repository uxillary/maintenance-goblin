"""Dashboard composition. Execution, persistence and elevation stay in the app."""
import queue
import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ScrolledText, ToolTip

import live_feedback
import ui_accessibility as a11y
import ui_visuals
from dashboard_widgets import AppShell, Panel, BrandArt, UsageMeter, ActivityMeter, UsageRing, CapacityBar, tokens


DESCRIPTIONS = {
    'DISM Health Restore': 'Repair the Windows component store.',
    'SFC Scan': 'Check and repair protected system files.',
    'Check Disk': 'A read-only filesystem diagnostic.',
    'Clear Temp': 'Remove available temporary files.',
    'Disk Cleanup': 'Open Windows’ built-in cleanup tool.',
    'Drive Optimization': 'Let Windows choose the right optimization.',
}


def build_dashboard(root, app):
    style = root.style
    a11y.install_names(root)
    app.configure_readability_styles(style)
    root.geometry(f'{min(1360,root.winfo_screenwidth()-80)}x{min(920,root.winfo_screenheight()-80)}')
    root.minsize(760,660)
    ui = dict(root=root,events=queue.Queue(),histories={key:live_feedback.MetricHistory() for key in ('cpu','ram')},
              sparklines={},metric_rings={},selection_controls=[],tooltips=[],closed=False,
              motion=app.SETTINGS.get('activity_motion',True) and not app.reduced_motion(),images={})
    root.maintenance_ui = ui
    ui['companion_var'] = tk.StringVar(value='Goblin standing by')
    shell = AppShell(root,app.__version__,app.TEST_MODE,app.is_admin(),ui['companion_var'])
    ui['shell'], ui['notebook'] = shell, shell.notebook
    ui['tooltips'].extend(shell.tips)
    nb = shell.notebook
    a11y.keep_notebook_focus_visible(nb)
    panels = []

    def panel(parent,**kwargs):
        widget = Panel(parent,**kwargs)
        panels.append(widget)
        return widget

    overview = ttk.Frame(nb)
    nb.add(overview,text='Overview')
    overview.columnconfigure(0,weight=1)
    overview.rowconfigure(2,weight=1)

    stats = ttk.Frame(overview)
    stats.grid(row=0,column=0,columnspan=2,sticky='ew')
    metric_details = {}
    for column,(key,title,caption) in enumerate((('cpu','CPU usage','Live CPU usage'),('ram','Memory','Physical memory in use'),('storage','System drive','Available storage'))):
        stats.columnconfigure(column,weight=1,uniform='metrics')
        card = panel(stats,padding=16)
        card.grid(row=0,column=column,sticky='nsew',padx=(0 if column==0 else 6,0 if column==2 else 6))
        body = card.body
        body.columnconfigure(0,weight=1)
        heading = ttk.Label(body,text=title,style='SurfaceMuted.TLabel',font=('Segoe UI Semibold',10))
        heading.grid(row=0,column=0,sticky='w')
        ui[key+'_var'] = tk.StringVar(value='—')
        ui[key+'_detail_var'] = tk.StringVar()
        value_label = ttk.Label(body,textvariable=ui[key+'_var'],style='Metric.TLabel')
        value_label.grid(row=1,column=0,sticky='w',pady=(2,0))
        detail = ttk.Label(body,textvariable=ui[key+'_detail_var'],style='SurfaceMuted.TLabel')
        detail.grid(row=2,column=0,sticky='w')
        metric_details[key] = (card,detail,value_label,heading)
        ring = UsageRing(body,key)
        ui['metric_rings'][key] = ring
        ring.grid(row=0,column=1,rowspan=3,sticky='e')
        if key in ui['histories']:
            chart = live_feedback.Sparkline(body,ui['histories'][key],background=style.colors.inputbg)
            chart.configure(height=42,width=100)
            chart.grid(row=3,column=0,columnspan=2,sticky='ew',pady=(10,0))
            ui['sparklines'][key] = chart
        else:
            capacity = CapacityBar(body)
            capacity.configure(height=16)
            capacity.grid(row=3,column=0,columnspan=2,sticky='ew',pady=(10,0))
            ui['storage_meter'] = capacity
            ui['storage_split_var'] = tk.StringVar()
            split = ttk.Label(body,textvariable=ui['storage_split_var'],style='SurfaceMuted.TLabel')
            split.grid(row=4,column=0,columnspan=2,sticky='w',pady=(6,0))
        explanation = ('Used and free capacity on the system drive. Usage is not a disk-health result.' if key=='storage' else
                       caption+'. Sampled every 2 seconds, with up to 60 seconds of history. Gaps mean unavailable data.')
        ui['tooltips'].append(ToolTip(card,text=explanation,delay=500))

    hero = panel(overview,padding=12)
    hero.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(14,18))
    hero.body.columnconfigure(2,weight=1)
    art = BrandArt(hero.body,size=56,style='Surface.TLabel')
    art.grid(row=0,column=0,rowspan=2,padx=(4,14))
    ttk.Label(hero.body,text='Quick Check',style='SurfaceHeading.TLabel').grid(row=0,column=1,sticky='sw')
    ttk.Label(hero.body,text='Read-only diagnostics  ·  No changes to your PC',style='SurfaceMuted.TLabel').grid(row=1,column=1,sticky='nw',pady=(3,0))
    traces = tk.Canvas(hero.body,width=1,height=52,highlightthickness=0,borderwidth=0,takefocus=False)
    traces.grid(row=0,column=2,rowspan=2,sticky='ew',padx=(32,12))
    def draw_traces(_event=None):
        c = tokens(style.theme_use())
        traces.configure(background=c['surface'])
        traces.delete('all')
        w = traces.winfo_width()
        if w<140:
            return
        # Static circuit traces distinguish the shortcut from live measurements.
        for y,start,end,bend in ((8,.16,.92,14),(26,.02,.82,0),(44,.27,.98,-14)):
            x1,x2 = int(start*w),int(end*w)
            mid = int(w*.53) - abs(bend)
            traces.create_line(x1,y,mid,y,mid+abs(bend),y+bend,x2,y+bend,fill=c['border'],width=2)
            for x,cy in ((x1,y),(x2,y+bend)):
                traces.create_oval(x-3,cy-3,x+3,cy+3,fill=c['surface'],outline=c['accent'] if y==26 else c['muted'])
    traces.bind('<Configure>',draw_traces)
    def quick_check():
        # The shortcut is independent of the editable maintenance plan.
        diagnostics.refresh()
        shell.navigate(4)
    quick_button = ttk.Button(hero.body,text='Run Quick Check  →',command=quick_check,style='Quiet.TButton',padding=(16,6))
    quick_button.grid(row=0,column=3,rowspan=2,padx=(18,4))
    ui['plan_controls'] = [quick_button]

    # Plan: native checkboxes inside visual task cards, with one scroll surface.
    plan = ttk.Frame(overview)
    plan.grid(row=2,column=0,sticky='nsew',padx=(0,18))
    plan.columnconfigure(0,weight=1)
    plan.rowconfigure(1,weight=1)
    plan_title = ttk.Frame(plan)
    plan_title.grid(row=0,column=0,columnspan=2,sticky='ew',pady=(0,12))
    plan_title.columnconfigure(0,weight=1)
    ttk.Label(plan_title,text='Maintenance plan',font=('Segoe UI Semibold',16)).grid(row=0,column=0,sticky='w')
    select_all = ttk.Button(plan_title,text='Select all',bootstyle='secondary-link',padding=(4,4))
    select_all.grid(row=0,column=1,padx=(8,8))
    select_none = ttk.Button(plan_title,text='Clear',bootstyle='secondary-link',padding=(4,4))
    select_none.grid(row=0,column=2)
    quick_shortcut = ttk.Button(plan_title,text='Quick Check  →',command=quick_check,style='Quiet.TButton',padding=(10,0))
    quick_shortcut.grid(row=0,column=3,padx=(12,0))
    ui['tooltips'].append(ToolTip(quick_shortcut,text='Read-only diagnostics. Your plan stays selected.',delay=350))
    ui['plan_controls'].extend((select_all,select_none,quick_shortcut))
    canvas = tk.Canvas(plan,highlightthickness=0,borderwidth=0,background=style.colors.bg)
    canvas.grid(row=1,column=0,sticky='nsew')
    scrollbar = ttk.Scrollbar(plan,command=canvas.yview,bootstyle='secondary-round')
    scrollbar.grid(row=1,column=1,sticky='ns',padx=(6,0))
    def set_scroll(first,last):
        scrollbar.set(first,last)
        if float(first) <= 0 and float(last) >= 1:
            scrollbar.grid_remove()
        else:
            scrollbar.grid()
    canvas.configure(yscrollcommand=set_scroll)
    task_list = ttk.Frame(canvas)
    task_list.columnconfigure(0,weight=1,uniform='taskcards')
    task_list.columnconfigure(1,weight=1,uniform='taskcards')
    window = canvas.create_window((0,0),window=task_list,anchor='nw')
    canvas.bind('<Configure>',lambda event:canvas.itemconfigure(window,width=event.width))
    task_list.bind('<Configure>',lambda _event:canvas.configure(scrollregion=canvas.bbox('all')))
    ui['task_canvas'] = canvas
    def scroll(event):
        delta = getattr(event,'delta',0)
        if delta:
            canvas.yview_moveto((canvas.canvasy(0)+(-1 if delta>0 else 1)*48*max(1,abs(delta)//120))/max(1,task_list.winfo_height()))
        return 'break'
    canvas.bind('<MouseWheel>',scroll)

    ui['task_vars'],ui['task_status_vars'] = {},{}
    def selection_summary():
        if ui.get('session_active'):
            return
        selected = [name for name,var in ui['task_vars'].items() if var.get()]
        count = len(selected)
        ui['summary_var'].set(f"{count} {'task' if count==1 else 'tasks'} selected" +
                              (f"  ·  {app.estimate_total_duration(selected)}" if selected else ""))
        if ui.get('phase') in ('finished','stopped','attention'):
            # A changed plan must not inherit checkmarks or progress from the last run.
            app.set_session_phase(ui,'idle')
            ui['console_frame'].grid_remove()
            for name,status in ui['task_status_vars'].items():
                status.set(app.TASK_READY_GUIDANCE[name])
        ui['status_var'].set('Simulation ready' if app.TEST_MODE else 'Ready for review')
        if 'profile_controls' in ui:
            ui['profile_controls'].selection_changed()
    ui['update_selection_summary'] = selection_summary
    task_cards, task_texts, task_headers = [],[],[]
    for index,task in enumerate(app.TASKS):
        card = panel(task_list,padding=12)
        card.grid(row=2+index//2,column=index%2,sticky='nsew',padx=(0,6) if index%2==0 else (6,0),pady=(0,12))
        task_cards.append(card)
        body = card.body
        body.columnconfigure(1,weight=1)
        body.columnconfigure(2,minsize=24)
        body.rowconfigure(0,minsize=26)
        var = tk.BooleanVar(value=not app.INITIAL_SELECTION or task.label in app.INITIAL_SELECTION)
        status = tk.StringVar(value=app.TASK_READY_GUIDANCE[task.label])
        ui['task_vars'][task.label],ui['task_status_vars'][task.label] = var,status
        icon = ttk.Label(body,style='Surface.TLabel')
        icon.grid(row=0,column=0,sticky='w',padx=(0,10))
        title = ttk.Label(body,text=task.label,style='Surface.TLabel',font=('Segoe UI Semibold',11),
                          anchor='w',justify='left',wraplength=170)
        title.grid(row=0,column=1,sticky='w')
        selector = ttk.Checkbutton(body,variable=var,bootstyle='success',takefocus=True,
                                   padding=0,width=0)
        selector.grid(row=0,column=2,sticky='e',padx=(12,0))
        selector.configure(style='Task.TCheckbutton')
        task_headers.append((card,title,selector))
        a11y.publish_name(selector,'Select '+task.label)
        ui['selection_controls'].append(selector)
        description = ttk.Label(body,text=DESCRIPTIONS[task.label],style='SurfaceMuted.TLabel',wraplength=260)
        description.grid(row=1,column=0,columnspan=3,sticky='w',pady=(7,6))
        display = tk.StringVar()
        state_label = ttk.Label(body,textvariable=display,style='SurfaceMuted.TLabel')
        state_label.grid(row=2,column=0,columnspan=3,sticky='w')
        task_texts.append((card,description,state_label))
        def render(*_args,source=status,target=display,label=state_label,chosen=var,
                   glyph=icon,heading=title,name=ui_visuals.TASK_ICONS[task.label],item=card):
            value = source.get()
            state = value.split(' ·')[0].lower()
            symbol = {'queued':'○','running':'▶','successful':'✓','failed':'!','skipped':'–','indeterminate':'?'}.get(state,'◷')
            c = tokens(style.theme_use())
            warning = state in ('failed','indeterminate') or 'findings' in value
            ink = 'amber' if warning else 'blue' if state=='running' else 'accent' if chosen.get() else 'muted'
            label.configure(foreground=c[ink] if warning or state in ('successful','running') else c['muted'])
            heading.configure(foreground=c['fg' if chosen.get() else 'muted'])
            glyph.configure(image=task_icon(name,ink))
            item.set_active(state=='running')
            target.set(f"{symbol}  {value.replace('Typical: ', '')}")
        status.trace_add('write',render)
        var.trace_add('write',render)
        ui.setdefault('status_renderers',[]).append(render)
        # Delegate card clicks to the actual checkbox so the disabled state,
        # keyboard controls and variable traces all follow the same path.
        def toggle_card(event,control=selector,item=card):
            inside = (0<=event.x_root-item.winfo_rootx()<item.winfo_width() and
                      0<=event.y_root-item.winfo_rooty()<item.winfo_height())
            if inside and not control.instate(['disabled']):
                control.invoke()
        for hit in (card,card.backdrop,body,icon,title,description,state_label):
            hit.configure(cursor='hand2')
            hit.bind('<ButtonRelease-1>',toggle_card)
        card.bind('<Enter>',lambda _event,item=card:item.set_hover(not ui.get('session_active')))
        card.bind('<Leave>',lambda _event,item=card:item.set_hover(False))
        explanation = DESCRIPTIONS[task.label]+' '+('Requests administrator access on Run.' if task.label in app.ADMIN_TASKS else 'No application elevation required.')
        tip = ToolTip(title,text=explanation,delay=500)
        ui['tooltips'].append(tip)
        selector.bind('<FocusIn>',lambda _event,tip=tip:tip.show_tip(),add='+')
        selector.bind('<FocusOut>',lambda _event,tip=tip:tip.hide_tip(),add='+')
        def reveal(_event,item=card):
            top = item.winfo_y()
            if top < canvas.canvasy(0) or top+item.winfo_height()>canvas.canvasy(0)+canvas.winfo_height():
                canvas.yview_moveto(max(0,top-6)/max(1,task_list.winfo_height()))
        selector.bind('<FocusIn>',reveal,add='+')
    def select_tasks(selected):
        if not ui.get('session_active'):
            for var in ui['task_vars'].values():
                var.set(selected)
    ui['select_tasks'] = select_tasks
    select_all.configure(command=lambda:select_tasks(True))
    select_none.configure(command=lambda:select_tasks(False))

    # Session panel stays alongside the plan on wide windows, below it on compact ones.
    session = panel(overview,padding=20)
    ui['session_panel'] = session
    session.grid(row=2,column=1,sticky='nsew')
    action = session.body
    action.columnconfigure(0,weight=1)
    ui['action_frame'] = action
    session_title = ttk.Label(action,text='SESSION',style='SurfaceEyebrow.TLabel')
    session_title.grid(row=0,column=0,sticky='w')
    session_heading = ttk.Label(action,text='Selected plan',style='SurfaceHeading.TLabel',wraplength=245)
    session_heading.grid(row=1,column=0,sticky='w',pady=(10,6))
    ui['status_var'] = tk.StringVar(value='Simulation ready' if app.TEST_MODE else 'Ready for maintenance')
    ui['summary_var'] = tk.StringVar()
    ui['current_elapsed_var'] = tk.StringVar(value='No task running')
    ui['session_elapsed_var'] = tk.StringVar(value='Session elapsed: 0s')
    status_label = ttk.Label(action,textvariable=ui['status_var'],style='Surface.TLabel',wraplength=245)
    status_label.grid(row=2,column=0,sticky='ew',pady=(0,6))
    summary_label = ttk.Label(action,textvariable=ui['summary_var'],style='SurfaceMuted.TLabel',wraplength=245)
    summary_label.grid(row=3,column=0,sticky='ew')
    ui['activity_section'] = activity_section = ttk.Frame(action,style='Surface.TFrame')
    activity_section.grid(row=4,column=0,sticky='ew',pady=(12,0))
    activity_section.columnconfigure(0,weight=1)
    timing_label = ttk.Label(activity_section,textvariable=ui['current_elapsed_var'],style='SurfaceMuted.TLabel',wraplength=245)
    timing_label.grid(row=0,column=0,sticky='w')
    ttk.Label(activity_section,textvariable=ui['session_elapsed_var'],style='SurfaceMuted.TLabel').grid(row=1,column=0,sticky='w',pady=(2,6))
    activity_section.grid_remove()
    steps = ttk.Frame(action,style='Surface.TFrame')
    steps.grid(row=5,column=0,sticky='ew',pady=(18,8))
    step_icons = {}
    for index,name in enumerate(ui['task_vars']):
        steps.columnconfigure(index,weight=1,uniform='steps')
        step = ttk.Label(steps,style='Surface.TLabel')
        step.grid(row=0,column=index)
        step_icons[name] = step
        ui['tooltips'].append(ToolTip(step,text=name,delay=350))
    progress_label = ttk.Label(action,text='Tasks finished',style='SurfaceMuted.TLabel')
    progress_label.grid(row=5,column=0,sticky='w',pady=(18,6))
    ui['progress'] = UsageMeter(action,maximum=6)
    ui['progress'].grid(row=6,column=0,sticky='ew')
    ui['session_notice_var'] = tk.StringVar()
    notice = ttk.Label(action,textvariable=ui['session_notice_var'],style='SurfaceMuted.TLabel',wraplength=245)
    notice.grid(row=7,column=0,sticky='ew',pady=(14,12))
    ui['run_button'] = run_button = ttk.Button(action,text='Run selected tasks  →',command=lambda:app.run_selected_tasks(ui),style='Primary.TButton',padding=(16,6))
    run_button.grid(row=8,column=0,sticky='ew')
    ui['stop_button'] = ttk.Button(action,text='Stop after current task',state='disabled',command=lambda:app.stop_after_current(ui),style='Quiet.TButton',padding=(12,6))
    ui['stop_button'].grid(row=8,column=0,sticky='ew')
    ui['last_session_var'] = tk.StringVar(value='No recorded maintenance yet.')
    recent_label = ttk.Label(action,textvariable=ui['last_session_var'],style='SurfaceMuted.TLabel',wraplength=245)
    action.rowconfigure(10,weight=1)
    recent_label.grid(row=10,column=0,sticky='sew',pady=(14,6))
    last_report = ttk.Button(action,text='View last report  →',state='disabled',style='Quiet.TButton',padding=(10,0))
    last_report.grid(row=11,column=0,sticky='w')

    console = panel(plan,padding=10)
    console.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(8,0))
    console.grid_remove()
    ui['console_frame'] = console
    console.body.columnconfigure(0,weight=1)
    ttk.Label(console.body,text='LIVE ACTIVITY · SIMULATED' if app.TEST_MODE else 'LIVE ACTIVITY',style='SurfaceEyebrow.TLabel').grid(row=0,column=0,sticky='w')
    ttk.Button(console.body,text='Full logs  ↗',command=lambda:shell.navigate(1),bootstyle='secondary-link',padding=0).grid(row=0,column=1,sticky='e')
    ui['task_progress_var'] = tk.StringVar()
    ttk.Label(console.body,textvariable=ui['task_progress_var'],style='SurfaceHeading.TLabel').grid(row=0,column=0,sticky='e',padx=(0,12))
    ui['activity'] = ActivityMeter(console.body)
    ui['activity'].grid(row=2,column=0,columnspan=2,sticky='ew',pady=(6,6))
    preview = tk.Text(console.body,height=2,font=('Cascadia Mono',9),wrap='word',borderwidth=0,padx=0,pady=4,state='disabled')
    preview.grid(row=3,column=0,columnspan=2,sticky='ew')
    a11y.readonly_text(preview,'Recent maintenance activity')
    ui['preview'] = preview

    # Logs and settings keep their existing operations inside the shared shell.
    logs = ttk.Frame(nb)
    nb.add(logs,text='Logs')
    logs.columnconfigure(0,weight=1)
    logs.rowconfigure(1,weight=1)
    log_header = ttk.Frame(logs)
    log_header.grid(row=0,column=0,sticky='ew',pady=(0,14))
    log_header.columnconfigure(0,weight=1)
    ttk.Label(log_header,text='SESSION OUTPUT',style='Eyebrow.TLabel').grid(row=0,column=0,sticky='w')
    ttk.Button(log_header,text='Export report…',command=lambda:app.export_report(log_text),style='Quiet.TButton',padding=(16,4)).grid(row=0,column=1)
    log_panel = panel(logs)
    log_panel.grid(row=1,column=0,sticky='nsew')
    output = ScrolledText(log_panel.body,wrap='word',font=('Cascadia Mono',10))
    output.pack(fill='both',expand=True)
    log_text = output.text
    log_text.configure(padx=14,pady=12,state='normal')
    log_text.insert('end','Waiting for session output…\n')
    log_text.configure(state='disabled')
    a11y.readonly_text(log_text,'Maintenance log output')
    ui['log_text'] = log_text
    ui['log'] = app.UIThreadLogger(ui['events'],log_text,preview,ui)

    settings = ttk.Frame(nb)
    nb.add(settings,text='Settings')
    settings.columnconfigure(0,weight=1)
    from config_manager import LOAD_ERRORS
    root.settings_status = tk.StringVar(value=LOAD_ERRORS.get('settings.json','Preferences are stored on this computer.'))
    settings_status = ttk.Label(settings,textvariable=root.settings_status,style='Caption.TLabel',wraplength=620)
    settings_status.grid(row=0,column=0,sticky='w',pady=(0,18))
    appearance = panel(settings,padding=22)
    appearance.grid(row=1,column=0,sticky='ew',pady=(0,14))
    appearance.body.columnconfigure(0,weight=1)
    ttk.Label(appearance.body,text='Appearance',style='SurfaceHeading.TLabel').grid(row=1,column=0,sticky='w',pady=(6,12))
    theme_var = tk.StringVar(value=app.THEME_NAMES[style.theme_use()])
    theme_selector = ttk.Combobox(appearance.body,textvariable=theme_var,values=list(app.THEME_NAMES.values()),state='readonly',width=18)
    theme_selector.grid(row=1,column=1,sticky='e')
    theme_selector.bind('<<ComboboxSelected>>',lambda _event:app.apply_theme(style,next(name for name,title in app.THEME_NAMES.items() if title==theme_var.get()),root))
    a11y.publish_name(theme_selector,'Application theme')
    ui['theme_selector'] = theme_selector
    companion_var = tk.BooleanVar(value=app.SETTINGS.get('companion',True))
    motion_var = tk.BooleanVar(value=ui['motion'])
    def update_preferences(persist=True):
        ui['motion'] = motion_var.get() and not app.reduced_motion()
        if ui['motion'] and ui.get('session_active') and str(ui['activity'].cget('mode'))=='indeterminate':
            app.start_activity(ui)
        elif not ui['motion']:
            ui['activity'].stop()
        shell.show_companion = companion_var.get()
        if companion_var.get() and not shell.compact:
            shell.companion.grid()
        else:
            shell.companion.grid_remove()
        if persist and not app.TEST_MODE:
            app.SETTINGS.update(companion=companion_var.get(),activity_motion=motion_var.get())
            app.persist_settings(root)
    ttk.Checkbutton(appearance.body,text='Show goblin status',variable=companion_var,command=update_preferences,bootstyle='success').grid(row=2,column=0,sticky='w',pady=6)
    ttk.Checkbutton(appearance.body,text='Animate activity indicator',variable=motion_var,command=update_preferences,bootstyle='success').grid(row=3,column=0,sticky='w',pady=6)
    ui['motion_var'],ui['update_preferences'] = motion_var,update_preferences
    update_preferences(persist=False)
    startup = panel(settings,padding=22)
    startup.grid(row=2,column=0,sticky='ew',pady=(0,14))
    startup.body.columnconfigure(0,weight=1)
    ttk.Label(startup.body,text='Open dashboard at sign-in',style='SurfaceHeading.TLabel').grid(row=1,column=0,sticky='w',pady=(0,6))
    ttk.Label(startup.body,text='Maintenance stays off until you start it.',style='SurfaceMuted.TLabel').grid(row=2,column=0,sticky='w')
    autostart_var = tk.BooleanVar(value=app.SETTINGS.get('autostart',False) or app.autostart.is_enabled())
    def set_autostart():
        if app.TEST_MODE:
            return
        try:
            (app.autostart.enable_autostart if autostart_var.get() else app.autostart.disable_autostart)()
        except OSError as exc:
            autostart_var.set(app.autostart.is_enabled())
            root.settings_status.set(f'Could not change sign-in startup: {exc}')
            return
        app.SETTINGS['autostart'] = autostart_var.get()
        app.persist_settings(root)
    switch = ttk.Checkbutton(startup.body,variable=autostart_var,command=set_autostart,bootstyle='success-round-toggle')
    switch.grid(row=1,column=1,rowspan=2,sticky='e',padx=(12,0))
    a11y.publish_name(switch,'Open the dashboard when you sign in')
    extras = panel(settings,padding=22)
    extras.grid(row=3,column=0,sticky='ew')
    extras.body.columnconfigure(0,weight=1)
    gallery_art = BrandArt(extras.body,size=46,style='Surface.TLabel')
    gallery_art.configure(text='  Goblin Gallery',compound='left',font=('Segoe UI Semibold',12))
    gallery_art.grid(row=0,column=0,sticky='w')
    ttk.Button(extras.body,text='View achievements  →',command=lambda:app.achievements.show_gallery(root,app.ICON_PATH),style='Quiet.TButton').grid(row=0,column=1,padx=(12,0))

    history = app.HistoryView(nb,root,simulation=app.TEST_MODE)
    diagnostics = app.DiagnosticsView(nb,root,lambda callback:app.post_ui(ui,callback))
    toolbox = app.ToolboxView(nb,root,lambda callback:app.post_ui(ui,callback),simulation=app.TEST_MODE)
    ui.update(history_view=history,history_store=history.store(app.TEST_MODE),diagnostics_view=diagnostics,toolbox_view=toolbox)
    diagnostics.open_toolbox = toolbox.open_tool
    profiles = app.ProfileControls(task_list,ui,app.estimate_total_duration,app.ADMIN_TASKS,simulation=app.TEST_MODE,initial_selection=bool(app.INITIAL_SELECTION))
    profiles.frame.grid_configure(columnspan=2,pady=(0,12))
    profiles.frame.lower(task_cards[0])
    ui['profile_controls'],ui['confirm_plan'] = profiles,profiles.confirm
    session_heading.configure(textvariable=profiles.mode)
    task_icons = {}
    def task_icon(name,ink,size=34):
        key = (name,ink,size)
        if key not in task_icons:
            c = tokens(style.theme_use())
            tile = c['selected'] if ink=='accent' else c['bg']
            task_icons[key] = ui_visuals.icon(name,c[ink],size,root,tile)
        return task_icons[key]

    def show_plan():
        idle = ui.get('phase','idle')=='idle'
        running = ui.get('phase')=='working'
        compact = ui.get('compact_layout')
        if compact and running and root.winfo_height()<800:
            stats.grid_remove()
        else:
            stats.grid()
        if root.winfo_height()<850 or compact or not idle:
            hero.grid_remove()
            quick_shortcut.grid()
            plan.grid_configure(pady=(14,0))
            if not compact:
                session.grid_configure(pady=(14,0))
        else:
            hero.grid()
            quick_shortcut.grid_remove()
            plan.grid_configure(pady=0)
            session.grid_configure(pady=0)
        for widget in (recent_label,last_report):
            widget.grid_remove() if compact or running or root.winfo_height()<760 else widget.grid()
        for widget in (session_title,session_heading):
            widget.grid_remove() if compact or (running and root.winfo_height()<760) else widget.grid()
        if running:
            run_button.grid_remove()
            ui['stop_button'].grid()
        else:
            ui['stop_button'].grid_remove()
            run_button.grid()
        ui['activity'].grid() if running else ui['activity'].grid_remove()
        if idle and not compact and not profiles.quick:
            for name,step in step_icons.items():
                ink = 'accent' if ui['task_vars'][name].get() else 'muted'
                step.configure(image=task_icon(ui_visuals.TASK_ICONS[name],ink,32))
            steps.grid()
        else:
            steps.grid_remove()
        progress_label.grid_remove() if idle or compact else progress_label.grid()
        ui['progress'].grid_remove() if idle else ui['progress'].grid()
        if idle:
            if profiles.quick:
                ui['status_var'].set('Read-only diagnostics')
            elif not profiles.selected():
                ui['status_var'].set('Select a task to continue')
            ui['session_notice_var'].set(profiles.notice())
            run_button.configure(state='normal' if profiles.quick or profiles.selected() else 'disabled')
    ui['show_plan'] = show_plan
    for var in ui['task_vars'].values():
        var.trace_add('write',lambda *_args:selection_summary())
    selection_summary()
    # Custom order passed through elevation must keep the Custom profile label.
    if not app.INITIAL_SELECTION:
        profiles.mode.set('Full Maintenance')
        profiles.describe()
    def reveal_profile(_event):
        canvas.yview_moveto(0)
    pending = [task_list]
    while pending:
        widget = pending.pop()
        pending.extend(widget.winfo_children())
        widget.bind('<MouseWheel>',scroll)
    for widget in profiles.frame.winfo_children():
        widget.bind('<FocusIn>',reveal_profile,add='+')

    def refresh_last():
        try:
            store = history.store(False)
            records = [record for record in store.list() if record['status']!='running']
            if records:
                latest = records[0]
                from history_view import date_label
                ui['last_session_var'].set(f"Last maintenance: {date_label(latest)} · {latest['status'].replace('_',' ')} · {app.maintenance_history.outcome(latest)}")
                last_report.configure(text='View last report  →',state='normal',command=lambda:history.open_record(latest['id']))
            else:
                ui['last_session_var'].set('Maintenance history unavailable. See History for details.' if store.warnings else 'No recorded maintenance yet.')
                last_report.configure(text='Open history  →',state='normal',command=lambda:shell.navigate(3))
        except (OSError,ValueError):
            ui['last_session_var'].set('Maintenance history unavailable. See History for details.')
            last_report.configure(state='disabled')
    history.on_change = refresh_last
    ui['refresh_history'] = history.refresh
    refresh_last()
    ui['os_var'] = tk.StringVar()

    def refresh_visuals():
        c = tokens(style.theme_use())
        shell.refresh()
        draw_traces()
        for widget in panels:
            widget.repaint()
        capacity.redraw()
        for key,ink in (('cpu','accent'),('ram','blue'),('storage','violet')):
            metric_details[key][3].configure(foreground=c[ink])
        ui['progress'].redraw()
        ui['activity'].redraw()
        canvas.configure(background=c['bg'])
        task_icons.clear()
        for name in ui_visuals.TASK_ICONS.values():
            ui['images'][name] = task_icon(name,'accent')
        show_plan()
        # Keep a local icon for each destination as well as the task symbols.
        for name in AppShell.ICONS:
            ui['images'][name] = ui_visuals.icon(name,c['accent'],size=20,master=root)
        for key,chart in ui['sparklines'].items():
            chart.configure(background=c['surface'])
            chart.stroke = c['blue'] if key=='ram' else c['accent']
            chart.muted = c['border']
            chart.redraw()
        for ring in ui['metric_rings'].values():
            ring.redraw()
        for render in ui.get('status_renderers',[]):
            render()
        for view in (history,diagnostics,toolbox):
            view.refresh_theme(style)
        for text in (preview,log_text):
            text.configure(background=c['surface'],foreground=c['fg'],insertbackground=c['fg'],selectbackground=c['selected'],selectforeground=c['fg'])
    root.refresh_visuals = refresh_visuals

    def resize(_event=None):
        compact = root.winfo_width()<1160
        short = root.winfo_height()<760
        if ui.get('compact_layout') != compact:
            ui['compact_layout'] = compact
            if compact:
                plan.grid_configure(row=2,column=0,columnspan=2,padx=0)
                session.grid_configure(row=3,column=0,columnspan=2,pady=(12,0))
                overview.columnconfigure(1,weight=0,minsize=0)
                status_label.grid_configure(row=0,column=0,pady=(0,4))
                summary_label.grid_configure(row=1,column=0)
                notice.grid_configure(row=2,column=0,pady=(8,0))
                ui['progress'].grid_configure(row=3,column=0,pady=(8,0),padx=(0,18))
                activity_section.grid_configure(row=4,column=0,columnspan=2,pady=(4,0))
                if not ui.get('session_active'):
                    activity_section.grid_remove()
                run_button.grid_configure(row=0,column=1,rowspan=4,padx=(18,0),sticky='e')
                ui['stop_button'].grid_configure(row=0,column=1,rowspan=4,padx=(18,0),sticky='e')
                action.columnconfigure(1,weight=0)
            else:
                plan.grid_configure(row=2,column=0,columnspan=1,padx=(0,18))
                session.grid_configure(row=2,column=1,columnspan=1,pady=0)
                overview.columnconfigure(1,weight=0,minsize=300)
                for widget,row in ((status_label,2),(summary_label,3),(activity_section,4),(ui['progress'],6),
                                   (notice,7),(run_button,8),(ui['stop_button'],8)):
                    widget.grid_configure(row=row,column=0,columnspan=1,rowspan=1)
                status_label.grid_configure(pady=(0,6))
                ui['progress'].grid_configure(pady=0,padx=0)
                notice.grid_configure(pady=(14,12))
                run_button.grid_configure(padx=0,sticky='ew')
                ui['stop_button'].grid_configure(padx=0,sticky='ew')
                activity_section.grid_configure(pady=(12,0))
                if not ui.get('session_active'):
                    activity_section.grid_remove()
        action.pack_configure(pady=12 if compact or short else 20)
        show_plan()
        # Reflow card labels for the allocated viewport and current font metrics.
        narrow = root.winfo_width()<1000
        for key,(card,detail,value,heading) in metric_details.items():
            ring = ui['metric_rings'][key]
            ring.grid_remove() if narrow else ring.grid()
            detail.configure(wraplength=max(155,card.winfo_width()-32-(0 if narrow else 92)))
            font_size = 18 if narrow else 22 if compact or root.winfo_width()<1280 else 26
            value.configure(font=('Segoe UI Semibold',font_size-2 if key=='storage' else font_size))
            card.body.pack_configure(padx=12 if narrow else 16,pady=10 if short else 16)
        for chart in ui['sparklines'].values():
            chart.configure(height=30 if short else 42)
        split.grid_remove() if short else split.grid()
        profiles.frame.grid_configure(pady=(0,8 if short else 12))
        for index,(card,description,state_label) in enumerate(task_texts):
            card.body.pack_configure(pady=8 if short else 12)
            card.grid_configure(pady=(0,0 if index>=len(task_texts)-2 else 8 if short else 12))
            description.grid_configure(pady=(2,2) if short else (7,6))
            width = max(120,card.winfo_width()-28)
            description.configure(wraplength=width)
            state_label.configure(wraplength=width)
        for card,title,selector in task_headers:
            title.configure(wraplength=max(90,card.winfo_width()-24-48-selector.winfo_reqwidth()-12))
        # A sidebar must not request a new width from its previous allocation:
        # wrapping to that allocation makes grid alternate between two widths.
        allocated = max(180,action.winfo_width()-run_button.winfo_reqwidth()-30) if compact else 245
        for label in (status_label,summary_label,notice,timing_label,recent_label):
            label.configure(wraplength=allocated)
        settings_status.configure(wraplength=max(280,settings.winfo_width()-20))
        shell.title.configure(font=('Segoe UI Semibold',21 if compact else 24))
    def on_root_resize(event):
        if event.widget==root:
            resize()
    root.bind('<Configure>',on_root_resize,add='+')
    # Child allocations settle after the root's Configure event.
    overview.bind('<Configure>',resize,add='+')
    for index in range(6):
        root.bind(f'<Alt-Key-{index+1}>',lambda _event,index=index:shell.navigate(index))
    nb.enable_traversal()
    def teardown(event):
        if event.widget!=root:
            return
        ui['closed'] = True
        diagnostics.close()
        toolbox.close()
        for key in ('sample_job','events_job','timer_job'):
            job = ui.pop(key,None)
            if job:
                root.after_cancel(job)
        while not ui['events'].empty():
            ui['events'].get_nowait()
        for tip in ui['tooltips']:
            tip.unschedule()
            tip.hide_tip()
    root.bind('<Destroy>',teardown,add='+')
    root.protocol('WM_DELETE_WINDOW',lambda:app.close_dashboard(ui))
    refresh_visuals()
    app.set_session_phase(ui,'idle')
    app.update_system_info(ui)
    app.process_ui_events(ui)
    def update_cb(latest,notes,url):
        if latest:
            app.post_ui(ui,lambda:app.show_update_dialog(ui,latest,notes,url))
    app.updater.check_async(app.__version__,update_cb)
