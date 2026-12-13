"""Pair an iPhone over USB and test or play with OpenController."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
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

from open_controller import (
    DEFAULT_PORT, LOOPBACK, MIDI_PAD_OFFSETS, PAIR_TOKEN, InputAccessError, PointerModeMismatch, ProtocolError,
    live_keyboard, mac_input_access_status, mac_midi, mac_pointer, request_mac_keyboard_access,
    run_pointer_session, run_session,
)


class Cancelled(Exception):
    """The user stopped the session."""


def usb_setup_hint(host: str) -> str:
    if host == "Darwin":
        return "USB helper not found. Run brew install libusbmuxd in Terminal, or use an existing local USB helper."
    return "USB helper not found. Install iproxy, or use an existing local USB helper on port 47823."


def session_status_after(session: DesktopSession, error: Exception | None) -> str:
    if session.cancel.is_set() or isinstance(error, Cancelled):
        return "Disconnected."
    if isinstance(error, InputAccessError):
        return "Live input needs Accessibility permission. Choose Allow Input Control, or use Test Input without permission."
    if session.paired.is_set() and isinstance(error, PointerModeMismatch):
        return "Pointer modes do not match. Select the same Trackpad or Tablet mode on your Mac and iPhone, then reconnect."
    if not session.paired.is_set() and (
        isinstance(error, ProtocolError) or (session.usb_connected.is_set() and isinstance(error, OSError))
    ):
        mode = {"keyboard": "a button layout", "midi": "a button layout", "trackpad": "Trackpad", "tablet": "Tablet"}[session.mode]
        return f"No pairing response. Unlock your iPhone, select {mode} (Trackpad and Tablet must match on both devices), and check the six-digit code and USB cable."
    if session.paired.is_set() and (error is None or isinstance(error, ConnectionError)):
        return "iPhone disconnected. Unlock it, check the cable, and reconnect."
    if isinstance(error, TimeoutError) and session.paired.is_set():
        return "The iPhone stopped responding. Bring OpenController to the front and reconnect."
    if error:
        return str(error)
    return "Disconnected."


def request_input_control() -> str:
    """Only invoked from the explicit macOS permission button."""
    granted = request_mac_keyboard_access()
    if granted:
        return "Input control allowed."
    subprocess.Popen(["/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"])
    return (
        "In System Settings → Privacy & Security → Accessibility, enable OpenController "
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
    def __init__(self, *, live: bool, manual: bool, mode: str = "keyboard"):
        if mode not in ("keyboard", "trackpad", "tablet", "midi"):
            raise ValueError("Unsupported output mode.")
        self.mode = mode
        self.live = live
        self.manual = manual
        self.cancel = Event()
        self.paired = Event()
        self.usb_connected = Event()
        self._lock = Lock()
        self._socket: socket.socket | None = None
        self._last: tuple[str, bool] | None = None
        self._pointer: str | None = None

    def last_edge(self) -> tuple[str, bool] | None:
        with self._lock:
            return self._last

    def last_pointer(self) -> str | None:
        with self._lock:
            return self._pointer

    def stop(self) -> None:
        self.cancel.set()
        with self._lock:
            if self._socket is not None:
                try:
                    self._socket.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

    def run(self, token: str) -> None:
        if not PAIR_TOKEN.fullmatch(token):
            raise ValueError("Enter the six-digit code from your iPhone.")
        with ExitStack() as cleanup:
            pointer_mode = self.mode in ("trackpad", "tablet")
            pointer = mac_pointer() if pointer_mode and self.live else None
            emit = None
            if self.live and self.mode == "keyboard":
                emit = cleanup.enter_context(live_keyboard())
            elif self.live and self.mode == "midi":
                emit = cleanup.enter_context(mac_midi(48, 1, 100))
            port, proxy = cleanup.enter_context(usb_route(self.cancel, manual=self.manual))
            conn = cleanup.enter_context(connect(port, proxy, self.cancel))
            with self._lock:
                if self.cancel.is_set():
                    raise Cancelled
                self._socket = conn
            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.usb_connected.set()

                posted: set[str] = set()

                def receive(key: str, down: bool) -> None:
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
                        if button:
                            side = "Left" if op == "MouseL" else "Right"
                            self._pointer = f"{side} click {'pressed' if x else 'released'}"
                        else:
                            word = {"M": "Move", "S": "Scroll", "A": "Position"}[op]
                            self._pointer = f"{word}: {x}, {y}"

                if pointer_mode:
                    run_pointer_session(conn, token, self.mode, receive_pointer, on_paired=self.paired.set)
                else:
                    run_session(conn, token, receive, on_paired=self.paired.set)
            finally:
                with self._lock:
                    self._socket = None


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
        print(f"Could not open the OpenController window: {exc}", file=sys.stderr)
        return 1

    root.title("OpenController")
    root.minsize(470, 390)
    root.columnconfigure(0, weight=1)
    frame = ttk.Frame(root, padding=22)
    frame.grid(sticky="nsew")
    frame.columnconfigure(0, weight=1)

    code = tk.StringVar()
    status = tk.StringVar(value="Not connected" if find_proxy() else usb_setup_hint(platform.system()))
    last = tk.StringVar(value="No input yet")
    access_status = tk.StringVar()
    manual = tk.BooleanVar(value=False)
    host = platform.system()
    modes = {"Keyboard": "keyboard"}
    if host == "Darwin":
        modes |= {"Trackpad": "trackpad", "Tablet": "tablet", "MIDI": "midi"}
    mode = tk.StringVar(value="Keyboard")
    session: DesktopSession | None = None
    future = None
    closing = False
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="opencontroller-usb")

    def refresh_access() -> None:
        if host != "Darwin":
            return
        try:
            allowed = mac_input_access_status()
        except OSError as exc:
            access_status.set(f"Accessibility status unavailable: {exc}")
        else:
            access_status.set(
                "Accessibility: allowed for this app." if allowed else
                "Accessibility: not allowed for this app. Test Input works without it."
            )

    def idle() -> None:
        for widget in (test_button, play_button, entry, advanced):
            widget.state(["!disabled"])
        if permission_button:
            permission_button.state(["!disabled"])
        mode_picker.state(["!disabled", "readonly"])
        stop_button.state(["disabled"])
        update_mode()
        refresh_access()

    def start(live: bool) -> None:
        nonlocal session, future
        if future is not None:
            return
        token = code.get().strip()
        if not PAIR_TOKEN.fullmatch(token):
            status.set("Enter the six-digit code from your iPhone.")
            entry.focus_set()
            return
        session = DesktopSession(live=live, manual=manual.get(), mode=modes[mode.get()])
        mode_picker.state(["disabled"])
        for widget in (test_button, play_button, entry, advanced):
            widget.state(["disabled"])
        if permission_button:
            permission_button.state(["disabled"])
        stop_button.state(["!disabled"])
        last.set("No input yet")
        status.set("Connecting to iPhone…")
        future = executor.submit(session.run, token)

    def stop() -> None:
        if session:
            session.stop()
            status.set("Stopping and releasing held inputs…")
            stop_button.state(["disabled"])

    def request_access() -> None:
        try:
            message = request_input_control()
        except OSError as exc:
            message = f"Could not request input control or open System Settings: {exc}. Open Privacy & Security → Accessibility manually."
        refresh_access()
        status.set(message)

    def refresh() -> None:
        nonlocal session, future
        if session is not None and future is not None:
            edge = session.last_edge()
            pointer_status = session.last_pointer()
            if pointer_status:
                last.set(pointer_status)
            elif edge:
                key, down = edge
                name = f"MIDI note {48 + MIDI_PAD_OFFSETS[key]}" if session.mode == "midi" else key.removeprefix("Key")
                last.set(f"{name} {'pressed' if down else 'released'}")
            if future.done():
                error = future.exception()
                reason = session_status_after(session, error)
                if session.paired.is_set():
                    code.set("")
                session, future = None, None
                status.set(reason)
                idle()
            elif session.paired.is_set() and not session.cancel.is_set():
                ready = {
                    "keyboard": "Keyboard on. Switch to your game.",
                    "trackpad": "Trackpad on. Move a finger on your phone.",
                    "tablet": "Tablet on. Touch to point and draw.",
                    "midi": "MIDI on. Enable OpenController MIDI in your DAW.",
                }
                status.set(ready[session.mode] if session.live else "Connected for testing. No input will be sent.")
            elif session.usb_connected.is_set() and not session.cancel.is_set():
                status.set("USB helper connected. Waiting for the iPhone…")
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

    ttk.Label(frame, text="OpenController", font=("TkDefaultFont", 23, "bold")).grid(sticky="w")
    ttk.Label(frame, text="Plug in your iPhone, open the app, and enter its code.").grid(sticky="w", pady=(6, 14))
    ttk.Label(frame, text="Output").grid(sticky="w")
    mode_picker = ttk.Combobox(frame, textvariable=mode, values=tuple(modes), width=18, state="readonly")
    mode_picker.grid(sticky="w", pady=(3, 10))
    mode_help = tk.StringVar()
    ttk.Label(frame, textvariable=mode_help, wraplength=400).grid(sticky="w", pady=(0, 8))
    ttk.Label(frame, text="Pairing code").grid(sticky="w")
    entry = ttk.Entry(frame, textvariable=code, width=14, show="•")
    entry.grid(sticky="w", pady=(3, 10))
    entry.bind("<Return>", lambda _event: start(False))

    buttons = ttk.Frame(frame)
    buttons.grid(sticky="w")
    test_button = ttk.Button(buttons, text="Test Input", command=lambda: start(False))
    test_button.pack(side="left")
    play_button = ttk.Button(buttons, text="Enable Keyboard", command=lambda: start(True))
    play_button.pack(side="left", padx=8)
    stop_button = ttk.Button(buttons, text="Stop", command=stop)
    stop_button.pack(side="left")

    ttk.Label(frame, textvariable=status, wraplength=400).grid(sticky="w", pady=(10, 2))
    ttk.Label(frame, textvariable=last).grid(sticky="w")
    if host == "Darwin":
        ttk.Label(frame, textvariable=access_status, wraplength=400).grid(sticky="w", pady=(4, 0))
    ttk.Separator(frame).grid(sticky="ew", pady=10)
    advanced = ttk.Checkbutton(frame, text="Use existing USB helper", variable=manual)
    advanced.grid(sticky="w")
    permission_button = None
    if host == "Darwin":
        permission_button = ttk.Button(frame, text="Allow Input Control…", command=request_access)
        permission_button.grid(sticky="w", pady=(6, 0))

    def update_mode(_event=None) -> None:
        chosen = mode.get()
        play_button.configure(text=f"Enable {chosen}")
        mode_help.set({
            "Keyboard": "On the phone, choose a pad or arcade layout.",
            "Trackpad": "Choose Trackpad on the phone. One finger moves, two scroll.",
            "Tablet": "Choose Tablet on the phone. The touch surface maps to your main display.",
            "MIDI": "Choose a pad layout on the phone, then select OpenController MIDI in your DAW.",
        }[chosen])
        if permission_button:
            permission_button.state(["disabled" if chosen == "MIDI" else "!disabled"])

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
