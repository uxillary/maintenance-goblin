"""Maintenance Goblin visual primitives. Original artwork, MIT (see LICENSE)."""
from PIL import Image, ImageDraw, ImageTk
from pathlib import Path
import sys
from ttkbootstrap.themes.standard import STANDARD_THEMES

PALETTES = {
    "superhero": ("#10181d", "#1b282f", "#edf5f4", "#b0c3c9", "#b3e890"),
    "darkly": ("#17191c", "#25282c", "#f1f3f3", "#bfc4c9", "#b8dba5"),
    "flatly": ("#f3f6f3", "#ffffff", "#24332d", "#53695f", "#3d692c"),
}


def brand_art(size, master):
    """Load the bundled, transparent brand illustration at the display size."""
    base = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    try:
        with Image.open(base / 'assets' / 'goblin-emblem-v1.png') as source:
            return ImageTk.PhotoImage(source.convert('RGBA').resize((size,size),Image.Resampling.LANCZOS),master=master)
    except OSError:
        return None


def soft_button_styles(style, colors):
    """Rounded native button surfaces, including a visible keyboard-focus edge."""
    if not hasattr(style,'_goblin_button_images'):
        style._goblin_button_images = {}
    theme = style.theme_use()
    for name,fill,outer,foreground in (
        ('Nav',colors['rail'],colors['rail'],colors['muted']),
        ('NavActive',colors['selected'],colors['rail'],colors['accent']),
        ('Primary',colors['accent'],colors['surface'],'#182719' if theme!='flatly' else '#ffffff'),
        ('Quiet',colors['surface'],colors['surface'],colors['fg']),
        ('Filter',colors['bg'],colors['bg'],colors['muted']),
        ('FilterActive',colors['selected'],colors['bg'],colors['accent']),
    ):
        element='Goblin.'+name+'.surface'
        if element not in style.element_names():
            images=[]
            for state in ('normal','active','focus','disabled'):
                canvas=Image.new('RGB',(108,108),outer)
                draw=ImageDraw.Draw(canvas)
                color = colors['selected'] if state=='active' and name in ('Nav','Quiet','Filter') else fill
                if state=='active' and name=='Primary':
                    color=colors['hover']
                if state=='disabled' and name=='Primary':
                    color=colors['selected']
                edge = colors['accent'] if state=='focus' else colors['border'] if name=='Quiet' else color
                if state=='focus' and name=='Primary':
                    edge=foreground
                draw.rounded_rectangle((1,1,106,106),radius=27,fill=color,outline=edge,width=5 if state=='focus' else 3)
                if name=='NavActive':
                    draw.rounded_rectangle((3,24,11,84),radius=4,fill=colors['accent'])
                images.append(ImageTk.PhotoImage(canvas.resize((36,36),Image.Resampling.LANCZOS),master=style.master))
            style._goblin_button_images[(theme,name)]=images
            style.element_create(element,'image',images[0],('disabled',images[3]),('focus',images[2]),('active',images[1]),border=12,sticky='nsew')
        style.layout(name+'.TButton',[(element,dict(sticky='nsew',children=[('Button.padding',dict(sticky='nsew',children=[('Button.label',dict(sticky='nsew'))]))]))])
        style.configure(name+'.TButton',foreground=foreground,background=fill,
                        font=('Segoe UI Semibold',10),anchor='w' if name.startswith('Nav') else 'center')
        style.map(name+'.TButton',foreground=[('disabled',colors['muted']),('!disabled',foreground)])
    task_check_style(style,colors)


def task_check_style(style, colors):
    """A clear, rounded indicator on a real keyboard-operable ttk checkbutton."""
    theme=style.theme_use()
    element=f'Goblin.{theme}.TaskCheck'
    if not hasattr(style,'_goblin_checks'):
        style._goblin_checks={}
    if element not in style.element_names():
        images={}
        for selected in (False,True):
            for state in ('normal','disabled','focus'):
                surface=Image.new('RGB',(96,96),colors['surface'])
                draw=ImageDraw.Draw(surface)
                fill=colors['selected'] if state=='disabled' else colors['accent'] if selected else colors['surface']
                edge=colors['accent'] if state=='focus' or selected and state!='disabled' else colors['muted']
                draw.rounded_rectangle((10,10,86,86),radius=20,fill=fill,outline=edge,width=5)
                if state=='focus':
                    draw.rounded_rectangle((1,1,95,95),radius=24,outline=colors['accent'],width=3)
                if selected:
                    ink=colors['muted'] if state=='disabled' else '#ffffff' if theme=='flatly' else '#182719'
                    draw.line([(28,48),(42,62),(69,34)],fill=ink,width=10,joint='curve')
                images[(selected,state)]=ImageTk.PhotoImage(surface.resize((24,24),Image.Resampling.LANCZOS),master=style.master)
        style._goblin_checks[theme]=images
        style.element_create(element,'image',images[(False,'normal')],
                             ('selected','disabled',images[(True,'disabled')]),
                             ('disabled',images[(False,'disabled')]),
                             ('selected','focus',images[(True,'focus')]),
                             ('focus',images[(False,'focus')]),
                             ('selected',images[(True,'normal')]))
    style.layout('Task.TCheckbutton',[(element,{'sticky':''})])
    style.configure('Task.TCheckbutton',background=colors['surface'],padding=0)


def install_palettes():
    for name, (bg, surface, fg, muted, accent) in PALETTES.items():
        STANDARD_THEMES[name]["colors"].update(
            bg=bg, fg=fg, primary=accent, success=accent, secondary=muted,
            inputbg=surface, inputfg=fg, selectbg=accent,
            selectfg="#15220f" if name != "flatly" else "#ffffff",
            border=surface, light=surface, dark=bg,
        )


def icon(name, color, size=24, master=None, tile=None):
    """Small antialiased semantic line icons; no external fonts or downloads."""
    image = Image.new("RGBA", (96, 96))
    draw = ImageDraw.Draw(image)
    def line(points):
        draw.line([(x*4, y*4) for x, y in points], fill=color, width=7, joint="curve")
    def box(bounds):
        draw.rounded_rectangle(tuple(v*4 for v in bounds), radius=5, outline=color, width=6)
    if name == "shield":
        line([(12,2),(21,6),(20,15),(16,20),(12,23),(8,20),(4,15),(3,6),(12,2)])
        line([(8,12),(11,15),(17,9)])
    elif name == "repair":
        box((3,5,21,20)); line([(8,5),(8,2),(16,2),(16,5)])
        line([(8,12),(16,12)]); line([(12,8),(12,16)])
    elif name == "disk":
        box((2,4,22,20)); line([(2,15),(22,15)]); line([(17,18),(19,18)])
    elif name == "optimize":
        box((2,3,22,21))
        line([(6,8),(17,8),(14,5)]); line([(17,8),(14,11)])
        line([(18,16),(7,16),(10,13)]); line([(7,16),(10,19)])
    elif name == "broom":
        line([(19,2),(10,12)]); line([(7,10),(14,17),(9,22),(2,15),(7,10)])
        line([(5,15),(10,20)])
    elif name == "cleanup":
        box((2,8,19,22)); line([(2,16),(19,16)]); line([(13,19),(16,19)])
        line([(19,1),(20,4),(23,5),(20,6),(19,9),(18,6),(15,5),(18,4),(19,1)])
    elif name == "overview":
        for bounds in ((3,3,10,10),(14,3,21,10),(3,14,10,21),(14,14,21,21)):
            box(bounds)
    elif name == "logs":
        box((4,2,20,22))
        for y in (7,12,17): line([(8,y),(16,y)])
    elif name == "history":
        draw.ellipse((8,8,88,88), outline=color, width=6)
        line([(12,6),(12,12),(17,15)])
    elif name == "diagnostics":
        box((2,3,22,19))
        line([(4,12),(8,12),(10,7),(13,16),(16,10),(20,10)])
        line([(8,23),(16,23)]); line([(12,19),(12,23)])
    elif name == "settings":
        for y,x in ((5,8),(12,16),(19,10)):
            line([(2,y),(22,y)]); box((x-2,y-2,x+2,y+2))
    elif name == "toolbox":
        box((2,7,22,22)); box((8,2,16,7))
        line([(2,13),(22,13)]); line([(11,11),(13,11),(13,15),(11,15),(11,11)])
    elif name == "tasks":
        box((3,2,21,22)); line([(7,17),(7,12)]); line([(12,17),(12,7)]); line([(17,17),(17,10)])
    elif name == "updates":
        line([(4,10),(6,5),(12,3),(18,5),(21,10),(16,9)])
        line([(20,14),(18,19),(12,21),(6,19),(3,14),(8,15)])
    elif name == "warning":
        line([(12,2),(23,21),(1,21),(12,2)])
        line([(12,9),(12,14)]); box((11,16,13,18))
    elif name in ("question","unavailable"):
        draw.ellipse((8,8,88,88),outline=color,width=6)
        if name == "question":
            line([(9,9),(10,7),(14,7),(15,9),(14,11),(12,12),(12,14)])
            box((11,16,13,18))
        else:
            line([(7,12),(17,12)])
    elif name == "info":
        draw.ellipse((8,8,88,88),outline=color,width=6)
        line([(12,10),(12,18)]); box((11,6,13,7))
    elif name == "ram":
        box((2,6,22,17))
        for p in (5,9,13,17):
            box((p,9,p+2,13))
            line([(p+1,17),(p+1,20)])
    elif name == "memory":
        box((5,5,19,19)); box((9,9,15,15))
        for p in (8,12,16):
            line([(p,2),(p,5)]); line([(p,19),(p,22)])
            line([(2,p),(5,p)]); line([(19,p),(22,p)])
    if tile:
        badge=Image.new('RGBA',(152,152))
        ImageDraw.Draw(badge).rounded_rectangle((0,0,151,151),radius=42,fill=tile)
        badge.alpha_composite(image,(28,28))
        image=badge
    return ImageTk.PhotoImage(image.resize((size,size), Image.Resampling.LANCZOS), master=master)


TASK_ICONS = {"DISM Health Restore": "repair", "SFC Scan": "shield", "Check Disk": "disk",
              "Clear Temp": "broom", "Disk Cleanup": "cleanup", "Drive Optimization": "optimize"}
