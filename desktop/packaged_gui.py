"""Native package launcher; the smoke flag is for hosted build verification."""
import platform
import sys
from pathlib import Path

from open_controller_gui import main


def check_packaged_window(root, ttk, host: str) -> None:
    """Check the frozen launcher's real defaults without sending any input."""
    def walk(widget):
        for child in widget.winfo_children():
            yield child
            yield from walk(child)

    widgets = list(walk(root))
    pickers = [widget for widget in widgets if isinstance(widget, ttk.Combobox)
               and "Keyboard" in root.tk.splitlist(widget.cget("values"))]
    if len(pickers) != 1:
        raise RuntimeError("The desktop mode picker did not initialize.")
    picker = pickers[0]
    allowed = tuple(root.tk.splitlist(picker.cget("values")))
    expected = {
        "Windows": ("Follow device", "Keyboard", "Trackpad", "Tablet", "MIDI", "Gamepad", "Air Bar", "Orbit"),
        "Linux": ("Follow device", "Keyboard", "Trackpad", "Gamepad"),
        "Darwin": ("Follow device", "Keyboard", "Trackpad", "Tablet", "MIDI", "Gamepad"),
    }[host]
    if allowed != expected or picker.get() != "Follow device":
        raise RuntimeError("This package has the wrong modes or does not default to Follow device.")

    def button(label):
        matches = [widget for widget in widgets if isinstance(widget, ttk.Button) and widget.cget("text") == label]
        if len(matches) != 1:
            raise RuntimeError(f"Expected one {label!r} button in the package.")
        return matches[0]

    if not button("Preview only").instate(("disabled",)) or button("Test Input").instate(("disabled",)):
        raise RuntimeError("Follow device must offer Test Input only.")
    demo = button("Try without a phone")
    if (not button("Test Input").winfo_ismapped() or button("Preview only").winfo_ismapped()
            or button("Stop").winfo_ismapped() or demo.winfo_ismapped()):
        raise RuntimeError("Idle controls should offer Test Input and keep the demo in Options.")
    options = button("Options")
    if not options.winfo_ismapped():
        raise RuntimeError("Missing Options button.")
    options.invoke()
    root.update()
    if not demo.winfo_ismapped() or demo.instate(("disabled",)):
        raise RuntimeError("The offline demo must be usable without connecting.")
    options.invoke()
    picker.set("Keyboard")
    picker.event_generate("<<ComboboxSelected>>")
    root.update()
    if not button("Enable Keyboard").winfo_ismapped() or button("Enable Keyboard").instate(("disabled",)):
        raise RuntimeError("Explicit Keyboard mode must still offer live output.")


def launch() -> int:
    if len(sys.argv) != 3 or sys.argv[1] != "--packaging-smoke-stamp":
        return main()
    if not getattr(sys, "frozen", False):
        raise RuntimeError("Smoke test requires the native package.")
    import tkinter
    from tkinter import ttk

    def show_then_close(root, _depth=0):
        # main() has constructed the real widgets and installed its callbacks
        # before it enters mainloop. Let Tk lay them out without pairing.
        root.update_idletasks()
        root.update()
        try:
            check_packaged_window(root, ttk, platform.system())
        finally:
            root.destroy()

    tkinter.Tk.mainloop = show_then_close
    result = main()
    if result == 0:
        Path(sys.argv[2]).write_text("OK\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    raise SystemExit(launch())
