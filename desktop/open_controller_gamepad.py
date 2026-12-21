"""Preview an OpenMobileController Gamepad session or emit a virtual gamepad on Windows or Linux."""
from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager, nullcontext
from dataclasses import dataclass
import ctypes
import getpass
import os
from pathlib import Path
import platform
import re
import socket
import sys
from time import monotonic
import warnings
from typing import Protocol

from open_controller import DEFAULT_PORT, LOOPBACK, PAIR_TIMEOUT, PAIR_TOKEN, ProtocolError

MAX_LINE = 17  # J L -32767 -32767, excluding LF
LINE_TIMEOUT = 2.0  # From first byte; subsequent bytes cannot extend this.
AXIS_LIMIT = 32767
BUTTON = re.compile(rb"B ([A-Z]{1,5}) ([01])")
AXIS = rb"(0|-?[1-9][0-9]{0,4})"
STICK = re.compile(rb"J ([LR]) " + AXIS + rb" " + AXIS)
KEY_NAMES = {
    "A": "BTN_SOUTH", "B": "BTN_EAST", "X": "BTN_WEST", "Y": "BTN_NORTH",
    "LB": "BTN_TL", "RB": "BTN_TR", "LT": "BTN_TL2", "RT": "BTN_TR2",
    "BACK": "BTN_SELECT", "START": "BTN_START",
}
DPAD = {"UP", "DOWN", "LEFT", "RIGHT"}


@dataclass(frozen=True, slots=True)
class Button:
    name: str
    pressed: bool


@dataclass(frozen=True, slots=True)
class Stick:
    side: str
    x: int
    y: int


Event = Button | Stick


def parse_event(line: bytes) -> Event:
    if match := BUTTON.fullmatch(line):
        name = match[1].decode("ascii")
        if name in KEY_NAMES or name in DPAD:
            return Button(name, match[2] == b"1")
    elif match := STICK.fullmatch(line):
        x, y = int(match[2]), int(match[3])
        if -AXIS_LIMIT <= x <= AXIS_LIMIT and -AXIS_LIMIT <= y <= AXIS_LIMIT:
            return Stick(match[1].decode("ascii"), x, y)
    raise ProtocolError("Invalid Gamepad frame.")


class LineInput(Protocol):
    def recv(self, maximum: int) -> bytes: ...
    def settimeout(self, seconds: float) -> None: ...


class Lines:
    def __init__(self, connection: LineInput, *, interrupted: Callable[[], bool] | None = None):
        self.connection = connection
        self.interrupted = interrupted
        self.pending = bytearray()
        self.last_chunk = 0.0

    def read(self, idle_timeout: float) -> bytes | None:
        deadline = monotonic() + idle_timeout
        if self.pending:
            deadline = min(deadline, self.last_chunk + LINE_TIMEOUT)
        while True:
            end = self.pending.find(b"\n")
            if end >= 0:
                line = bytes(self.pending[:end])
                del self.pending[:end + 1]
                return line
            if len(self.pending) > MAX_LINE:
                raise ProtocolError("Gamepad line exceeds the size limit.")
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError("The phone stopped sending complete Gamepad lines.")
            self.connection.settimeout(remaining)
            chunk = self.connection.recv(MAX_LINE + 1 - len(self.pending))
            self.last_chunk = monotonic()
            if not chunk:
                # A local preview shutdown can cut recv short anywhere.
                # Only forgive EOF here, never a complete malformed frame.
                if self.pending and not (self.interrupted and self.interrupted()):
                    raise ProtocolError("Connection closed mid-line.")
                return None
            if self.last_chunk >= deadline:
                raise TimeoutError("The phone stopped sending complete Gamepad lines.")
            if not self.pending:
                deadline = min(deadline, self.last_chunk + LINE_TIMEOUT)
            self.pending.extend(chunk)


def preview(event: Event) -> None:
    if isinstance(event, Button):
        print(f"B {event.name} {int(event.pressed)}", flush=True)
    else:
        print(f"J {event.side} {event.x} {event.y}", flush=True)


@contextmanager
def linux_gamepad() -> Iterator[Callable[[Event], None]]:
    try:
        from evdev import AbsInfo, ecodes
        from evdev.uinput import UInput, UInputError
    except ImportError as exc:
        raise OSError("Linux Gamepad output requires the optional Python evdev package.") from exc

    keys = {name: getattr(ecodes, code) for name, code in KEY_NAMES.items()}
    sticks = {"L": (ecodes.ABS_X, ecodes.ABS_Y), "R": (ecodes.ABS_RX, ecodes.ABS_RY)}
    hat = (ecodes.ABS_HAT0X, ecodes.ABS_HAT0Y)
    ranges = {code: AXIS_LIMIT for pair in sticks.values() for code in pair}
    ranges.update((code, 1) for code in hat)
    capabilities = {
        ecodes.EV_KEY: list(keys.values()),
        ecodes.EV_ABS: [(code, AbsInfo(0, -limit, limit, 0, 0, 0)) for code, limit in ranges.items()],
    }
    dpad: set[str] = set()
    device = None

    def write_pair(codes: tuple[int, int], x: int, y: int) -> None:
        device.write(ecodes.EV_ABS, codes[0], x)
        device.write(ecodes.EV_ABS, codes[1], y)

    def emit(event: Event) -> None:
        if isinstance(event, Stick):
            write_pair(sticks[event.side], event.x, event.y)
        elif event.name in keys:
            device.write(ecodes.EV_KEY, keys[event.name], int(event.pressed))
        else:
            if event.pressed:
                dpad.add(event.name)
            else:
                dpad.discard(event.name)
            write_pair(hat, int("RIGHT" in dpad) - int("LEFT" in dpad),
                       int("DOWN" in dpad) - int("UP" in dpad))
        device.syn()

    try:
        try:
            device = UInput(capabilities, name="OpenMobileController Gamepad", bustype=ecodes.BUS_VIRTUAL,
                            vendor=0, product=0, devnode="/dev/uinput")
        except (OSError, UInputError) as exc:
            raise OSError(f"Could not create the Gamepad using /dev/uinput with your current access: {exc}") from exc
        yield emit
    finally:
        if device is not None:
            try:
                for code in keys.values():
                    device.write(ecodes.EV_KEY, code, 0)
                for code in ranges:
                    device.write(ecodes.EV_ABS, code, 0)
                device.syn()
            finally:
                device.close()


def _vjoy_api():
    # Use the installed x64 SDK library only, never a DLL from the current directory.
    root = Path(os.environ["ProgramFiles"]) / "vJoy" / "x64"
    try:
        api = ctypes.CDLL(str(root / "vJoyInterface.dll"))
    except OSError as exc:
        raise OSError(f"Gamepad needs vJoy with vJoyInterface.dll in {root}.") from exc
    uint, number = ctypes.c_uint32, ctypes.c_int32
    for name, arguments in (
        ("vJoyEnabled", []), ("GetVJDStatus", [uint]), ("GetVJDButtonNumber", [uint]),
        ("AcquireVJD", [uint]), ("RelinquishVJD", [uint]), ("ResetVJD", [uint]),
        ("GetVJDAxisExist", [uint, uint]),
        ("GetVJDAxisMin", [uint, uint, ctypes.POINTER(number)]),
        ("GetVJDAxisMax", [uint, uint, ctypes.POINTER(number)]),
        ("SetBtn", [number, uint, ctypes.c_ubyte]), ("SetAxis", [number, uint, uint]),
    ):
        fn = getattr(api, name)
        fn.argtypes = arguments
        fn.restype = None if name == "RelinquishVJD" else number
    return api


@contextmanager
def windows_gamepad() -> Iterator[Callable[[Event], None]]:
    api = _vjoy_api()
    device = 1
    if not api.vJoyEnabled() or api.GetVJDStatus(device) != 1:  # VJD_STAT_FREE
        raise OSError("Enable vJoy device 1 and close any other application feeding it.")
    buttons = (*KEY_NAMES, "UP", "DOWN", "LEFT", "RIGHT")
    count = api.GetVJDButtonNumber(device)
    if count < 7:
        raise OSError("Configure vJoy device 1 with at least seven buttons.")
    axes = {"L": (0x30, 0x31), "R": (0x33, 0x34)}  # HID X, Y, Rx, Ry
    limits = {}
    for pair in axes.values():
        for axis in pair:
            low, high = ctypes.c_int32(), ctypes.c_int32()
            if (api.GetVJDAxisExist(device, axis)
                    and api.GetVJDAxisMin(device, axis, ctypes.byref(low))
                    and api.GetVJDAxisMax(device, axis, ctypes.byref(high)) and low.value < high.value):
                limits[axis] = low.value, high.value
    if not all(axis in limits for axis in axes["L"]):
        raise OSError("Enable both X and Y on vJoy device 1.")

    def emit(event: Event) -> None:
        if isinstance(event, Button):
            button = buttons.index(event.name) + 1
            if button > count or not api.SetBtn(int(event.pressed), device, button):
                raise OSError(f"Could not set button {button} on vJoy device 1.")
        else:
            for axis, raw in zip(axes[event.side], (event.x, event.y)):
                if axis not in limits:
                    raise OSError("Enable Rx and Ry on vJoy device 1 for the right stick.")
                low, high = limits[axis]
                value = low + round((raw + AXIS_LIMIT) * (high - low) / (2 * AXIS_LIMIT))
                if not api.SetAxis(value, device, axis):
                    raise OSError("Could not move the vJoy axis.")

    if not api.AcquireVJD(device):
        raise OSError("Could not acquire vJoy device 1.")
    try:
        if not api.ResetVJD(device):
            raise OSError("Could not initialize vJoy device 1.")
        yield emit
    finally:
        try:
            if not api.ResetVJD(device):
                raise OSError("Could not reset vJoy device 1.")
        finally:
            api.RelinquishVJD(device)


def live_gamepad():
    if platform.system() == "Windows":
        return windows_gamepad()
    if platform.system() == "Linux":
        return linux_gamepad()
    raise OSError("Live Gamepad needs Windows or Linux.")


def run_gamepad_session(
    connection: socket.socket, token: str, output: Callable[[], AbstractContextManager[Callable[[Event], None]]],
    *, idle_timeout: float = 15.0,
) -> None:
    """Pair once, then open the selected output for exactly this stream."""
    connection.settimeout(PAIR_TIMEOUT)
    connection.sendall(f"OCG {token}\n".encode("ascii"))
    lines = Lines(connection)
    if lines.read(PAIR_TIMEOUT) != b"OK":
        raise ProtocolError("Pairing failed. Check the code and select Gamepad on the phone.")
    with output() as emit:
        read_gamepad_frames(lines.read, emit, idle_timeout=idle_timeout)


def read_gamepad_frames(
    read: Callable[[float], bytes | None], emit: Callable[[Event], None], *, idle_timeout: float = 15.0,
) -> None:
    while (line := read(idle_timeout)) is not None and line != b"R":
        if line != b"P":
            emit(parse_event(line))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit-gamepad", action="store_true", help="Opt in to vJoy on Windows or uinput on Linux (default: preview).")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Local iproxy port (default: 47823).")
    parser.add_argument("--idle-timeout", type=float, default=15.0, help="Seconds without a complete line (default: 15).")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if not 1 <= args.idle_timeout <= 300:
        parser.error("idle timeout must be between 1 and 300 seconds")
    if args.emit_gamepad and platform.system() not in ("Linux", "Windows"):
        print("OpenMobileController Gamepad: live output needs Windows or Linux; omit --emit-gamepad to preview.", file=sys.stderr)
        return 1

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            token = getpass.getpass("Six-digit code from the phone: ")
        if not PAIR_TOKEN.fullmatch(token):
            raise ProtocolError("Pairing code must contain exactly six ASCII digits.")
        with socket.create_connection((LOOPBACK, args.port), timeout=PAIR_TIMEOUT) as connection:
            connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            output = live_gamepad if args.emit_gamepad else lambda: nullcontext(preview)
            run_gamepad_session(connection, token, output, idle_timeout=args.idle_timeout)
    except KeyboardInterrupt:
        return 130
    except (EOFError, getpass.GetPassWarning):
        print("OpenMobileController Gamepad: enter the code in an interactive terminal.", file=sys.stderr)
        return 1
    except (OSError, ProtocolError) as exc:
        print(f"OpenMobileController Gamepad: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
