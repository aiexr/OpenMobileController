"""OpenController's local USB-companion prototype."""
from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
import ctypes
import getpass
import platform
import re
import socket
import sys
import time
import warnings

LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 47823
MAX_FRAME = 24  # Bytes, excluding LF.
PAIR_TIMEOUT = 5.0
PHYSICAL_KEY = re.compile(rb"(?:Key[A-Z]|Space)")
PAIR_TOKEN = re.compile(r"[0-9]{6}")

# Physical keyboard positions, rather than characters in the current layout.
WINDOWS_SCAN = dict(zip("QWERTYUIOPASDFGHJKLZXCVBNM", (
    *range(0x10, 0x1A), *range(0x1E, 0x27), *range(0x2C, 0x33),
)))
MAC_KEY = {
    "A": 0, "S": 1, "D": 2, "F": 3, "H": 4, "G": 5, "Z": 6, "X": 7,
    "C": 8, "V": 9, "B": 11, "Q": 12, "W": 13, "E": 14, "R": 15,
    "Y": 16, "T": 17, "O": 31, "U": 32, "I": 34, "P": 35, "L": 37,
    "J": 38, "K": 40, "N": 45, "M": 46,
}
Emit = Callable[[str, bool], None]


class ProtocolError(Exception):
    """Invalid or unauthenticated input."""


class Frames:
    def __init__(self, connection: socket.socket):
        self.connection = connection
        self.pending = bytearray()

    def read(self, timeout: float) -> bytes | None:
        deadline = time.monotonic() + timeout
        while True:
            end = self.pending.find(b"\n")
            if end >= 0:
                if end > MAX_FRAME:
                    raise ProtocolError("Frame exceeds the size limit.")
                frame = bytes(self.pending[:end])
                del self.pending[: end + 1]
                return frame
            if len(self.pending) > MAX_FRAME:
                raise ProtocolError("Frame exceeds the size limit.")
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("The phone stopped sending complete frames.")
            self.connection.settimeout(remaining)
            chunk = self.connection.recv(128)
            if not chunk:
                if self.pending:
                    raise ProtocolError("Connection closed mid-frame.")
                return None
            self.pending.extend(chunk)


class Keys:
    def __init__(self, emit: Emit):
        self.emit = emit
        self.held: dict[str, None] = {}

    def down(self, key: str) -> None:
        if key not in self.held:
            self.held[key] = None
            self.emit(key, True)

    def up(self, key: str) -> None:
        if key in self.held:
            self.emit(key, False)
            del self.held[key]

    def release(self) -> None:
        # Attempt all releases even if one fails; avoid leaving a whole chord held.
        error: Exception | None = None
        for key in reversed(tuple(self.held)):
            try:
                self.up(key)
            except Exception as exc:
                error = error or exc
        if error:
            raise error


def run_session(
    connection: socket.socket, token: str, emit: Emit, *, idle_timeout: float = 15.0, on_paired: Callable[[], None] | None = None,
) -> None:
    if not PAIR_TOKEN.fullmatch(token):
        raise ValueError("Pairing code must contain exactly six digits.")
    reader, keys = Frames(connection), Keys(emit)
    connection.settimeout(PAIR_TIMEOUT)
    connection.sendall(f"OC1 {token}\n".encode("ascii"))
    if reader.read(PAIR_TIMEOUT) != b"OK":
        raise ProtocolError("Pairing rejected; check the code shown on the phone.")
    try:
        if on_paired is not None:
            on_paired()
        while (frame := reader.read(idle_timeout)) is not None:
            if frame == b"P":
                continue
            if frame == b"R":
                keys.release()
                continue
            action, separator, payload = frame.partition(b" ")
            if not separator or action not in (b"D", b"U") or not PHYSICAL_KEY.fullmatch(payload):
                raise ProtocolError("Invalid input frame from the phone.")
            key = payload.decode("ascii")
            if action == b"D":
                keys.down(key)
            else:
                keys.up(key)
    finally:
        keys.release()


def windows_keyboard() -> Emit:
    from ctypes import wintypes as w

    class KeyboardInput(ctypes.Structure):
        _fields_ = [
            ("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD),
            ("time", w.DWORD), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class MouseInput(ctypes.Structure):
        _fields_ = [
            ("dx", w.LONG), ("dy", w.LONG), ("mouseData", w.DWORD),
            ("dwFlags", w.DWORD), ("time", w.DWORD), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class HardwareInput(ctypes.Structure):
        _fields_ = [("uMsg", w.DWORD), ("wParamL", w.WORD), ("wParamH", w.WORD)]

    class InputPayload(ctypes.Union):
        _fields_ = [("ki", KeyboardInput), ("mi", MouseInput), ("hi", HardwareInput)]

    class Input(ctypes.Structure):
        _fields_ = [("type", w.DWORD), ("payload", InputPayload)]

    send_input = ctypes.WinDLL("user32", use_last_error=True).SendInput
    send_input.argtypes = [w.UINT, ctypes.POINTER(Input), ctypes.c_int]
    send_input.restype = w.UINT

    def emit(key: str, down: bool) -> None:
        scan = 0x39 if key == "Space" else WINDOWS_SCAN[key[-1]]
        flags = 0x0008 | (0 if down else 0x0002)  # SCANCODE | optional KEYUP.
        event = Input(1, InputPayload(ki=KeyboardInput(0, scan, flags, 0, 0)))
        if send_input(1, ctypes.byref(event), ctypes.sizeof(Input)) != 1:
            raise OSError(ctypes.get_last_error(), "Windows refused the key event.")

    return emit


def mac_keyboard() -> Emit:
    cg = ctypes.CDLL(
        "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
    )
    cf = ctypes.CDLL(
        "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
    )
    cg.CGPreflightPostEventAccess.argtypes = []
    cg.CGPreflightPostEventAccess.restype = ctypes.c_bool
    if not cg.CGPreflightPostEventAccess():
        raise OSError("macOS has not granted this process permission to post input events.")
    cg.CGEventCreateKeyboardEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint16, ctypes.c_bool]
    cg.CGEventCreateKeyboardEvent.restype = ctypes.c_void_p
    cg.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
    cg.CGEventPost.restype = None
    cf.CFRelease.argtypes = [ctypes.c_void_p]
    cf.CFRelease.restype = None

    def emit(key: str, down: bool) -> None:
        code = 49 if key == "Space" else MAC_KEY[key[-1]]
        event = cg.CGEventCreateKeyboardEvent(None, code, down)
        if not event:
            raise OSError("macOS could not create a key event.")
        try:
            cg.CGEventPost(0, event)  # kCGHIDEventTap.
        finally:
            cf.CFRelease(event)

    return emit


@contextmanager
def linux_keyboard() -> Iterator[Emit]:
    try:
        from evdev import ecodes
        from evdev.uinput import UInput, UInputError
    except ImportError as exc:
        raise OSError("Linux keyboard output requires the optional Python evdev package.") from exc

    codes = {f"Key{letter}": getattr(ecodes, f"KEY_{letter}") for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"}
    codes["Space"] = ecodes.KEY_SPACE
    try:
        device = UInput({ecodes.EV_KEY: list(codes.values())}, name="OpenController")
    except (OSError, UInputError) as exc:
        raise OSError(f"Could not open /dev/uinput with your current permissions: {exc}") from exc

    def emit(key: str, down: bool) -> None:
        device.write(ecodes.EV_KEY, codes[key], int(down))
        device.syn()

    try:
        yield emit
    finally:
        device.close()


@contextmanager
def live_keyboard() -> Iterator[Emit]:
    host = platform.system()
    if host == "Linux":
        with linux_keyboard() as emit:
            yield emit
        return
    factory = {"Darwin": mac_keyboard, "Windows": windows_keyboard}.get(host)
    if not factory:
        raise OSError("Keyboard output is available on macOS, Windows and Linux only.")
    yield factory()


def request_mac_keyboard_access() -> bool:
    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cg.CGRequestPostEventAccess.argtypes = []
    cg.CGRequestPostEventAccess.restype = ctypes.c_bool
    return bool(cg.CGRequestPostEventAccess())


def dry_run(key: str, down: bool) -> None:
    print(f"{'down' if down else 'up'} {key}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="Log input without changing desktop state (default).")
    mode.add_argument("--emit-keys", action="store_true", help="Opt into real local input on supported hosts.")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Local iproxy port (default: 47823).")
    parser.add_argument("--idle-timeout", type=float, default=15.0, help="Seconds without a frame before disconnection (default: 15).")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if not 1 <= args.idle_timeout <= 300:
        parser.error("idle timeout must be between 1 and 300 seconds")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            token = getpass.getpass("Six-digit code from the phone: ")
        if not PAIR_TOKEN.fullmatch(token):
            raise ValueError("Pairing code must contain exactly six digits.")
        with ExitStack() as cleanup:
            emit = dry_run
            if args.emit_keys:
                emit = cleanup.enter_context(live_keyboard())
                print("Live local keyboard input enabled. Press Ctrl+C to stop.", file=sys.stderr)
            conn = cleanup.enter_context(socket.create_connection((LOOPBACK, args.port), timeout=PAIR_TIMEOUT))
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            run_session(conn, token, emit, idle_timeout=args.idle_timeout)
    except KeyboardInterrupt:
        return 130
    except (EOFError, getpass.GetPassWarning):
        print("OpenController: enter the code in an interactive terminal.", file=sys.stderr)
        return 1
    except (OSError, ProtocolError, ValueError) as exc:
        print(f"OpenController: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
