from contextlib import contextmanager
import errno
from threading import Event, Thread
from unittest import TestCase, mock
import socket

import open_controller_gui as gui


class DesktopSessionTests(TestCase):
    def test_manual_route_leaves_existing_proxy_alone(self):
        with mock.patch.object(gui, "find_proxy", side_effect=AssertionError):
            with gui.usb_route(Event(), manual=True) as route:
                self.assertEqual(route, (47823, None))

    def test_spawned_proxy_is_loopback_usb_only_and_owned(self):
        process = mock.Mock()
        with (
            mock.patch.object(gui, "find_proxy", return_value="/custom/iproxy"),
            mock.patch.object(gui, "unused_port", return_value=49161),
            mock.patch.object(gui.platform, "system", return_value="Darwin"),
            mock.patch.object(gui.subprocess, "Popen", return_value=process) as spawn,
            mock.patch.object(gui, "stop_proxy") as stop,
        ):
            with gui.usb_route(Event(), manual=False) as route:
                self.assertEqual(route, (49161, process))
            spawn.assert_called_once()
            self.assertEqual(spawn.call_args.args[0], [
                "/custom/iproxy", "--local", "--source", "127.0.0.1", "49161:47823"
            ])
            stop.assert_called_once_with(process)

    def test_stop_during_proxy_start_does_not_connect(self):
        cancel = Event()
        cancel.set()
        with mock.patch.object(gui.socket, "create_connection", side_effect=AssertionError):
            with self.assertRaises(gui.Cancelled):
                gui.connect(47823, None, cancel)

    def test_proxy_errors_include_setup_hint(self):
        with mock.patch.object(gui.socket, "create_connection", side_effect=ConnectionRefusedError(errno.ECONNREFUSED, "")):
            with self.assertRaisesRegex(OSError, "Could not reach the USB helper"):
                gui.connect(47823, None, Event())

    def test_test_input_never_opens_keyboard(self):
        session = gui.DesktopSession(live=False, manual=True)
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        def protocol(_conn, _token, emit, *, on_paired):
            on_paired()
            emit("KeyD", True)
        with (
            mock.patch.object(gui, "live_keyboard", side_effect=AssertionError),
            mock.patch.object(gui, "connect", return_value=conn),
            mock.patch.object(gui, "run_session", side_effect=protocol),
        ):
            session.run("012345")
        self.assertTrue(session.paired.is_set())
        self.assertEqual(session.last_edge(), ("KeyD", True))

    def test_live_stop_prevents_new_down_and_releases_held_chord(self):
        session = gui.DesktopSession(live=True, manual=True)
        ready = Event()
        shutdown = Event()
        posted = []
        errors = []
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.shutdown.side_effect = lambda _how: shutdown.set()

        @contextmanager
        def keyboard():
            yield lambda key, down: posted.append((key, down))

        def protocol(_conn, _token, emit, *, on_paired):
            on_paired()
            emit("KeyD", True)
            emit("KeyF", True)
            ready.set()
            if not shutdown.wait(2):
                raise TimeoutError("Stop did not close read side")
            emit("KeyJ", True)  # Could already be buffered before Stop.
            emit("KeyJ", False)
            emit("KeyF", False)
            emit("KeyD", False)

        def worker():
            try:
                session.run("012345")
            except Exception as exc:
                errors.append(exc)

        with (
            mock.patch.object(gui, "live_keyboard", keyboard),
            mock.patch.object(gui, "connect", return_value=conn),
            mock.patch.object(gui, "run_session", side_effect=protocol),
        ):
            thread = Thread(target=worker)
            thread.start()
            try:
                self.assertTrue(ready.wait(2))
            finally:
                session.stop()
                thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, [])
        conn.shutdown.assert_called_once_with(socket.SHUT_RDWR)
        self.assertEqual(posted, [("KeyD", True), ("KeyF", True), ("KeyF", False), ("KeyD", False)])
