"""OC2 receiver and native event selection, tested without posting any input."""
from contextlib import ExitStack
import ctypes
import struct
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from open_controller import (
    PointerModeMismatch, ProtocolError, live_pointer, live_pointer_output, mac_pointer,
    main, run_pointer_session, windows_keyboard,
)
from open_controller_gui import DesktopSession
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

    def test_tablet_hover_contact_and_lift(self):
        # No button events for Pencil hover before or after the contact stroke.
        self.session("tablet", b"OK\nA 100 200\nA 5000 5000\n",
                     b"A 5001 5002\nD MouseL\nA 6000 7000\nU MouseL\nA 7100 7200\n")
        self.assertEqual(self.record.call_args_list, [
            call("A", 100, 200), call("A", 5000, 5000), call("A", 5001, 5002),
            call("MouseL", 1, 0), call("A", 6000, 7000), call("MouseL", 0, 0), call("A", 7100, 7200),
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

    @patch("open_controller.platform.system", return_value="Linux")
    def test_preview_routes_to_loopback_without_native_adapter(self, _host):
        with patch("open_controller.getpass.getpass", return_value="024681"), patch(
            "open_controller.socket.create_connection"
        ) as connect, patch("open_controller.live_pointer_output") as native, patch("builtins.print") as log:
            connection = connect.return_value.__enter__.return_value
            connection.recv.side_effect = [b"OK\nA 0 9999\n", b""]
            self.assertEqual(main(["--pointer", "tablet"]), 0)
        native.assert_not_called()
        self.assertEqual(connect.call_args.args[0], ("127.0.0.1", 47823))
        connection.sendall.assert_called_once_with(b"OC2 024681\n")
        log.assert_called_once_with("A 0 9999", flush=True)


    def test_live_host_selection(self):
        with patch("open_controller.platform.system") as host, patch("open_controller.mac_pointer") as mac:
            host.return_value = "Darwin"
            self.assertIs(live_pointer(), mac.return_value)
            host.return_value = "Linux"
            with self.assertRaisesRegex(OSError, "macOS and Windows"):
                live_pointer()


class LinuxPointerTests(unittest.TestCase):
    def setUp(self):
        resources = ExitStack()
        self.addCleanup(resources.close)
        resources.enter_context(patch("open_controller.platform.system", return_value="Linux"))
        self.codes = SimpleNamespace(EV_KEY=1, EV_REL=2, REL_X=0, REL_Y=1, REL_WHEEL=8,
                                     REL_HWHEEL=6, BTN_LEFT=272, BTN_RIGHT=273, BUS_VIRTUAL=6)
        self.device = Mock()
        self.open_device = Mock(return_value=self.device)
        self.attach_error = type("UInputError", (Exception,), {})
        resources.enter_context(patch.dict("sys.modules", {
            "evdev": SimpleNamespace(ecodes=self.codes),
            "evdev.uinput": SimpleNamespace(UInput=self.open_device, UInputError=self.attach_error),
        }))

    @patch("builtins.print")
    @patch("open_controller.getpass.getpass", return_value="024681")
    @patch("open_controller.socket.create_connection")
    def test_cli_relative_only_batches_each_nonzero_frame(self, connect, _prompt, _print):
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = [b"OK\nM -2048 2048\nM 0 0\nM 0 -1\nS -2 3\nS 0 0\nS 0 -120\nS 1 0\n", b""]
        self.assertEqual(main(["--emit-pointer", "trackpad"]), 0)
        conn.sendall.assert_called_once_with(b"OC2 024681\n")
        self.open_device.assert_called_once()
        caps, = self.open_device.call_args.args
        options = self.open_device.call_args.kwargs
        c = self.codes
        self.assertEqual(set(caps), {c.EV_REL, c.EV_KEY})
        self.assertCountEqual(caps[c.EV_REL], [c.REL_X, c.REL_Y, c.REL_WHEEL, c.REL_HWHEEL])
        self.assertCountEqual(caps[c.EV_KEY], [c.BTN_LEFT, c.BTN_RIGHT])
        self.assertEqual((options["bustype"], options["devnode"]), (c.BUS_VIRTUAL, "/dev/uinput"))
        self.assertEqual(self.device.mock_calls, [
            call.write(c.EV_REL, c.REL_X, -2048), call.write(c.EV_REL, c.REL_Y, 2048), call.syn(),
            call.write(c.EV_REL, c.REL_Y, -1), call.syn(),
            call.write(c.EV_REL, c.REL_WHEEL, 3), call.write(c.EV_REL, c.REL_HWHEEL, -2), call.syn(),
            call.write(c.EV_REL, c.REL_WHEEL, -120), call.syn(),
            call.write(c.EV_REL, c.REL_HWHEEL, 1), call.syn(), call.close(),
        ])

    def test_drag_releases_in_reverse_order_on_reset_and_eof(self):
        conn = Connection([b"OK\nD MouseL\nD MouseL\nM 4 0\nD MouseR\nR\nU MouseR\nD MouseL\n"])
        with live_pointer_output("trackpad") as emit:
            run_pointer_session(conn, "024681", "trackpad", emit)
        c = self.codes
        self.assertEqual(self.device.mock_calls, [
            call.write(c.EV_KEY, c.BTN_LEFT, 1), call.syn(),
            call.write(c.EV_REL, c.REL_X, 4), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 0), call.syn(),
            call.write(c.EV_KEY, c.BTN_LEFT, 0), call.syn(),
            call.write(c.EV_KEY, c.BTN_LEFT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_LEFT, 0), call.syn(), call.close(),
        ])

    def test_absolute_motion_aborts_and_releases_before_close(self):
        conn = Connection([b"OK\nD MouseR\nA 20 15\n"])
        with self.assertRaises(PointerModeMismatch), live_pointer_output("trackpad") as emit:
            run_pointer_session(conn, "024681", "trackpad", emit)
        c = self.codes
        self.assertEqual(self.device.mock_calls, [
            call.write(c.EV_KEY, c.BTN_RIGHT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 0), call.syn(), call.close(),
        ])

    def test_failed_down_and_release_syn_retry_only_uncertain_button(self):
        self.device.syn.side_effect = [None, OSError("down failed"), OSError("up failed"), None, None]
        self.device.close.side_effect = OSError("close failed")
        conn = Connection([b"OK\nD MouseL\nD MouseR\n"])
        with self.assertRaisesRegex(OSError, "down failed"), live_pointer_output("trackpad") as emit:
            run_pointer_session(conn, "024681", "trackpad", emit)
        c = self.codes
        self.assertEqual(self.device.mock_calls, [
            call.write(c.EV_KEY, c.BTN_LEFT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 0), call.syn(),
            call.write(c.EV_KEY, c.BTN_LEFT, 0), call.syn(),
            call.write(c.EV_KEY, c.BTN_RIGHT, 0), call.syn(), call.close(),
        ])

    def test_partial_motion_failure_never_releases_unpressed_buttons(self):
        self.device.write.side_effect = [None, OSError("motion failed")]
        with self.assertRaisesRegex(OSError, "motion failed"), live_pointer_output("trackpad") as emit:
            emit("M", 5, 8)
        c = self.codes
        self.assertEqual(self.device.mock_calls, [
            call.write(c.EV_REL, c.REL_X, 5), call.write(c.EV_REL, c.REL_Y, 8), call.close(),
        ])

    @patch("open_controller_gui.connect")
    def test_gui_preview_and_stop_only_release_posted_buttons(self, connect):
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = [b"OK\nM 2 4\n", b""]
        preview = DesktopSession(live=False, manual=True, mode="trackpad")
        preview.run("024681")
        self.assertEqual(preview.last_input_status(), "Move: 2, 4")
        self.open_device.assert_not_called()

        session = DesktopSession(live=True, manual=True, mode="trackpad")

        def frames():
            yield b"OK\nD MouseL\n"
            session.stop()
            yield b"D MouseR\nM 1 2\n"
            yield b""

        conn.recv.side_effect = frames()
        session.run("024681")
        c = self.codes
        self.assertEqual(self.device.mock_calls, [
            call.write(c.EV_KEY, c.BTN_LEFT, 1), call.syn(),
            call.write(c.EV_KEY, c.BTN_LEFT, 0), call.syn(), call.close(),
        ])

    def test_setup_errors_explain_required_access_and_dependency(self):
        self.open_device.side_effect = self.attach_error("denied")
        with self.assertRaisesRegex(OSError, "/dev/uinput"), live_pointer_output("trackpad"):
            self.fail("opened a denied device")
        with patch.dict("sys.modules", {"evdev": None}):
            with self.assertRaisesRegex(OSError, "evdev"), live_pointer_output("trackpad"):
                self.fail("opened a device without evdev")
        self.assertEqual(self.device.mock_calls, [])

    @patch("builtins.print")
    @patch("open_controller.getpass.getpass", return_value="024681")
    @patch("open_controller.socket.create_connection")
    def test_cli_live_tablet_rejected_before_usb(self, connect, _prompt, output):
        self.assertEqual(main(["--emit-pointer", "tablet"]), 1)
        self.assertIn("--pointer tablet", output.call_args.args[0])
        connect.assert_not_called()
        self.open_device.assert_not_called()


class WindowsPointerTests(unittest.TestCase):
    def setUp(self):
        host = patch("open_controller.platform.system", return_value="Windows")
        host.start()
        self.addCleanup(host.stop)
        loader = patch("open_controller.ctypes.WinDLL", create=True)
        self.send = loader.start().return_value.SendInput
        self.addCleanup(loader.stop)
        self.events = []
        self.reject = None
        self.send.side_effect = self.record

    def record(self, count, address, size):
        # Decode the actual ABI bytes at call time. 0P aligns the union to ULONG_PTR.
        self.assertEqual(count, 1)
        self.assertEqual(size, 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28)
        kind, dx, dy, data, flags, time, extra = struct.unpack("@I0PiiIIIP", ctypes.string_at(address, size))
        self.assertEqual((kind, time, extra), (0, 0, 0))
        self.events.append((flags, dx, dy, data))
        return 0 if flags == self.reject else 1

    def test_absolute_primary_display_rounds_including_edges(self):
        emit = live_pointer()
        emit("A", 0, 9999)
        emit("A", 9998, 1)
        emit("A", 5000, 4999)
        self.assertEqual(self.events, [
            (0x8001, 0, 65535, 0), (0x8001, 65528, 7, 0), (0x8001, 32771, 32764, 0),
        ])

    def test_wheels_use_separate_signed_deltas_and_skip_zero_axes(self):
        emit = live_pointer()
        emit("S", -2, 3)
        emit("S", 0, 0)
        emit("S", 0, -120)
        emit("S", 1, 0)
        emit("M", -2048, 2048)
        self.assertEqual(self.events, [
            (0x0800, 0, 0, 360), (0x1000, 0, 0, 0xFFFFFF10),
            (0x0800, 0, 0, (-14400) & 0xFFFFFFFF), (0x1000, 0, 0, 120),
            (0x0001, -2048, 2048, 0),
        ])

    def test_rejected_move_releases_each_held_button_once(self):
        self.reject = 0x0001
        conn = Connection([b"OK\nD MouseL\nD MouseL\nD MouseR\nM -5 2\nM 3 4\n"])
        with self.assertRaisesRegex(OSError, "Windows refused"):
            run_pointer_session(conn, "024681", "trackpad", live_pointer())
        self.assertEqual(self.events, [
            (0x0002, 0, 0, 0), (0x0008, 0, 0, 0), (0x0001, -5, 2, 0),
            (0x0010, 0, 0, 0), (0x0004, 0, 0, 0),
        ])

    @patch("builtins.print")
    @patch("open_controller.getpass.getpass", return_value="024681")
    @patch("open_controller.socket.create_connection")
    def test_cli_live_trackpad_drag(self, connect, _prompt, _print):
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = [b"OK\nD MouseL\nM 7 -2\nR\n", b""]
        self.assertEqual(main(["--emit-pointer", "trackpad"]), 0)
        conn.sendall.assert_called_once_with(b"OC2 024681\n")
        self.assertEqual(self.events, [(2, 0, 0, 0), (1, 7, -2, 0), (4, 0, 0, 0)])

    @patch("open_controller_gui.connect")
    def test_gui_stop_releases_only_posted_buttons(self, connect):
        session = DesktopSession(live=True, manual=True, mode="tablet")
        conn = connect.return_value.__enter__.return_value

        def frames():
            yield b"OK\nA 0 9999\nD MouseR\n"
            session.stop()
            yield b"D MouseL\nA 0 0\n"
            yield b""

        conn.recv.side_effect = frames()
        session.run("024681")
        self.assertEqual(self.events, [(0x8001, 0, 65535, 0), (8, 0, 0, 0), (16, 0, 0, 0)])

    @patch("open_controller_gui.connect")
    def test_gui_preview_never_posts(self, connect):
        session = DesktopSession(live=False, manual=True, mode="trackpad")
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = [b"OK\nM -5 2\n", b""]
        session.run("024681")
        self.assertEqual(session.last_input_status(), "Move: -5, 2")
        self.send.assert_not_called()

    def test_shared_input_preserves_keyboard_scan_codes(self):
        keys = []

        def record_key(count, address, size):
            self.assertEqual(count, 1)
            keys.append(struct.unpack_from("@I0PHHIIP", ctypes.string_at(address, size)))
            return 1

        self.send.side_effect = record_key
        emit = windows_keyboard()
        emit("KeyQ", True)
        emit("KeyQ", False)
        self.assertEqual(keys, [(1, 0, 0x10, 8, 0, 0), (1, 0, 0x10, 10, 0, 0)])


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
