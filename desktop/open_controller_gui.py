"""Pair an iPhone over USB and test or play with OpenController."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
from threading import Event, Lock
import time

from open_controller import (
    DEFAULT_PORT, LOOPBACK, PAIR_TIMEOUT, PAIR_TOKEN, ProtocolError, live_keyboard,
    request_mac_keyboard_access, run_session,
)


class Cancelled(Exception):
    """The user stopped the session."""


def find_proxy() -> str | None:
    command = shutil.which("iproxy")
    if command:
        return command
    if platform.system() == "Darwin":
        for path in ("/opt/homebrew/bin/iproxy", "/usr/local/bin/iproxy"):
            if Path(path).is_file():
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
        raise OSError("USB helper not found. On Mac, install libusbmuxd with Homebrew. If a proxy is already running, select Use existing USB helper.")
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
                raise OSError("Could not reach the USB helper. Check the cable and that OpenController is open on your phone.") from None
            cancel.wait(0.045)


class DesktopSession:
    def __init__(self, *, live: bool, manual: bool):
        self.live = live
        self.manual = manual
        self.cancel = Event()
        self.paired = Event()
        self._lock = Lock()
        self._socket: socket.socket | None = None
        self._last: tuple[str, bool] | None = None

    def last_edge(self) -> tuple[str, bool] | None:
        with self._lock:
            return self._last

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
            emit = cleanup.enter_context(live_keyboard()) if self.live else None
            port, proxy = cleanup.enter_context(usb_route(self.cancel, manual=self.manual))
            conn = cleanup.enter_context(connect(port, proxy, self.cancel))
            with self._lock:
                if self.cancel.is_set():
                    raise Cancelled
                self._socket = conn
            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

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
    root.minsize(470, 300)
    root.columnconfigure(0, weight=1)
    frame = ttk.Frame(root, padding=22)
    frame.grid(sticky="nsew")
    frame.columnconfigure(0, weight=1)

    code = tk.StringVar()
    status = tk.StringVar(value="Not connected")
    last = tk.StringVar(value="No input yet")
    manual = tk.BooleanVar(value=False)
    host = platform.system()
    session: DesktopSession | None = None
    future = None
    closing = False
    executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="opencontroller-usb")

    def idle() -> None:
        for widget in (test_button, play_button, entry, advanced):
            widget.state(["!disabled"])
        if permission_button:
            permission_button.state(["!disabled"])
        stop_button.state(["disabled"])

    def start(live: bool) -> None:
        nonlocal session, future
        if future is not None:
            return
        token = code.get().strip()
        if not PAIR_TOKEN.fullmatch(token):
            status.set("Enter the six-digit code from your iPhone.")
            entry.focus_set()
            return
        session = DesktopSession(live=live, manual=manual.get())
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
            status.set("Stopping and releasing keys…")
            stop_button.state(["disabled"])

    def request_access() -> None:
        if request_mac_keyboard_access():
            status.set("Keyboard control is already allowed.")
        else:
            status.set("Enable the app or its launcher in System Settings → Privacy & Security → Accessibility, then try again.")

    def refresh() -> None:
        nonlocal session, future
        if session is not None and future is not None:
            edge = session.last_edge()
            if edge:
                key, down = edge
                name = key.removeprefix("Key")
                last.set(f"{name} {'pressed' if down else 'released'}")
            if future.done():
                reason = "Disconnected"
                try:
                    future.result()
                    if not session.cancel.is_set() and not session.paired.is_set():
                        reason = "Phone unavailable. Unlock it, open OpenController and check the USB cable."
                except Cancelled:
                    pass
                except (OSError, ValueError, ProtocolError) as exc:
                    if not session.cancel.is_set():
                        if not session.paired.is_set() and isinstance(exc, ProtocolError):
                            reason = "Could not pair. Verify the code, cable and that OpenController stays open on your iPhone."
                        else:
                            reason = str(exc)
                except Exception as exc:
                    reason = f"Session stopped: {exc}"
                if session.paired.is_set():
                    code.set("")
                session, future = None, None
                status.set(reason)
                idle()
            elif session.paired.is_set() and not session.cancel.is_set():
                status.set("Keyboard on. Switch to your game." if session.live else "Connected for testing. No keys will be sent.")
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
    ttk.Separator(frame).grid(sticky="ew", pady=10)
    advanced = ttk.Checkbutton(frame, text="Use existing USB helper", variable=manual)
    advanced.grid(sticky="w")
    permission_button = None
    if host == "Darwin":
        permission_button = ttk.Button(frame, text="Allow Keyboard Control…", command=request_access)
        permission_button.grid(sticky="w", pady=(6, 0))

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
