"""Read OpenTabletDriver profile data locally. Plugin paths are identifiers only."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import sys

from display_area import DisplayArea
from tablet_filters import RadialSettings, TabletSettings


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate setting.")
    return result


def load_profiles(path: Path) -> list[dict]:
    with path.open("rb") as file:
        raw = file.read(1024 * 1024 + 1)
    if len(raw) > 1024 * 1024:
        raise ValueError("Settings file exceeds 1 MB.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Invalid settings JSON.") from exc
    profiles = data.get("Profiles", [data]) if isinstance(data, dict) else None
    if not (isinstance(profiles, list) and profiles and all(isinstance(p, dict) for p in profiles)):
        raise ValueError("Choose OpenTabletDriver settings.json or an exported profile.")
    if not any("AbsoluteModeSettings" in p or "Filters" in p for p in profiles):
        raise ValueError("No OpenTabletDriver profiles found.")
    return profiles


def _number(value):
    if type(value) not in (int, float) or not -1e9 < value < 1e9:
        raise ValueError("Invalid number in tablet profile.")
    return float(value)


def _size(area):
    if not isinstance(area, dict):
        raise ValueError("Missing profile area.")
    width, height = _number(area.get("Width")), _number(area.get("Height"))
    if min(width, height) < 0.001:
        raise ValueError("Invalid profile area.")
    return width, height


def _display(data, screen):
    width, height = _size(data)
    x, y = _number(data.get("X")), _number(data.get("Y"))
    if min(width, height) < 1 or _number(data.get("Rotation", 0)) != 0:
        raise ValueError("Unsupported display size or rotation.")
    try:
        return DisplayArea.centered(screen, round(width), round(height), x, y), False
    except ValueError:
        scale = min(screen[0] / width, screen[1] / height)
        return DisplayArea.centered(screen, max(1, round(width * scale)), max(1, round(height * scale)),
                                    screen[0] / 2, screen[1] / 2), True


@dataclass(frozen=True)
class ImportPreview:
    rate: int | None
    radial: RadialSettings | None
    area: DisplayArea | None
    fitted: bool
    summary: str


def preview(profile: dict, screen: tuple[int, int]) -> ImportPreview:
    absolute = profile.get("AbsoluteModeSettings", {})
    output = profile.get("OutputMode") or {}
    if not isinstance(absolute, dict) or not isinstance(output, dict):
        raise ValueError("Invalid output settings.")
    display = absolute.get("Display")
    area, fitted = None, False
    lines = []
    if display is not None:
        if str(output.get("Path", "AbsoluteMode")).split(".")[-1] == "AbsoluteMode":
            area, fitted = _display(display, screen)
        else:
            lines.append("Only absolute display mappings can be imported.")

    rate, radial = None, None
    filters = profile.get("Filters", [])
    if not isinstance(filters, list):
        raise ValueError("Invalid filter list.")
    skipped = 0
    for item in filters:
        if not isinstance(item, dict):
            raise ValueError("Invalid filter entry.")
        if item.get("Enable") is not True:
            continue
        name = item.get("Path")
        if name not in ("TemporalResampler", "RadialFollow.RadialFollowSmoothingScreenSpace",
                        "RadialFollow.RadialFollowSmoothingTabletSpace"):
            skipped += 1
            continue
        entries = item.get("Settings")
        if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get("Property"), str)
                                                   for e in entries):
            raise ValueError("Invalid filter settings.")
        values = _unique([(e["Property"], e.get("Value")) for e in entries])
        if name == "TemporalResampler":
            hz = _number(values.get("Frequency"))
            if rate is not None or not hz.is_integer() or hz <= 0:
                raise ValueError("Expected one positive whole-number resampling frequency.")
            rate = TabletSettings(int(hz)).rate
            lines.append(f"Temporal resampling   {rate} Hz (frequency only)")
        else:
            if radial is not None:
                raise ValueError("Choose a profile with one enabled Radial Follow filter.")
            tablet_space = name.endswith("TabletSpace")
            units = "mm" if tablet_space else "px"
            extent = _size(absolute.get("Tablet") if tablet_space else display)
            radial = RadialSettings(_number(values.get("OuterRadius")),
                                    _number(values.get("SmoothingCoefficient")),
                                    _number(values.get("InnerRadius", 0)), extent)
            lines.append(f"Radial Follow   {radial.inner:g}–{radial.outer:g} {units} · {radial.retention:g} smoothing")
            lines.append("Approximate smoothing. Soft knee and leak are skipped.")
    if skipped:
        lines.append(f"Other enabled filters skipped: {skipped}")
    if area is None and rate is None and radial is None:
        raise ValueError("No compatible display area or enabled filters in this profile.")
    if rate is None or radial is None:
        lines.append("Unlisted filters keep their current settings.")
    return ImportPreview(rate, radial, area, fitted, "\n".join(lines))


def import_settings(parent, screen, apply):
    import tkinter as tk
    from tkinter import filedialog, ttk

    folder = Path.home() / "Library/Application Support/OpenTabletDriver"
    options = {"initialdir": str(folder)} if sys.platform == "darwin" and folder.is_dir() else {}
    path = filedialog.askopenfilename(parent=parent, title="OpenTabletDriver settings",
                                      filetypes=[("OpenTabletDriver JSON", "*.json")], **options)
    if not path:
        return
    profiles = load_profiles(Path(path))
    window = tk.Toplevel(parent)
    window.title("Import OpenTabletDriver settings")
    window.transient(parent)
    window.resizable(False, False)
    panel = ttk.Frame(window, padding=(20, 16))
    panel.grid(sticky="ew")
    panel.columnconfigure(0, weight=1)
    names = []
    for index, profile in enumerate(profiles, 1):
        name = profile.get("Tablet")
        names.append(f"{index}. {name[:60]}" if isinstance(name, str) and name.isprintable() else f"Profile {index}")
    picker = ttk.Combobox(panel, values=names, state="readonly", width=36)
    picker.grid(sticky="ew")
    summary = ttk.Label(panel, wraplength=380)
    summary.grid(sticky="w", pady=12)
    use_area = tk.BooleanVar(window)
    mapping = ttk.Checkbutton(panel, variable=use_area)
    mapping.grid(sticky="w")
    ttk.Label(panel, text="Tablet Area stays on the device. Hardware rotation and bindings are skipped.",
              wraplength=380).grid(sticky="w", pady=(12, 0))
    ttk.Separator(window).grid(sticky="ew")
    footer = ttk.Frame(window, padding=(16, 12))
    footer.grid(sticky="e")
    selected = None

    def refresh(*_):
        nonlocal selected
        selected = None
        mapping.grid_remove()
        try:
            selected = preview(profiles[picker.current()], screen)
        except ValueError as exc:
            summary.configure(text=str(exc))
            confirm.state(["disabled"])
            return
        summary.configure(text=selected.summary)
        area = selected.area
        use_area.set(bool(area and not selected.fitted))
        if area:
            label = "Fit to main display" if selected.fitted else "Use display area"
            mapping.configure(text=f"{label}  ·  {area.width} × {area.height} at ({area.left}, {area.top})")
            mapping.grid()
        update_button()

    def update_button(*_):
        valid = selected and (selected.rate or selected.radial or use_area.get())
        confirm.state(["!disabled" if valid else "disabled"])

    def finish():
        if selected:
            apply(selected, use_area.get())
            window.destroy()

    ttk.Button(footer, text="Cancel", command=window.destroy).grid(row=0, column=0, padx=8)
    confirm = ttk.Button(footer, text="Apply", command=finish, default="active")
    confirm.grid(row=0, column=1)
    use_area.trace_add("write", update_button)
    picker.current(0)
    picker.bind("<<ComboboxSelected>>", refresh)
    window.bind("<Escape>", lambda _: window.destroy())
    refresh()
    window.wait_visibility()
    window.grab_set()
    parent.wait_window(window)
