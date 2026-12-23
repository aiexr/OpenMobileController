"""Pair a phone or tablet over USB and test or play with OpenMobileController."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager, nullcontext
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import platform
import shutil
import socket
import subprocess
import sys
from threading import Event, Lock
import time

import air_bar
import orbit
import otd_profile
from display_area import DisplayArea, edit_area
import open_controller_gamepad as gamepad
from rhythm_profile import Profile, edit_profile
from tablet_filters import RADIAL, RATE_PRESETS, TabletSettings, parse_rate
from open_controller import (
    DEFAULT_MIDI_SETTINGS, DEFAULT_PORT, LOOPBACK, MIDI_BASE_MAX, PAIR_TIMEOUT, PAIR_TOKEN,
    midi_note, windows_midi, windows_midi_ports,
    CoreMIDIError, InputAccessError, PointerModeMismatch, ProtocolError,
    live_keyboard, live_pointer_output, mac_input_access_status, mac_midi, request_mac_keyboard_access,
    read_keyboard_frames, read_pointer_frames, run_pointer_session, run_session, validate_midi_settings,
)


AUTO_LABEL = "Follow device"
PHONE_MODE_LABELS = {"orbit": "Orbit", "slider": "Air Bar", "midi": "MIDI", "keyboard": "Keyboard", "trackpad": "Trackpad", "tablet": "Tablet", "gamepad": "Gamepad"}
AUTO_REPLIES = {f"OK {mode}".encode("ascii"): mode for mode in PHONE_MODE_LABELS}


class DiscoveryUnavailable(ProtocolError):
    """Follow device closed or returned a legacy OK without a mode."""


class Cancelled(Exception):
    """The user stopped the session."""


def usb_setup_hint(host: str) -> str:
    if host == "Darwin":
        return "USB helper not found. Run brew install libusbmuxd in Terminal, or use an existing local USB helper."
    return "USB helper not found. Install iproxy, or use an existing local USB helper on port 47823."


def session_status_after(session: DesktopSession, error: Exception | None) -> str:
    if isinstance(error, Cancelled):
        return "Disconnected."
    if session.cancel.is_set():
        if session.mode == "auto" and session.paired.is_set() and error is not None:
            return f"Preview ended: {error}"
        return "Disconnected."
    if isinstance(error, InputAccessError):
        return "Live input needs Accessibility permission. Choose Allow Input Control, or use Test Input without permission."
    if isinstance(error, CoreMIDIError):
        return f"{error} Use Preview MIDI to test the phone connection without sending notes."
    if session.paired.is_set() and isinstance(error, PointerModeMismatch):
        return "Pointer modes do not match. Select the same Trackpad or Tablet mode on your computer and mobile device, then reconnect."
    if not session.paired.is_set() and (
        isinstance(error, ProtocolError) or (session.usb_connected.is_set() and isinstance(error, OSError))
    ):
        if isinstance(error, DiscoveryUnavailable):
            return "Check the code and unlock your device. For older apps, select 4K on the phone and click Test Keyboard, or choose the mode manually."
        if session.keyboard_test:
            return "Keyboard test failed. Check the six-digit code, USB cable and 4K layout. Select Keyboard manually to retry."
        if session.mode == "auto":
            return "Could not detect the layout. Check the code, unlock your device or choose the mode manually."
        mode = {
            "keyboard": "a button layout", "midi": "MIDI or a button layout",
            "gamepad": "Gamepad or Controller output in IIDX or SDVX",
            "trackpad": "Trackpad", "tablet": "Tablet", "slider": "Air Bar → Slider I/O",
        }[session.mode]
        if session.mode in ("trackpad", "tablet"):
            mode += " (Trackpad and Tablet must match on both devices)"
        return (
            "The USB helper answered, but OpenMobileController on your device didn't pair. "
            f"Unlock your device, open OpenMobileController, select {mode}, and re-enter the six-digit code. "
            "If it still won't pair, try reconnecting the USB cable."
        )
    if session.paired.is_set() and (error is None or isinstance(error, ConnectionError)):
        return "Device disconnected. Unlock it, check the cable, and reconnect."
    if isinstance(error, TimeoutError) and session.paired.is_set():
        return "The device stopped responding. Bring OpenMobileController to the front and reconnect."
    if error:
        return str(error)
    return "Disconnected."


def request_input_control() -> str:
    """Only invoked from the explicit macOS permission button."""
    granted = request_mac_keyboard_access()
    if granted:
        return "Input control allowed."
    subprocess.Popen(["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])
    bundle = next((p for p in Path(sys.executable).parents if p.suffix == ".app"), None)
    if bundle and bundle.name in ("Python.app", "OpenMobileController.app"):
        return (
            f"In Accessibility, enable {bundle.stem}. If it’s missing, click +, press ⇧⌘G and enter "
            f"{bundle}\nTest Input needs no permission."
        )
    return (
        "In System Settings → Privacy & Security → Accessibility, enable OpenMobileController "
        "(or the Python launcher when running from source), then return and try Enable again. "
        "Test Input needs no permission."
    )


def find_proxy() -> str | None:
    command = shutil.which("iproxy")
    if command:
        return command
    if platform.system() == "Darwin":
        for path in ("/opt/homebrew/bin/iproxy", "/usr/local/bin/iproxy"):
            if Path(path).is_file() and os.access(path, os.X_OK):
                return path
    return None


def unused_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((LOOPBACK, 0))
        return sock.getsockname()[1]


def stop_proxy(process) -> None:
    if process.poll() is not None:
        return
    process.terminate()
    try:
        process.wait(timeout=1.5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=1.5)


@contextmanager
def usb_route(cancel: Event, *, manual: bool):
    if manual:
        yield DEFAULT_PORT, None
        return
    program = find_proxy()
    if not program:
        raise OSError(usb_setup_hint(platform.system()))
    if cancel.is_set():
        raise Cancelled
    port = unused_port()
    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if platform.system() == "Windows" else {}
    process = subprocess.Popen(
        [program, "--local", "--source", LOOPBACK, f"{port}:{DEFAULT_PORT}"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs,
    )
    try:
        yield port, process
    finally:
        stop_proxy(process)


def connect(port: int, proxy, cancel: Event) -> socket.socket:
    end = time.monotonic() + 2.5
    while True:
        if cancel.is_set():
            raise Cancelled
        if proxy is not None and proxy.poll() is not None:
            raise OSError("The USB helper could not start. Check that iproxy supports the current port syntax.")
        try:
            return socket.create_connection((LOOPBACK, port), timeout=0.75)
        except ConnectionRefusedError:
            if proxy is None or time.monotonic() >= end:
                if proxy is None:
                    raise OSError("Could not reach the USB helper on port 47823. Start your helper or turn off Use existing USB helper.") from None
                raise OSError("Could not reach the USB helper after starting it. Check your iproxy installation.") from None
            cancel.wait(0.045)


class DesktopSession:
    def __init__(
        self, *, live: bool, manual: bool, mode: str = "keyboard",
        midi_settings: tuple[int, int, int] = DEFAULT_MIDI_SETTINGS,
        midi_port: tuple[int, str] | None = None,
        tablet_settings: TabletSettings = TabletSettings(),
        display_area: DisplayArea | None = None,
        keyboard_test: bool = False,
        profile: Profile | None = None,
    ):
        if mode != "auto" and mode not in PHONE_MODE_LABELS:
            raise ValueError("Unsupported output mode.")
        if keyboard_test and (mode != "auto" or live):
            raise ValueError("The compatibility test is preview only.")
        if profile is not None and mode != "keyboard":
            raise ValueError("4K profiles require Keyboard mode.")
        self.bindings = profile.bindings() if profile else None
        self.keyboard_test = keyboard_test
        if mode == "auto" and live:
            raise ValueError("Choose a specific mode before enabling live input.")
        if mode == "gamepad" and live and platform.system() not in ("Linux", "Windows"):
            raise ValueError("Live Gamepad needs Windows or Linux. Use Test Input to preview.")
        if mode == "slider" and live and platform.system() != "Windows":
            raise ValueError("Live Air Bar needs Windows.")
        if mode == "midi":
            validate_midi_settings(*midi_settings)
        self.mode = mode
        self.midi_settings = midi_settings
        self.midi_port = midi_port
        if mode == "orbit" and live and platform.system() != "Windows":
            raise ValueError("Live Orbit needs Windows.")
        if display_area and mode not in ("orbit", "tablet"):
            raise ValueError("Display Area requires Tablet or Orbit.")
        self.display_area = display_area
        self.tablet_settings = tablet_settings
        self.live = live
        self.manual = manual
        self.cancel = Event()
        self.paired = Event()
        self.usb_connected = Event()
        self._lock = Lock()
        self._socket: socket.socket | None = None
        self._last: tuple[str, bool] | None = None
        self._pointer: str | None = None
        self._slider: str | None = None
        self._gamepad: gamepad.Event | None = None
        self.detected_mode: str | None = None

    @staticmethod
    def _pointer_status(op: str, x: int, y: int) -> str:
        if op in ("MouseL", "MouseR"):
            side = "Left" if op == "MouseL" else "Right"
            return f"{side} click {'pressed' if x else 'released'}"
        word = {"M": "Move", "S": "Scroll", "A": "Position"}[op]
        return f"{word}: {x}, {y}"

    def _run_auto_preview(self, conn: socket.socket | OfflinePreviewPhone, token: str) -> None:
        # One authenticated handshake and one continuous stream; no reconnect,
        # mode probes or access to any live output backend.
        reader = gamepad.Lines(conn, interrupted=self.cancel.is_set)
        conn.settimeout(PAIR_TIMEOUT)
        if self.keyboard_test:
            # A separate user-initiated test for older builds. Never accept
            # a bare OK on the discovery stream or reuse its buffered frames.
            conn.sendall(f"OC1 {token}\n".encode("ascii"))
            if reader.read(PAIR_TIMEOUT) != b"OK":
                raise ProtocolError("Keyboard test was not accepted.")
            mode = "keyboard"
        else:
            try:
                conn.sendall(f"OCA {token}\n".encode("ascii"))
                reply = reader.read(PAIR_TIMEOUT)
            except ConnectionError as exc:
                raise DiscoveryUnavailable("Phone closed before mode discovery.") from exc
            if reply in (None, b"OK"):
                raise DiscoveryUnavailable("No phone mode supplied.")
            mode = AUTO_REPLIES.get(reply)
            if mode is None:
                raise ProtocolError("Phone mode discovery was not accepted.")
        with self._lock:
            if self.cancel.is_set():
                raise Cancelled
            self.detected_mode = mode
            self.paired.set()

        def preview_key(key: str, down: bool) -> None:
            with self._lock:
                if not self.cancel.is_set():
                    self._last = key, down

        def preview_pointer(op: str, x: int, y: int) -> None:
            with self._lock:
                if not self.cancel.is_set():
                    self._pointer = self._pointer_status(op, x, y)

        if mode == "orbit":
            self._read_orbit(reader)
        elif mode == "slider":
            self._read_slider(reader)
        elif mode in ("keyboard", "midi"):
            read_keyboard_frames(reader.read, preview_key, instrument=mode == "midi")
        elif mode in ("trackpad", "tablet"):
            read_pointer_frames(reader.read, mode, preview_pointer)
        else:
            with self._gamepad_output() as preview_gamepad:
                gamepad.read_gamepad_frames(reader.read, preview_gamepad)

    def _read_orbit(self, reader: gamepad.Lines) -> None:
        if self.cancel.is_set():
            raise Cancelled
        with orbit.windows_touch(self.display_area) if self.live else nullcontext(None) as output:
            def receive(contacts):
                with self._lock:
                    if self.cancel.is_set():
                        raise Cancelled
                    if output is not None:
                        output(contacts)
                    self._pointer = f"Orbit: {len(contacts)} active"

            orbit.read_frames(reader.read, receive)

    def _read_slider(self, reader: gamepad.Lines) -> None:
        if self.cancel.is_set():
            raise Cancelled
        with air_bar.windows_slider() if self.live else nullcontext(None) as output:
            def receive(cells: int, beams: int) -> None:
                with self._lock:
                    if self.cancel.is_set():
                        raise Cancelled
                    if output is not None:
                        output(cells, beams)
                    self._slider = f"Air Bar: {cells.bit_count()} cells, air {beams.bit_count()}/6"

            air_bar.read_frames(reader.read, receive)

    def last_input_status(self) -> str | None:
        with self._lock:
            if self._slider is not None:
                return self._slider
            edge, pointer, event = self._last, self._pointer, self._gamepad
        if event is not None:
            kind = "Live Gamepad" if self.live else "Gamepad preview"
            if isinstance(event, gamepad.Stick):
                side = "Left" if event.side == "L" else "Right"
                return f"{kind}: {side} stick X {event.x}, Y {event.y}"
            control = "trigger" if event.name in ("LT", "RT") else "button"
            return f"{kind}: {event.name} {control} {'pressed' if event.pressed else 'released'}"
        if edge is None:
            return pointer
        key, down = edge
        if self.mode == "midi" or self.detected_mode == "midi":
            note = midi_note(key, self.midi_settings[0])
            kind = "Live MIDI" if self.live else "MIDI preview"
            return f"{kind}: note {note} {'on' if down else 'off'}"
        return f"{key.removeprefix('Key')} {'pressed' if down else 'released'}"

    def stop(self) -> None:
        self.cancel.set()
        with self._lock:
            if self._socket is not None:
                try:
                    self._socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    @contextmanager
    def _gamepad_output(self):
        # The phone accepted the code even if attaching the virtual controller fails.
        self.paired.set()
        if self.cancel.is_set():
            raise Cancelled
        with gamepad.live_gamepad() if self.live else nullcontext(None) as emit:
            def receive(event: gamepad.Event) -> None:
                # Shutdown wakes recv, but a complete frame may already be buffered.
                with self._lock:
                    if self.cancel.is_set():
                        raise Cancelled
                    if emit is not None:
                        emit(event)
                    self._gamepad = event

            yield receive

    def run(self, token: str) -> None:
        if not PAIR_TOKEN.fullmatch(token):
            raise ValueError("Enter the six-digit code from your phone or tablet.")
        with ExitStack() as cleanup:
            pointer_mode = self.mode in ("trackpad", "tablet")
            pointer = cleanup.enter_context(live_pointer_output(self.mode)) if pointer_mode and self.live else None
            emit = None
            if self.live and self.mode == "keyboard":
                emit = cleanup.enter_context(live_keyboard())
            elif self.live and self.mode == "midi":
                output = (windows_midi(*self.midi_settings, self.midi_port) if platform.system() == "Windows"
                          else mac_midi(*self.midi_settings))
                emit = cleanup.enter_context(output)
            port, proxy = cleanup.enter_context(usb_route(self.cancel, manual=self.manual))
            conn = cleanup.enter_context(connect(port, proxy, self.cancel))
            with self._lock:
                if self.cancel.is_set():
                    raise Cancelled
                self._socket = conn
            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.usb_connected.set()
                if self.mode == "auto":
                    self._run_auto_preview(conn, token)
                    return
                if self.mode in ("slider", "orbit"):
                    reader = gamepad.Lines(conn, interrupted=self.cancel.is_set)
                    conn.settimeout(PAIR_TIMEOUT)
                    protocol = "OCT" if self.mode == "orbit" else "OCS"
                    conn.sendall(f"{protocol} {token}\n".encode("ascii"))
                    if reader.read(PAIR_TIMEOUT) != b"OK":
                        if self.mode == "orbit":
                            raise ProtocolError("Select Orbit on the phone.")
                        raise ProtocolError("Select Air Bar and Slider I/O on the phone.")
                    self.paired.set()
                    if self.mode == "orbit":
                        self._read_orbit(reader)
                    else:
                        self._read_slider(reader)
                    return
                if self.mode == "gamepad":
                    gamepad.run_gamepad_session(conn, token, self._gamepad_output)
                    return

                posted: set[str] = set()

                def receive(key: str, down: bool) -> None:
                    if self.bindings is not None:
                        if key not in self.bindings:
                            return
                        key = self.bindings[key]
                    if emit:
                        # Keep posting key-up even after Stop. Never post new downs after it.
                        if down:
                            if self.cancel.is_set():
                                return
                            # Record before posting, so an uncertain failure still gets a release.
                            posted.add(key)
                            emit(key, True)
                        elif key in posted:
                            emit(key, False)
                            posted.discard(key)
                    with self._lock:
                        self._last = key, down

                pointer_buttons: set[str] = set()
                def receive_pointer(op: str, x: int, y: int) -> None:
                    if op == "A" and self.display_area is not None:
                        x, y = self.display_area.absolute(x, y)
                    button = op in ("MouseL", "MouseR")
                    if pointer:
                        if button and not x:
                            if op in pointer_buttons:
                                pointer(op, x, y)
                                pointer_buttons.discard(op)
                        elif not self.cancel.is_set():
                            if button:
                                pointer_buttons.add(op)
                            pointer(op, x, y)
                    with self._lock:
                        self._pointer = self._pointer_status(op, x, y)

                if pointer_mode:
                    run_pointer_session(conn, token, self.mode, receive_pointer, on_paired=self.paired.set,
                                        tablet_settings=self.tablet_settings)
                else:
                    run_session(conn, token, receive, midi=self.mode == "midi", on_paired=self.paired.set)
            finally:
                with self._lock:
                    self._socket = None


class OfflinePreviewPhone:
    """In-memory wire response. Never owns a socket, helper or input device."""

    def __init__(self, response: bytes):
        self._response = response
        self._pending = b""
        self._started = False

    def settimeout(self, _seconds: float) -> None:
        pass

    def sendall(self, request: bytes) -> None:
        if self._started or request != b"OCA 000000\n":
            raise ProtocolError("Invalid offline demo greeting.")
        self._started = True
        self._pending = self._response

    def recv(self, maximum: int) -> bytes:
        result, self._pending = self._pending[:maximum], self._pending[maximum:]
        return result


def offline_preview_samples() -> list[tuple[str, str]]:
    """Exercise the real preview parser across a simulated mode change."""
    samples = []
    for response in (b"OK keyboard\nD KeyD\nU KeyD\nR\n", b"OK trackpad\nM 5 -3\n"):
        preview = DesktopSession(live=False, manual=True, mode="auto")
        # Call only the stream parser; run() is the real USB entry point.
        preview._run_auto_preview(OfflinePreviewPhone(response), "000000")
        mode = preview.detected_mode
        event = preview.last_input_status()
        if mode is None or event is None:
            raise ProtocolError("The offline demo did not receive input.")
        samples.append((PHONE_MODE_LABELS[mode], event))
    return samples


def main() -> int:
    try:
        import tkinter as tk
        from tkinter import ttk
    except ImportError:
        print("Tk is missing. On Mac, use the Python.org installer or install the Homebrew Tk formula matching your Python.", file=sys.stderr)
        return 1
    try:
        root = tk.Tk()
    except tk.TclError as exc:
        print(f"Could not open the OpenMobileController window: {exc}", file=sys.stderr)
        return 1

    root.title("OpenMobileController")
    root.minsize(448, 215)
    root.resizable(False, False)
    root.rowconfigure(0, weight=1)
    root.columnconfigure(0, weight=1)
    frame = ttk.Frame(root, padding=(22, 18))
    frame.grid(sticky="nsew")
    frame.columnconfigure(0, weight=1)

    code = tk.StringVar()
    status = tk.StringVar()
    last = tk.StringVar()
    access_status = tk.StringVar()
    manual = tk.BooleanVar(value=False)
    host = platform.system()
    modes = {AUTO_LABEL: "auto", "Keyboard": "keyboard"}
    if host in ("Darwin", "Windows", "Linux"):
        modes["Trackpad"] = "trackpad"
    if host in ("Darwin", "Windows"):
        modes["Tablet"] = "tablet"
        modes["MIDI"] = "midi"
    modes["Gamepad"] = "gamepad"
    if host == "Windows":
        modes["Air Bar"] = "slider"
        modes["Orbit"] = "orbit"
    mode = tk.StringVar(value=AUTO_LABEL)
    areas: dict[str, DisplayArea | None] = {}
    rates = ("Off", *(f"{hz} Hz" for hz in RATE_PRESETS))
    strengths = {"Off": "off", **{name.title(): name for name in RADIAL}}
    rate = tk.StringVar(value="Off")
    strength = tk.StringVar(value="Off")
    midi_values = tuple(tk.StringVar(value=str(value)) for value in DEFAULT_MIDI_SETTINGS) if "MIDI" in modes else ()
    port_label = tk.StringVar()
    midi_ports: dict[str, tuple[int, str]] = {}
    session: DesktopSession | None = None
    future = None
    closing = False
    demo: object | None = None
    pending_output: str | None = None
    retry_offer: object | None = None
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="opencontroller-usb")

    def reset_status() -> None:
        status.set("Enter the six-digit code from your phone or tablet."
                   if manual.get() or find_proxy() else usb_setup_hint(host))

    def show_running(title: str) -> None:
        hide_retry()
        heading.configure(text=title)
        for widget in (test_button, play_button, entry, advanced, demo_button, profile_button,
                       reset_button, mode_picker, *midi_entries):
            widget.state(["disabled"])
        for widget in (options_button, options, test_button, play_button, profile_row, help_label, area_row, *tablet_widgets):
            widget.grid_remove()
        if permission_button:
            permission_button.state(["disabled"])
            access_row.grid_remove()
        if midi_options:
            midi_options.grid_remove()
        stop_button.grid()
        stop_button.state(["!disabled"])

    def refresh_access() -> None:
        if host != "Darwin" or mode.get() in ("Gamepad", "MIDI"):
            return
        try:
            allowed = mac_input_access_status()
        except OSError as exc:
            access_status.set(f"Accessibility status unavailable: {exc}")
        else:
            access_status.set(
                "Input control allowed." if allowed else
                "Live input needs permission."
            )

    def idle() -> None:
        heading.configure(text="Connect over USB")
        stop_button.grid_remove()
        options_button.grid()
        test_button.grid()
        if show_options:
            options.grid()
        setup_button.grid_remove()
        setup_button.state(["disabled"])
        for widget in (test_button, play_button, entry, advanced, demo_button, profile_button, reset_button):
            widget.state(["!disabled"])
        if permission_button:
            permission_button.state(["!disabled"])
        mode_picker.state(["!disabled", "readonly"])
        stop_button.state(["disabled"])
        update_mode()

    def hide_retry() -> None:
        nonlocal retry_offer
        retry_offer = None
        retry_button.state(["disabled"])
        retry_button.grid_remove()

    def offer_keyboard_test() -> None:
        nonlocal retry_offer
        marker = retry_offer = object()
        retry_button.grid()

        def ready() -> None:
            if retry_offer is marker and not closing:
                retry_button.state(["!disabled"])

        # ControllerTransport declines new connections for one second after
        # a rejected greeting. Do not reconnect; only unlock the button.
        root.after(1100, ready)

    def start(live: bool, *, keyboard_test: bool = False) -> None:
        nonlocal session, future
        if closing or demo is not None or future is not None:
            return
        if keyboard_test and (retry_button.instate(["disabled"]) or mode.get() != AUTO_LABEL):
            return
        token = code.get().strip()
        if not PAIR_TOKEN.fullmatch(token):
            status.set("Enter the six-digit code from your phone or tablet.")
            entry.focus_set()
            return
        output_mode = modes[mode.get()]
        midi_settings = DEFAULT_MIDI_SETTINGS
        if output_mode == "midi":
            try:
                base, channel, velocity = (int(value.get()) for value in midi_values)
            except ValueError:
                status.set("Enter whole numbers for MIDI base, channel and velocity.")
                return
            midi_settings = base, channel, velocity
            if host == "Windows" and live and port_label.get() not in midi_ports:
                status.set("Choose a MIDI output. For FL Studio, create a virtual MIDI port and click Refresh.")
                return
        selected_area = areas.get(mode.get())
        try:
            if selected_area and selected_area.screen != orbit.screen_size(root):
                raise ValueError("Display size changed. Select Display Area again.")
            session = DesktopSession(
                display_area=selected_area,
                live=live, manual=manual.get(), mode=output_mode,
                midi_settings=midi_settings, midi_port=midi_ports.get(port_label.get()), keyboard_test=keyboard_test,
                profile=profile if output_mode == "keyboard" else None,
                tablet_settings=(TabletSettings(parse_rate(rate.get()), strengths[strength.get()])
                                 if output_mode == "tablet" else TabletSettings()),
            )
        except (OSError, ValueError) as exc:
            status.set(str(exc))
            return
        show_running("Live input" if live else "Input preview")
        show_input("")
        status.set("Starting MIDI and connecting…" if live and output_mode == "midi" else "Connecting over USB…")
        future = executor.submit(session.run, token)

    def start_demo() -> None:
        nonlocal demo
        if demo is not None or future is not None or closing:
            return
        try:
            (first_mode, first_input), (second_mode, second_input) = offline_preview_samples()
        except (ValueError, ProtocolError):
            status.set("Offline demo couldn't load. No USB connection was attempted.")
            return
        marker = demo = object()
        show_running("Offline demo")
        steps = [
            (f"{first_mode} detected.", first_input),
            ("Layout changed. Reconnecting…", ""),
            (f"{second_mode} detected after reconnect.", second_input),
            ("Offline demo finished. No phone connected and no input sent.", second_input),
        ]

        def step(index: int) -> None:
            nonlocal demo
            if demo is not marker or closing:
                return
            message, sample = steps[index]
            status.set(message)
            show_input(sample)
            if index + 1 < len(steps):
                root.after(1400, lambda: step(index + 1))
            else:
                demo = None
                idle()

        step(0)

    def detected_output() -> str | None:
        if not session or session.mode != "auto" or not session.paired.is_set():
            return None
        label = PHONE_MODE_LABELS[session.detected_mode]
        if label not in modes or (label == "Gamepad" and host not in ("Windows", "Linux")):
            return None
        return label

    def prepare_output() -> None:
        # Stop preview first. Never reconnect, request access or enable output
        # here; the user must make a separate choice after the USB worker ends.
        nonlocal pending_output
        if (closing or not session or not future or future.done()
                or session.cancel.is_set() or not session.last_input_status()):
            return
        selected = detected_output()
        if selected:
            stop()
            pending_output = selected

    def stop() -> None:
        nonlocal demo, pending_output
        pending_output = None
        setup_button.state(["disabled"])
        if demo is not None:
            demo = None
            status.set("Offline demo stopped. No input sent.")
            show_input("")
            idle()
            return
        if session:
            session.stop()
            status.set("Stopping and releasing held inputs…")
            stop_button.state(["disabled"])

    def request_access() -> None:
        if demo is not None:
            return
        try:
            message = request_input_control()
        except OSError as exc:
            message = f"Could not request input control or open System Settings: {exc}. Open Privacy & Security → Accessibility manually."
        refresh_access()
        status.set(message)

    def refresh() -> None:
        nonlocal session, future, pending_output
        if session is not None and future is not None:
            input_status = session.last_input_status()
            if input_status:
                show_input(input_status)
            if future.done():
                error = future.exception()
                reason = session_status_after(session, error)
                # In preview mode, switching layouts on the phone ends this
                # stream. Keep the masked code in this open window so the user
                # can start another explicit test without typing it again.
                can_retest = session.mode == "auto" and session.paired.is_set()
                if session.paired.is_set() and not can_retest:
                    code.set("")
                if pending_output and not closing and can_retest and (error is None or isinstance(error, Cancelled)):
                    mode.set(pending_output)
                    status.set(f"{pending_output} selected. Choose Enable {pending_output} to send input.")
                    show_input("")
                else:
                    status.set(reason + (" Choose Test Input to reconnect." if can_retest else ""))
                pending_output = None
                offer_retry = isinstance(error, DiscoveryUnavailable) and not session.cancel.is_set()
                session, future = None, None
                idle()
                if offer_retry and not closing:
                    offer_keyboard_test()
            elif session.paired.is_set() and not session.cancel.is_set():
                ready = {
                    "keyboard": "Keyboard on. Switch to your game.",
                    "trackpad": "Trackpad on. Move a finger on your phone.",
                    "tablet": "Tablet on. Touch to point and draw.",
                    "midi": (f"Live MIDI on. Sending to {session.midi_port[1]}." if session.midi_port
                             else "Live MIDI on. Enable OpenMobileController MIDI in your DAW."),
                    "gamepad": "Gamepad connected. Live controller output enabled.",
                    "orbit": "Orbit on. Touches go to the selected display area.",
                    "slider": "Air Bar connected. Slider and air input enabled.",
                }
                if session.live:
                    status.set(ready[session.mode])
                elif session.mode == "auto":
                    label = PHONE_MODE_LABELS[session.detected_mode]
                    if not detected_output():
                        requirement = {
                            "MIDI": "Live MIDI needs macOS or Windows.",
                            "Tablet": "Live Tablet needs macOS or Windows.",
                            "Gamepad": "Live Gamepad needs Windows or Linux.",
                            "Air Bar": "Live Air Bar needs Windows.",
                            "Orbit": "Live Orbit needs Windows.",
                        }.get(label, "Live output isn't available on this computer.")
                        status.set(f"{label} detected. Preview only. {requirement}")
                    elif session.keyboard_test and not input_status:
                        status.set("Keyboard test connected. Hold D on the 4K layout, then release. Live input stays off.")
                    elif not input_status:
                        status.set(f"{label} detected. Try a control on your device. No input is sent to other apps.")
                    else:
                        status.set(f"{label} detected. End the test to select this output. Live input stays off.")
                        if setup_button.instate(["disabled"]):
                            setup_button.configure(text=f"Set up {label}")
                            setup_button.state(["!disabled"])
                            setup_button.grid()
                elif session.mode == "midi":
                    status.set("MIDI preview connected. No notes are sent.")
                elif session.mode == "gamepad":
                    status.set("Gamepad preview connected. No input will be sent.")
                else:
                    status.set("Connected for testing. No input will be sent.")
            elif session.usb_connected.is_set() and not session.cancel.is_set():
                status.set("USB helper connected. Waiting for the device…")
        if closing and future is None:
            root.destroy()
        else:
            root.after(40, refresh)

    def close() -> None:
        nonlocal closing
        closing = True
        stop()
        if future is None:
            root.destroy()

    heading = ttk.Label(frame, font=("TkDefaultFont", 17, "bold"))
    heading.grid(sticky="w")
    ttk.Label(frame, textvariable=status, wraplength=400).grid(sticky="w", pady=(4, 0))

    fields = ttk.Frame(frame)
    fields.grid(sticky="ew", pady=(18, 0))
    fields.columnconfigure(0, weight=1)
    fields.columnconfigure(1, weight=1)
    ttk.Label(fields, text="Pairing code").grid(row=0, column=0, sticky="w")
    entry = ttk.Entry(fields, textvariable=code, width=14, show="•")
    entry.grid(row=1, column=0, sticky="ew", padx=(0, 16), pady=(4, 0))
    entry.bind("<Return>", lambda _event: start(False))
    ttk.Label(fields, text="Output").grid(row=0, column=1, sticky="w")
    mode_picker = ttk.Combobox(fields, textvariable=mode, values=tuple(modes), width=18, state="readonly")
    mode_picker.grid(row=1, column=1, sticky="ew", pady=(4, 0))

    tablet_widgets = []
    if "Tablet" in modes:
        for column, (title, variable, choices) in enumerate((
            ("Temporal resampling (Hz)", rate, rates), ("Radial Follow smoothing", strength, strengths),
        )):
            label = ttk.Label(fields, text=title)
            label.grid(row=2, column=column, sticky="w", pady=(12, 0))
            picker = ttk.Combobox(fields, textvariable=variable, values=tuple(choices),
                                  width=16 if column == 0 else 20, state="normal" if variable is rate else "readonly")
            if variable is strength:
                strength_picker = picker
            picker.grid(row=3, column=column, sticky="ew", padx=(0, 16 if column == 0 else 0), pady=(4, 0))
            tablet_widgets.extend((label, picker))

    def choose_area():
        chosen = mode.get()
        try:
            screen = orbit.screen_size(root)
        except OSError as exc:
            status.set(str(exc))
            return
        previous = areas.get(chosen)

        def apply(area):
            areas[chosen] = area
            update_mode()
            reset_status()
            show_input("")

        edit_area(root, screen, previous if previous and previous.screen == screen else None, apply)

    area_row = ttk.Frame(fields)
    area_row.grid(row=4, columnspan=2, sticky="ew", pady=(10, 0))
    area_row.columnconfigure(0, weight=1)
    area_label = ttk.Label(area_row)
    area_label.grid(row=0, column=0, sticky="w")
    area_label.configure(wraplength=190)
    ttk.Button(area_row, text="Display Area…", command=choose_area).grid(row=0, column=1)

    def import_tablet():
        def apply(selected, use_area):
            if selected.rate is not None:
                rate.set(f"{selected.rate} Hz")
            if selected.radial is not None:
                strengths["Imported"] = selected.radial
                strength_picker.configure(values=tuple(strengths))
                strength.set("Imported")
            if use_area:
                areas["Tablet"] = None if selected.area == DisplayArea.full(screen) else selected.area
            update_mode()
            show_input("")
            status.set("OpenTabletDriver settings applied to Tablet.")

        try:
            screen = orbit.screen_size(root)
            otd_profile.import_settings(root, screen, apply)
        except (OSError, ValueError) as exc:
            status.set(f"Couldn’t import settings. {exc}")

    if "Tablet" in modes:
        import_button = ttk.Button(area_row, text="Import OTD…", command=import_tablet)
        import_button.grid(row=0, column=2, padx=(8, 0))
        tablet_widgets.append(import_button)

    mode_help = tk.StringVar()
    help_label = ttk.Label(frame, textvariable=mode_help, wraplength=400)
    help_label.grid(sticky="w", pady=(12, 0))
    profile: Profile | None = None

    def set_profile(selected):
        nonlocal profile
        profile = selected
        show_input("")
        status.set("Keyboard off. Test Input to preview.")
        update_mode()

    profile_row = ttk.Frame(frame)
    profile_row.grid(sticky="ew", pady=(10, 0))
    profile_button = ttk.Button(profile_row, text="4K bindings…",
                                command=lambda: edit_profile(root, profile, set_profile))
    profile_row.columnconfigure(0, weight=1)
    profile_button.grid(row=0, column=1)
    reset_button = ttk.Button(profile_row, text="Use phone keys", command=lambda: set_profile(None))
    reset_button.grid(row=0, column=0, sticky="e", padx=(0, 8))
    midi_options = None
    midi_entries = []

    def refresh_ports():
        midi_ports.clear()
        try:
            for index, name in windows_midi_ports().items():
                midi_ports[f"{index} · {name}"] = (index, name)
        except OSError as exc:
            status.set(str(exc))
        port_picker.configure(values=tuple(midi_ports))
        if port_label.get() not in midi_ports:
            port_label.set("Select MIDI output" if midi_ports else "No MIDI outputs found")

    if "MIDI" in modes:
        midi_options = ttk.Frame(frame)
        midi_options.grid(sticky="w", pady=(12, 0))
        labels = (f"Legacy base (0–{MIDI_BASE_MAX})", "Channel (1–16)", "Velocity (1–127)")
        for column, (label, value) in enumerate(zip(labels, midi_values)):
            ttk.Label(midi_options, text=label).grid(row=0, column=column, sticky="w", padx=(0, 12))
            midi_entry = ttk.Entry(midi_options, textvariable=value, width=8)
            midi_entry.grid(row=1, column=column, sticky="w", pady=(3, 0))
            midi_entries.append(midi_entry)
        if host == "Windows":
            port_row = ttk.Frame(midi_options)
            port_row.grid(row=2, columnspan=3, sticky="w", pady=(8, 0))
            port_picker = ttk.Combobox(port_row, textvariable=port_label, width=33, state="readonly")
            port_picker.pack(side="left")
            refresh_button = ttk.Button(port_row, text="Refresh", command=refresh_ports)
            refresh_button.pack(side="left", padx=6)
            midi_entries.extend((port_picker, refresh_button))
    permission_button = None
    if host == "Darwin":
        access_row = ttk.Frame(frame)
        access_row.grid(sticky="ew", pady=(12, 0))
        access_row.columnconfigure(0, weight=1)
        ttk.Label(access_row, textvariable=access_status, wraplength=222).grid(row=0, column=0, sticky="w")
        permission_button = ttk.Button(access_row, text="Allow Input Control…", command=request_access)
        permission_button.grid(row=0, column=1, padx=(8, 0))

    last_label = ttk.Label(frame, textvariable=last, wraplength=400)
    # Both can reappear together after Stop or a completed demo.
    last_label.grid(row=7, column=0, sticky="w", pady=(12, 0))
    last_label.grid_remove()

    def show_input(value: str) -> None:
        if last.get() == value:
            return
        last.set(value)
        if value:
            last_label.grid()
        else:
            last_label.grid_remove()

    show_options = False
    options = ttk.Frame(frame)
    options.grid(row=8, column=0, sticky="ew", pady=(14, 0))
    options.grid_remove()
    options.columnconfigure(0, weight=1)
    advanced = ttk.Checkbutton(options, text="Use existing USB helper", variable=manual, command=reset_status)
    advanced.grid(row=0, column=0, sticky="w")
    demo_button = ttk.Button(options, text="Try without a phone", command=start_demo)
    demo_button.grid(row=0, column=1, padx=(8, 0))

    def toggle_options() -> None:
        nonlocal show_options
        show_options = not show_options
        if show_options:
            options.grid()
        else:
            options.grid_remove()
        options_button.configure(text="Hide Options" if show_options else "Options")

    ttk.Separator(root).grid(row=1, column=0, sticky="ew")
    footer = ttk.Frame(root, padding=(20, 12))
    footer.grid(row=2, column=0, sticky="ew")
    footer.columnconfigure(0, weight=1)
    options_button = ttk.Button(footer, text="Options", command=toggle_options)
    options_button.grid(row=0, column=0, sticky="w")
    retry_button = ttk.Button(footer, text="Test Keyboard", command=lambda: start(False, keyboard_test=True))
    retry_button.grid(row=0, column=1, padx=(8, 0))
    test_button = ttk.Button(footer, text="Test Input", command=lambda: start(False))
    test_button.grid(row=0, column=2, padx=(8, 0))
    play_button = ttk.Button(footer, command=lambda: start(True))
    play_button.grid(row=0, column=3, padx=(8, 0))
    stop_button = ttk.Button(footer, text="Stop", command=stop)
    stop_button.grid(row=0, column=4, padx=(8, 0))
    setup_button = ttk.Button(footer, command=prepare_output, default="active")
    setup_button.grid(row=0, column=5, padx=(8, 0))

    def update_mode(_event=None) -> None:
        hide_retry()
        if _event is not None:
            reset_status()
            show_input("")
        chosen = mode.get()
        if chosen in ("Tablet", "Orbit"):
            area = areas.get(chosen)
            if area:
                center_x, center_y = area.left + area.width / 2, area.top + area.height / 2
                area_label.configure(text=f"{area.width} × {area.height} · Center {center_x:g}, {center_y:g}")
            else:
                area_label.configure(text="Full main display")
            area_row.grid()
        else:
            area_row.grid_remove()
        for widget in tablet_widgets:
            if chosen == "Tablet":
                widget.grid()
            else:
                widget.grid_remove()
        if chosen == "Keyboard":
            profile_row.grid()
            if profile:
                reset_button.grid()
            else:
                reset_button.grid_remove()
            reset_button.state(["!disabled" if profile else "disabled"])
        else:
            profile_row.grid_remove()
        is_midi = chosen == "MIDI"
        is_gamepad = chosen == "Gamepad"
        is_auto = chosen == AUTO_LABEL
        preview_only = is_auto or (is_gamepad and host not in ("Windows", "Linux"))
        if preview_only:
            play_button.grid_remove()
        else:
            play_button.grid()
        test_button.configure(text="Preview MIDI" if is_midi else "Test Input",
                              default="active" if preview_only else "normal")
        play_button.configure(text="Preview only" if preview_only else f"Enable {chosen}", default="active")
        play_button.state(["disabled" if preview_only else "!disabled"])
        mode_help.set({
            AUTO_LABEL: "",
            "Keyboard": (f"4K · {profile.name}: {' / '.join(profile.keys)}\n"
                         "Select 4K on the phone. Only D, F, J and K are remapped; other keys are ignored."
                         if profile else "On the phone, choose a pad or arcade layout."),
            "Air Bar": "Choose Air Bar → Output → Slider I/O on the phone. Close other slider senders before enabling the Brokenithm input buffer.",
            "Gamepad": (
                "Use Gamepad or choose Controller output in SDVX or IIDX. Enable Gamepad needs vJoy device 1 with X, Y and at least 7 buttons."
                if host == "Windows" else
                "Mac supports Gamepad preview only."
                if preview_only else
                "Experimental. Select Gamepad on the phone. Test Input previews only. Enable Gamepad needs evdev and /dev/uinput access."
            ),
            "Trackpad": (
                "Choose Trackpad on the phone. One finger moves, two scroll."
                + (" Enable Trackpad needs evdev and /dev/uinput access." if host == "Linux" else "")
            ),
            "Tablet": "",
            "Orbit": "Fit the display area to the circular playfield.",
            "MIDI": "Choose MIDI on your iPhone or iPad. " + (
                "For FL Studio, select a virtual port here and enable it under MIDI settings → Input. "
                "For standalone sound, choose Microsoft GS Wavetable Synth."
                if host == "Windows" else
                "In FL Studio, enable OpenMobileController MIDI under MIDI settings → Input."
            ),
        }[chosen])
        if is_auto or chosen == "Tablet":
            help_label.grid_remove()
        else:
            help_label.grid()
        if midi_options is not None:
            if is_midi:
                midi_options.grid()
                if host == "Windows":
                    refresh_ports()
                for widget in midi_entries:
                    widget.state(["!disabled"])
            else:
                midi_options.grid_remove()
        if permission_button:
            if is_auto or is_midi or is_gamepad:
                access_row.grid_remove()
                permission_button.state(["disabled"])
            else:
                access_row.grid()
                permission_button.state(["!disabled"])
                refresh_access()

    reset_status()
    mode_picker.bind("<<ComboboxSelected>>", update_mode)
    idle()
    entry.focus_set()
    root.protocol("WM_DELETE_WINDOW", close)
    refresh()
    try:
        root.mainloop()
    finally:
        if session is not None:
            session.stop()
        executor.shutdown(wait=True, cancel_futures=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
