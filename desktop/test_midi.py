"""CoreMIDI routing and cleanup without a real DAW or output events."""
import ctypes
import unittest
from unittest.mock import Mock, call, patch

from open_controller import ProtocolError, mac_midi, midi_note_word, run_session
from test_open_controller import Connection


class MidiTests(unittest.TestCase):
    def test_physical_rows_and_channel(self):
        self.assertEqual(midi_note_word("KeyQ", True, 48, 1, 100), 0x20903064)
        self.assertEqual(midi_note_word("KeyA", True, 48, 16, 127), 0x209F3A7F)
        self.assertEqual(midi_note_word("KeyZ", False, 48, 1, 100), 0x20804300)
        self.assertEqual(midi_note_word("Space", False, 101, 16, 127), 0x208F7F00)

    @patch("open_controller.platform.system", return_value="Darwin")
    @patch("open_controller.ctypes.CDLL")
    def test_disconnect_releases_notes_before_disposing_source(self, load, _host):
        api = Mock()
        load.side_effect = [api.cm, api.cf, api.libc]
        api.cf.CFStringCreateWithCString.return_value = 42
        api.cm.MIDIEventListInit.return_value = 11
        api.libc.mach_absolute_time.return_value = 123
        def ref(value):
            def output(*args):
                ctypes.cast(args[-1], ctypes.POINTER(ctypes.c_uint32))[0] = value
                return 0
            return output
        api.cm.MIDIClientCreate.side_effect = ref(1)
        api.cm.MIDISourceCreateWithProtocol.side_effect = ref(2)
        for func in ("MIDIEndpointDispose", "MIDIClientDispose", "MIDIReceivedEventList"):
            getattr(api.cm, func).return_value = 0
        words = []
        def packet(buffer, size, packet_ptr, timestamp, count, data):
            self.assertGreaterEqual(size, 24)
            self.assertEqual((packet_ptr, timestamp, count), (11, 123, 1))
            words.append(ctypes.cast(data, ctypes.POINTER(ctypes.c_uint32))[0])
            return 11
        api.cm.MIDIEventListAdd.side_effect = packet
        connection = Connection([b"OK\nD KeyQ\nD KeyA\nD KeyQ\ninvalid\n"])
        with self.assertRaises(ProtocolError), mac_midi(48, 1, 100) as emit:
            run_session(connection, "123456", emit)
        self.assertEqual(connection.sent, b"OC1 123456\n")
        self.assertEqual(words, [0x20903064, 0x20903A64, 0x20803A00, 0x20803000])
        self.assertEqual(api.mock_calls[-3:], [
            call.cm.MIDIEndpointDispose(2), call.cm.MIDIClientDispose(1), call.cf.CFRelease(42),
        ])
        self.assertEqual(api.cm.MIDIReceivedEventList.call_count, 4)
        api.cf.CFStringCreateWithCString.assert_called_once_with(None, b"OpenController MIDI", 0x08000100)
