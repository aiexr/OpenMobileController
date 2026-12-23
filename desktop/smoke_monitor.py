"""Run the packaged monitor's actual UI callbacks with a synthetic USB phone."""
from collections import deque
from pathlib import Path
from queue import Empty, Queue
from tempfile import TemporaryDirectory
import json
import runpy
import sys
import time
from types import ModuleType, SimpleNamespace
from unittest.mock import patch


class SyntheticPhone:
    def __init__(self, mode, protocol="OCA", *, reply=None):
        self.reply = reply
        self.mode = mode
        self.protocol = protocol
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
        assert request == f"{self.protocol} 024681\n".encode(), request
        self.started.append(request)
        default = f"OK {self.mode}\n".encode() if self.protocol == "OCA" else b"OK\n"
        self.incoming.put(default if self.reply is None else self.reply)

    def recv(self, max_bytes):
        if not self.rest:
            try:
                self.rest = self.incoming.get(timeout=min(3, self.timeout))
            except Empty as exc:
                raise TimeoutError from exc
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

    pack = columnconfigure = focus_set = bind = noop

    def grid(self, **_kwargs):
        self.visible = True

    def grid_remove(self):
        self.visible = False

    def instate(self, states):
        assert states == ["disabled"]
        return self.disabled

    def state(self, changes):
        if "disabled" in changes:
            self.disabled = True
        if "!disabled" in changes:
            self.disabled = False

    def configure(self, *, text=None, **options):
        if text is not None:
            self.text = text
        self.options.update(options)

    def click(self):
        assert not self.disabled and getattr(self, "visible", True), self.text
        return self.command()


class Root:
    def __init__(self, ui_flow):
        self.root = self
        self.widgets, self.callbacks = [], deque()
        self.ui_flow = ui_flow
        self.closed = False

    title = minsize = resizable = rowconfigure = columnconfigure = wait_window = transient = wait_visibility = grab_set = Widget.noop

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


def test_archive(archive: Path, host="Linux", *, use_trackpad=False, use_midi=False):
    tablet, trackpad = SyntheticPhone("tablet"), SyntheticPhone("trackpad")
    gamepad = SyntheticPhone("gamepad")
    # A separate preview, then another explicit Test Input after setup.
    selected, protocol, frame, expected = {
        "Linux": ("Gamepad", "OCG", b"B A 0\n", "A button released"),
        "Windows": ("Keyboard", "OC1", b"D KeyF\n", "F pressed"),
        "Darwin": ("Tablet", "OC2", b"A 42 13\n", "Position: 42, 13"),
    }[host]
    if use_midi:
        selected, protocol, frame, expected = "MIDI", "OC1", b"D Piano60\n", "MIDI preview: note 60 on"
    if use_trackpad:
        selected, protocol, frame, expected = "Trackpad", "OC2", b"M 1 2\n", "Move: 1, 2"
    preview = gamepad if host == "Linux" else SyntheticPhone(selected.lower())
    explicit = SyntheticPhone(selected.lower(), protocol, reply=b"OK midi\n" if use_midi else None)
    available = deque([tablet, trackpad, gamepad])
    if host != "Linux":
        available.append(preview)
    available.append(explicit)
    total = len(available)

    def connect(address, *, timeout):
        assert address == ("127.0.0.1", 47823) and timeout > 0
        return available.popleft()

    def flow(root):
        masked = next(w for w in root.widgets if w.options.get("show") == "•")
        assert root.has("Follow device") and root.find("Preview only").disabled
        root.find("Options").click()
        root.find("Use existing USB helper").options["variable"].set(True)
        masked.variable.set("024681")
        test = root.find("Test Input")
        setup = next(w for w in root.widgets if w.command and w.command.__name__ == "prepare_output")
        assert setup.disabled and not setup.visible
        play = root.find("Preview only")
        offline = root.find("Try without a phone")
        stop = root.find("Stop")
        assert not stop.visible and not play.visible and test.visible
        offline.click()
        assert stop.visible and not play.visible and not test.visible
        assert root.has("Keyboard detected") and root.has("D released")
        assert offline.disabled and test.disabled and play.disabled
        assert setup.disabled and not setup.visible
        setup.command()
        # Even a queued keyboard event or stale callback must not start USB.
        test.command()
        play.command()
        assert not tablet.started and len(available) == total
        root.until(lambda: root.has("Trackpad detected after reconnect"))
        assert root.has("Move: 5, -3")
        root.until(lambda: root.has("No phone connected and no input sent"))
        assert not test.disabled and play.disabled and masked.variable.get() == "024681"
        assert not tablet.started and len(available) == total
        offline.click()
        stop.click()
        assert root.has("Offline demo stopped") and not test.disabled
        for _ in range(4):
            if root.callbacks:
                root.callbacks.popleft()()
        assert root.has("Offline demo stopped")
        test.click()
        root.until(lambda: root.has("Tablet detected"))
        assert not setup.visible and setup.disabled
        setup.command()  # No input has arrived.
        tablet.incoming.put(b"A 1337 42\n")
        root.until(lambda: root.has("Position: 1337, 42"))
        if host == "Linux":
            assert root.has("Live Tablet needs macOS or Windows.")
            assert setup.disabled and not setup.visible
            setup.command()
        else:
            assert setup.visible and not setup.disabled and setup.text == "Set up Tablet"
        # Switching layouts on the same phone ends the first session.
        tablet.incoming.put(b"R\n")
        tablet.incoming.put(b"")
        root.until(lambda: not test.disabled)
        assert masked.variable.get() == "024681"
        assert root.has("Choose Test Input to reconnect")
        assert not setup.visible and setup.disabled
        setup.command()
        assert root.has("Follow device") and play.disabled
        test.click()
        root.until(lambda: root.has("Trackpad detected"))
        assert not root.has("Position: 1337, 42")
        trackpad.incoming.put(b"M 5 -3\nM 4")  # Stop during a split frame.
        root.until(lambda: root.has("Move: 5, -3"))
        assert setup.visible and setup.text == "Set up Trackpad" and play.disabled
        # A regular Stop must never preselect output.
        stop.click()
        root.until(lambda: not test.disabled)
        assert root.has("Disconnected.") and root.has("Follow device")
        assert not setup.visible and setup.disabled
        test.click()
        root.until(lambda: root.has("Gamepad detected"))
        gamepad.incoming.put(b"B A 1\nB A")
        root.until(lambda: root.has("Gamepad preview: A button pressed"))
        if host != "Linux":
            if host == "Windows":
                assert setup.visible and setup.text == "Set up Gamepad"
            else:
                assert root.has("Live Gamepad needs Windows or Linux.")
                assert setup.disabled and not setup.visible
            stop.click()
            root.until(lambda: not test.disabled)
            test.click()
            root.until(lambda: root.has(selected + " detected"))
            # A local shutdown during a split frame must not lose setup.
            preview.incoming.put(frame + (b"M 4" if use_trackpad else frame[:3]))
            root.until(lambda: root.has(expected))

        assert setup.visible and setup.text == "Set up " + selected and play.disabled
        setup.click()
        setup.command()  # A duplicate callback cannot start live input.
        assert play.disabled and test.disabled and setup.disabled
        root.until(lambda: not test.disabled)
        assert not setup.visible and setup.disabled
        assert root.find("Enable " + selected) is play and not play.disabled
        assert root.has(selected + " selected.") and not root.has(expected)
        assert play.visible and test.visible and not stop.visible
        assert masked.variable.get() == "024681"
        assert tablet.started == trackpad.started == [b"OCA 024681\n"]
        assert gamepad.started == [b"OCA 024681\n"]
        assert preview.started == [b"OCA 024681\n"]
        assert not explicit.started and len(available) == 1
        if selected == "Tablet":
            for value in ("240 Hz", "Strong"):
                picker = next(w for w in root.widgets if value in w.options.get("values", ()))
                assert picker.visible and picker.variable.get() == "Off"
                if value == "240 Hz":
                    assert picker.options["state"] == "normal"
                    picker.variable.set("invalid")
                    test.click()
                    assert root.has("Enter a whole number") and not explicit.started
                    picker.variable.set("360")
                else:
                    assert picker.options["state"] == "readonly"
                    picker.variable.set(value)
        if use_midi:
            assert root.find("Preview MIDI") is test
            if host == "Windows":
                play.click()
                assert root.has("Choose a MIDI output") and not explicit.started
        # Retest the detected mode explicitly without typing a new code.
        test.click()
        root.until(lambda: bool(explicit.started))
        assert play.disabled and not setup.visible and not available
        if selected == "Tablet":
            assert not root.find("Radial Follow smoothing").visible
            explicit.incoming.put(frame + b"A 142 13\n")
            root.until(lambda: root.has("Position: 112, 13"))
        else:
            explicit.incoming.put(frame)
            root.until(lambda: root.has(expected))
        stop.click()
        root.until(lambda: not test.disabled)
        if selected == "Tablet":
            assert root.find("Radial Follow smoothing").visible and root.has("360")
        assert not masked.variable.get()
        root.close()
        assert root.closed

    if use_midi and host == "Windows":
        with patch("ctypes.WinDLL", create=True) as winmm:
            winmm.return_value.midiOutGetNumDevs.return_value = 0
            launch_monitor(archive, host, flow, connect)
            winmm.return_value.midiOutOpen.assert_not_called()
    else:
        launch_monitor(archive, host, flow, connect)


def test_keyboard_retry(archive: Path, host: str):
    rejected = SyntheticPhone("keyboard", reply=b"")
    old = SyntheticPhone("keyboard", reply=b"OK\nD KeyJ\n")
    keyboard = SyntheticPhone("keyboard", "OC1")
    available = deque([rejected, old, keyboard])

    def connect(address, *, timeout):
        assert address == ("127.0.0.1", 47823) and timeout > 0
        return available.popleft()

    def flow(root):
        masked = next(w for w in root.widgets if w.options.get("show") == "•")
        masked.variable.set("024681")
        root.find("Options").click()
        root.find("Use existing USB helper").options["variable"].set(True)
        test, retry = root.find("Test Input"), root.find("Test Keyboard")
        play = root.find("Preview only")
        assert not retry.visible and retry.disabled
        retry.command()
        assert len(available) == 3 and play.disabled
        test.click()
        root.until(lambda: not test.disabled)
        assert retry.visible and retry.disabled
        retry.command()  # The phone may still be refusing connections.
        assert len(available) == 2 and rejected.started == [b"OCA 024681\n"]
        root.find("Try without a phone").click()
        root.until(lambda: root.has("No phone connected and no input sent"))
        assert not retry.visible and retry.disabled
        retry.command()  # A delayed callback must not re-arm the old offer.
        assert len(available) == 2
        test.click()
        root.until(lambda: not retry.disabled)
        assert old.started == [b"OCA 024681\n"] and not keyboard.started
        assert retry.visible and not retry.disabled and root.has("select 4K")
        assert not root.has("J pressed") and play.disabled
        assert masked.variable.get() == "024681"
        retry.click()
        retry.command()  # A duplicate click cannot open another connection.
        root.until(lambda: root.has("Hold D"))
        assert keyboard.started == [b"OC1 024681\n"] and not available
        assert not retry.visible and retry.disabled and play.disabled
        assert not root.has("J pressed")
        keyboard.incoming.put(b"D KeyD\n")
        root.until(lambda: root.has("D pressed"))
        keyboard.incoming.put(b"U KeyD\n")
        root.until(lambda: root.has("D released"))
        root.find("Set up Keyboard").click()
        root.until(lambda: not test.disabled)
        retry.command()
        assert not test.disabled and root.find("Enable Keyboard") is play
        assert root.has("Keyboard selected.") and masked.variable.get() == "024681"
        root.close()
        assert root.closed

    launch_monitor(archive, host, flow, connect)


def test_profile(archive, host):
    phone = SyntheticPhone("keyboard", "OC1")

    def flow(root):
        root.find("Options").click()
        root.find("Use existing USB helper").options["variable"].set(True)
        next(w for w in root.widgets if w.options.get("show") == "•").variable.set("024681")
        next(w for w in root.widgets if w.variable and w.variable.get() == "Follow device").variable.set("Keyboard")
        button = root.find("4K bindings…")
        button.click()
        dialog = root.dialog
        dialog.find("Load…").click()
        assert dialog.has("Travel") and not root.has("Travel") and not phone.started
        dialog.find("Save as…").click()
        assert json.loads(copy.read_text()) == data and not root.has("Travel")
        dialog.find("Cancel").click()
        assert dialog.closed and not phone.started
        button.click()
        root.dialog.find("Load…").click()
        root.dialog.find("Apply").click()
        assert root.has("Travel: A / S / K / L") and not phone.started
        root.find("Test Input").click()
        root.until(lambda: bool(phone.started))
        assert button.disabled and root.find("Use phone keys").disabled
        phone.incoming.put(b"D KeyD\n")
        root.until(lambda: root.has("A pressed"))
        phone.incoming.put(b"U KeyD\n")
        root.until(lambda: root.has("A released"))
        root.find("Stop").click()
        root.until(lambda: not button.disabled)
        root.find("Use phone keys").click()
        assert not root.has("Travel")
        root.close()

    with TemporaryDirectory() as folder:
        path = Path(folder) / "travel.json"
        copy = Path(folder) / "copy.json"
        data = {"format": "opencontroller-4k-v1", "name": "Travel", "keys": list("ASKL")}
        path.write_text(json.dumps(data), encoding="utf-8")
        launch_monitor(archive, host, flow, lambda *a, **kw: phone, files=(path, copy))


def launch_monitor(archive, host, flow, connect, files=None):
    def dialog(root):
        root.dialog = Root(None)
        return root.dialog

    fake_tk = ModuleType("tkinter")
    fake_tk.Tk = lambda: Root(flow)
    fake_tk.Toplevel = dialog
    if files:
        fake_tk.filedialog = SimpleNamespace(askopenfilename=lambda **kw: files[0],
                                             asksaveasfilename=lambda **kw: files[1])
    fake_tk.TclError = RuntimeError
    fake_tk.StringVar = fake_tk.BooleanVar = Variable
    fake_tk.ttk = SimpleNamespace(**{
        kind: Widget for kind in ("Frame", "Label", "Combobox", "Entry", "Button", "Separator", "Checkbutton")
    })
    with (
        patch.dict(sys.modules, {"tkinter": fake_tk}),
        patch("platform.system", return_value=host),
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
    for host in ("Linux", "Windows", "Darwin"):
        test_archive(Path(sys.argv[1]).resolve(), host)
        test_keyboard_retry(Path(sys.argv[1]).resolve(), host)
        test_profile(Path(sys.argv[1]).resolve(), host)
    test_archive(Path(sys.argv[1]).resolve(), "Windows", use_trackpad=True)
    for host in ("Windows", "Darwin"):
        test_archive(Path(sys.argv[1]).resolve(), host, use_midi=True)
    print("Packaged monitor: offline demo and Stop; synthetic USB mode discovery, input, layout switch, reconnect, and Stop passed.")
