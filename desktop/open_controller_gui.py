"""One-window pairing and input monitor. Does not emit OS keys."""

import socket
import sys
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from open_controller import DEFAULT_PORT, LOOPBACK, PAIR_TIMEOUT, PAIR_TOKEN, ProtocolError, run_session


def main():
    try:
        import tkinter as tk
        from tkinter import ttk
        root = tk.Tk()
    except ImportError:
        print("Tk is not installed. Use open_controller.py for the CLI.", file=sys.stderr)
        return 1
    except tk.TclError as exc:
        print(f"Could not open the window: {exc}", file=sys.stderr)
        return 1

    root.title("Open Controller")
    root.minsize(370, 200)
    frame = ttk.Frame(root, padding=18)
    frame.grid(sticky="nsew")
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    code, status, last = (tk.StringVar() for _ in range(3))
    status.set("Disconnected")
    last.set("No input yet")
    paired = Event()
    cancelled = Event()
    active = None
    connection = None
    latest = None
    executor = ThreadPoolExecutor(max_workers=1)

    def run(token):
        nonlocal connection, latest
        with socket.create_connection((LOOPBACK, DEFAULT_PORT), timeout=PAIR_TIMEOUT) as conn:
            connection = conn
            if cancelled.is_set():
                return
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

            def monitor(key, down):
                nonlocal latest
                latest = f"{key} {'down' if down else 'up'}"

            run_session(conn, token, monitor, on_paired=paired.set)

    def start():
        nonlocal active, latest
        token = code.get()
        if not PAIR_TOKEN.fullmatch(token):
            status.set("Enter the six-digit code from your phone.")
            return
        code.set("")
        latest = None
        last.set("No input yet")
        cancelled.clear()
        paired.clear()
        start_button.state(["disabled"])
        disconnect_button.state(["!disabled"])
        status.set("Pairing…")
        active = executor.submit(run, token)

    def stop():
        cancelled.set()
        if connection is not None:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        status.set("Disconnecting…")
        disconnect_button.state(["disabled"])

    def refresh():
        nonlocal active, connection
        if active is not None:
            if latest is not None:
                last.set(latest)
            if active.done():
                try:
                    active.result()
                except (OSError, ValueError, ProtocolError) as exc:
                    status.set("Disconnected" if cancelled.is_set() else str(exc))
                else:
                    status.set("Disconnected")
                active = connection = None
                start_button.state(["!disabled"])
                disconnect_button.state(["disabled"])
            elif paired.is_set() and not cancelled.is_set():
                status.set("Connected • dry run")
        root.after(40, refresh)

    def close():
        stop()
        root.destroy()

    ttk.Label(frame, text="Pairing code from phone").grid(row=0, column=0, sticky="w")
    entry = ttk.Entry(frame, textvariable=code, show="•")
    entry.grid(row=1, column=0, sticky="ew", pady=(4, 8))
    buttons = ttk.Frame(frame)
    buttons.grid(row=2, column=0, sticky="w")
    start_button = ttk.Button(buttons, text="Pair & Start", command=start)
    start_button.pack(side="left")
    disconnect_button = ttk.Button(buttons, text="Disconnect", command=stop)
    disconnect_button.state(["disabled"])
    disconnect_button.pack(side="left", padx=8)
    ttk.Label(frame, textvariable=status, wraplength=330).grid(row=3, column=0, sticky="w", pady=(8, 0))
    ttk.Separator(frame).grid(row=4, column=0, sticky="ew", pady=10)
    ttk.Label(frame, text="Test input (no OS keys)").grid(row=5, column=0, sticky="w")
    ttk.Label(frame, textvariable=last).grid(row=6, column=0, sticky="w")
    entry.focus_set()
    root.protocol("WM_DELETE_WINDOW", close)
    refresh()
    try:
        root.mainloop()
    finally:
        executor.shutdown(wait=True, cancel_futures=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
