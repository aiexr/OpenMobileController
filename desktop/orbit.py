"""Orbit sends complete multitouch frames. Only explicit live sessions use Win32."""
from __future__ import annotations

from contextlib import contextmanager
import ctypes
import platform
import re
import time

from display_area import DisplayArea
from open_controller import ProtocolError

CONTACT = re.compile(rb"T ([0-9]) ([0-9]{1,4}) ([0-9]{1,4})")
Contacts = dict[int, tuple[int, int]]


def read_frames(read, receive):
    pending: Contacts = {}
    held: Contacts = {}
    while (line := read(0.5 if pending or held else 15.0)) is not None:
        if line == b"R":
            pending = {}
        elif line == b"P" and not pending:
            # Windows requires updates even for stationary fingers.
            if held:
                receive(held)
            continue
        elif line != b"F":
            match = CONTACT.fullmatch(line)
            if not match or int(match[1]) in pending:
                raise ProtocolError("Invalid Orbit contact.")
            pending[int(match[1])] = int(match[2]), int(match[3])
            continue
        held, pending = pending, {}
        receive(held)
    if pending:
        raise ProtocolError("Incomplete Orbit frame.")


# Windows uses 32-bit LONG/DWORD even on 64-bit systems.
U32, I32 = ctypes.c_uint32, ctypes.c_int32


class Point(ctypes.Structure):
    _fields_ = [("x", I32), ("y", I32)]


class PointerInfo(ctypes.Structure):
    _fields_ = [
        ("type", U32), ("id", U32), ("frame", U32), ("flags", U32),
        ("source", ctypes.c_void_p), ("window", ctypes.c_void_p),
        ("pixel", Point), ("himetric", Point), ("raw", Point), ("raw_himetric", Point),
        ("time", U32), ("history", U32), ("data", I32), ("keys", U32),
        ("counter", ctypes.c_uint64), ("button_change", U32),
    ]


class TouchInfo(ctypes.Structure):
    _fields_ = [
        ("pointer", PointerInfo), ("flags", U32), ("mask", U32),
        ("contact", I32 * 4), ("raw_contact", I32 * 4), ("orientation", U32), ("pressure", U32),
    ]


def touch_frame(previous: Contacts, current: Contacts, *, cancel=False):
    ids = sorted(previous.keys() | current.keys())
    frame = (TouchInfo * len(ids))()
    for info, index in zip(frame, ids):
        pointer = info.pointer
        pointer.type, pointer.id = 2, index + 1  # PT_TOUCH
        if index in current:
            x, y = current[index]
            # INRANGE | INCONTACT | (UPDATE or DOWN)
            pointer.flags = 0x0006 | (0x20000 if index in previous else 0x10000)
        else:
            # UP must use the last successfully injected pixel position.
            x, y = previous[index]
            pointer.flags = 0x40000 | (0x8000 if cancel else 0)
        pointer.pixel = Point(x, y)
        info.mask = 1  # TOUCH_MASK_CONTACTAREA
        info.contact[:] = (x - 2, y - 2, x + 2, y + 2)
    return frame


@contextmanager
def physical_desktop():
    user = ctypes.WinDLL("user32", use_last_error=True)
    # Touch injection uses physical pixels, including on scaled displays.
    if not hasattr(user, "SetThreadDpiAwarenessContext"):
        raise OSError("Display mapping needs a Windows version with per-monitor DPI support.")
    awareness = user.SetThreadDpiAwarenessContext
    awareness.argtypes, awareness.restype = [ctypes.c_void_p], ctypes.c_void_p
    previous = awareness(-4)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
    if not previous:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield user
    finally:
        awareness(previous)


def screen_size(root):
    if platform.system() == "Windows":
        with physical_desktop() as user:
            return user.GetSystemMetrics(0), user.GetSystemMetrics(1)
    return root.winfo_screenwidth(), root.winfo_screenheight()


@contextmanager
def windows_touch(area: DisplayArea | None):
    if platform.system() != "Windows":
        raise OSError("Live Orbit needs Windows.")
    with physical_desktop() as user:
        screen = user.GetSystemMetrics(0), user.GetSystemMetrics(1)
        area = area or DisplayArea.full(screen)
        if area.screen != screen:
            raise OSError("Display size changed. Select Display Area again.")
        user.InitializeTouchInjection.argtypes = [U32, U32]
        user.InjectTouchInput.argtypes = [U32, ctypes.POINTER(TouchInfo)]
        if not user.InitializeTouchInjection(10, 3):  # TOUCH_FEEDBACK_NONE
            raise ctypes.WinError(ctypes.get_last_error())
        held: Contacts = {}

        def send(contacts, *, cancel=False):
            nonlocal held
            if not cancel and screen != (user.GetSystemMetrics(0), user.GetSystemMetrics(1)):
                # Windows cancels injected contacts on a display change.
                raise OSError("Display size changed. Select Display Area again.")
            pixels = {key: area.pixels(*point) for key, point in contacts.items()}
            frame = touch_frame(held, pixels, cancel=cancel)
            if not frame:
                return
            for attempt in range(3):
                if user.InjectTouchInput(len(frame), frame):
                    held = pixels
                    return
                error = ctypes.get_last_error()
                if error != 21 or attempt == 2:  # ERROR_NOT_READY on closely spaced frames
                    raise ctypes.WinError(error)
                time.sleep(0.001)

        try:
            yield send
        finally:
            if held:
                send({}, cancel=True)
