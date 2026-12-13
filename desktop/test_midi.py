"""CoreMIDI routing and cleanup without a real DAW or output events."""
from contextlib import redirect_stderr, redirect_stdout
import ctypes
from io import StringIO
import unittest
from unittest.mock import Mock, call, patch

from open_controller import ProtocolError, mac_midi, main, midi_note_word, run_session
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
        self.api.cf.CFStringCreateWithCString.assert_called_once_with(None, b"OpenController MIDI", 0x08000100)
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
