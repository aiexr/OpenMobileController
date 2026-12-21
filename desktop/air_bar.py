"""Air Bar snapshots and the Windows Brokenithm-compatible input buffer."""
from __future__ import annotations

from contextlib import contextmanager
import mmap
import re

from open_controller import ProtocolError

FRAME = re.compile(rb"S ([0-9A-F]{8}) ([0-3][0-9A-F])")
BUFFER_NAME = r"Local\BROKENITHM_SHARED_BUFFER"
INPUT_SIZE = 6 + 32


def read_frames(read, emit):
    while (line := read(15.0)) is not None:
        if line == b"P":
            continue
        if line == b"R":
            emit(0, 0)
            continue
        match = FRAME.fullmatch(line)
        if not match:
            raise ProtocolError("Invalid Air Bar frame.")
        emit(int(match[1], 16), int(match[2], 16))


@contextmanager
def windows_slider():
    # https://github.com/tindy2013/Brokenithm-Android-Server/blob/master/src/struct.h
    # Only the first 38 bytes are player input. Leave LEDs and all other fields alone.
    with mmap.mmap(-1, 1024, tagname=BUFFER_NAME) as buffer:
        if any(buffer[:INPUT_SIZE]):
            raise OSError("Air Bar input is already active. Stop the other slider sender first.")

        def emit(cells: int, beams: int) -> None:
            state = bytes((beams >> i) & 1 for i in range(6))
            state += bytes(255 if cells & (1 << i) else 0 for i in range(32))
            buffer[:INPUT_SIZE] = state

        try:
            yield emit
        finally:
            buffer[:INPUT_SIZE] = bytes(INPUT_SIZE)
