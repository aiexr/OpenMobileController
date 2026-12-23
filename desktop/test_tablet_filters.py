"""Run OC2 on a virtual clock, including timeouts in the middle of a line."""
from collections import deque
import unittest
from unittest.mock import call, patch

from open_controller import ProtocolError, main, run_pointer_session
from tablet_filters import TabletSettings, parse_rate


class TimedPhone:
    def __init__(self, packets):
        self.packets = deque([(0, b"OK\n"), *packets])
        self.now = 0.0

    def sendall(self, data):
        assert data == b"OC2 024681\n"

    def settimeout(self, timeout):
        assert timeout > 0
        self.timeout = timeout

    def recv(self, limit):
        when, data = self.packets[0]
        if when > self.now + self.timeout:
            self.now += self.timeout
            raise TimeoutError
        self.now = when
        self.packets.popleft()
        assert len(data) <= limit
        return data


class TabletTests(unittest.TestCase):
    def test_typed_rates_and_presets(self):
        for value, expected in (("Off", 0), ("0", 0), ("1", 1), (" 144 ", 144),
                                ("240 Hz", 240), ("360hz", 360), ("1000 HZ", 1000)):
            self.assertEqual(TabletSettings(parse_rate(value)).rate, expected)
        for value in ("", "Hz", "-1", "60.5", "1e2", "1001", "120 Hz Hz"):
            with self.assertRaises(ValueError):
                parse_rate(value)
        for value in (-1, 1001, 250.5, True):
            with self.assertRaises(ValueError):
                TabletSettings(value)

    def test_custom_rate_drives_interpolation(self):
        self.play([(0, b"A 0 0\n"), (1/60, b"A 600 0\n"), (0.1, b"")],
                  TabletSettings(parse_rate("360 Hz")))
        self.assertEqual(self.events, [("A", x, 0) for x in range(0, 601, 100)])

    def play(self, packets, settings=TabletSettings(240), timeout=1, emit=None):
        self.phone = TimedPhone(packets)
        self.events = []

        def output(op, x, y):
            self.events.append((op, x, y))
            if emit:
                emit(op, x, y)

        with patch("time.monotonic", side_effect=lambda: self.phone.now):
            run_pointer_session(self.phone, "024681", "tablet", output,
                                tablet_settings=settings, idle_timeout=timeout)

    def test_temporal_fills_gap_even_while_next_frame_is_fragmented(self):
        self.play([(0, b"A 0 400\n"), (1/60, b"A 400 0\nP"), (0.04, b"\n"), (0.2, b"")])
        self.assertEqual(self.events, [("A", x, 400-x) for x in range(0, 401, 100)])

    def test_coalesced_samples_are_bounded_and_pause_starts_fresh(self):
        self.play([(0, b"A 0 0\n"), (1/60, b"A 9999 9999\nA 400 200\n"),
                   (0.1, b"A 9999 0\n"), (0.101, b"")])
        self.assertEqual(self.events, [("A", x, x//2) for x in range(0, 401, 100)] + [("A", 9999, 0)])

    def test_radial_follow_damps_jitter_and_caps_diagonal_trailing_distance(self):
        self.play([(0, b"A 0 0\nA 60 80\nA 43 56\n"), (0.1, b"")], TabletSettings(0, "strong"))
        self.assertEqual(self.events, [("A", 0, 0), ("A", 42, 56)])

    def test_smoothing_precedes_resampling(self):
        self.play([(0, b"A 0 0\n"), (1/60, b"A 430 0\n"), (0.1, b"")], TabletSettings(240, "strong"))
        self.assertEqual(self.events, [("A", x, 0) for x in range(0, 401, 100)])

    def test_exact_contact_lift_scroll_and_new_hover(self):
        self.play([(0, b"A 50 100\n"), (0.01, b"A 110 90\nD MouseL\n"),
                   (0.02, b"A 500 500\nU MouseL\nA 5 5\nA 9 9\nS 0 1\n"), (0.1, b"")],
                  TabletSettings(240, "light"))
        self.assertEqual(self.events, [
            ("A", 50, 100), ("A", 110, 90), ("MouseL", 1, 0),
            ("A", 500, 500), ("MouseL", 0, 0), ("A", 5, 5), ("A", 9, 9), ("S", 0, 1),
        ])

    def test_reset_and_disconnect_cancel_pending_motion_and_release_drag(self):
        self.play([(0, b"A 100 0\nD MouseL\nA 500 0\nR\nA 0 0\nD MouseR\nA 999 1\n"), (0, b"")])
        self.assertEqual(self.events, [
            ("A", 100, 0), ("MouseL", 1, 0), ("MouseL", 0, 0),
            ("A", 0, 0), ("MouseR", 1, 0), ("MouseR", 0, 0),
        ])

    def test_ticks_do_not_extend_idle_timeout_or_hide_invalid_frames(self):
        with self.assertRaises(TimeoutError):
            self.play([(0, b"D MouseL\nA 0 0\n"), (0.01, b"A 90 90\nA"), (1, b"")], timeout=0.02)
        self.assertAlmostEqual(self.phone.now, 0.03)
        self.assertEqual(self.events[-1], ("MouseL", 0, 0))
        with self.assertRaises(ProtocolError):
            self.play([(0, b"D MouseL\nA 10000 50\n")])
        self.assertEqual(self.events, [("MouseL", 1, 0), ("MouseL", 0, 0)])

    def test_failure_on_timer_tick_still_releases(self):
        def fail(op, x, y):
            if op == "A" and x:
                raise OSError("posting failed")

        with self.assertRaisesRegex(OSError, "posting failed"):
            self.play([(0, b"A 0 0\nD MouseL\n"), (0.01, b"A 100 0\n"), (1, b"")], emit=fail)
        self.assertEqual(self.events[-1], ("MouseL", 0, 0))

    def test_cli_tablet_only(self):
        with patch("open_controller.getpass.getpass", return_value="024681") as prompt, \
                patch("open_controller.socket.create_connection") as connect, \
                patch("sys.stderr"), patch("builtins.print") as log:
            with self.assertRaises(SystemExit):
                main(["--pointer", "trackpad", "--tablet-hz", "240"])
            with self.assertRaises(SystemExit):
                main(["--pointer", "tablet", "--tablet-hz", "1001"])
            prompt.assert_not_called()
            connect.assert_not_called()
            connection = connect.return_value.__enter__.return_value
            connection.recv.side_effect = [b"OK\nA 100 100\nA 110 100\n", b""]
            log.reset_mock()
            self.assertEqual(main(["--pointer", "tablet", "--tablet-smoothing", "strong"]), 0)
            self.assertEqual(log.call_args_list, [call("A 100 100", flush=True), call("A 101 100", flush=True)])
