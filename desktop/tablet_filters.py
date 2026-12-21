"""Desktop Tablet filters inspired by shmkle and AbstractQbit. See THIRD_PARTY_NOTICES.md."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import math
import time

RATES = (120, 240, 480)
# Maximum trailing distance in OC2 coordinates and fraction of error retained.
RADIAL = {"light": (12, 0.65), "strong": (30, 0.90)}
Point = tuple[float, float]


@dataclass(frozen=True)
class TabletSettings:
    rate: int = 0
    smoothing: str = "off"

    def __post_init__(self):
        if self.rate and self.rate not in RATES:
            raise ValueError("Unsupported tablet resampling rate.")
        if self.smoothing != "off" and self.smoothing not in RADIAL:
            raise ValueError("Unsupported tablet smoothing setting.")

    @property
    def enabled(self) -> bool:
        return self.rate != 0 or self.smoothing != "off"


class TabletFilter:
    """One stroke at a time. The socket reader doubles as the resampling clock."""

    def __init__(self, settings: TabletSettings, emit: Callable[[str, int, int], None]):
        self.period = 1 / settings.rate if settings.rate else 0
        self.radial = RADIAL.get(settings.smoothing)
        self.emit = emit
        self.reset()

    def reset(self) -> None:
        self.raw: Point | None = None
        self.sent: tuple[int, int] | None = None
        self.pending = False

    def _send(self, point: Point) -> None:
        rounded = round(point[0]), round(point[1])
        if rounded != self.sent:
            self.emit("A", *rounded)
            self.sent = rounded

    def flush(self) -> None:
        # Contact and lift carry an exact position immediately before the button.
        if self.raw is not None:
            self._send(self.raw)
            self.target = self.raw
            self.pending = False

    def _position(self, now: float) -> Point:
        if not self.pending or now >= self.end:
            return self.target
        fraction = (now - self.start) / (self.end - self.start)
        x, y = self.origin
        return x + (self.target[0] - x) * fraction, y + (self.target[1] - y) * fraction

    def move(self, x: int, y: int) -> None:
        now = time.monotonic()
        if self.raw is None or now - self.start >= 0.050:
            # Never interpolate across a pause in Pencil hover or a new stroke.
            self.reset()
            self.raw = self.target = (x, y)
            self.start = self.next_tick = now
            self._send(self.target)
            return

        self.raw = (x, y)
        target = self.raw
        if self.radial:
            radius, retention = self.radial
            dx, dy = self.target[0] - x, self.target[1] - y
            distance = math.hypot(dx, dy)
            if distance:
                scale = min(retention, radius / distance)
                target = x + dx * scale, y + dy * scale

        if not self.period:
            self.start, self.target = now, target
            self._send(target)
            return

        # OC2 has no device timestamps. Coalesced reports update the destination
        # without collapsing a whole display frame into a few microseconds.
        interval = now - self.start
        if interval < 0.001 and self.pending:
            self.target = target
            return
        self.origin = self._position(now)
        self.start, self.target = now, target
        self.end = now + min(max(interval, self.period), 1 / 60)
        if not self.pending:
            self._schedule(now)
        self.pending = True

    def _schedule(self, now: float) -> None:
        # Keep the same clock across reports. Skip missed ticks after a stall.
        if now >= self.next_tick:
            missed = int((now - self.next_tick) / self.period)
            self.next_tick += (missed + 1) * self.period

    def read(self, read: Callable[[float], bytes | None], timeout: float) -> bytes | None:
        """Wake for interpolation without extending the deadline for a complete frame."""
        if not self.pending:
            return read(timeout)
        deadline = time.monotonic() + timeout
        while True:
            now = time.monotonic()
            if now >= deadline:
                raise TimeoutError("The phone stopped sending complete frames.")
            if not self.pending or self.next_tick >= deadline:
                return read(deadline - now)
            if now >= self.next_tick:
                self._send(self._position(now))
                self.pending = now < self.end
                self._schedule(now)
                continue
            try:
                return read(self.next_tick - now)
            except TimeoutError:
                # Frames retains any partial line across these short reads.
                continue
