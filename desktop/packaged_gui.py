"""Native package launcher; the smoke flag is for hosted build verification."""
import sys
from pathlib import Path

from open_controller_gui import main


def launch() -> int:
    if len(sys.argv) != 3 or sys.argv[1] != "--packaging-smoke-stamp":
        return main()
    if not getattr(sys, "frozen", False):
        raise RuntimeError("Smoke test requires the native package.")
    import tkinter

    def show_then_close(root, _depth=0):
        # main() has constructed the real widgets and installed its callbacks
        # before it enters mainloop. Let Tk lay them out without pairing.
        root.update_idletasks()
        root.update()
        if not root.winfo_children():
            raise RuntimeError("The desktop window did not initialize.")
        root.destroy()

    tkinter.Tk.mainloop = show_then_close
    result = main()
    if result == 0:
        Path(sys.argv[2]).write_text("OK\n", encoding="utf-8")
    return result


if __name__ == "__main__":
    raise SystemExit(launch())
