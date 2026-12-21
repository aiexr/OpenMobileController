"""Exercise the Gamepad CLI and GUI worker without an input device or phone."""
from asyncio import CancelledError
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from io import StringIO
import socket
from threading import Event
from types import SimpleNamespace
from unittest import TestCase, mock

import open_controller_gamepad as gamepad
import open_controller_gui as gui


BUTTON_CODES = {
    b"A": "BTN_SOUTH", b"B": "BTN_EAST", b"X": "BTN_WEST", b"Y": "BTN_NORTH",
    b"LB": "BTN_TL", b"RB": "BTN_TR", b"LT": "BTN_TL2", b"RT": "BTN_TR2",
    b"BACK": "BTN_SELECT", b"START": "BTN_START",
}
AXIS_CODES = ("ABS_X", "ABS_Y", "ABS_RX", "ABS_RY", "ABS_HAT0X", "ABS_HAT0Y")


def fake_connection(*replies):
    connection = mock.MagicMock(spec=socket.socket)
    connection.__enter__.return_value = connection
    steps = iter(replies)
    pending = b""

    def recv(size):
        nonlocal pending
        if not pending:
            reply = next(steps, b"")
            if isinstance(reply, BaseException):
                raise reply
            pending = reply
        chunk, pending = pending[:size], pending[size:]
        return chunk

    connection.recv.side_effect = recv
    return connection


class GamepadTests(TestCase):
    def setUp(self):
        self.resources = ExitStack()
        self.addCleanup(self.resources.close)
        self.stdout = self.resources.enter_context(redirect_stdout(StringIO()))
        self.stderr = self.resources.enter_context(redirect_stderr(StringIO()))
        self.code = self.resources.enter_context(mock.patch.object(gamepad.getpass, "getpass", return_value="012345"))

    def run_mock(self, connection, *args):
        with mock.patch.object(gamepad.socket, "create_connection", return_value=connection) as connect:
            result = gamepad.main(list(args))
        connect.assert_called_once_with(("127.0.0.1", 47823), timeout=5.0)
        connection.__exit__.assert_called_once()
        return result

    def fake_device(self):
        names = (*BUTTON_CODES.values(), *AXIS_CODES, "EV_KEY", "EV_ABS", "BUS_VIRTUAL")
        codes = SimpleNamespace(**{name: value for value, name in enumerate(names, start=1)})
        abs_info = namedtuple("AbsInfo", "value min max fuzz flat resolution")
        self.device = mock.Mock()
        self.open_device = mock.Mock(return_value=self.device)
        self.attach_error = type("UInputError", (Exception,), {})
        self.resources.enter_context(mock.patch.dict("sys.modules", {
            "evdev": SimpleNamespace(ecodes=codes, AbsInfo=abs_info),
            "evdev.uinput": SimpleNamespace(UInput=self.open_device, UInputError=self.attach_error),
        }))
        self.resources.enter_context(mock.patch.object(gamepad.platform, "system", return_value="Linux"))
        return codes

    def assert_neutral_and_closed(self, codes):
        neutral = [mock.call.write(codes.EV_KEY, getattr(codes, name), 0) for name in BUTTON_CODES.values()]
        neutral.extend(mock.call.write(codes.EV_ABS, getattr(codes, name), 0) for name in AXIS_CODES)
        self.assertCountEqual(self.device.mock_calls[-len(neutral)-2:-2], neutral)
        self.assertEqual(self.device.mock_calls[-2:], [mock.call.syn(), mock.call.close()])
        self.device.close.assert_called_once_with()

    def gui_session(self, connection, *, live=False):
        self.resources.enter_context(mock.patch.object(gui, "connect", return_value=connection))
        for adapter in ("live_keyboard", "live_pointer_output", "mac_midi"):
            self.resources.enter_context(mock.patch.object(gui, adapter, side_effect=AssertionError(adapter)))
        return gui.DesktopSession(live=live, manual=True, mode="gamepad")

    def test_gui_preview_never_opens_output_and_reports_last_control(self):
        with mock.patch.object(gamepad, "linux_gamepad", side_effect=AssertionError("preview opened uinput")):
            for host in ("Darwin", "Windows", "Linux"):
                for frame, expected in (
                    (b"B A 1", "A button pressed"), (b"B LT 0", "LT trigger released"),
                    (b"J R -32767 72", "Right stick X -32767, Y 72"),
                ):
                    with self.subTest(host=host, frame=frame), mock.patch.object(gui.platform, "system", return_value=host):
                        conn = fake_connection(b"O", b"K\nP\n" + frame + b"\nR\nB X 1\n")
                        session = self.gui_session(conn)
                        session.run("012345")
                        conn.sendall.assert_called_once_with(b"OCG 012345\n")
                        self.assertTrue(session.paired.is_set())
                        self.assertEqual(session.last_input_status(), f"Gamepad preview: {expected}")

    def test_gui_rejects_unsupported_live_before_usb(self):
        for host in ("Darwin", "Other"):
            with (
                self.subTest(host=host),
                mock.patch.object(gui.platform, "system", return_value=host),
                mock.patch.object(gui, "usb_route", side_effect=AssertionError("started USB")),
                self.assertRaisesRegex(ValueError, "Windows or Linux"),
            ):
                gui.DesktopSession(live=True, manual=False, mode="gamepad").run("012345")

    def test_gui_requires_exact_pairing_before_output_and_reports_attach_failure(self):
        self.fake_device()
        conn = fake_connection(b"OK \nB A 1\n")
        session = self.gui_session(conn, live=True)
        with self.assertRaises(gui.ProtocolError) as caught:
            session.run("012345")
        self.assertFalse(session.paired.is_set())
        self.assertIn("select Gamepad", gui.session_status_after(session, caught.exception))
        self.open_device.assert_not_called()

        self.open_device.side_effect = self.attach_error("denied")
        session = self.gui_session(fake_connection(b"OK\nB A 1\n"), live=True)
        with self.assertRaises(OSError) as caught:
            session.run("012345")
        self.assertTrue(session.paired.is_set())
        self.assertIn("/dev/uinput", gui.session_status_after(session, caught.exception))
        self.assertIsNone(session.last_input_status())

    def test_gui_live_neutralizes_on_release_disconnect_and_failure(self):
        codes = self.fake_device()
        for end, error in ((b"R\nB X 1\n", None), (b"", None), (TimeoutError(), TimeoutError),
                           (b"D KeyD\n", gui.ProtocolError), (b"M 1 2\n", gui.ProtocolError)):
            with self.subTest(end=end):
                self.device.reset_mock()
                conn = fake_connection(b"OK\nB RT 1\nJ L 4 -5\n", end)
                session = self.gui_session(conn, live=True)
                if error:
                    with self.assertRaises(error):
                        session.run("012345")
                else:
                    session.run("012345")
                conn.sendall.assert_called_once_with(b"OCG 012345\n")
                self.assertEqual(session.last_input_status(), "Live Gamepad: Left stick X 4, Y -5")
                self.assertIn(mock.call.write(codes.EV_KEY, codes.BTN_TR2, 1), self.device.mock_calls)
                self.assertIn(mock.call.write(codes.EV_ABS, codes.ABS_Y, -5), self.device.mock_calls)
                self.assert_neutral_and_closed(codes)
                conn.__exit__.assert_called_once()

    def test_gui_stop_during_pairing_or_read_drops_buffered_input(self):
        codes = self.fake_device()
        for pairing in (True, False):
            with self.subTest(pairing=pairing):
                self.open_device.reset_mock()
                self.device.reset_mock()
                waiting, stopped = Event(), Event()
                conn = fake_connection()
                session = self.gui_session(conn, live=True)

                def recv(_size):
                    if not pairing and not session.paired.is_set():
                        return b"OK\nB A 1\n"
                    waiting.set()
                    if not stopped.wait(2):
                        raise TimeoutError("Stop did not wake the worker")
                    return b"OK\nB X 1\n" if pairing else b"J R 9 8\nB X 1\n"

                conn.recv.side_effect = recv
                conn.shutdown.side_effect = lambda _how: stopped.set()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    worker = pool.submit(session.run, "012345")
                    try:
                        self.assertTrue(waiting.wait(2))
                    finally:
                        session.stop()
                    with self.assertRaises(gui.Cancelled):
                        worker.result(timeout=2)
                conn.shutdown.assert_called_once_with(socket.SHUT_RDWR)
                conn.__exit__.assert_called_once()
                if pairing:
                    self.open_device.assert_not_called()
                else:
                    self.assertEqual(self.device.mock_calls[:-len(BUTTON_CODES)-len(AXIS_CODES)-2], [
                        mock.call.write(codes.EV_KEY, codes.BTN_SOUTH, 1), mock.call.syn(),
                    ])
                    self.assert_neutral_and_closed(codes)

    def test_loopback_preview_pairs_and_ends_on_r_without_waiting_for_eof(self):
        def phone(listener):
            connection, _ = listener.accept()
            with connection:
                connection.settimeout(3)
                greeting = b""
                while not greeting.endswith(b"\n") and len(greeting) < 11:
                    chunk = connection.recv(11 - len(greeting))
                    if not chunk:
                        break
                    greeting += chunk
                self.assertEqual(greeting, b"OCG 012345\n")
                connection.sendall(b"O")
                connection.sendall(b"K\nP\nB LT 1\nJ L -32767 -32767\nJ R 32767 0\nB LT 0\nR\n")
                self.assertEqual(connection.recv(1), b"")

        with (
            socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener,
            ThreadPoolExecutor(max_workers=1) as pool,
            mock.patch.object(gamepad, "linux_gamepad", side_effect=AssertionError("preview opened a device")),
        ):
            listener.bind(("127.0.0.1", 0))
            listener.listen(1)
            listener.settimeout(3)
            worker = pool.submit(phone, listener)
            self.assertEqual(gamepad.main(["--port", str(listener.getsockname()[1]), "--idle-timeout", "3"]), 0)
            worker.result(timeout=3)
        self.assertEqual(self.stdout.getvalue(), "B LT 1\nJ L -32767 -32767\nJ R 32767 0\nB LT 0\n")
        self.assertEqual(self.stderr.getvalue(), "")

    def test_requires_exact_ack_before_live_device_creation(self):
        self.fake_device()
        for reply in (b"", b"OC1 012345\n", b"OC2 012345\n", b"OK \n", b"OK\r\n", b"ok\n"):
            with self.subTest(reply=reply):
                connection = fake_connection(reply)
                self.assertEqual(self.run_mock(connection, "--emit-gamepad"), 1)
                connection.sendall.assert_called_once_with(b"OCG 012345\n")
        self.open_device.assert_not_called()
        self.assertIn("select Gamepad", self.stderr.getvalue())
        self.assertEqual(self.stdout.getvalue(), "")

    def test_pairing_code_rejects_non_ascii_digits_without_connecting(self):
        self.code.return_value = "０12345"
        with mock.patch.object(gamepad.socket, "create_connection") as connect:
            self.assertEqual(gamepad.main([]), 1)
        connect.assert_not_called()
        self.assertIn("six ASCII digits", self.stderr.getvalue())

    def test_noncanonical_and_wrong_mode_lines_fail_closed(self):
        for line in (
            b"\n", b"B A 2\n", b"B A 01\n", b"B a 1\n", b"B ZZ 1\n", b"B A -1\n", b"B A 1\r\n", b"B A 1 \n",
            b"B\tA 1\n", b"B \xff 1\n", b"J U 0 1\n", b"J R -0 1\n", b"J L 01 2\n", b"J L 1 +2\n",
            b"J L 0 -32768\n", b"J L 32768 0\n", b"J R 1 1.0\n", b"J R 1\n", b"J R 1 ",
            b"J R 00000000000 0\n", b"D KeyA\n", b"M 1 2\n", b"P 1\n", b"R 0\n",
        ):
            with self.subTest(line=line):
                self.assertEqual(self.run_mock(fake_connection(b"OK\n", line)), 1)
        self.assertEqual(self.stdout.getvalue(), "")

    def test_live_maps_generic_capabilities_and_batches_both_axes(self):
        codes = self.fake_device()
        hits = [b"B " + name + b" 1\n" for name in BUTTON_CODES]
        connection = fake_connection(b"OK\n", *hits, b"J L 32767 -30\nJ R -100 200\n",
                                     b"B UP 1\nB RIGHT 1\nB LEFT 1\nB RIGHT 0\nR\nB A 1\n")
        self.assertEqual(self.run_mock(connection, "--emit-gamepad"), 0)
        self.open_device.assert_called_once()
        capabilities, = self.open_device.call_args.args
        self.assertEqual(set(capabilities), {codes.EV_KEY, codes.EV_ABS})
        self.assertCountEqual(capabilities[codes.EV_KEY], [getattr(codes, name) for name in BUTTON_CODES.values()])
        self.assertEqual({code: tuple(info) for code, info in capabilities[codes.EV_ABS]}, {
            getattr(codes, name): (0, -limit, limit, 0, 0, 0)
            for name, limit in zip(AXIS_CODES, (32767, 32767, 32767, 32767, 1, 1))
        })
        options = self.open_device.call_args.kwargs
        self.assertEqual((options["bustype"], options["vendor"], options["product"], options["devnode"]),
                         (codes.BUS_VIRTUAL, 0, 0, "/dev/uinput"))
        events = []
        for name in BUTTON_CODES.values():
            events.extend([mock.call.write(codes.EV_KEY, getattr(codes, name), 1), mock.call.syn()])
        for x_code, y_code, x, y in [
            (codes.ABS_X, codes.ABS_Y, 32767, -30), (codes.ABS_RX, codes.ABS_RY, -100, 200),
            (codes.ABS_HAT0X, codes.ABS_HAT0Y, 0, -1), (codes.ABS_HAT0X, codes.ABS_HAT0Y, 1, -1),
            (codes.ABS_HAT0X, codes.ABS_HAT0Y, 0, -1), (codes.ABS_HAT0X, codes.ABS_HAT0Y, -1, -1),
        ]:
            events.extend([mock.call.write(codes.EV_ABS, x_code, x), mock.call.write(codes.EV_ABS, y_code, y), mock.call.syn()])
        self.assertEqual(self.device.mock_calls[:-len(BUTTON_CODES)-len(AXIS_CODES)-2], events)
        self.assert_neutral_and_closed(codes)
        self.assertEqual(self.stdout.getvalue(), "")

    def test_live_neutralizes_on_eof_timeout_invalid_input_and_interrupt(self):
        codes = self.fake_device()
        for end, status in ((b"", 0), (TimeoutError(), 1), (b"J L 10", 1), (b"D KeyA\n", 1), (KeyboardInterrupt(), 130)):
            with self.subTest(end=end):
                self.device.reset_mock()
                connection = fake_connection(b"OK\nB A 1\n", b"J L 120 0\nJ R 0 -90\n", end)
                self.assertEqual(self.run_mock(connection, "--emit-gamepad"), status)
                self.assertIn(mock.call.write(codes.EV_KEY, codes.BTN_SOUTH, 1), self.device.mock_calls)
                self.assertIn(mock.call.write(codes.EV_ABS, codes.ABS_RY, -90), self.device.mock_calls)
                self.assert_neutral_and_closed(codes)

    def test_cancellation_still_neutralizes_and_closes(self):
        codes = self.fake_device()
        connection = fake_connection(b"OK\nB LEFT 1\n", CancelledError())
        with mock.patch.object(gamepad.socket, "create_connection", return_value=connection):
            with self.assertRaises(CancelledError):
                gamepad.main(["--emit-gamepad"])
        self.assert_neutral_and_closed(codes)
        connection.__exit__.assert_called_once()

    def test_partial_line_deadline_is_not_extended_by_dribbling(self):
        codes = self.fake_device()
        connection = fake_connection()
        clock = 0.0
        chunks = iter([(0.0, b"OK\nB A 1\nJ"), (1.5, b" L"), (2.01, b" 1 2\n")])

        def recv(_size):
            nonlocal clock
            clock, chunk = next(chunks)
            return chunk

        connection.recv.side_effect = recv
        with mock.patch.object(gamepad, "monotonic", side_effect=lambda: clock):
            self.assertEqual(self.run_mock(connection, "--emit-gamepad"), 1)
        self.assertIn("stopped sending complete", self.stderr.getvalue())
        self.assertNotIn(mock.call.write(codes.EV_ABS, codes.ABS_X, 1), self.device.mock_calls)
        self.assert_neutral_and_closed(codes)

    def test_attach_failure_never_emits_and_closes_socket(self):
        self.fake_device()
        self.open_device.side_effect = self.attach_error("denied")
        self.assertEqual(self.run_mock(fake_connection(b"OK\nB A 1\n"), "--emit-gamepad"), 1)
        self.assertIn("/dev/uinput with your current access", self.stderr.getvalue())
        self.assertEqual(self.device.mock_calls, [])

    def test_output_error_during_active_session_still_closes_device(self):
        codes = self.fake_device()
        self.device.write.side_effect = OSError("device disconnected")
        self.assertEqual(self.run_mock(fake_connection(b"OK\nJ R 1 2\n"), "--emit-gamepad"), 1)
        self.device.write.assert_has_calls([
            mock.call(codes.EV_ABS, codes.ABS_RX, 1), mock.call(codes.EV_KEY, codes.BTN_SOUTH, 0),
        ])
        self.device.close.assert_called_once_with()

    def test_unsupported_hosts_only_preview(self):
        for system in ("Darwin", "Other"):
            with self.subTest(system=system), mock.patch.object(gamepad.platform, "system", return_value=system):
                with mock.patch.object(gamepad.socket, "create_connection") as connect:
                    self.assertEqual(gamepad.main(["--emit-gamepad"]), 1)
                connect.assert_not_called()
                self.assertEqual(self.run_mock(fake_connection(b"OK\nR\n")), 0)
        self.assertIn("Windows or Linux", self.stderr.getvalue())
