from __future__ import annotations

import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

from open_controller import Frames, Keys, ProtocolError, linux_keyboard, main, run_session


class Connection:
    def __init__(self, chunks):
        self.chunks = iter(chunks)
        self.sent = b""

    def settimeout(self, timeout):
        assert timeout > 0

    def sendall(self, request):
        self.sent += request

    def recv(self, _limit):
        data = next(self.chunks, b"")
        if isinstance(data, BaseException):
            raise data
        return data


class SessionTests(unittest.TestCase):
    def exercise(self, chunks, error=None):
        socket = Connection(chunks)
        events = []
        if error:
            with self.assertRaises(error):
                run_session(socket, "024681", lambda *args: events.append(args))
        else:
            run_session(socket, "024681", lambda *args: events.append(args))
        self.assertEqual(socket.sent, b"OC1 024681\n")
        return events

    def test_fragmented_chord_repeat_and_heartbeat(self):
        events = self.exercise([
            b"O", b"K\nD KeyD\nD Key", b"F\nP\nD KeyF\nU KeyD\nD KeyD\nU Key",
            b"D\nU KeyF\nD Space\nU Space\n",
        ])
        self.assertEqual(events, [
            ("KeyD", True), ("KeyF", True), ("KeyD", False), ("KeyD", True),
            ("KeyD", False), ("KeyF", False), ("Space", True), ("Space", False),
        ])

    def test_disconnect_releases_held_keys_in_reverse_order(self):
        self.assertEqual(self.exercise([b"OK\nD KeyD\nD KeyF\n"]), [
            ("KeyD", True), ("KeyF", True), ("KeyF", False), ("KeyD", False),
        ])

    def test_explicit_release_does_not_reissue_releases_on_eof(self):
        self.assertEqual(self.exercise([b"OK\nD KeyD\nR\nU KeyD\nP\n"]), [
            ("KeyD", True), ("KeyD", False),
        ])

    def test_missing_ack_emits_no_keys(self):
        self.assertEqual(self.exercise([b"D KeyD\n"], ProtocolError), [])
        self.assertEqual(self.exercise([b"NO\nD KeyD\n"], ProtocolError), [])
        self.assertEqual(self.exercise([], ProtocolError), [])

    def test_bad_token_not_sent(self):
        conn = Connection([b"OK\n"])
        emit = Mock()
        with self.assertRaises(ValueError):
            run_session(conn, "12\n34", emit)
        self.assertEqual(conn.sent, b"")
        emit.assert_not_called()

    def test_invalid_frames_release_all_and_disconnect(self):
        for bad in (b"D KeyLEFT\n", b"D KeyD KeyF\n", b"D Keya\n", b"D \xff\n", b"\n", b"A" * 25 + b"\n"):
            with self.subTest(bad=bad):
                self.assertEqual(self.exercise([b"OK\nD KeyD\n" + bad], ProtocolError), [
                    ("KeyD", True), ("KeyD", False),
                ])

    def test_timeout_interrupt_and_truncated_frames_release_all(self):
        for bad, error in ((TimeoutError(), TimeoutError), (KeyboardInterrupt(), KeyboardInterrupt), (b"D Ke", ProtocolError)):
            with self.subTest(error=error):
                self.assertEqual(self.exercise([b"OK\nD KeyD\n", bad], error), [
                    ("KeyD", True), ("KeyD", False),
                ])

    def test_release_attempts_remaining_keys_if_one_fails(self):
        calls = []

        def emit(key, down):
            calls.append((key, down))
            if not down and key == "KeyF":
                raise RuntimeError("failed")
        keys = Keys(emit)
        keys.down("KeyD")
        keys.down("KeyF")
        with self.assertRaises(RuntimeError):
            keys.release()
        self.assertEqual(calls[-2:], [("KeyF", False), ("KeyD", False)])

    def test_rejects_overlong_fragment_without_waiting_for_newline(self):
        frames = Frames(Connection([b"X" * 25, AssertionError("unexpected read")]))
        with self.assertRaises(ProtocolError):
            frames.read(1)


class CliTests(unittest.TestCase):
    @patch("open_controller.dry_run")
    @patch("open_controller.mac_keyboard")
    @patch("open_controller.windows_keyboard")
    @patch("open_controller.getpass.getpass", return_value="123456")
    @patch("open_controller.socket.create_connection")
    def test_default_remains_loopback_dry_run(self, connect, code, win, mac, dry_run):
        fake_socket = connect.return_value.__enter__.return_value
        fake_socket.recv.side_effect = (b"OK\nD KeyA\n", b"")
        self.assertEqual(main([]), 0)
        self.assertEqual(connect.call_args.args[0], ("127.0.0.1", 47823))
        fake_socket.sendall.assert_called_once_with(b"OC1 123456\n")
        self.assertEqual([call.args for call in dry_run.call_args_list], [("KeyA", True), ("KeyA", False)])
        win.assert_not_called()
        mac.assert_not_called()


class LinuxTests(unittest.TestCase):
    def fake_evdev(self, *, fails=False):
        e = SimpleNamespace(EV_KEY=1, KEY_SPACE=57, **{
            f"KEY_{letter}": i for i, letter in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ", 10)
        })
        uinput_error = type("UInputError", (Exception,), {})
        factory = Mock(side_effect=PermissionError("denied") if fails else None)
        return {"evdev": SimpleNamespace(ecodes=e), "evdev.uinput": SimpleNamespace(
            UInput=factory, UInputError=uinput_error,
        )}, factory

    def test_malformed_frame_releases_key_then_destroys_device(self):
        modules, factory = self.fake_evdev()
        with patch.dict(sys.modules, modules):
            with self.assertRaises(ProtocolError), linux_keyboard() as emit:
                run_session(Connection([b"OK\nD KeyA\nX bogus\n"]), "123456", emit)
        self.assertEqual(factory.call_args, call({1: list(range(10, 36)) + [57]}, name="OpenMobileController"))
        self.assertEqual(factory.return_value.mock_calls, [
            call.write(1, 10, 1), call.syn(), call.write(1, 10, 0), call.syn(), call.close(),
        ])

    def test_uinput_permission_error_is_reported(self):
        modules, _ = self.fake_evdev(fails=True)
        with patch.dict(sys.modules, modules), self.assertRaisesRegex(OSError, "/dev/uinput"):
            with linux_keyboard():
                self.fail("No input may be emitted when initialization fails.")

    def test_missing_dependency_message(self):
        with patch.dict(sys.modules, {"evdev": None}), self.assertRaisesRegex(OSError, "optional Python evdev"):
            with linux_keyboard():
                self.fail("No adapter may be started without evdev.")


if __name__ == "__main__":
    unittest.main()
