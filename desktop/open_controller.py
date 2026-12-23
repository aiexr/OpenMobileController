"""OpenMobileController's local USB-companion prototype."""
from __future__ import annotations

import argparse
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, ExitStack, contextmanager, suppress
import ctypes
import getpass
import platform
import re
import socket
import sys
import time
import warnings

from tablet_filters import MAX_RATE, RADIAL, TabletFilter, TabletSettings

LOOPBACK = "127.0.0.1"
DEFAULT_PORT = 47823
MAX_FRAME = 24  # Bytes, excluding LF.
PAIR_TIMEOUT = 5.0
PHYSICAL_KEY = re.compile(rb"(?:Key[A-Z]|Space)")
MIDI_KEY = re.compile(rb"(?:Piano|Drum)(?:0|[1-9][0-9]?|1[01][0-9]|12[0-7])")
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


class PointerModeMismatch(ProtocolError):
    """The phone sent pointer motion for a different selected mode."""


class InputAccessError(OSError):
    """The user has not granted OS input-posting access."""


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
    connection: socket.socket, token: str, emit: Emit, *, midi: bool = False,
    idle_timeout: float = 15.0, on_paired: Callable[[], None] | None = None,
) -> None:
    if not PAIR_TOKEN.fullmatch(token):
        raise ValueError("Pairing code must contain exactly six digits.")
    reader = Frames(connection)
    connection.settimeout(PAIR_TIMEOUT)
    connection.sendall(f"OC1 {token}\n".encode("ascii"))
    reply = reader.read(PAIR_TIMEOUT)
    # Older pad layouts still use bare OK and physical keys in desktop MIDI mode.
    instrument = midi and reply == b"OK midi"
    if reply != b"OK" and not instrument:
        raise ProtocolError("Pairing rejected; check the code and layout shown on the phone.")
    if on_paired is not None:
        on_paired()
    read_keyboard_frames(reader.read, emit, idle_timeout=idle_timeout, instrument=instrument)


def read_keyboard_frames(
    read: Callable[[float], bytes | None], emit: Emit, *, idle_timeout: float = 15.0,
    instrument: bool = False,
) -> None:
    pattern = MIDI_KEY if instrument else PHYSICAL_KEY
    keys = Keys(emit)
    try:
        while (frame := read(idle_timeout)) is not None:
            if frame == b"P":
                continue
            if frame == b"R":
                keys.release()
                continue
            action, separator, payload = frame.partition(b" ")
            if not separator or action not in (b"D", b"U") or not pattern.fullmatch(payload):
                raise ProtocolError("Invalid input frame from the phone.")
            key = payload.decode("ascii")
            if action == b"D":
                keys.down(key)
            else:
                keys.up(key)
    finally:
        keys.release()


POINTER_BUTTON = re.compile(rb"(?:D|U) (MouseL|MouseR)")
POINTER_MOTION = re.compile(rb"(M|S|A) (-?[0-9]{1,4}) (-?[0-9]{1,4})")
PointerEmit = Callable[[str, int, int], None]


@contextmanager
def _pointer_cleanup(cleanup: Callable[[], None]) -> Iterator[None]:
    """Report cleanup failures only when they aren't hiding a session failure."""
    try:
        yield
    except BaseException:
        with suppress(Exception):
            cleanup()
        raise
    else:
        cleanup()


def run_pointer_session(
    connection: socket.socket, token: str, mode: str, emit: PointerEmit, *, idle_timeout: float = 15.0,
    on_paired: Callable[[], None] | None = None,
    tablet_settings: TabletSettings = TabletSettings(),
) -> None:
    if not PAIR_TOKEN.fullmatch(token) or mode not in ("trackpad", "tablet"):
        raise ValueError("Pointer pairing requires a six-digit code and one pointer mode.")
    if mode != "tablet" and tablet_settings.enabled:
        raise ValueError("Tablet filters require Tablet mode.")
    reader = Frames(connection)
    connection.settimeout(PAIR_TIMEOUT)
    connection.sendall(f"OC2 {token}\n".encode("ascii"))
    if reader.read(PAIR_TIMEOUT) != b"OK":
        raise ProtocolError("Pointer pairing rejected; check the code and selected mode.")
    if on_paired is not None:
        on_paired()
    tablet = TabletFilter(tablet_settings, emit) if tablet_settings.enabled else None
    read_pointer_frames(reader.read, mode, emit, idle_timeout=idle_timeout, tablet=tablet)


def read_pointer_frames(
    read: Callable[[float], bytes | None], mode: str, emit: PointerEmit, *, idle_timeout: float = 15.0,
    tablet: TabletFilter | None = None,
) -> None:
    buttons = Keys(lambda button, down: emit(button, int(down), 0))
    with _pointer_cleanup(buttons.release):
        while True:
            frame = tablet.read(read, idle_timeout) if tablet else read(idle_timeout)
            if frame is None:
                break
            if frame == b"P":
                continue
            if frame == b"R":
                if tablet:
                    tablet.reset()
                buttons.release()
                continue
            button = POINTER_BUTTON.fullmatch(frame)
            if button:
                name = button[1].decode("ascii")
                if tablet:
                    tablet.flush()
                    if frame.startswith(b"U"):
                        tablet.reset()
                (buttons.down if frame.startswith(b"D") else buttons.up)(name)
                continue
            motion = POINTER_MOTION.fullmatch(frame)
            if not motion:
                raise ProtocolError("Invalid pointer frame from the phone.")
            op, x, y = motion[1].decode("ascii"), int(motion[2]), int(motion[3])
            allowed = (
                (op == "S" and -120 <= x <= 120 and -120 <= y <= 120)
                or (op == "M" and mode == "trackpad" and -2048 <= x <= 2048 and -2048 <= y <= 2048)
                or (op == "A" and mode == "tablet" and not motion[2].startswith(b"-")
                    and not motion[3].startswith(b"-") and 0 <= x <= 9999 and 0 <= y <= 9999)
            )
            if not allowed:
                opposite_mode = (
                    (op == "M" and mode == "tablet" and -2048 <= x <= 2048 and -2048 <= y <= 2048)
                    or (op == "A" and mode == "trackpad" and not motion[2].startswith(b"-")
                        and not motion[3].startswith(b"-") and 0 <= x <= 9999 and 0 <= y <= 9999)
                )
                if opposite_mode:
                    raise PointerModeMismatch("Pointer modes do not match.")
                raise ProtocolError("Pointer frame exceeds limits or does not match the selected mode.")
            if tablet and op == "A":
                tablet.move(x, y)
            else:
                if tablet:
                    tablet.flush()
                emit(op, x, y)


def mac_double_click_interval() -> float:
    """Read the AppKit preference without opening a window or changing it."""
    try:
        appkit = ctypes.CDLL("/System/Library/Frameworks/AppKit.framework/AppKit")
        objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
        ptr = ctypes.c_void_p
        objc.objc_getClass.argtypes, objc.objc_getClass.restype = [ctypes.c_char_p], ptr
        objc.sel_registerName.argtypes, objc.sel_registerName.restype = [ctypes.c_char_p], ptr
        # Bind a typed function pointer rather than changing objc_msgSend's signature.
        send = ctypes.CFUNCTYPE(ctypes.c_double, ptr, ptr)(("objc_msgSend", objc))
        event = objc.objc_getClass(b"NSEvent")
        selector = objc.sel_registerName(b"doubleClickInterval")
        interval = send(event, selector) if event and selector else 0.0
        del appkit  # Keep AppKit loaded until after the call.
        if 0.0 < interval <= 10.0:
            return interval
    except (OSError, AttributeError, ValueError):
        pass
    return 0.5


def mac_pointer() -> PointerEmit:
    if platform.system() != "Darwin":
        raise OSError("CoreGraphics pointer output requires macOS.")
    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    u32, i32, ptr = ctypes.c_uint32, ctypes.c_int32, ctypes.c_void_p

    class Point(ctypes.Structure):
        _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]

    class Size(ctypes.Structure):
        _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]

    class Rect(ctypes.Structure):
        _fields_ = [("origin", Point), ("size", Size)]

    for library, name, args, ret in (
        (cg, "CGPreflightPostEventAccess", [], ctypes.c_bool),
        (cg, "CGEventCreate", [ptr], ptr),
        (cg, "CGEventGetLocation", [ptr], Point),
        (cg, "CGEventCreateMouseEvent", [ptr, u32, Point, u32], ptr),
        (cg, "CGEventCreateScrollWheelEvent2", [ptr, u32, u32, i32, i32, i32], ptr),
        (cg, "CGMainDisplayID", [], u32),
        (cg, "CGDisplayBounds", [u32], Rect),
        (cg, "CGEventPost", [u32, ptr], None),
        (cg, "CGEventSetIntegerValueField", [ptr, u32, ctypes.c_int64], None),
        (cf, "CFRelease", [ptr], None),
    ):
        fn = getattr(library, name)
        fn.argtypes, fn.restype = args, ret
    if not cg.CGPreflightPostEventAccess():
        raise InputAccessError("macOS has not granted this process permission to post input events.")
    # CGEventTypes.h and IOKit hidsystem/IOLLEvent.h.
    down_up_drag = {"MouseL": (1, 2, 6, 0), "MouseR": (3, 4, 7, 1)}
    # AppKit supplies the time limit, but does not publish a position threshold.
    interval = mac_double_click_interval()
    slop_squared = 16.0  # Four Quartz coordinate units.
    held: dict[str, tuple[float, float, float, int, bool]] = {}
    last: dict[str, tuple[float, float, float, int]] = {}
    requested: Point | None = None

    def within(x0: float, y0: float, point: Point) -> bool:
        return (point.x - x0) ** 2 + (point.y - y0) ** 2 <= slop_squared

    def post(event, click_count: int = 0):
        if not event:
            raise OSError("macOS could not create a pointer event.")
        try:
            if click_count:
                cg.CGEventSetIntegerValueField(event, 1, click_count)  # kCGMouseEventClickState
            cg.CGEventPost(0, event)
        finally:
            cf.CFRelease(event)

    def position() -> Point:
        event = cg.CGEventCreate(None)
        if not event:
            raise OSError("macOS could not read the cursor position.")
        try:
            return cg.CGEventGetLocation(event)
        finally:
            cf.CFRelease(event)

    def emit(op: str, x: int, y: int) -> None:
        nonlocal requested
        if op == "S":
            # Quartz wheel axes are vertical then horizontal (whole lines).
            post(cg.CGEventCreateScrollWheelEvent2(None, 1, 2, y, x, 0))
            return
        if op in down_up_drag:
            down, up, _, button = down_up_drag[op]
            point = requested if requested is not None else position()
            now = time.monotonic()
            if x:
                previous = last.pop(op, None)
                count = 1
                if previous and 0 <= now - previous[0] <= interval and within(previous[1], previous[2], point):
                    count = min(3, previous[3] + 1)
                held[op] = now, point.x, point.y, count, False
                post(cg.CGEventCreateMouseEvent(None, down, point, button), count)
            else:
                start, x0, y0, count, dragged = held.get(op, (now, point.x, point.y, 1, True))
                post(cg.CGEventCreateMouseEvent(None, up, point, button), count)
                held.pop(op, None)
                if not dragged and now - start <= interval and within(x0, y0, point):
                    last[op] = start, x0, y0, count
            return
        display = cg.CGDisplayBounds(cg.CGMainDisplayID())
        left, top = display.origin.x, display.origin.y
        right = left + max(0, display.size.width - 1)
        bottom = top + max(0, display.size.height - 1)
        if op == "A":
            point = Point(left + x / 9999 * (right - left), top + y / 9999 * (bottom - top))
        else:
            cursor = requested if requested is not None else position()
            point = Point(
                min(right, max(left, cursor.x + x)),
                min(bottom, max(top, cursor.y + y)),
            )
        count = 0
        recent = next(reversed(held), None)
        if recent:
            _, _, kind, button = down_up_drag[recent]
            for name, (start, x0, y0, clicks, dragged) in held.items():
                if not dragged and not within(x0, y0, point):
                    held[name] = start, x0, y0, clicks, True
            count = held[recent][3]
        else:
            kind, button = 5, 0  # kCGEventMouseMoved, kCGMouseButtonLeft.
        post(cg.CGEventCreateMouseEvent(None, kind, point, button), count)
        requested = point

    return emit


def _windows_input():
    # Win32 LONG and DWORD are 32-bit even on x64; ULONG_PTR follows pointer size.
    u16, u32, i32 = ctypes.c_uint16, ctypes.c_uint32, ctypes.c_int32

    class KeyboardInput(ctypes.Structure):
        _fields_ = [
            ("wVk", u16), ("wScan", u16), ("dwFlags", u32),
            ("time", u32), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class MouseInput(ctypes.Structure):
        _fields_ = [
            ("dx", i32), ("dy", i32), ("mouseData", u32),
            ("dwFlags", u32), ("time", u32), ("dwExtraInfo", ctypes.c_size_t),
        ]

    class HardwareInput(ctypes.Structure):
        _fields_ = [("uMsg", u32), ("wParamL", u16), ("wParamH", u16)]

    class InputPayload(ctypes.Union):
        _fields_ = [("ki", KeyboardInput), ("mi", MouseInput), ("hi", HardwareInput)]

    class Input(ctypes.Structure):
        _fields_ = [("type", u32), ("payload", InputPayload)]

    send_input = ctypes.WinDLL("user32", use_last_error=True).SendInput
    send_input.argtypes = [u32, ctypes.POINTER(Input), ctypes.c_int]
    send_input.restype = u32
    event = Input()
    address, size = ctypes.byref(event), ctypes.sizeof(Input)

    def send() -> bool:
        return send_input(1, address, size) == 1

    return event, send


def windows_pointer() -> PointerEmit:
    event, send = _windows_input()
    event.type = 0  # INPUT_MOUSE
    mouse = event.payload.mi
    MOVE, ABSOLUTE = 0x0001, 0x8000
    WHEEL, HWHEEL, WHEEL_DELTA = 0x0800, 0x1000, 120
    down_up = {"MouseL": (0x0002, 0x0004), "MouseR": (0x0008, 0x0010)}

    def post(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> None:
        mouse.dx, mouse.dy = dx, dy
        mouse.dwFlags, mouse.mouseData = flags, data  # DWORD preserves signed wheel bits.
        if not send():
            raise OSError("Windows refused the pointer event.")

    def absolute(value: int) -> int:
        return (value * 65535 + 4999) // 9999

    def emit(op: str, x: int, y: int) -> None:
        if op == "M":
            post(MOVE, x, y)
        elif op == "A":
            post(MOVE | ABSOLUTE, absolute(x), absolute(y))
        elif op == "S":
            if y:
                post(WHEEL, data=y * WHEEL_DELTA)
            if x:
                post(HWHEEL, data=x * WHEEL_DELTA)
        else:
            down, up = down_up[op]
            post(down if x else up)

    return emit


def live_pointer() -> PointerEmit:
    host = platform.system()
    if host == "Darwin":
        return mac_pointer()
    if host == "Windows":
        return windows_pointer()
    raise OSError("Live pointer output is available on macOS and Windows only.")


@contextmanager
def linux_trackpad() -> Iterator[PointerEmit]:
    try:
        from evdev import ecodes
        from evdev.uinput import UInput, UInputError
    except ImportError as exc:
        raise OSError("Linux Trackpad output requires the optional Python evdev package.") from exc

    codes = {"MouseL": ecodes.BTN_LEFT, "MouseR": ecodes.BTN_RIGHT}
    capabilities = {
        ecodes.EV_KEY: list(codes.values()),
        ecodes.EV_REL: [ecodes.REL_X, ecodes.REL_Y, ecodes.REL_WHEEL, ecodes.REL_HWHEEL],
    }
    try:
        device = UInput(capabilities, name="OpenMobileController Trackpad", bustype=ecodes.BUS_VIRTUAL,
                        vendor=0, product=0, devnode="/dev/uinput")
    except (OSError, UInputError) as exc:
        raise OSError(f"Could not open /dev/uinput with your current access: {exc}") from exc

    def post_button(name: str, down: bool) -> None:
        device.write(ecodes.EV_KEY, codes[name], int(down))
        device.syn()

    # Track actual output separately from phone state. Keys records the down
    # before write and forgets it only after the up and its syn both succeed.
    buttons = Keys(post_button)

    def emit(op: str, x: int, y: int) -> None:
        if op in codes:
            (buttons.down if x else buttons.up)(op)
            return
        if op == "M":
            if x:
                device.write(ecodes.EV_REL, ecodes.REL_X, x)
            if y:
                device.write(ecodes.EV_REL, ecodes.REL_Y, y)
        elif op == "S":
            if y:
                device.write(ecodes.EV_REL, ecodes.REL_WHEEL, y)
            if x:
                device.write(ecodes.EV_REL, ecodes.REL_HWHEEL, x)
        else:
            raise ValueError("Linux Trackpad supports relative pointer input only.")
        if x or y:
            device.syn()

    with _pointer_cleanup(device.close), _pointer_cleanup(buttons.release):
        yield emit


@contextmanager
def _native_pointer_output() -> Iterator[PointerEmit]:
    yield live_pointer()


def live_pointer_output(mode: str) -> AbstractContextManager[PointerEmit]:
    # Reject unsupported modes before prompting or connecting, but defer all
    # native setup until the caller actually enters the output context.
    if platform.system() == "Linux":
        if mode != "trackpad":
            raise OSError("Live Tablet is unsupported on Linux. Use --pointer tablet to preview or --emit-pointer trackpad for relative input.")
        return linux_trackpad()
    return _native_pointer_output()


def windows_keyboard() -> Emit:
    event, send = _windows_input()
    event.type = 1  # INPUT_KEYBOARD
    keyboard = event.payload.ki

    def emit(key: str, down: bool) -> None:
        keyboard.wScan = 0x39 if key == "Space" else WINDOWS_SCAN[key[-1]]
        keyboard.dwFlags = 0x0008 | (0 if down else 0x0002)  # SCANCODE | optional KEYUP.
        if not send():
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
        raise InputAccessError("macOS has not granted this process permission to post input events.")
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
        device = UInput({ecodes.EV_KEY: list(codes.values())}, name="OpenMobileController")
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


MIDI_PAD_ORDER = tuple("Key" + letter for letter in "QWERTYUIOPASDFGHJKLZXCVBNM") + ("Space",)
MIDI_PAD_OFFSETS = {key: offset for offset, key in enumerate(MIDI_PAD_ORDER)}
MIDI_BASE_MAX = 128 - len(MIDI_PAD_ORDER)
DEFAULT_MIDI_SETTINGS = (48, 1, 100)  # Base note, channel, note-on velocity.


class CoreMIDIError(OSError):
    """CoreMIDI could not initialize, send, or dispose of the virtual source."""


def validate_midi_settings(base: int, channel: int, velocity: int) -> None:
    if not 0 <= base <= MIDI_BASE_MAX:
        raise ValueError(f"MIDI base must be 0–{MIDI_BASE_MAX} so all pads fit within notes 0–127.")
    if not 1 <= channel <= 16:
        raise ValueError("MIDI channel must be 1–16.")
    if not 1 <= velocity <= 127:
        raise ValueError("MIDI velocity must be 1–127.")


def midi_note(key: str, base: int) -> int:
    if key in MIDI_PAD_OFFSETS:
        return base + MIDI_PAD_OFFSETS[key]
    # The instrument frame reader already validated the prefix and pitch.
    return int(key[5:] if key.startswith("Piano") else key[4:])


def midi_message(key: str, down: bool, base: int, channel: int, velocity: int) -> bytes:
    status = (0x90 if down else 0x80) | (channel - 1)
    return bytes((status, midi_note(key, base), velocity if down else 0))


def midi_note_word(key: str, down: bool, base: int, channel: int, velocity: int) -> int:
    """Encode one MIDI 1.0 channel-voice UMP word, group 0."""
    return (0x2 << 28) | int.from_bytes(midi_message(key, down, base, channel, velocity), "big")


@contextmanager
def mac_midi(
    base: int, channel: int, velocity: int, *, name: str = "OpenMobileController MIDI",
) -> Iterator[Emit]:
    if platform.system() != "Darwin":
        raise OSError("CoreMIDI requires macOS. For Windows MIDI, select a MIDI output.")
    validate_midi_settings(base, channel, velocity)
    u32, i32, u64, ptr = ctypes.c_uint32, ctypes.c_int32, ctypes.c_uint64, ctypes.c_void_p
    u32p = ctypes.POINTER(u32)
    try:
        cm = ctypes.CDLL("/System/Library/Frameworks/CoreMIDI.framework/CoreMIDI")
        cf = ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        libc = ctypes.CDLL(None)
        for library, symbol, argtypes, restype in (
            (cm, "MIDIClientCreate", [ptr, ptr, ptr, u32p], i32),
            (cm, "MIDIClientDispose", [u32], i32),
            (cm, "MIDISourceCreateWithProtocol", [u32, ptr, i32, u32p], i32),
            (cm, "MIDIEndpointDispose", [u32], i32),
            (cm, "MIDIEventListInit", [ptr, i32], ptr),
            (cm, "MIDIEventListAdd", [ptr, ctypes.c_size_t, ptr, u64, ctypes.c_size_t, u32p], ptr),
            (cm, "MIDIReceivedEventList", [u32, ptr], i32),
            (cf, "CFStringCreateWithCString", [ptr, ctypes.c_char_p, u32], ptr),
            (cf, "CFRelease", [ptr], None),
            (libc, "mach_absolute_time", [], u64),
        ):
            fn = getattr(library, symbol)
            fn.argtypes, fn.restype = argtypes, restype
    except (OSError, AttributeError) as exc:
        raise CoreMIDIError(f"CoreMIDI initialization failed: required macOS MIDI APIs unavailable ({exc}).") from exc

    def check(status: int, action: str) -> None:
        if not status:
            return
        message = f"CoreMIDI {action} failed (OSStatus {status})."
        if status == -10833:  # kMIDINoConnection
            message += " Could not connect to the MIDI service. Try from your logged-in Mac desktop or Terminal."
        raise CoreMIDIError(message)

    # Use CoreMIDI's builders rather than hard-coding the packet layout.
    # Allocate the aligned one-word message buffer only if a note is sent.
    buffer = None
    protocol = 1  # kMIDIProtocol_1_0
    with ExitStack() as cleanup:
        label = cf.CFStringCreateWithCString(None, name.encode("utf-8"), 0x08000100)
        if not label:
            raise CoreMIDIError("CoreMIDI initialization failed: could not allocate the source name.")
        cleanup.callback(cf.CFRelease, label)
        client, endpoint = u32(), u32()
        check(cm.MIDIClientCreate(label, None, None, ctypes.byref(client)), "initialization (client creation)")
        cleanup.callback(lambda: check(cm.MIDIClientDispose(client.value), "client disposal"))
        check(
            cm.MIDISourceCreateWithProtocol(client.value, label, protocol, ctypes.byref(endpoint)),
            "initialization (source creation)",
        )
        cleanup.callback(lambda: check(cm.MIDIEndpointDispose(endpoint.value), "source disposal"))

        def emit(key: str, down: bool) -> None:
            nonlocal buffer
            if buffer is None:
                buffer = (u64 * 8)()
            word = u32(midi_note_word(key, down, base, channel, velocity))
            packet = cm.MIDIEventListInit(buffer, protocol)
            if not packet or not cm.MIDIEventListAdd(
                buffer, ctypes.sizeof(buffer), packet, libc.mach_absolute_time(), 1, ctypes.byref(word)
            ):
                raise CoreMIDIError("CoreMIDI could not build the MIDI message.")
            check(cm.MIDIReceivedEventList(endpoint.value, buffer), "send")

        yield emit


class _MIDIOutCapsW(ctypes.Structure):
    _fields_ = [
        ("manufacturer", ctypes.c_uint16), ("product", ctypes.c_uint16),
        ("version", ctypes.c_uint32), ("name", ctypes.c_wchar * 32),
        ("technology", ctypes.c_uint16), ("voices", ctypes.c_uint16),
        ("notes", ctypes.c_uint16), ("channels", ctypes.c_uint16),
        ("support", ctypes.c_uint32),
    ]


def _winmm():
    if platform.system() != "Windows":
        raise OSError("Windows MIDI outputs require Windows.")
    api = ctypes.WinDLL("winmm")
    uint, size, handle = ctypes.c_uint32, ctypes.c_size_t, ctypes.c_void_p
    for fn, args in (
        (api.midiOutGetNumDevs, []),
        (api.midiOutGetDevCapsW, [size, ctypes.POINTER(_MIDIOutCapsW), uint]),
        (api.midiOutOpen, [ctypes.POINTER(handle), uint, size, size, uint]),
        (api.midiOutShortMsg, [handle, uint]),
        (api.midiOutClose, [handle]),
    ):
        fn.argtypes, fn.restype = args, uint
    return api


def windows_midi_ports() -> dict[int, str]:
    api = _winmm()
    ports = {}
    for index in range(api.midiOutGetNumDevs()):
        caps = _MIDIOutCapsW()
        if api.midiOutGetDevCapsW(index, ctypes.byref(caps), ctypes.sizeof(caps)) == 0:
            ports[index] = caps.name
    return ports


@contextmanager
def windows_midi(
    base: int, channel: int, velocity: int, port: tuple[int, str] | None,
) -> Iterator[Emit]:
    validate_midi_settings(base, channel, velocity)
    if port is None or windows_midi_ports().get(port[0]) != port[1]:
        raise OSError("Select a Windows MIDI output. Refresh the list if your port changed.")
    index, name = port
    api = _winmm()
    handle = ctypes.c_void_p()

    def check(code: int, action: str) -> None:
        if code:
            raise OSError(f"Windows MIDI {action} failed for {name} (WinMM error {code}).")

    def emit(key: str, down: bool) -> None:
        # The built-in GM synth uses channel 10 for percussion. DAWs use the
        # selected channel for both layouts so a single FL input can receive both.
        percussion = name == "Microsoft GS Wavetable Synth" and key.startswith("Drum")
        message = midi_message(key, down, base, 10 if percussion else channel, velocity)
        check(api.midiOutShortMsg(handle, int.from_bytes(message, "little")), "send")

    check(api.midiOutOpen(ctypes.byref(handle), index, 0, 0, 0), "open")
    try:
        yield emit
    finally:
        check(api.midiOutClose(handle), "close")


def mac_input_access_status() -> bool:
    """Query event-posting access without prompting or changing system state."""
    cg = ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    cg.CGPreflightPostEventAccess.argtypes = []
    cg.CGPreflightPostEventAccess.restype = ctypes.c_bool
    return bool(cg.CGPreflightPostEventAccess())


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
    mode.add_argument("--emit-pointer", choices=("trackpad", "tablet"), help="Opt into live local pointer output on macOS, Windows or Linux (Trackpad only on Linux).")
    mode.add_argument("--pointer", choices=("trackpad", "tablet"), help="Preview an OC2 pointer session without emitting OS input.")
    parser.add_argument("--tablet-hz", type=int, help=f"Temporal resampling target in Hz, 1–{MAX_RATE} (default off).")
    parser.add_argument("--tablet-smoothing", choices=tuple(RADIAL), help="Radial Follow strength (default off).")
    mode.add_argument("--emit-midi", action="store_true", help="Send notes to CoreMIDI on macOS or a Windows MIDI output.")
    mode.add_argument("--list-midi-ports", action="store_true", help="List Windows MIDI outputs.")
    parser.add_argument("--midi-port", type=int, help="Windows output index from --list-midi-ports.")
    mode.add_argument("--check-midi", action="store_true", help="Check MIDI output setup and cleanup without sending notes or connecting to the phone.")
    base, channel, velocity = DEFAULT_MIDI_SETTINGS
    parser.add_argument("--midi-base", type=int, default=base, help=f"Note number for the Q pad, 0–{MIDI_BASE_MAX} (default: {base}).")
    parser.add_argument("--midi-channel", type=int, default=channel, help=f"MIDI channel, 1–16 (default: {channel}).")
    parser.add_argument("--midi-velocity", type=int, default=velocity, help=f"Note-on velocity, 1–127 (default: {velocity}).")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Local iproxy port (default: 47823).")
    parser.add_argument("--idle-timeout", type=float, default=15.0, help="Seconds without a frame before disconnection (default: 15).")
    args = parser.parse_args(argv)
    pointer_mode = args.pointer or args.emit_pointer
    if args.tablet_hz is not None and not 1 <= args.tablet_hz <= MAX_RATE:
        parser.error(f"--tablet-hz must be between 1 and {MAX_RATE}")
    if (args.tablet_hz or args.tablet_smoothing) and pointer_mode != "tablet":
        parser.error("Tablet filters require --pointer tablet or --emit-pointer tablet")
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    if not 1 <= args.idle_timeout <= 300:
        parser.error("idle timeout must be between 1 and 300 seconds")

    midi_settings = args.midi_base, args.midi_channel, args.midi_velocity
    if args.emit_midi or args.check_midi:
        try:
            validate_midi_settings(*midi_settings)
        except ValueError as exc:
            parser.error(str(exc))

    if args.midi_port is not None and (platform.system() != "Windows" or not (args.emit_midi or args.check_midi)):
        parser.error("--midi-port requires --emit-midi or --check-midi on Windows")

    try:
        if args.list_midi_ports:
            for index, label in windows_midi_ports().items():
                print(f"{index}: {label}")
            return 0
        if args.emit_midi or args.check_midi:
            if platform.system() == "Windows":
                ports = windows_midi_ports()
                if args.midi_port not in ports:
                    parser.error("Choose --midi-port INDEX from --list-midi-ports.")
                output = windows_midi(*midi_settings, (args.midi_port, ports[args.midi_port]))
                description = f"Windows MIDI output {ports[args.midi_port]}"
            else:
                output = mac_midi(*midi_settings)
                description = "CoreMIDI"
        if args.check_midi:
            with output:
                pass  # Exercise source setup and disposal, not note delivery.
            print(f"{description} ready: MIDI output opened and closed. "
                  "No notes sent; phone and DAW delivery were not tested.")
            return 0
        pointer_output = live_pointer_output(args.emit_pointer) if args.emit_pointer else None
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
            elif args.emit_midi:
                emit = cleanup.enter_context(output)
                print(f"{description} open. Press Ctrl+C to stop.", file=sys.stderr)
            conn = cleanup.enter_context(socket.create_connection((LOOPBACK, args.port), timeout=PAIR_TIMEOUT))
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            if pointer_mode:
                if pointer_output is not None:
                    pointer = cleanup.enter_context(pointer_output)
                    print("Live local pointer input enabled. Press Ctrl+C to stop.", file=sys.stderr)
                else:
                    pointer = lambda op, x, y: print(f"{op} {x} {y}", flush=True)
                run_pointer_session(conn, token, pointer_mode, pointer, idle_timeout=args.idle_timeout,
                                    tablet_settings=TabletSettings(args.tablet_hz or 0, args.tablet_smoothing or "off"))
            else:
                run_session(conn, token, emit, midi=args.emit_midi, idle_timeout=args.idle_timeout)
    except KeyboardInterrupt:
        return 130
    except (EOFError, getpass.GetPassWarning):
        print("OpenMobileController: enter the code in an interactive terminal.", file=sys.stderr)
        return 1
    except (OSError, ProtocolError, ValueError) as exc:
        print(f"OpenMobileController: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
