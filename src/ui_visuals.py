"""Maintenance Goblin visual primitives. Original artwork, MIT (see LICENSE)."""
from PIL import Image, ImageDraw, ImageTk
from ttkbootstrap.themes.standard import STANDARD_THEMES

PALETTES = {
    "superhero": ("#191f27", "#242d38", "#eef2f6", "#aab8c8", "#8dc76a"),
    "darkly": ("#191b1e", "#272a2f", "#f0f2f4", "#b4bbc5", "#99ce77"),
    "flatly": ("#f3f5f7", "#ffffff", "#202a35", "#536273", "#376622"),
}


def install_palettes():
    for name, (bg, surface, fg, muted, accent) in PALETTES.items():
        STANDARD_THEMES[name]["colors"].update(
            bg=bg, fg=fg, primary=accent, success=accent, secondary=muted,
            inputbg=surface, inputfg=fg, selectbg=accent,
            selectfg="#15220f" if name != "flatly" else "#ffffff",
            border=surface, light=surface, dark=bg,
        )


def icon(name, color, size=24, master=None):
    """Small antialiased semantic line icons; no external fonts or downloads."""
    image = Image.new("RGBA", (96, 96))
    draw = ImageDraw.Draw(image)
    def line(points):
        draw.line([(x*4, y*4) for x, y in points], fill=color, width=6, joint="curve")
    def box(bounds):
        draw.rounded_rectangle(tuple(v*4 for v in bounds), radius=5, outline=color, width=6)
    if name == "shield":
        line([(12,2),(21,6),(20,15),(16,20),(12,23),(8,20),(4,15),(3,6),(12,2)])
        line([(8,12),(11,15),(17,9)])
    elif name == "repair":
        box((3,5,21,20)); line([(8,5),(8,2),(16,2),(16,5)])
        line([(8,12),(16,12)]); line([(12,8),(12,16)])
    elif name in ("disk", "optimize"):
        box((2,4,22,20)); line([(2,15),(22,15)]); line([(17,18),(19,18)])
        if name == "optimize":
            line([(7,8),(11,8),(9,11),(14,11),(12,14)])
    elif name == "broom":
        line([(19,2),(10,12)]); line([(7,10),(14,17),(9,22),(2,15),(7,10)])
        line([(5,15),(10,20)])
    elif name == "cleanup":
        box((4,6,20,22)); line([(2,6),(22,6)]); line([(8,6),(8,2),(16,2),(16,6)])
        line([(9,10),(9,18)]); line([(15,10),(15,18)])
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
    return ImageTk.PhotoImage(image.resize((size,size), Image.Resampling.LANCZOS), master=master)


TASK_ICONS = {"DISM Health Restore": "repair", "SFC Scan": "shield", "Check Disk": "disk",
              "Clear Temp": "broom", "Disk Cleanup": "cleanup", "Drive Optimization": "optimize"}
