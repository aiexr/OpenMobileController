"""Run the packaged monitor's actual UI callbacks with a synthetic USB phone."""
from collections import deque
from pathlib import Path
from queue import Queue
import runpy
import sys
import time
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


class SyntheticPhone:
    def __init__(self, mode):
        self.mode = mode
        self.started = []
        self.incoming = Queue()
        self.rest = b""

    def __enter__(self):
        return self

    def __exit__(self, *_error):
        return False

    def settimeout(self, timeout):
        self.timeout = timeout

    def setsockopt(self, *_args):
        pass

    def sendall(self, request):
        assert request == b"OCA 024681\n", request
        self.started.append(request)
        self.incoming.put(f"OK {self.mode}\n".encode())

    def recv(self, max_bytes):
        if not self.rest:
            self.rest = self.incoming.get(timeout=3)
        result, self.rest = self.rest[:max_bytes], self.rest[max_bytes:]
        return result

    def shutdown(self, _direction):
        self.incoming.put(b"")


class Variable:
    def __init__(self, value=""):
        self.value = value

    def set(self, value):
        self.value = value

    def get(self):
        return self.value


class Widget:
    def __init__(self, parent, text=None, textvariable=None, command=None, **options):
        self.root = parent.root
        self.root.widgets.append(self)
        self.text, self.variable, self.command, self.options = text, textvariable, command, options
        self.disabled = False

    def noop(self, *_args, **_kwargs):
        pass

    grid = grid_remove = pack = columnconfigure = focus_set = bind = noop

    def state(self, changes):
        if "disabled" in changes:
            self.disabled = True
        if "!disabled" in changes:
            self.disabled = False

    def configure(self, *, text):
        self.text = text

    def click(self):
        assert not self.disabled, self.text
        return self.command()


class Root:
    def __init__(self, ui_flow):
        self.root = self
        self.widgets, self.callbacks = [], deque()
        self.ui_flow = ui_flow
        self.closed = False

    title = minsize = columnconfigure = Widget.noop

    def protocol(self, event, callback):
        assert event == "WM_DELETE_WINDOW"
        self.close = callback

    def after(self, _ms, callback):
        self.callbacks.append(callback)

    def find(self, label):
        return next(widget for widget in self.widgets if widget.text == label)

    def has(self, text):
        return any(w.variable is not None and text in str(w.variable.get()) for w in self.widgets)

    def until(self, predicate):
        end = time.monotonic() + 4
        while not predicate() and time.monotonic() < end:
            if self.callbacks:
                self.callbacks.popleft()()
            time.sleep(.001)
        assert predicate(), [w.variable.get() for w in self.widgets if w.variable is not None]

    def mainloop(self):
        self.ui_flow(self)

    def destroy(self):
        self.closed = True


def test_archive(archive: Path):
    tablet, trackpad = SyntheticPhone("tablet"), SyntheticPhone("trackpad")
    available = deque([tablet, trackpad])

    def connect(address, *, timeout):
        assert address == ("127.0.0.1", 47823) and timeout > 0
        return available.popleft()

    def flow(root):
        masked = next(w for w in root.widgets if w.options.get("show") == "•")
        assert root.has("Follow iPhone") and root.find("Preview only").disabled
        root.find("Use existing USB helper").options["variable"].set(True)
        masked.variable.set("024681")
        test = root.find("Test Input")
        play = root.find("Preview only")
        offline = root.find("Try without a phone")
        stop = root.find("Stop")
        offline.click()
        assert root.has("Offline demo: Keyboard detected") and root.has("D released")
        assert offline.disabled and test.disabled and play.disabled
        # Even a queued keyboard event or stale callback must not start USB.
        test.command()
        play.command()
        assert not tablet.started and len(available) == 2
        root.until(lambda: root.has("Trackpad detected after reconnect"))
        assert root.has("Move: 5, -3")
        root.until(lambda: root.has("No phone connected and no input sent"))
        assert not test.disabled and play.disabled and masked.variable.get() == "024681"
        assert not tablet.started and len(available) == 2
        offline.click()
        stop.click()
        assert root.has("Offline demo stopped") and not test.disabled
        for _ in range(4):
            if root.callbacks:
                root.callbacks.popleft()()
        assert root.has("Offline demo stopped")
        test.click()
        root.until(lambda: root.has("Tablet detected"))
        tablet.incoming.put(b"A 1337 42\n")
        root.until(lambda: root.has("Position: 1337, 42"))
        # Switching layouts on the same phone ends the first session.
        tablet.incoming.put(b"R\n")
        tablet.incoming.put(b"")
        root.until(lambda: not test.disabled)
        assert masked.variable.get() == "024681"
        assert root.has("Choose Test Input to reconnect")
        test.click()
        root.until(lambda: root.has("Trackpad detected"))
        assert not root.has("Position: 1337, 42")
        trackpad.incoming.put(b"M 5 -3\n")
        root.until(lambda: root.has("Move: 5, -3"))
        root.find("Stop").click()
        root.until(lambda: not test.disabled)
        assert root.has("Disconnected.")
        root.close()
        assert root.closed and not available and tablet.started == trackpad.started == [b"OCA 024681\n"]

    fake_tk = ModuleType("tkinter")
    fake_tk.Tk = lambda: Root(flow)
    fake_tk.TclError = RuntimeError
    fake_tk.StringVar = fake_tk.BooleanVar = Variable
    fake_tk.ttk = SimpleNamespace(**{
        kind: Widget for kind in ("Frame", "Label", "Combobox", "Entry", "Button", "Separator", "Checkbutton")
    })
    with (
        patch.dict(sys.modules, {"tkinter": fake_tk}),
        patch("platform.system", return_value="Linux"),
        patch("socket.create_connection", side_effect=connect),
        patch("subprocess.Popen", side_effect=AssertionError("USB helper or input permission unexpectedly opened")),
        patch("shutil.which", return_value=None),
    ):
        try:
            runpy.run_path(str(archive), run_name="__main__")
        except SystemExit as exc:
            assert exc.code == 0, exc.code
        else:
            raise AssertionError("Packaged monitor did not return its exit status.")


if __name__ == "__main__":
    test_archive(Path(sys.argv[1]).resolve())
    print("Packaged monitor: offline demo and Stop; synthetic USB mode discovery, input, layout switch, reconnect, and Stop passed.")
