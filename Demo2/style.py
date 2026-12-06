"""Shared desktop colors, type, and widget configurations."""

from tkinter import PhotoImage, font, ttk

INK = "#1D242E"
MUTED = "#596575"
BLUE = "#145AB7"
BLUE_HOVER = "#104A98"
BLUE_WASH = "#E5EFFC"
PAPER = "#FFFFFF"
SIDEBAR = "#F1F3F7"
INSPECTOR = "#F8F9FB"
LINE = "#DCE2EB"
HOVER = "#E8ECF2"
WARNING = "#963D20"
GREEN = "#2C6B57"


def rounded_image(root, fill, border, size=22, radius=6):
    picture = PhotoImage(master=root, width=size, height=size)
    for y in range(size):
        for x in range(size):
            dx = max(radius - x - 0.5, x + 0.5 - (size - radius), 0)
            dy = max(radius - y - 0.5, y + 0.5 - (size - radius), 0)
            distance = dx * dx + dy * dy
            if distance <= radius * radius:
                edge = (distance > (radius - 1) ** 2 or
                        min(x, y, size - 1 - x, size - 1 - y) == 0)
                picture.put(border if edge else fill, (x, y))
    return picture


def buttons(root, style):
    images = []
    for name, normal, hover, border, focus in (
        ("TButton", PAPER, INSPECTOR, LINE, BLUE),
        ("Primary.TButton", BLUE, BLUE_HOVER, BLUE, INK),
        ("Quiet.TButton", SIDEBAR, HOVER, SIDEBAR, BLUE),
        ("NavSelected.TButton", BLUE_WASH, "#DCE9FC", BLUE_WASH, BLUE),
    ):
        plain = rounded_image(root, normal, border)
        active = rounded_image(root, hover, border if name == "TButton" else hover)
        focused = rounded_image(root, normal, focus)
        images.extend((plain, active, focused))
        element = f"{name}.Surface"
        style.element_create(element, "image", plain, ("focus", focused), ("active", active),
                             border=8, sticky="nsew")
        style.layout(name, [(element, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.label", {"sticky": "nsew"})]})]})])
    icon = rounded_image(root, BLUE, BLUE, 32, 8)
    for y, width in ((9, 15), (15, 12), (21, 9)):
        icon.put(PAPER, to=(9, y, 9 + width, y + 2))
    root.iconphoto(True, icon)
    root.ttm_images = images + [icon]


def setup(root):
    families = font.families(root)
    family = next((name for name in (".AppleSystemUIFont", "Segoe UI Variable", "Segoe UI",
                                    "Helvetica Neue", "Helvetica") if name in families),
                  font.nametofont("TkDefaultFont").actual("family"))
    fonts = {}
    for name, size, weight in (
        ("body", 10, "normal"), ("strong", 10, "bold"), ("small", 9, "normal"),
        ("section", 13, "bold"), ("title", 25, "bold"), ("brand", 16, "bold"),
    ):
        fonts[name] = font.Font(root, family=family, size=size, weight=weight)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", font=fonts["body"], background=PAPER, foreground=INK)
    style.configure("TButton", padding=(13, 7), background=PAPER, bordercolor=LINE,
                    lightcolor=PAPER, darkcolor=PAPER, focusthickness=1, focuscolor=BLUE)
    style.map("TButton", background=[("pressed", HOVER), ("active", INSPECTOR)],
              bordercolor=[("focus", BLUE)])
    style.configure("Primary.TButton", background=BLUE, foreground=PAPER,
                    lightcolor=BLUE, darkcolor=BLUE, bordercolor=BLUE, focuscolor=PAPER,
                    font=fonts["strong"])
    style.map("Primary.TButton", background=[("pressed", BLUE_HOVER), ("active", BLUE_HOVER)],
              foreground=[("disabled", MUTED)])
    style.configure("Quiet.TButton", background=SIDEBAR, bordercolor=SIDEBAR,
                    lightcolor=SIDEBAR, darkcolor=SIDEBAR, anchor="w", padding=(12, 6))
    style.map("Quiet.TButton", lightcolor=[("active", HOVER)], darkcolor=[("active", HOVER)],
              background=[("active", HOVER)], bordercolor=[("focus", BLUE), ("active", HOVER)])
    style.configure("NavSelected.TButton", background=BLUE_WASH, foreground=BLUE,
                    lightcolor=BLUE_WASH, darkcolor=BLUE_WASH, bordercolor=BLUE_WASH,
                    anchor="w", padding=(12, 6), font=fonts["strong"])
    style.map("NavSelected.TButton", bordercolor=[("focus", BLUE)])
    style.configure("TEntry", padding=(8, 6), bordercolor=LINE, fieldbackground=PAPER,
                    lightcolor=PAPER, darkcolor=PAPER)
    style.map("TEntry", bordercolor=[("focus", BLUE)])
    style.configure("TCombobox", padding=(8, 5), bordercolor=LINE, fieldbackground=PAPER,
                    selectbackground=PAPER, selectforeground=INK)
    style.map("TCombobox", fieldbackground=[("readonly", PAPER)],
              selectbackground=[("readonly", PAPER)], selectforeground=[("readonly", INK)])
    style.configure("Treeview", rowheight=43, relief="flat", borderwidth=0,
                    fieldbackground=PAPER, background=PAPER, foreground=INK,
                    bordercolor=LINE, lightcolor=PAPER, darkcolor=PAPER)
    style.configure("Treeview.Heading", background=INSPECTOR, foreground=MUTED,
                    font=fonts["small"], relief="flat", padding=(7, 9))
    style.map("Treeview", background=[("selected", BLUE_WASH)],
              foreground=[("selected", INK)])
    style.configure("Vertical.TScrollbar", width=9, borderwidth=0, background="#BAC6D4",
                    troughcolor=INSPECTOR, lightcolor="#BAC6D4", darkcolor="#BAC6D4",
                    relief="flat")
    style.map("Vertical.TScrollbar", background=[("active", "#9EADBF")])
    style.layout("Vertical.TScrollbar", [
        ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
            ("Vertical.Scrollbar.thumb", {"expand": 1, "sticky": "nswe"})]})])
    buttons(root, style)
    return fonts
