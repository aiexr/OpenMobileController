"""OC2 receiver and native event selection, tested without posting any input."""
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from open_controller import PointerModeMismatch, ProtocolError, mac_pointer, main, run_pointer_session
from test_open_controller import Connection


class PointerSessionTests(unittest.TestCase):
    def session(self, mode, *chunks, failure=None):
        connection = Connection(chunks)
        self.record = Mock()
        if failure:
            with self.assertRaises(failure):
                run_pointer_session(connection, "024681", mode, self.record)
        else:
            run_pointer_session(connection, "024681", mode, self.record)
        self.assertEqual(connection.sent, b"OC2 024681\n")

    def test_trackpad_drag_dedup_and_release(self):
        self.session("trackpad", b"OK\nD MouseL\nD MouseL\nM -10",
                     b" 4\nS 120 -120\nP\nR\nU MouseL\n")
        self.assertEqual(self.record.call_args_list, [
            call("MouseL", 1, 0), call("M", -10, 4), call("S", 120, -120), call("MouseL", 0, 0),
        ])

    def test_release_after_eof_or_faults(self):
        for terminal, failure in [
            (b"", None), (TimeoutError(), TimeoutError), (OSError(), OSError),
            (KeyboardInterrupt(), KeyboardInterrupt), (b"D KeyA\n", ProtocolError),
            (b"M 1", ProtocolError),
        ]:
            with self.subTest(terminal=terminal):
                self.session("trackpad", b"OK\nD MouseL\nD MouseR\n", terminal, failure=failure)
                self.assertEqual(self.record.call_args_list, [
                    call("MouseL", 1, 0), call("MouseR", 1, 0),
                    call("MouseR", 0, 0), call("MouseL", 0, 0),
                ])

    def test_modes_and_limits(self):
        self.session("tablet", b"OK\nA 0 9999\nS 0 1\n")
        self.assertEqual(self.record.call_args_list, [call("A", 0, 9999), call("S", 0, 1)])
        for mode, bad in [
            ("tablet", b"M 1 2"), ("trackpad", b"A 1 2"), ("trackpad", b"M -2049 0"),
            ("tablet", b"A -0 0"), ("tablet", b"A 10000 0"), ("tablet", b"U MouseMiddle"),
            ("trackpad", b"S 0 121"), ("trackpad", b"M 1 2 3"), ("trackpad", b"M +1 0"),
            ("trackpad", b"M 1 2\r"), ("trackpad", b"M 0 \xff"), ("trackpad", b"x"*25),
        ]:
            with self.subTest(mode=mode, bad=bad):
                self.session(mode, b"OK\n" + bad + b"\n", failure=ProtocolError)
                self.record.assert_not_called()

    def test_opposite_mode_only_for_valid_motion(self):
        for mode, frame in (("tablet", b"M -2048 2048"), ("trackpad", b"A 0 9999")):
            with self.subTest(mode=mode):
                self.session(mode, b"OK\n" + frame + b"\n", failure=PointerModeMismatch)
                self.record.assert_not_called()
        for mode, frame in (("tablet", b"M 2049 0"), ("trackpad", b"A -0 0"),
                            ("trackpad", b"A 10000 0")):
            with self.subTest(mode=mode, frame=frame):
                self.session(mode, b"OK\n" + frame + b"\n", failure=ProtocolError)
                self.record.assert_not_called()

    def test_no_output_without_acknowledgement(self):
        self.session("trackpad", b"NO\nD MouseL\n", failure=ProtocolError)
        self.record.assert_not_called()

    def test_preview_routes_to_loopback_without_native_adapter(self):
        with patch("open_controller.getpass.getpass", return_value="024681"), patch(
            "open_controller.socket.create_connection"
        ) as connect, patch("open_controller.mac_pointer") as native, patch("builtins.print") as log:
            connection = connect.return_value.__enter__.return_value
            connection.recv.side_effect = [b"OK\nA 0 9999\n", b""]
            self.assertEqual(main(["--pointer", "tablet"]), 0)
        native.assert_not_called()
        self.assertEqual(connect.call_args.args[0], ("127.0.0.1", 47823))
        connection.sendall.assert_called_once_with(b"OC2 024681\n")
        log.assert_called_once_with("A 0 9999", flush=True)


class QuartzTests(unittest.TestCase):
    @patch("open_controller.mac_double_click_interval", return_value=0.5)
    @patch("open_controller.platform.system", return_value="Darwin")
    @patch("open_controller.ctypes.CDLL")
    def test_absolute_bounds_drag_and_scroll(self, load, _platform, _interval):
        cg, cf = Mock(), Mock()
        load.side_effect = [cg, cf]
        cg.CGPreflightPostEventAccess.return_value = True
        cg.CGEventCreate.return_value = 72
        cg.CGEventCreateMouseEvent.return_value = 73
        cg.CGEventCreateScrollWheelEvent2.return_value = 74
        cg.CGDisplayBounds.return_value = SimpleNamespace(
            origin=SimpleNamespace(x=0, y=0), size=SimpleNamespace(width=100, height=50),
        )
        emit = mac_pointer()
        point = cg.CGEventGetLocation.restype
        cg.CGEventGetLocation.return_value = point(5, 10)
        emit("MouseR", 1, 0)
        emit("M", 3, -5)
        emit("A", 9999, 9999)
        emit("MouseR", 0, 0)
        emit("M", 0, 1)
        emit("S", -2, 3)
        posted = [(x.args[1], x.args[2].x, x.args[2].y, x.args[3]) for x in
                  cg.CGEventCreateMouseEvent.call_args_list]
        self.assertEqual(posted, [(3, 5, 10, 1), (7, 8, 5, 1), (7, 99, 49, 1), (4, 99, 49, 1), (5, 99, 49, 0)])
        cg.CGEventCreateScrollWheelEvent2.assert_called_once_with(None, 1, 2, 3, -2, 0)
        self.assertEqual(cg.CGEventPost.call_count, 6)
        self.assertEqual(cf.CFRelease.call_count, 8)

    @patch("open_controller.mac_double_click_interval", return_value=0.28)
    @patch("open_controller.platform.system", return_value="Darwin")
    @patch("open_controller.ctypes.CDLL")
    def test_click_counts_reset_on_time_distance_and_drag(self, load, _platform, _interval):
        cg, cf = Mock(), Mock()
        load.side_effect = [cg, cf]
        cg.CGPreflightPostEventAccess.return_value = True
        cg.CGEventCreate.return_value = 72
        cg.CGEventCreateMouseEvent.return_value = 73
        cg.CGDisplayBounds.return_value = SimpleNamespace(
            origin=SimpleNamespace(x=0, y=0), size=SimpleNamespace(width=200, height=100),
        )
        emit = mac_pointer()
        Point = cg.CGEventGetLocation.restype

        def click(button, now, x=5):
            cg.CGEventGetLocation.return_value = Point(x, 10)
            with patch("open_controller.time.monotonic", side_effect=[now, now + 0.01]):
                emit(button, 1, 0)
                emit(button, 0, 0)
            return [c.args[2] for c in cg.CGEventSetIntegerValueField.call_args_list[-2:]]

        self.assertEqual(click("MouseL", 1), [1, 1])
        self.assertEqual(click("MouseR", 1.02), [1, 1])
        self.assertEqual(click("MouseL", 1.10, x=7), [2, 2])
        self.assertEqual(click("MouseR", 1.14), [2, 2])
        self.assertEqual(click("MouseL", 1.40, x=7), [1, 1])  # Beyond system interval.
        self.assertEqual(click("MouseL", 1.50, x=50), [1, 1])  # Too far apart.
        with patch("open_controller.time.monotonic", side_effect=[1.60, 1.62]):
            emit("MouseL", 1, 0)
            emit("M", 6, 0)  # Excursion counts as a drag, even when up is back at origin.
            emit("MouseL", 0, 0)
        self.assertEqual(cg.CGEventCreateMouseEvent.call_args_list[-2].args[1], 6)
        self.assertEqual([c.args[2] for c in cg.CGEventSetIntegerValueField.call_args_list[-3:]], [2, 2, 2])
        self.assertEqual(click("MouseL", 1.68, x=50), [1, 1])

    @patch("open_controller.mac_double_click_interval", return_value=0.5)
    @patch("open_controller.platform.system", return_value="Darwin")
    @patch("open_controller.ctypes.CDLL")
    def test_rapid_motion_uses_emitted_point_and_clamps_at_edges(self, load, _platform, _interval):
        cg, cf = Mock(), Mock()
        load.side_effect = [cg, cf]
        cg.CGPreflightPostEventAccess.return_value = True
        cg.CGEventCreate.return_value = 72
        cg.CGEventCreateMouseEvent.return_value = 73
        cg.CGDisplayBounds.return_value = SimpleNamespace(
            origin=SimpleNamespace(x=20, y=30), size=SimpleNamespace(width=101, height=51),
        )
        cg.CGEventGetLocation.return_value = SimpleNamespace(x=25, y=35)
        emit = mac_pointer()
        emit("A", 9999, 9999)
        emit("MouseL", 1, 0)
        emit("M", -3, -4)
        emit("M", -2, -3)
        emit("MouseL", 0, 0)
        emit("M", 100, 100)
        emit("M", -500, -500)
        posted = [(c.args[1], c.args[2].x, c.args[2].y) for c in cg.CGEventCreateMouseEvent.call_args_list]
        self.assertEqual(posted, [
            (5, 120, 80), (1, 120, 80), (6, 117, 76), (6, 115, 73),
            (2, 115, 73), (5, 120, 80), (5, 20, 30),
        ])
        cg.CGEventGetLocation.assert_not_called()

    @patch("open_controller.ctypes.CDLL")
    def test_access_status_is_read_only(self, load):
        cg = load.return_value
        cg.CGPreflightPostEventAccess.return_value = False
        from open_controller import mac_input_access_status
        self.assertFalse(mac_input_access_status())
        cg.CGPreflightPostEventAccess.assert_called_once_with()
        cg.CGRequestPostEventAccess.assert_not_called()
