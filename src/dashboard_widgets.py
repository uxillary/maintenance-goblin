"""Local dashboard surfaces and navigation; all controls remain native Tk widgets."""
import math
import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.widgets import ToolTip
from PIL import Image, ImageDraw, ImageTk

import ui_visuals
from ui_accessibility import publish_name
from ui_accessibility import readonly_text


def tokens(theme):
    bg, surface, fg, muted, accent = ui_visuals.PALETTES[theme]
    light = theme == 'flatly'
    return dict(bg=bg, surface=surface, fg=fg, muted=muted, accent=accent,
                border='#d6e1dc' if light else '#394047' if theme=='darkly' else '#31434c',
                rail='#ebf0eb' if light else '#121417' if theme=='darkly' else '#0c1317',
                selected='#e1ecda' if light else '#293f35',
                hover='#325920' if light else '#cdf6b6',
                blue='#236b94' if light else '#7dd2ff',
                violet='#7356ad' if light else '#c1adff',
                amber='#805100' if light else '#efc27b')


class Panel(ttk.Frame):
    """Rounded backdrop around a normal, keyboard-accessible content frame."""
    def __init__(self, parent, padding=18, **kwargs):
        super().__init__(parent, **kwargs)
        self.backdrop = tk.Canvas(self, borderwidth=0, highlightthickness=0, takefocus=False)
        self.backdrop.place(x=0, y=0, relwidth=1, relheight=1)
        self.body = ttk.Frame(self, style='Surface.TFrame')
        self.body.pack(fill='both', expand=True, padx=padding, pady=padding)
        self.backdrop.tk.call('lower', self.backdrop._w)
        self.bind('<Configure>', lambda _event: self.repaint())
        self._render_key = None
        self.active = False
        self.hover = False
        self.repaint()

    def set_hover(self, hover):
        self.hover = hover
        self.repaint()

    def set_active(self, active):
        self.active = bool(active)
        self.repaint()

    def repaint(self):
        c = tokens(self.winfo_toplevel().style.theme_use())
        w,h = self.winfo_width(),self.winfo_height()
        border = c['blue'] if self.active else c['accent'] if self.hover else c['border']
        key = (w,h,c['bg'],c['surface'],border,self.active)
        if key==self._render_key or min(w,h)<2:
            return
        self._render_key = key
        self.backdrop.configure(background=c['bg'])
        self.backdrop.delete('all')
        scale=2
        surface=Image.new('RGB',(w*scale,h*scale),c['bg'])
        draw=ImageDraw.Draw(surface)
        draw.rounded_rectangle((1,1,w*scale-2,h*scale-2),radius=16*scale,
                               fill=c['surface'],outline=border,width=(2 if self.active else 1)*scale)
        self._surface_image=ImageTk.PhotoImage(surface.resize((w,h),Image.Resampling.LANCZOS),master=self)
        self.backdrop.create_image(0,0,image=self._surface_image,anchor='nw')


class CountPanel(Panel):
    """Shared summary for history totals and diagnostic findings."""
    def __init__(self,parent,title,icon,ink):
        super().__init__(parent,padding=12)
        self.icon_name,self.ink=icon,ink
        self.value=tk.StringVar(value='—')
        self.body.columnconfigure(0,weight=1)
        ttk.Label(self.body,text=title,style='SurfaceMuted.TLabel').grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Label(self.body,textvariable=self.value,style='SurfaceHeading.TLabel',
                  font=('Segoe UI Semibold',22)).grid(row=1,column=0,sticky='w',pady=(4,0))
        self.icon=ttk.Label(self.body,style='Surface.TLabel')
        self.icon.grid(row=1,column=1,sticky='e')

    def refresh_theme(self,style):
        c=tokens(style.theme_use())
        self.image=ui_visuals.icon(self.icon_name,c[self.ink],34,self,c['bg'])
        self.icon.configure(image=self.image)
        self.repaint()


class Inspector(Panel):
    """Readable, selectable report content with a clear heading and metadata."""
    def __init__(self,parent,name,icon_name,**kwargs):
        super().__init__(parent,padding=14,**kwargs)
        self.icon_name=icon_name
        self.body.columnconfigure(1,weight=1)
        self.body.rowconfigure(1,weight=1)
        self.header=ttk.Frame(self.body,style='Surface.TFrame')
        self.header.grid(row=0,column=0,columnspan=3,sticky='ew')
        self.header.columnconfigure(1,weight=1)
        self.icon=ttk.Label(self.header,style='Surface.TLabel')
        self.icon.grid(row=0,column=0,rowspan=2,sticky='n',padx=(0,10))
        self.title=tk.StringVar(value=name)
        self.subtitle=tk.StringVar(value='')
        ttk.Label(self.header,textvariable=self.title,style='SurfaceHeading.TLabel',wraplength=270).grid(row=0,column=1,sticky='w')
        self.subtitle_label=ttk.Label(self.header,textvariable=self.subtitle,style='SurfaceMuted.TLabel',wraplength=270)
        self.subtitle_label.grid(row=1,column=1,sticky='w',pady=(4,8))
        self.text=tk.Text(self.body,width=32,height=5,wrap='word',borderwidth=0,highlightthickness=0,
                          font=('Segoe UI',10),padx=0,pady=8,spacing3=5,state='disabled')
        self.text.grid(row=1,column=0,columnspan=2,sticky='nsew')
        scrollbar=ttk.Scrollbar(self.body,command=self.text.yview,bootstyle='secondary-round')
        scrollbar.grid(row=1,column=2,sticky='ns',padx=(8,0))
        self.text.configure(yscrollcommand=scrollbar.set)
        readonly_text(self.text,name)

    def refresh_theme(self,style):
        c=tokens(style.theme_use())
        self._icon_image=ui_visuals.icon(self.icon_name,c['accent'],size=26,master=self)
        self.icon.configure(image=self._icon_image)
        self.text.configure(background=c['surface'],foreground=c['fg'],insertbackground=c['fg'],
                            selectbackground=c['selected'],selectforeground=c['fg'])
        self.text.tag_configure('heading',font=('Segoe UI Semibold',11),spacing1=12,spacing3=6)
        self.text.tag_configure('value',font=('Segoe UI Semibold',16),spacing3=14)
        self.text.tag_configure('muted',foreground=c['muted'])
        self.text.tag_configure('code',foreground=c['muted'],font=('Cascadia Mono',9))
        self.text.tag_configure('attention',foreground=c['amber'])
        self.repaint()


class EmptyState(ttk.Frame):
    """Small empty-state artwork, shown only when a list has no rows."""
    def __init__(self,parent,icon_name,title,message):
        super().__init__(parent,style='Surface.TFrame')
        self.icon_name=icon_name
        self.icon=ttk.Label(self,style='Surface.TLabel')
        self.icon.pack(pady=(0,12))
        self.title_text=tk.StringVar(value=title)
        self.message_text=tk.StringVar(value=message)
        ttk.Label(self,textvariable=self.title_text,style='SurfaceHeading.TLabel').pack()
        ttk.Label(self,textvariable=self.message_text,style='SurfaceMuted.TLabel',wraplength=250,justify='center').pack(pady=(6,0))

    def refresh_theme(self,style):
        self._image=ui_visuals.icon(self.icon_name,tokens(style.theme_use())['muted'],size=38,master=self)
        self.icon.configure(image=self._image)


class UsageMeter(tk.Canvas):
    """A smooth, purely visual meter for measured system usage."""
    def __init__(self,parent,maximum=100,**kwargs):
        super().__init__(parent,width=80,height=6,borderwidth=0,highlightthickness=0,takefocus=False,**kwargs)
        self.value=0
        self.maximum=maximum
        self.bind('<Configure>',lambda _event:self.redraw())

    def configure(self,cnf=None,**kwargs):
        if isinstance(cnf,dict):
            kwargs={**cnf,**kwargs}
            cnf=None
        value=kwargs.pop('value',None)
        maximum=kwargs.pop('maximum',None)
        result=super().configure(cnf,**kwargs) if cnf is not None or kwargs else None
        if value is not None:
            self.value=value
        if maximum is not None:
            self.maximum=maximum
        if hasattr(self,'value'):
            self.redraw()
        return result

    config=configure

    def cget(self,name):
        if name in ('value','maximum'):
            return getattr(self,name)
        return super().cget(name)

    def __getitem__(self,name):
        return self.cget(name)

    def redraw(self):
        c=tokens(self.winfo_toplevel().style.theme_use())
        super().configure(background=c['surface'])
        w,h=max(1,self.winfo_width()),6
        scale=3
        surface=Image.new('RGB',(w*scale,h*scale),c['surface'])
        draw=ImageDraw.Draw(surface)
        draw.rounded_rectangle((0,0,w*scale-1,h*scale-1),radius=9,fill=c['border'])
        fraction=max(0,min(1,self.value/max(1,self.maximum)))
        extent=round(w*scale*fraction)
        if extent>0:
            draw.rounded_rectangle((0,0,max(1,extent-1),h*scale-1),radius=min(9,extent//2),fill=c['accent'])
        self._meter_image=ImageTk.PhotoImage(surface.resize((w,h),Image.Resampling.LANCZOS),master=self)
        self.delete('all')
        self.create_image(0,0,image=self._meter_image,anchor='nw')


class ActivityMeter(UsageMeter):
    """Rounded measured progress, or an explicitly indeterminate activity sweep."""
    def __init__(self, parent, **kwargs):
        self.mode = 'indeterminate'
        self._job = None
        self._offset = 0
        super().__init__(parent,maximum=100,**kwargs)
        self.bind('<Destroy>',lambda event:self.stop() if event.widget is self else None)

    def configure(self, cnf=None, **kwargs):
        if isinstance(cnf,dict):
            kwargs={**cnf,**kwargs}
            cnf=None
        self.mode=kwargs.pop('mode',self.mode)
        return super().configure(cnf,**kwargs)

    config=configure

    def cget(self, name):
        return self.mode if name=='mode' else super().cget(name)

    def start(self, interval=80):
        self.stop()
        def tick():
            self._offset=(self._offset+.035)%1
            self.redraw()
            self._job=self.after(max(60,interval),tick)
        tick()

    def stop(self):
        if self._job:
            self.after_cancel(self._job)
            self._job=None

    def redraw(self):
        if self.mode=='determinate':
            return super().redraw()
        c=tokens(self.winfo_toplevel().style.theme_use())
        tk.Canvas.configure(self,background=c['surface'])
        width=max(8,self.winfo_width())
        self.delete('all')
        self.create_line(3,3,width-3,3,width=6,fill=c['border'],capstyle='round')
        start=3+self._offset*max(1,width-50)
        self.create_line(start,3,min(width-3,start+width*.2),3,width=6,fill=c['accent'],capstyle='round')


class UsageRing(tk.Canvas):
    """A calibrated 0–100% dial. Missing observations leave the track empty."""
    def __init__(self, parent, key):
        super().__init__(parent, width=92, height=86, borderwidth=0, highlightthickness=0,
                         takefocus=False)
        self.key = key
        self.value = None
        self._render_key = None
        self.bind('<Configure>', lambda _event: self.redraw())

    def update_value(self, value):
        self.value = value
        self.redraw()

    def redraw(self):
        theme = self.winfo_toplevel().style.theme_use()
        if self._render_key == (theme,self.value):
            return
        self._render_key = (theme,self.value)
        c = tokens(theme)
        ink = c[{'cpu':'accent','ram':'blue','storage':'violet'}[self.key]]
        self.configure(background=c['surface'])
        self.delete('all')
        scale=4
        surface=Image.new('RGB',(92*scale,86*scale),c['surface'])
        draw=ImageDraw.Draw(surface)
        bounds=tuple(v*scale for v in (8,8,84,84))
        draw.arc(bounds,135,405,fill=c['border'],width=6*scale)
        if self.value:
            draw.arc(bounds,135,135+self.value*2.7,fill=ink,width=6*scale)
        for i in range(41):
            angle=math.radians(135+i*6.75)
            def point(r):
                return ((46+r*math.cos(angle))*scale,(46+r*math.sin(angle))*scale)
            lit=self.value is not None and i < self.value*.4
            draw.line((point(40),point(45 if i%4==0 else 43)),fill=ink if lit else c['muted'],width=scale)
        self._ring_image=ImageTk.PhotoImage(surface.resize((92,86),Image.Resampling.LANCZOS),master=self)
        self.create_image(0,0,image=self._ring_image,anchor='nw')
        if self.key=='storage':
            self.create_text(46,41,text=f'{self.value:.0f}%' if self.value is not None else '—',
                             fill=c['fg'],font=('Segoe UI Semibold',11))
            self.create_text(46,58,text='USED',fill=c['muted'],font=('Segoe UI',7))
        else:
            self._icon=ui_visuals.icon('memory' if self.key=='cpu' else 'ram',ink,30,self)
            self.create_image(46,46,image=self._icon)


class CapacityBar(UsageMeter):
    """Show used storage at the same scale as the numeric free-space readout."""
    def redraw(self):
        c=tokens(self.winfo_toplevel().style.theme_use())
        tk.Canvas.configure(self,background=c['surface'])
        self.delete('all')
        width=self.winfo_width()
        step=width/40
        for i in range(40):
            left,right=i*step,(i+1)*step-2
            if right<=left:
                continue
            self.create_rectangle(left,1,right,15,fill=c['border'],outline='')
            portion=min(1,self.value*.4-i)
            if portion>0:
                self.create_rectangle(left,1,left+portion*(right-left),15,fill=c['violet'],outline='')


class BrandArt(ttk.Label):
    """Transparent, bundled illustration with a text fallback."""
    def __init__(self,parent,size=64,**kwargs):
        super().__init__(parent,**kwargs)
        self.image=ui_visuals.brand_art(size,self)
        self.configure(image=self.image) if self.image else self.configure(text='G',font=('Segoe UI',24,'bold'))


class AppShell:
    PAGES = ('Overview','Logs','Settings','History','Diagnostics','Toolbox')
    TITLES = ('System overview','Session logs','Settings',
              'Maintenance history','System diagnostics','Windows toolbox')
    ICONS = ('overview','logs','settings','history','diagnostics','toolbox')

    def __init__(self, root, version, simulation, admin, companion_var):
        self.root, self.compact = root, None
        self.images, self.buttons, self.icon_cache = {}, {}, {}
        root.columnconfigure(1,weight=1)
        root.rowconfigure(1,weight=1)
        self.rail = ttk.Frame(root,style='Rail.TFrame',padding=(16,24))
        self.rail.grid(row=0,column=0,rowspan=2,sticky='nsew')
        self.rail.rowconfigure(9,weight=1)
        self.brand_lockup = ttk.Frame(self.rail,style='Rail.TFrame')
        self.brand_lockup.grid(row=0,column=0,sticky='w',padx=8,pady=(2,12))
        self.brand = BrandArt(self.brand_lockup,size=54,style='Brand.TLabel')
        self.brand.grid(row=0,column=0,rowspan=2,sticky='w',padx=(0,10))
        self.brand_kicker = ttk.Label(self.brand_lockup,text='Maintenance',style='RailCaption.TLabel')
        self.brand_kicker.grid(row=0,column=1,sticky='sw')
        self.brand_name = ttk.Label(self.brand_lockup,text='Goblin',style='RailHeading.TLabel',font=('Segoe UI Semibold',19))
        self.brand_name.grid(row=1,column=1,sticky='nw',pady=(0,2))
        self.tips = []
        for row,index in enumerate((0,4,5,3,1),start=3):
            self.make_button(index,row)
        self.make_button(2,11)
        self.companion = ttk.Label(self.rail,textvariable=companion_var,style='RailCaption.TLabel',wraplength=156)
        self.companion.grid(row=12,column=0,sticky='w',padx=12,pady=(22,4))
        self.version = ttk.Label(self.rail,text=f'v{version}  ·  Local',style='RailCaption.TLabel')
        self.version.grid(row=13,column=0,sticky='w',padx=12)

        self.header = ttk.Frame(root,padding=(28,16,28,12))
        self.header.grid(row=0,column=1,sticky='ew')
        self.header.columnconfigure(0,weight=1)
        self.title = ttk.Label(self.header,text=self.TITLES[0],style='PageTitle.TLabel')
        self.title.grid(row=0,column=0,sticky='w')
        self.mode = ttk.Label(self.header,text='●  Simulation' if simulation else '●  Live metrics',style='Badge.TLabel',padding=(12,7))
        self.mode.grid(row=0,column=2,sticky='e',padx=(16,0))
        self.access = ttk.Label(self.header,text='Administrator' if admin else 'Standard user',style='Caption.TLabel')
        self.access.grid(row=0,column=1,sticky='e')
        self.notebook = ttk.Notebook(root,style='Dashboard.TNotebook',padding=0)
        self.notebook.grid(row=1,column=1,sticky='nsew',padx=(28,28),pady=(0,24))
        publish_name(self.notebook,'Application views: Overview, Logs, Settings, History, Diagnostics, Toolbox')
        self.notebook.bind('<<NotebookTabChanged>>',self.changed,add='+')
        root.bind('<Configure>',self.resize,add='+')
        self.refresh()

    def make_button(self,index,row):
        button = ttk.Button(self.rail,text=self.PAGES[index],style='Nav.TButton',
                            command=lambda:self.navigate(index),padding=(12,4),width=17)
        button.grid(row=row,column=0,sticky='ew',pady=3)
        publish_name(button,self.PAGES[index])
        self.tips.append(ToolTip(button,text=f'{self.PAGES[index]}   Alt+{index+1}',delay=450))
        self.buttons[index] = button

    def navigate(self,index):
        self.notebook.select(index)
        self.notebook.focus_set()

    def changed(self,_event=None):
        if not self.notebook.tabs():
            return
        selected = self.notebook.index(self.notebook.select())
        self.title.configure(text=self.TITLES[selected])
        c=tokens(self.root.style.theme_use())
        for index,button in self.buttons.items():
            button.configure(style='NavActive.TButton' if index == selected else 'Nav.TButton')
            key=(index,index==selected,self.root.style.theme_use())
            if key not in self.icon_cache:
                self.icon_cache[key]=ui_visuals.icon(self.ICONS[index],c['accent'] if index==selected else c['muted'],size=20,master=self.root)
            self.images[index]=self.icon_cache[key]
            button.configure(image=self.images[index],compound='left')

    def resize(self,event):
        if event.widget != self.root:
            return
        compact = event.width < 1160
        if compact == self.compact:
            return
        self.compact = compact
        self.rail.configure(padding=(8,20) if compact else (16,24))
        self.header.configure(padding=(20,14,20,12) if compact else (28,16,28,12))
        self.notebook.grid_configure(padx=(20,20) if compact else (28,28),pady=(0,16) if compact else (0,24))
        for label in (self.brand_name,self.brand_kicker,self.version,self.companion):
            if compact:
                label.grid_remove()
            elif label != self.companion or getattr(self,'show_companion',True):
                label.grid()
        self.brand_lockup.grid_configure(padx=2 if compact else 8,pady=(0,24))
        self.brand.grid_configure(padx=0 if compact else (0,10))
        for index,button in self.buttons.items():
            button.configure(text='' if compact else self.PAGES[index],width=3 if compact else 17,
                             padding=(10,6) if compact else (12,7))

    def refresh(self):
        self.changed()
