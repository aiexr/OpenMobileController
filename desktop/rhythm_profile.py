"""Local, single-key 4K bindings for the desktop monitor."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from string import ascii_uppercase

SOURCES = ("KeyD", "KeyF", "KeyJ", "KeyK")
CHOICES = (*ascii_uppercase, "Space")
FORMAT = "opencontroller-4k-v1"


@dataclass(frozen=True)
class Profile:
    name: str
    keys: tuple[str, ...]

    def __post_init__(self):
        if (not isinstance(self.name, str) or not self.name.isprintable()
                or self.name.strip() != self.name or not 1 <= len(self.name) <= 32):
            raise ValueError("Give this layout a name (1–32 characters).")
        if (not isinstance(self.keys, tuple) or len(self.keys) != 4
                or any(k not in CHOICES for k in self.keys) or len(set(self.keys)) != 4):
            raise ValueError("Choose four different keys from A–Z or Space.")

    def bindings(self):
        return dict(zip(SOURCES, (k if k == "Space" else "Key" + k for k in self.keys)))

    def save(self, path: Path):
        data = {"format": FORMAT, "name": self.name, "keys": self.keys}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path):
        def unique(pairs):
            result = dict(pairs)
            if len(result) != len(pairs):
                raise ValueError("Duplicate profile field.")
            return result

        with path.open("rb") as file:
            raw = file.read(4097)
        if len(raw) > 4096:
            raise ValueError("Layout file is too large.")
        try:
            data = json.loads(raw.decode("utf-8"), object_pairs_hook=unique)
        except (UnicodeError, ValueError, RecursionError) as exc:
            raise ValueError("Invalid layout file.") from exc
        if (not isinstance(data, dict) or set(data) != {"format", "name", "keys"}
                or data["format"] != FORMAT or not isinstance(data["keys"], list)):
            raise ValueError("Choose an OpenMobileController 4K profile.")
        return cls(data["name"], tuple(data["keys"]))


def edit_profile(parent, active: Profile | None, apply):
    import tkinter as tk
    from tkinter import filedialog, ttk

    window = tk.Toplevel(parent)
    window.title("4K bindings")
    window.resizable(False, False)
    window.transient(parent)
    window.columnconfigure(0, weight=1)
    panel = ttk.Frame(window, padding=(20, 16))
    panel.grid(sticky="ew")
    for column in range(4):
        panel.columnconfigure(column, weight=1)
    name = tk.StringVar(window)
    keys = [tk.StringVar(window) for _ in SOURCES]
    message = tk.StringVar(window)

    def preview(profile):
        name.set(profile.name)
        for field, key in zip(keys, profile.keys):
            field.set(key)
        message.set("Apply to use these keys in Keyboard mode.")

    def load():
        path = filedialog.askopenfilename(parent=window, filetypes=[("4K profiles", "*.json")])
        if path:
            try:
                preview(Profile.load(Path(path)))
            except (ValueError, OSError) as exc:
                message.set(f"Not loaded: {exc}")

    def finish(save=False):
        try:
            profile = Profile(name.get().strip(), tuple(k.get() for k in keys))
            if save:
                path = filedialog.asksaveasfilename(parent=window, defaultextension=".json",
                                                    filetypes=[("4K profiles", "*.json")])
                if path:
                    profile.save(Path(path))
                    message.set("Saved. Apply to use this layout here.")
                return
        except (OSError, ValueError) as exc:
            message.set(str(exc))
            return
        apply(profile)
        window.destroy()

    ttk.Label(panel, text="Layout name").grid(row=0, column=0, columnspan=4, sticky="w")
    ttk.Entry(panel, textvariable=name, width=32).grid(row=1, column=0, columnspan=4, sticky="ew")
    for index, key in enumerate(keys):
        ttk.Label(panel, text=f"Lane {index + 1} · {SOURCES[index][-1]}").grid(row=2, column=index, pady=(14, 4))
        ttk.Combobox(panel, textvariable=key, values=CHOICES, width=6, state="readonly").grid(row=3, column=index)
    ttk.Label(panel, textvariable=message, wraplength=330).grid(row=4, column=0, columnspan=4, pady=12)
    ttk.Separator(window).grid(sticky="ew")
    footer = ttk.Frame(window, padding=(18, 12))
    footer.grid(sticky="ew")
    footer.columnconfigure(2, weight=1)
    ttk.Button(footer, text="Load…", command=load).grid(row=0, column=0)
    ttk.Button(footer, text="Save as…", command=lambda: finish(True)).grid(row=0, column=1, padx=(8, 0))
    ttk.Button(footer, text="Cancel", command=window.destroy).grid(row=0, column=3, padx=(24, 8))
    ttk.Button(footer, text="Apply", command=finish, default="active").grid(row=0, column=4)
    preview(active or Profile("My 4K", tuple("DFJK")))
    window.wait_visibility()
    window.grab_set()
    parent.wait_window(window)
