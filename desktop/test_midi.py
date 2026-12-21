"""Windows MIDI and CoreMIDI routing and cleanup without a real DAW or output events."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes
from io import StringIO
import unittest
from unittest.mock import Mock, call, patch

from open_controller import ProtocolError, mac_midi, main, midi_note_word, run_session, windows_midi, windows_midi_ports
from open_controller_gui import DesktopSession
from test_open_controller import Connection


class MidiTests(unittest.TestCase):
    def test_physical_rows_and_channel(self):
        self.assertEqual(midi_note_word("KeyQ", True, 48, 1, 100), 0x20903064)
        self.assertEqual(midi_note_word("KeyA", True, 48, 16, 127), 0x209F3A7F)
        self.assertEqual(midi_note_word("KeyZ", False, 48, 1, 100), 0x20804300)
        self.assertEqual(midi_note_word("Space", False, 101, 16, 127), 0x208F7F00)
        self.assertEqual(midi_note_word("KeyQ", True, 0, 1, 1), 0x20900001)

    def test_cli_rejects_out_of_range_midi_before_pairing_or_opening_a_source(self):
        with (
            patch("open_controller.getpass.getpass", side_effect=AssertionError),
            patch("open_controller.mac_midi", side_effect=AssertionError),
        ):
            for mode in ("--emit-midi", "--check-midi"):
                for field, value in (("base", "-1"), ("base", "102"), ("channel", "0"),
                                     ("channel", "17"), ("velocity", "0"), ("velocity", "128")):
                    with self.subTest(mode=mode, field=field, value=value):
                        error = StringIO()
                        with redirect_stderr(error), self.assertRaises(SystemExit) as caught:
                            main([mode, f"--midi-{field}", value])
                        self.assertEqual(caught.exception.code, 2)
                        self.assertIn(f"MIDI {field} must be", error.getvalue())

    def test_tagged_instrument_uses_absolute_pitches_and_releases_on_reset_and_eof(self):
        self.assertEqual(midi_note_word("Piano60", True, 101, 1, 100), 0x20903C64)
        self.assertEqual(midi_note_word("Drum36", False, 48, 2, 100), 0x20812400)
        emit = Mock()
        conn = Connection([b"OK mi", b"di\nD Piano0\nD Piano0\nD Piano127\nP\nR\nD Drum36\n"])
        run_session(conn, "012345", emit, midi=True)
        self.assertEqual(emit.call_args_list, [
            call("Piano0", True), call("Piano127", True), call("Piano127", False),
            call("Piano0", False), call("Drum36", True), call("Drum36", False),
        ])

    def test_keyboard_and_midi_cannot_be_mixed(self):
        for midi, data in [(False, b"OK midi\nD Piano60\n"), (False, b"OK\nD Drum36\n"),
                           (True, b"OK\nD Piano60\n"), (True, b"OK midi\nD KeyA\n")]:
            emit = Mock()
            with self.subTest(data=data), self.assertRaises(ProtocolError):
                run_session(Connection([data]), "012345", emit, midi=midi)
            emit.assert_not_called()

    def test_invalid_note_releases_chord(self):
        for bad in (b"Piano128", b"Drum-1", b"Drum01", b"Piano60 ", b"Piano", b"Drum255"):
            emit = Mock()
            with self.subTest(bad=bad), self.assertRaises(ProtocolError):
                run_session(Connection([b"OK midi\nD Piano60\nD " + bad + b"\n"]), "012345", emit, midi=True)
            self.assertEqual(emit.call_args_list, [call("Piano60", True), call("Piano60", False)])


class WindowsMIDITests(unittest.TestCase):
    def setUp(self):
        self.api = api = Mock()
        self.names = ["Microsoft GS Wavetable Synth", "FL loop"]
        for patcher in (
            patch("open_controller.platform.system", return_value="Windows"),
            patch("open_controller.ctypes.WinDLL", create=True, return_value=api),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

        def caps(index, pointer, size):
            pointer._obj.name = self.names[index]
            return 0

        api.midiOutGetNumDevs.return_value = len(self.names)
        api.midiOutGetDevCapsW.side_effect = caps
        api.midiOutOpen.return_value = api.midiOutShortMsg.return_value = api.midiOutClose.return_value = 0

    def test_live_windows_session_routes_chord_and_drums_to_selected_port(self):
        session = DesktopSession(live=True, manual=True, mode="midi", midi_settings=(101, 3, 90),
                                 midi_port=(1, "FL loop"))
        with patch("open_controller_gui.connect") as connect:
            conn = connect.return_value.__enter__.return_value
            conn.recv.side_effect = [b"OK midi\nD Piano60\nD Piano64\nR\nD Drum36\n", b""]
            session.run("012345")
        handle = self.api.midiOutOpen.call_args.args[0]._obj
        self.assertEqual(self.api.midiOutOpen.call_args.args[1:], (1, 0, 0, 0))
        self.assertEqual(self.api.midiOutShortMsg.call_args_list, [
            call(handle, word) for word in (0x5A3C92, 0x5A4092, 0x4082, 0x3C82, 0x5A2492, 0x2482)
        ])
        self.api.midiOutClose.assert_called_once_with(handle)

    def test_missing_or_reassigned_port_does_not_send(self):
        self.assertEqual(windows_midi_ports(), dict(enumerate(self.names)))
        for port in (None, (1, "Other"), (2, "FL loop")):
            with self.assertRaises(OSError), windows_midi(0, 1, 100, port):
                self.fail("Unexpected output")
        self.api.midiOutOpen.assert_not_called()

    def test_synth_uses_percussion_channel_and_closes_on_send_failure(self):
        self.api.midiOutShortMsg.return_value = 4
        with self.assertRaisesRegex(OSError, "send"), windows_midi(0, 1, 100, (0, self.names[0])) as emit:
            emit("Drum36", True)
        self.assertEqual(self.api.midiOutShortMsg.call_args.args[1], 0x642499)
        self.api.midiOutClose.assert_called_once()

    def test_cli_probe_opens_chosen_port_without_sending(self):
        with redirect_stdout(StringIO()):
            self.assertEqual(main(["--check-midi", "--midi-port", "1"]), 0)
        self.api.midiOutOpen.assert_called_once()
        self.api.midiOutShortMsg.assert_not_called()
        self.api.midiOutClose.assert_called_once()


class CoreMIDITests(unittest.TestCase):
    def setUp(self):
        self.api = api = Mock()
        for patcher in (
            patch("open_controller.platform.system", return_value="Darwin"),
            patch("open_controller.ctypes.CDLL", side_effect=[api.cm, api.cf, api.libc]),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)
        api.cf.CFStringCreateWithCString.return_value = 42
        api.cm.MIDIEventListInit.return_value = 11
        api.libc.mach_absolute_time.return_value = 123
        api.cm.MIDIEndpointDispose.return_value = 0
        api.cm.MIDIClientDispose.return_value = 0
        self.words = []

        def ref(value):
            def output(*args):
                ctypes.cast(args[-1], ctypes.POINTER(ctypes.c_uint32))[0] = value
                return 0
            return output

        def packet(buffer, size, packet_ptr, timestamp, count, data):
            self.assertGreaterEqual(size, 24)
            self.assertEqual((packet_ptr, timestamp, count), (11, 123, 1))
            self.assertEqual(api.cm.MIDIEventListInit.call_args.args[1], 1)  # MIDI 1.0
            self.word = ctypes.cast(data, ctypes.POINTER(ctypes.c_uint32))[0]
            return 11

        def send(endpoint, buffer):
            self.assertEqual(endpoint, 2)
            self.words.append(self.word)
            return 0

        api.cm.MIDIClientCreate.side_effect = ref(1)
        api.cm.MIDISourceCreateWithProtocol.side_effect = ref(2)
        api.cm.MIDIEventListAdd.side_effect = packet
        api.cm.MIDIReceivedEventList.side_effect = send

    def assert_source_closed(self):
        self.assertEqual(self.api.mock_calls[-3:], [
            call.cm.MIDIEndpointDispose(2), call.cm.MIDIClientDispose(1), call.cf.CFRelease(42),
        ])

    def test_eight_quick_stabs_and_chord_with_explicit_release(self):
        taps = b"D Space\nU Space\n" * 4
        connection = Connection([b"OK\n" + taps, taps, b"D KeyQ\nD Space\nU KeyQ\nR\nU Space\n"])
        with mac_midi(101, 16, 127) as emit:
            run_session(connection, "123456", emit)
        self.assertEqual(connection.sent, b"OC1 123456\n")
        self.assertEqual(self.words, [0x209F7F7F, 0x208F7F00] * 8 + [
            0x209F657F, 0x209F7F7F, 0x208F6500, 0x208F7F00,
        ])
        self.assert_source_closed()

    def test_disconnect_releases_held_chord_before_disposing_source(self):
        connection = Connection([b"OK\nD KeyQ\nD KeyA\n"])
        with mac_midi(48, 1, 100) as emit:
            run_session(connection, "123456", emit)
        self.assertEqual(self.words, [0x20903064, 0x20903A64, 0x20803A00, 0x20803000])
        self.assert_source_closed()

    def test_malformed_frame_also_releases_held_chord(self):
        connection = Connection([b"OK\nD KeyQ\nD KeyA\nD KeyQ\ninvalid\n"])
        with self.assertRaises(ProtocolError), mac_midi(48, 1, 100) as emit:
            run_session(connection, "123456", emit)
        self.assertEqual(self.words, [0x20903064, 0x20903A64, 0x20803A00, 0x20803000])
        self.assert_source_closed()

    def check_midi(self):
        output, error = StringIO(), StringIO()
        with (
            patch("open_controller.getpass.getpass", side_effect=AssertionError("check must not ask for a code")),
            patch("open_controller.socket.create_connection", side_effect=AssertionError("check must not open USB")),
            redirect_stdout(output),
            redirect_stderr(error),
        ):
            result = main(["--check-midi"])
        self.api.cm.MIDIEventListInit.assert_not_called()
        self.api.cm.MIDIReceivedEventList.assert_not_called()
        return result, output.getvalue(), error.getvalue()

    def test_check_reports_temporary_source_ready_without_sending_notes(self):
        result, output, error = self.check_midi()
        self.assertEqual(result, 0)
        self.assertIn("CoreMIDI ready", output)
        self.assertIn("No notes sent", output)
        self.assertEqual(error, "")
        self.api.cf.CFStringCreateWithCString.assert_called_once_with(None, b"OpenMobileController MIDI", 0x08000100)
        self.assert_source_closed()

    def test_check_identifies_client_connection_failure_without_claiming_readiness(self):
        self.api.cm.MIDIClientCreate.side_effect = None
        self.api.cm.MIDIClientCreate.return_value = -10833
        result, output, error = self.check_midi()
        self.assertEqual(result, 1)
        self.assertEqual(output, "")
        for text in ("CoreMIDI", "client creation", "-10833", "MIDI service"):
            self.assertIn(text, error)
        self.api.cm.MIDISourceCreateWithProtocol.assert_not_called()
        self.api.cf.CFRelease.assert_called_once_with(42)

    def test_check_identifies_source_initialization_failure_and_cleans_up_client(self):
        self.api.cm.MIDISourceCreateWithProtocol.side_effect = None
        self.api.cm.MIDISourceCreateWithProtocol.return_value = -10844
        result, output, error = self.check_midi()
        self.assertEqual(result, 1)
        self.assertEqual(output, "")
        self.assertIn("initialization (source creation) failed (OSStatus -10844)", error)
        self.api.cm.MIDIEndpointDispose.assert_not_called()
        self.assertEqual(self.api.mock_calls[-2:], [call.cm.MIDIClientDispose(1), call.cf.CFRelease(42)])

    def test_check_does_not_claim_success_if_source_disposal_fails(self):
        self.api.cm.MIDIEndpointDispose.return_value = -10834
        result, output, error = self.check_midi()
        self.assertEqual(result, 1)
        self.assertEqual(output, "")
        self.assertIn("source disposal failed (OSStatus -10834)", error)
        self.assert_source_closed()
