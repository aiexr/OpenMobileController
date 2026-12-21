"""Primary display mapping. Offsets are measured to the center, as in OpenTabletDriver."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DisplayArea:
    screen: tuple[int, int]
    left: int
    top: int
    width: int
    height: int

    def __post_init__(self):
        if not (0 <= self.left < self.left + self.width <= self.screen[0]
                and 0 <= self.top < self.top + self.height <= self.screen[1]):
            raise ValueError("Keep the rectangle inside the display.")

    @classmethod
    def full(cls, screen):
        return cls(screen, 0, 0, *screen)

    @classmethod
    def square(cls, screen):
        side = min(screen)
        return cls.centered(screen, side, side, screen[0] / 2, screen[1] / 2)

    @classmethod
    def centered(cls, screen, width, height, x, y):
        if not (1 <= width <= screen[0] and 1 <= height <= screen[1]
                and width / 2 <= x <= screen[0] - width / 2
                and height / 2 <= y <= screen[1] - height / 2):
            raise ValueError("Keep the rectangle inside the display.")
        return cls(screen, round(x - width / 2), round(y - height / 2), width, height)

    def pixels(self, x, y):
        return (self.left + round(x * (self.width - 1) / 9999),
                self.top + round(y * (self.height - 1) / 9999))

    def absolute(self, x, y):
        # Preserve sub-pixel Tablet precision through the OC2 native adapters.
        def axis(value, offset, size, total):
            return round((offset * 9999 + value * (size - 1)) / max(1, total - 1))
        return axis(x, self.left, self.width, self.screen[0]), axis(y, self.top, self.height, self.screen[1])


def edit_area(parent, screen, current, apply):
    import tkinter as tk
    from tkinter import ttk

    dialog = tk.Toplevel(parent)
    dialog.title("Display Area")
    dialog.transient(parent)
    dialog.resizable(False, False)
    panel = ttk.Frame(dialog, padding=(20, 16))
    panel.grid()
    sw, sh = screen
    scale = min(440 / sw, 242 / sh)
    width, height = round(sw * scale), round(sh * scale)
    ttk.Label(panel, text=f"Main display   {sw} × {sh}").grid(row=0, columnspan=4, sticky="w")
    canvas = tk.Canvas(panel, width=width, height=height, highlightthickness=1,
                       highlightbackground="#80858c", background="#20252b")
    canvas.grid(row=1, columnspan=4, pady=12)
    outline = canvas.create_rectangle(0, 0, width, height, fill="#126eac", outline="#79d4ff", width=2)
    values = [tk.StringVar() for _ in range(4)]
    for column, (label, var) in enumerate(zip(("Width", "Height", "Center X", "Center Y"), values)):
        ttk.Label(panel, text=label).grid(row=2, column=column, sticky="w")
        ttk.Entry(panel, textvariable=var, width=10).grid(row=3, column=column, sticky="ew",
                                                          padx=(0, 8 if column < 3 else 0), pady=(4, 0))
    hint = tk.StringVar()
    ttk.Label(panel, textvariable=hint).grid(row=4, columnspan=4, sticky="w", pady=(10, 0))
    full = DisplayArea.full(screen)
    selected = current or full
    drag = None

    def render(area):
        nonlocal selected
        selected = area
        canvas.coords(outline, area.left * scale, area.top * scale,
                      (area.left + area.width) * scale, (area.top + area.height) * scale)
        hint.set("Drag to draw a new area. Shift-drag to move it.")
        confirm.state(["!disabled"])

    def populate(area):
        for var, number in zip(values, (area.width, area.height, area.left + area.width / 2,
                                        area.top + area.height / 2)):
            var.set(f"{number:g}")
        render(area)

    def changed(*_):
        try:
            w, h, x, y = (var.get() for var in values)
            render(DisplayArea.centered(screen, int(w), int(h), float(x), float(y)))
        except (ValueError, OverflowError):
            hint.set("Enter a valid size and center inside the display.")
            confirm.state(["disabled"])

    def point(event):
        return min(sw, max(0, round(event.x / scale))), min(sh, max(0, round(event.y / scale)))

    def start(event):
        nonlocal drag
        drag = point(event), selected, bool(event.state & 1)

    def move(event):
        if drag is None:
            return
        (x0, y0), original, moving = drag
        x, y = point(event)
        if moving:
            left = min(sw - original.width, max(0, original.left + x - x0))
            top = min(sh - original.height, max(0, original.top + y - y0))
            populate(DisplayArea(screen, left, top, original.width, original.height))
        elif x != x0 and y != y0:
            populate(DisplayArea(screen, min(x, x0), min(y, y0), abs(x-x0), abs(y-y0)))

    def finish():
        apply(None if selected == full else selected)
        dialog.destroy()

    canvas.bind("<ButtonPress-1>", start)
    canvas.bind("<B1-Motion>", move)
    ttk.Separator(dialog).grid(sticky="ew")
    footer = ttk.Frame(dialog, padding=(18, 12))
    footer.grid(sticky="ew")
    footer.columnconfigure(2, weight=1)
    ttk.Button(footer, text="Full display", command=lambda: populate(full)).grid(row=0, column=0)
    ttk.Button(footer, text="Fit square", command=lambda: populate(DisplayArea.square(screen))).grid(row=0, column=1, padx=8)
    ttk.Button(footer, text="Cancel", command=dialog.destroy).grid(row=0, column=3, padx=8)
    confirm = ttk.Button(footer, text="Apply", default="active", command=finish)
    confirm.grid(row=0, column=4)
    for var in values:
        var.trace_add("write", changed)
    populate(selected)
    dialog.bind("<Escape>", lambda _: dialog.destroy())
    dialog.bind("<Return>", lambda _: confirm.invoke())
    dialog.wait_visibility()
    dialog.grab_set()
    parent.wait_window(dialog)
