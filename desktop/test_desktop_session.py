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
        def protocol(_conn, _token, emit, *, on_paired, midi):
            self.assertFalse(midi)
            on_paired()
            emit("KeyD", True)
        with (
            mock.patch.object(gui, "live_keyboard", side_effect=AssertionError),
            mock.patch.object(gui, "connect", return_value=conn),
            mock.patch.object(gui, "run_session", side_effect=protocol),
        ):
            session.run("012345")
        self.assertTrue(session.paired.is_set())
        self.assertEqual(session.last_input_status(), "D pressed")

    def test_follow_phone_pairs_once_and_routes_all_modes_without_live_output(self):
        examples = {
            "midi": (b"D Piano60\n", "MIDI preview: note 60 off"),
            "keyboard": (b"D KeyD\n", "D released"),
            "trackpad": (b"M 3 -4\n", "Move: 3, -4"),
            "tablet": (b"A 7 8\n", "Position: 7, 8"),
            "gamepad": (b"J R 1 2\nR\n", "Gamepad preview: Right stick X 1, Y 2"),
        }
        for mode, (frame, status) in examples.items():
            with self.subTest(mode=mode):
                session = gui.DesktopSession(live=False, manual=True, mode="auto")
                conn = mock.MagicMock()
                conn.__enter__.return_value = conn
                # Split the handshake and put the first real frame in the same
                # packet as its remainder. This must use one buffered reader.
                payload = bytearray(f"K {mode}\n".encode() + frame)
                def next_frame(maximum):
                    chunk = bytes(payload[:maximum])
                    del payload[:maximum]
                    return chunk
                call = 0
                def receive(maximum):
                    nonlocal call
                    call += 1
                    return b"O" if call == 1 else next_frame(maximum)
                conn.recv.side_effect = receive
                with (
                    mock.patch.object(gui, "connect", return_value=conn) as connect,
                    mock.patch.object(gui, "live_keyboard", side_effect=AssertionError),
                    mock.patch.object(gui, "live_pointer_output", side_effect=AssertionError),
                    mock.patch.object(gui, "mac_midi", side_effect=AssertionError),
                    mock.patch.object(gui.gamepad, "linux_gamepad", side_effect=AssertionError),
                ):
                    session.run("012345")
                connect.assert_called_once_with(47823, None, session.cancel)
                conn.sendall.assert_called_once_with(b"OCA 012345\n")
                self.assertTrue(session.paired.is_set())
                self.assertEqual(session.detected_mode, mode)
                self.assertEqual(session.last_input_status(), status)

    def test_follow_phone_fail_closed_for_unknown_or_legacy_ack_and_live_use(self):
        with self.assertRaisesRegex(ValueError, "Choose a specific mode"):
            gui.DesktopSession(live=True, manual=True, mode="auto")
        for response in (b"OK\nD KeyD\n", b"OK unknown\n", b""):
            with self.subTest(response=response):
                session = gui.DesktopSession(live=False, manual=True, mode="auto")
                conn = mock.MagicMock()
                conn.__enter__.return_value = conn
                conn.recv.return_value = response
                with mock.patch.object(gui, "connect", return_value=conn):
                    with self.assertRaises(gui.ProtocolError) as caught:
                        session.run("012345")
                self.assertFalse(session.paired.is_set())
                self.assertIsNone(session.detected_mode)
                self.assertIsNone(session.last_input_status())
                self.assertIn("choose the mode manually", gui.session_status_after(session, caught.exception))

    def test_legacy_hint_only_on_missing_mode_or_disconnect(self):
        for reply in (b"", b"OK\nD KeyD\n", ConnectionResetError(), b"OK fake\n", b"OK track"):
            with self.subTest(reply=reply):
                session = gui.DesktopSession(live=False, manual=True, mode="auto")
                conn = mock.MagicMock()
                conn.__enter__.return_value = conn
                conn.recv.side_effect = [reply, b""]
                with mock.patch.object(gui, "connect", return_value=conn) as connect:
                    with self.assertRaises(gui.ProtocolError) as caught:
                        session.run("012345")
                connect.assert_called_once()
                conn.sendall.assert_called_once_with(b"OCA 012345\n")
                self.assertFalse(session.paired.is_set())
                self.assertIsNone(session.last_input_status())
                hint = gui.session_status_after(session, caught.exception)
                self.assertEqual("Test Keyboard" in hint, reply not in (b"OK fake\n", b"OK track"))
                self.assertNotIn("012345", hint)

    def test_compatibility_test_is_preview_only_and_requires_explicit_keyboard_ack(self):
        for mode, live in (("auto", True), ("keyboard", False), ("trackpad", True)):
            with self.assertRaisesRegex(ValueError, "preview only"):
                gui.DesktopSession(live=live, manual=True, mode=mode, keyboard_test=True)
        for reply in (b"OK keyboard\nD KeyD\n", b"", b"OK\nD KeyD\nU KeyD\n"):
            with self.subTest(reply=reply):
                session = gui.DesktopSession(live=False, manual=True, mode="auto", keyboard_test=True)
                conn = mock.MagicMock()
                conn.__enter__.return_value = conn
                conn.recv.side_effect = [reply, b""]
                with (
                    mock.patch.object(gui, "live_keyboard", side_effect=AssertionError),
                    mock.patch.object(gui, "connect", return_value=conn) as connect,
                ):
                    if reply.startswith(b"OK\n"):
                        session.run("012345")
                        self.assertEqual(session.last_input_status(), "D released")
                        self.assertEqual(session.detected_mode, "keyboard")
                    else:
                        with self.assertRaises(gui.ProtocolError) as caught:
                            session.run("012345")
                        self.assertIn("Keyboard test failed", gui.session_status_after(session, caught.exception))
                        self.assertFalse(session.paired.is_set())
                        self.assertIsNone(session.last_input_status())
                connect.assert_called_once()
                conn.sendall.assert_called_once_with(b"OC1 012345\n")

    def test_follow_phone_cancelled_before_ack_cannot_mark_paired_or_report_input(self):
        session = gui.DesktopSession(live=False, manual=True, mode="auto")
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        def acknowledge_after_stop(_maximum):
            session.stop()
            return b"OK keyboard\nD KeyD\n"
        conn.recv.side_effect = acknowledge_after_stop
        with mock.patch.object(gui, "connect", return_value=conn):
            with self.assertRaises(gui.Cancelled):
                session.run("012345")
        self.assertFalse(session.paired.is_set())
        self.assertIsNone(session.detected_mode)
        self.assertIsNone(session.last_input_status())

    def test_follow_phone_uses_detected_mode_to_reject_the_wrong_pointer_frames(self):
        session = gui.DesktopSession(live=False, manual=True, mode="auto")
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.recv.side_effect = [b"OK tablet\n", b"M 2 3\n", b""]
        with mock.patch.object(gui, "connect", return_value=conn):
            with self.assertRaises(gui.PointerModeMismatch):
                session.run("012345")
        self.assertEqual(session.detected_mode, "tablet")
        self.assertIsNone(session.last_input_status())

    def test_follow_phone_only_discards_a_partial_frame_on_local_stop(self):
        for action in ("local", "remote", "invalid", "cleanup"):
            with self.subTest(action=action):
                session = gui.DesktopSession(live=False, manual=True, mode="auto")
                conn = mock.MagicMock()
                conn.__enter__.return_value = conn
                chunks = iter((b"OK trackpad\n", b"M 1 2\nM 4"))

                def recv(_maximum):
                    chunk = next(chunks, None)
                    if chunk is not None:
                        return chunk
                    self.assertEqual(session.last_input_status(), "Move: 1, 2")
                    if action != "remote":
                        session.stop()
                    # A complete invalid frame racing Stop must still fail.
                    return b" ?\n" if action == "invalid" else b""

                conn.recv.side_effect = recv
                if action == "cleanup":
                    conn.__exit__.side_effect = OSError("USB cleanup failed")
                with mock.patch.object(gui, "connect", return_value=conn):
                    if action == "local":
                        session.run("012345")
                        conn.shutdown.assert_called_once_with(socket.SHUT_RDWR)
                        self.assertEqual(gui.session_status_after(session, None), "Disconnected.")
                    else:
                        expected = {
                            "remote": "Connection closed mid-line",
                            "invalid": "Invalid pointer frame",
                            "cleanup": "USB cleanup failed",
                        }[action]
                        error = OSError if action == "cleanup" else gui.ProtocolError
                        with self.assertRaisesRegex(error, expected) as caught:
                            session.run("012345")
                        self.assertIn(expected, gui.session_status_after(session, caught.exception))
                self.assertEqual(session.last_input_status(), "Move: 1, 2")

    def test_midi_preview_does_not_open_source_and_uses_selected_base(self):
        session = gui.DesktopSession(live=False, manual=True, mode="midi", midi_settings=(43, 5, 70))
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.recv.side_effect = [b"OK\nD Space\n", b""]
        with (
            mock.patch.object(gui, "mac_midi", side_effect=AssertionError("preview must not open CoreMIDI")),
            mock.patch.object(gui, "connect", return_value=conn),
        ):
            session.run("012345")
        conn.sendall.assert_called_once_with(b"OC1 012345\n")
        self.assertEqual(session.last_input_status(), "MIDI preview: note 69 off")

    def test_live_midi_uses_selected_settings_and_releases_on_disconnect(self):
        session = gui.DesktopSession(live=True, manual=True, mode="midi", midi_settings=(101, 16, 1))
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.recv.side_effect = [b"OK\nD Space\n", b""]
        source = mock.MagicMock()
        emit = source.__enter__.return_value
        with (
            mock.patch.object(gui.platform, "system", return_value="Darwin"),
            mock.patch.object(gui, "mac_midi", return_value=source) as midi,
            mock.patch.object(gui, "connect", return_value=conn),
        ):
            session.run("012345")
        midi.assert_called_once_with(101, 16, 1)
        self.assertEqual(emit.call_args_list, [mock.call("Space", True), mock.call("Space", False)])
        self.assertEqual(session.last_input_status(), "Live MIDI: note 127 off")

    def test_midi_settings_are_validated_even_in_preview(self):
        with self.assertRaisesRegex(ValueError, "base must be 0–101"):
            gui.DesktopSession(live=False, manual=True, mode="midi", midi_settings=(102, 1, 100))

    def test_live_midi_initialization_failure_is_not_a_pairing_or_permission_error(self):
        session = gui.DesktopSession(live=True, manual=True, mode="midi")
        error = gui.CoreMIDIError("CoreMIDI initialization (client creation) failed (OSStatus -10833).")
        with (
            mock.patch.object(gui.platform, "system", return_value="Darwin"),
            mock.patch.object(gui, "mac_midi", side_effect=error),
            mock.patch.object(gui, "connect", side_effect=AssertionError("should not connect after MIDI failure")),
        ):
            with self.assertRaises(gui.CoreMIDIError) as caught:
                session.run("012345")
        message = gui.session_status_after(session, caught.exception)
        for text in ("CoreMIDI", "-10833", "Preview MIDI"):
            self.assertIn(text, message)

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

        def protocol(_conn, _token, emit, *, on_paired, midi):
            self.assertFalse(midi)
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

    def test_phone_rejection_suggests_matching_mode_and_code(self):
        session = gui.DesktopSession(live=False, manual=True, mode="trackpad")
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.recv.return_value = b""  # Proxy accepts TCP but phone rejects before OK.
        with mock.patch.object(gui, "connect", return_value=conn):
            with self.assertRaises(gui.ProtocolError) as caught:
                session.run("012345")
        conn.sendall.assert_called_once_with(b"OC2 012345\n")
        self.assertTrue(session.usb_connected.is_set())
        self.assertFalse(session.paired.is_set())
        message = gui.session_status_after(session, caught.exception)
        self.assertIn("select Trackpad", message)
        self.assertIn("Trackpad and Tablet must match", message)
        self.assertIn("six-digit code", message)

    def test_tablet_rejection_explains_mode_mismatch(self):
        session = gui.DesktopSession(live=False, manual=True, mode="tablet")
        session.usb_connected.set()
        message = gui.session_status_after(session, gui.ProtocolError("Pairing rejected"))
        self.assertIn("select Tablet", message)
        self.assertIn("Trackpad and Tablet must match", message)

    def test_unreachable_manual_usb_helper_is_not_a_pairing_failure(self):
        session = gui.DesktopSession(live=False, manual=True)
        with mock.patch.object(gui.socket, "create_connection", side_effect=ConnectionRefusedError):
            with self.assertRaises(OSError) as caught:
                session.run("012345")
        message = gui.session_status_after(session, caught.exception)
        self.assertIn("Could not reach the USB helper on port 47823", message)
        self.assertNotIn("six-digit code", message)

    def test_usb_helper_response_does_not_confirm_phone_pairing(self):
        for desktop_mode, phone_mode in (
            ("keyboard", "a button layout"), ("midi", "MIDI or a button layout"), ("gamepad", "Gamepad"),
        ):
            with self.subTest(mode=desktop_mode):
                session = gui.DesktopSession(live=False, manual=True, mode=desktop_mode)
                session.usb_connected.set()
                message = gui.session_status_after(session, ConnectionResetError())
                self.assertIn("USB helper answered", message)
                self.assertIn("device didn't pair", message)
                self.assertIn(f"select {phone_mode}", message)
                self.assertIn("re-enter the six-digit code", message)
                self.assertNotIn("Trackpad", message)

    def test_paired_pointer_mode_mismatch_guides_reconnect(self):
        session = gui.DesktopSession(live=False, manual=True, mode="tablet")
        session.paired.set()
        message = gui.session_status_after(session, gui.PointerModeMismatch("Pointer modes do not match."))
        for text in ("computer", "device", "Trackpad", "Tablet", "reconnect"):
            self.assertIn(text, message)

    def test_successful_pair_closes_and_surfaces_disconnect(self):
        session = gui.DesktopSession(live=False, manual=True)
        conn = mock.MagicMock()
        conn.__enter__.return_value = conn
        conn.recv.side_effect = [b"OK\nD KeyA\n", b""]
        with mock.patch.object(gui, "connect", return_value=conn):
            session.run("012345")
        conn.sendall.assert_called_once_with(b"OC1 012345\n")
        self.assertTrue(session.paired.is_set())
        self.assertEqual(session.last_input_status(), "A released")
        self.assertIn("Device disconnected", gui.session_status_after(session, None))
        self.assertIn("stopped responding", gui.session_status_after(session, TimeoutError()))

    def test_access_block_points_to_test_input(self):
        session = gui.DesktopSession(live=True, manual=False)
        hint = gui.session_status_after(session, gui.InputAccessError())
        self.assertIn("Accessibility", hint)
        self.assertIn("Test Input", hint)
        session.stop()
        self.assertEqual(gui.session_status_after(session, gui.InputAccessError()), "Disconnected.")

    def test_permission_request_only_opens_settings_when_denied(self):
        with (
            mock.patch.object(gui.sys, "executable", "/usr/local/bin/python3"),
            mock.patch.object(gui, "request_mac_keyboard_access", return_value=False) as request,
            mock.patch.object(gui.subprocess, "Popen") as open_settings,
        ):
            message = gui.request_input_control()
        request.assert_called_once_with()
        open_settings.assert_called_once_with([
            "/usr/bin/open", "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility"
        ])
        self.assertIn("OpenMobileController", message)
        self.assertIn("Python launcher", message)
        self.assertIn("Test Input", message)
        for name in ("Python", "OpenMobileController"):
            bundle = f"/Applications/{name}.app"
            with (
                self.subTest(name=name),
                mock.patch.object(gui.sys, "executable", f"{bundle}/Contents/MacOS/{name}"),
                mock.patch.object(gui, "request_mac_keyboard_access", return_value=False),
                mock.patch.object(gui.subprocess, "Popen"),
            ):
                hint = gui.request_input_control()
                self.assertIn(f"enable {name}.", hint)
                self.assertIn("click +", hint)
                self.assertIn(bundle + "\n", hint)
                self.assertIn("Test Input", hint)
        with (
            mock.patch.object(gui, "request_mac_keyboard_access", return_value=True),
            mock.patch.object(gui.subprocess, "Popen") as open_settings,
        ):
            self.assertIn("allowed", gui.request_input_control())
        open_settings.assert_not_called()

    def test_missing_helper_directions_do_not_require_gui(self):
        self.assertIn("brew install libusbmuxd", gui.usb_setup_hint("Darwin"))
        self.assertIn("port 47823", gui.usb_setup_hint("Windows"))
