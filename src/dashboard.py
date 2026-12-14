"""Dashboard composition. Execution, persistence and elevation stay in the app."""
import queue
import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ScrolledText, ToolTip

import live_feedback
import ui_accessibility as a11y
import ui_visuals
from dashboard_widgets import AppShell, Panel, BrandArt, UsageMeter, ActivityMeter, UsageRing, tokens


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
    nb = shell.notebook
    a11y.keep_notebook_focus_visible(nb)
    panels, icon_labels = [], []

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
    metric_details = []
    for column,(key,title,caption) in enumerate((('cpu','CPU usage','Live CPU usage'),('ram','Memory','Physical memory in use'),('storage','System drive','Available storage'))):
        stats.columnconfigure(column,weight=1,uniform='metrics')
        card = panel(stats,padding=16)
        card.grid(row=0,column=column,sticky='nsew',padx=(0 if column == 0 else 12,0))
        body = card.body
        body.columnconfigure(0,weight=1)
        ttk.Label(body,text=title,style='SurfaceMuted.TLabel').grid(row=0,column=0,sticky='w')
        ui[key+'_var'] = tk.StringVar(value='—')
        ui[key+'_detail_var'] = tk.StringVar(value='Taking the first measurement…')
        value_label = ttk.Label(body,textvariable=ui[key+'_var'],style='Metric.TLabel')
        value_label.grid(row=1,column=0,columnspan=2,sticky='w',pady=(4,2))
        detail = ttk.Label(body,textvariable=ui[key+'_detail_var'],style='SurfaceMuted.TLabel')
        detail.grid(row=2,column=0,columnspan=2,sticky='w')
        metric_details.append((card,detail,value_label))
        meter = UsageMeter(body)
        meter.grid(row=3,column=0,columnspan=2,sticky='ew',pady=(10,0))
        ui[key+'_meter'] = meter
        if key in ui['histories']:
            chart = live_feedback.Sparkline(body,ui['histories'][key],background=style.colors.inputbg)
            chart.configure(height=30)
            chart.grid(row=4,column=0,columnspan=2,sticky='ew',pady=(7,0))
            ui['sparklines'][key] = chart
        else:
            ui['storage_split_var'] = tk.StringVar(value='Used / free capacity')
            ttk.Label(body,textvariable=ui['storage_split_var'],style='SurfaceMuted.TLabel').grid(row=4,column=0,columnspan=2,sticky='w',pady=(12,10))
            # The ring's value is the same measured used-capacity percentage as the bar.
            ring = UsageRing(body)
            ui['metric_rings'][key] = ring
            ring.grid(row=1,column=1,rowspan=2,sticky='e')
            value_label.grid_configure(columnspan=1)
            detail.grid_configure(columnspan=1)
        explanation = ('Used and free capacity on the system drive. Usage is not a disk-health result.' if key=='storage' else
                       caption+'. Sampled every 2 seconds, with up to 60 seconds of history. Gaps mean unavailable data.')
        ui['tooltips'].append(ToolTip(card,text=explanation,delay=500))

    hero = panel(overview,padding=14)
    hero.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(14,18))
    hero.body.columnconfigure(1,weight=1)
    art = BrandArt(hero.body,size=64,style='Surface.TLabel')
    art.grid(row=0,column=0,rowspan=2,padx=(0,12))
    ttk.Label(hero.body,text='Start with a Quick Check.',style='Hero.TLabel').grid(row=0,column=1,sticky='sw')
    ttk.Label(hero.body,text='Read-only diagnostics. No changes.',style='SurfaceMuted.TLabel').grid(row=1,column=1,sticky='nw',pady=(5,0))
    def quick_check():
        profiles.mode.set('Quick Check')
        profiles.choose()
        app.run_selected_tasks(ui)
    quick_button = ttk.Button(hero.body,text='Run Quick Check  ↗',command=quick_check,style='Quiet.TButton',padding=(16,6))
    quick_button.grid(row=0,column=2,rowspan=2,padx=(18,0))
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
    ui['plan_controls'].extend((select_all,select_none))
    canvas = tk.Canvas(plan,highlightthickness=0,borderwidth=0,background=style.colors.bg)
    canvas.grid(row=1,column=0,sticky='nsew')
    scrollbar = ttk.Scrollbar(plan,command=canvas.yview)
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
        ui['summary_var'].set(f'{len(selected)} tasks selected · {app.estimate_total_duration(selected)}')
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
        icon_labels.append((icon,ui_visuals.TASK_ICONS[task.label]))
        title = ttk.Label(body,text=task.label,style='Surface.TLabel',font=('Segoe UI',10,'bold'),
                          anchor='w',justify='left',wraplength=170)
        title.grid(row=0,column=1,sticky='w')
        selector = ttk.Checkbutton(body,variable=var,command=selection_summary,bootstyle='success',takefocus=True,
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
        def render(*_args,source=status,target=display,label=state_label):
            value = source.get()
            state = value.split(' ·')[0].lower()
            symbol = {'queued':'○','running':'▶','successful':'✓','failed':'!','skipped':'–','indeterminate':'?'}.get(state,'◷')
            c = tokens(style.theme_use())
            warning = state in ('failed','indeterminate') or 'findings' in value
            label.configure(foreground=c['amber'] if warning else c['accent'] if state in ('successful','running') else c['muted'])
            target.set(f'{symbol}  {value}')
        status.trace_add('write',render)
        ui.setdefault('status_renderers',[]).append(render)
        render()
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
            selection_summary()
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
    session_title = ttk.Label(action,text='Session',style='SurfaceMuted.TLabel')
    session_title.grid(row=0,column=0,sticky='w')
    session_heading = ttk.Label(action,text='Selected plan',style='SurfaceHeading.TLabel')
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
    progress_label = ttk.Label(action,text='Tasks finished',style='SurfaceMuted.TLabel')
    progress_label.grid(row=5,column=0,sticky='w',pady=(18,6))
    ui['progress'] = UsageMeter(action,maximum=6)
    ui['progress'].grid(row=6,column=0,sticky='ew')
    ui['session_notice_var'] = tk.StringVar()
    notice = ttk.Label(action,textvariable=ui['session_notice_var'],style='SurfaceMuted.TLabel',wraplength=245)
    notice.grid(row=7,column=0,sticky='ew',pady=(14,12))
    ui['run_button'] = run_button = ttk.Button(action,text='Run selected tasks  →',command=lambda:app.run_selected_tasks(ui),style='Primary.TButton',padding=(16,6))
    run_button.grid(row=8,column=0,sticky='ew')
    ui['stop_button'] = ttk.Button(action,text='Stop after current task',state='disabled',command=lambda:app.stop_after_current(ui),bootstyle='secondary-link',padding=(0,7))
    ui['stop_button'].grid(row=9,column=0,sticky='ew')
    ui['last_session_var'] = tk.StringVar(value='No recorded maintenance yet.')
    recent_label = ttk.Label(action,textvariable=ui['last_session_var'],style='SurfaceMuted.TLabel',wraplength=245)
    recent_label.grid(row=10,column=0,sticky='ew',pady=(22,6))
    last_report = ttk.Button(action,text='View last report  ↗',state='disabled',bootstyle='secondary-link',padding=0)
    last_report.grid(row=11,column=0,sticky='w')

    console = panel(plan,padding=10)
    console.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(8,0))
    console.grid_remove()
    ui['console_frame'] = console
    console.body.columnconfigure(0,weight=1)
    ttk.Label(console.body,text='LIVE ACTIVITY · SIMULATED' if app.TEST_MODE else 'LIVE ACTIVITY',style='SurfaceEyebrow.TLabel').grid(row=0,column=0,sticky='w')
    ttk.Button(console.body,text='Full logs  ↗',command=lambda:shell.navigate(1),bootstyle='secondary-link',padding=0).grid(row=0,column=1,sticky='e')
    ui['task_progress_var'] = tk.StringVar()
    ttk.Label(console.body,textvariable=ui['status_var'],style='SurfaceHeading.TLabel',wraplength=470).grid(row=1,column=0,sticky='w',pady=(8,8))
    ttk.Label(console.body,textvariable=ui['task_progress_var'],style='SurfaceHeading.TLabel').grid(row=1,column=1,sticky='e')
    ui['activity'] = ActivityMeter(console.body)
    ui['activity'].grid(row=2,column=0,columnspan=2,sticky='ew',pady=(0,6))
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
    ttk.Button(log_header,text='Export report…',command=lambda:app.export_report(log_text),bootstyle='secondary-outline',padding=(16,9)).grid(row=0,column=1)
    log_panel = panel(logs)
    log_panel.grid(row=1,column=0,sticky='nsew')
    output = ScrolledText(log_panel.body,wrap='word',font=('Cascadia Mono',10))
    output.pack(fill='both',expand=True)
    log_text = output.text
    log_text.configure(padx=14,pady=12,state='normal')
    log_text.insert('end','The goblin is standing by. Command output and results will appear here.\n')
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
    ttk.Label(appearance.body,text='01  /  APPEARANCE',style='SurfaceEyebrow.TLabel').grid(row=0,column=0,sticky='w')
    ttk.Label(appearance.body,text='Set the mood.',style='Hero.TLabel').grid(row=1,column=0,sticky='w',pady=(6,12))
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
    ttk.Label(startup.body,text='02  /  STARTUP',style='SurfaceEyebrow.TLabel').grid(row=0,column=0,sticky='w')
    ttk.Label(startup.body,text='Ready when you sign in.',style='SurfaceHeading.TLabel').grid(row=1,column=0,sticky='w',pady=(8,6))
    ttk.Label(startup.body,text='Open the dashboard. Maintenance always waits for you.',style='SurfaceMuted.TLabel').grid(row=2,column=0,sticky='w')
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
    ttk.Label(extras.body,text='03  /  GOBLIN GALLERY',style='SurfaceEyebrow.TLabel').grid(row=0,column=0,sticky='w')
    ttk.Label(extras.body,text='Little milestones along the way.',style='SurfaceHeading.TLabel').grid(row=1,column=0,sticky='w',pady=(8,0))
    ttk.Button(extras.body,text='Open Gallery  ↗',command=lambda:app.achievements.show_gallery(root,app.ICON_PATH),bootstyle='secondary-outline').grid(row=0,column=1,rowspan=2,padx=(12,0))

    history = app.HistoryView(nb,root,simulation=app.TEST_MODE)
    diagnostics = app.DiagnosticsView(nb,root,lambda callback:app.post_ui(ui,callback))
    toolbox = app.ToolboxView(nb,root,lambda callback:app.post_ui(ui,callback),simulation=app.TEST_MODE)
    ui.update(history_view=history,history_store=history.store(app.TEST_MODE),diagnostics_view=diagnostics,toolbox_view=toolbox)
    diagnostics.open_toolbox = toolbox.open_tool
    profiles = app.ProfileControls(task_list,ui,app.estimate_total_duration,app.ADMIN_TASKS,simulation=app.TEST_MODE,initial_selection=bool(app.INITIAL_SELECTION))
    profiles.frame.grid_configure(columnspan=2,pady=(0,14))
    profiles.frame.lower(task_cards[0])
    ui['profile_controls'],ui['confirm_plan'] = profiles,profiles.confirm
    session_heading.configure(textvariable=profiles.mode)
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
                last_report.configure(state='normal',command=lambda:history.open_record(latest['id']))
            else:
                ui['last_session_var'].set('Maintenance history unavailable. See History for details.' if store.warnings else 'No recorded maintenance yet. Choose tasks when needed.')
                last_report.configure(state='disabled')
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
        for widget in panels:
            widget.repaint()
        for key in ('cpu','ram','storage'):
            ui[key+'_meter'].redraw()
        ui['progress'].redraw()
        ui['activity'].redraw()
        canvas.configure(background=c['bg'])
        for label,name in icon_labels:
            ui['images'][name] = ui_visuals.icon(name,c['accent'],size=26,master=root)
            label.configure(image=ui['images'][name])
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
                hero.grid_remove()
                plan.grid_configure(row=2,column=0,columnspan=2,padx=0)
                session.grid_configure(row=3,column=0,columnspan=2,pady=(12,0))
                overview.columnconfigure(1,weight=0,minsize=0)
                for widget in (session_title,session_heading,progress_label,recent_label,last_report):
                    widget.grid_remove()
                status_label.grid_configure(row=0,column=0,pady=(0,4))
                summary_label.grid_configure(row=1,column=0)
                notice.grid_configure(row=2,column=0,pady=(8,0))
                ui['progress'].grid_configure(row=3,column=0,pady=(8,0),padx=(0,18))
                activity_section.grid_configure(row=4,column=0,columnspan=2)
                if not ui.get('session_active'):
                    activity_section.grid_remove()
                run_button.grid_configure(row=0,column=1,rowspan=4,padx=(18,0),sticky='e')
                ui['stop_button'].grid_configure(row=5,column=1)
                if not ui.get('session_active'):
                    ui['stop_button'].grid_remove()
                action.columnconfigure(1,weight=0)
            else:
                hero.grid()
                plan.grid_configure(row=2,column=0,columnspan=1,padx=(0,18))
                session.grid_configure(row=2,column=1,columnspan=1,pady=0)
                overview.columnconfigure(1,weight=0,minsize=300)
                for widget,row in ((session_title,0),(session_heading,1),(status_label,2),(summary_label,3),(activity_section,4),(progress_label,5),(ui['progress'],6),(notice,7),(run_button,8),(ui['stop_button'],9),(recent_label,10),(last_report,11)):
                    widget.grid_configure(row=row,column=0,columnspan=1,rowspan=1)
                status_label.grid_configure(pady=(0,6))
                ui['progress'].grid_configure(pady=0,padx=0)
                notice.grid_configure(pady=(14,12))
                run_button.grid_configure(padx=0,sticky='ew')
                if not ui.get('session_active'):
                    activity_section.grid_remove()
                    ui['stop_button'].grid_remove()
        # Reflow card labels for the allocated viewport and current font metrics.
        for card,detail,value in metric_details:
            detail.configure(wraplength=max(100,card.winfo_width()-32))
            value.configure(font=('Segoe UI Semibold',20 if compact else 28))
            card.body.pack_configure(pady=10 if short else 12)
        storage_ring = ui['metric_rings']['storage']
        if compact:
            storage_ring.grid_remove()
            metric_details[2][2].grid_configure(columnspan=2)
            metric_details[2][1].grid_configure(columnspan=2)
        else:
            storage_ring.grid()
            metric_details[2][2].grid_configure(columnspan=1)
            metric_details[2][1].grid_configure(columnspan=1)
        for card,description,state_label in task_texts:
            width = max(120,card.winfo_width()-28)
            description.configure(wraplength=width)
            state_label.configure(wraplength=width)
        for card,title,selector in task_headers:
            title.configure(wraplength=max(90,card.winfo_width()-24-32-selector.winfo_reqwidth()-12))
        # A sidebar must not request a new width from its previous allocation:
        # wrapping to that allocation makes grid alternate between two widths.
        allocated = max(180,action.winfo_width()-run_button.winfo_reqwidth()-30) if compact else 245
        for label in (status_label,summary_label,notice,timing_label,recent_label):
            label.configure(wraplength=allocated)
        settings_status.configure(wraplength=max(280,settings.winfo_width()-20))
        shell.title.configure(font=('Segoe UI Semibold',21 if compact else 24))
        shell.subtitle.grid_remove() if short else shell.subtitle.grid()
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
