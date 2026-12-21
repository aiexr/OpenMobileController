"""Exercise the display transform, Orbit protocol and Win32 frames without posting input."""
import ctypes
from contextlib import nullcontext
import unittest
from unittest.mock import Mock, patch

from display_area import DisplayArea
import orbit
from open_controller import ProtocolError
from open_controller_gui import DesktopSession


class DisplayAreaTests(unittest.TestCase):
    def test_center_offsets_odd_dimensions_and_bounds(self):
        self.assertEqual(DisplayArea.square((1920, 1080)), DisplayArea((1920, 1080), 420, 0, 1080, 1080))
        area = DisplayArea.centered((1920, 1080), 1920, 943, 960, 471.5)
        self.assertEqual(area.pixels(0, 0), (0, 0))
        self.assertEqual(area.pixels(9999, 9999), (1919, 942))
        for args in [(0, 0, 0, 0), (100, 100, 49, 50), (100, 100, 960, 1031),
                     (100, 100, float("nan"), 50), (1921, 1080, 960, 540)]:
            with self.assertRaises(ValueError):
                DisplayArea.centered((1920, 1080), *args)

    def test_full_area_preserves_raw_and_subarea_maps_edges(self):
        self.assertEqual(DisplayArea.full((1920, 1080)).absolute(4001, 7003), (4001, 7003))
        area = DisplayArea((10000, 10000), 200, 500, 1000, 2000)
        self.assertEqual(area.absolute(0, 0), (200, 500))
        self.assertEqual(area.absolute(9999, 9999), (1199, 2499))

    @patch("open_controller_gui.connect")
    def test_tablet_preview_maps_and_other_modes_cannot_inherit_area(self, connect):
        area = DisplayArea((10000, 10000), 200, 500, 1000, 2000)
        session = DesktopSession(mode="tablet", live=False, manual=True, display_area=area)
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = [b"OK\nA 9999 9999\n", b""]
        session.run("012345")
        self.assertEqual(session.last_input_status(), "Position: 1199, 2499")
        with self.assertRaises(ValueError):
            DesktopSession(mode="trackpad", live=False, manual=True, display_area=area)


class OrbitTests(unittest.TestCase):
    def test_snapshots_holds_and_release(self):
        lines = iter([b"T 0 100 500", b"T 2 80 7", b"F", b"P", b"T 2 82 6", b"F", b"R", None])
        events = []
        orbit.read_frames(lambda _: next(lines), events.append)
        start = {0: (100, 500), 2: (80, 7)}
        self.assertEqual(events, [start, start, {2: (82, 6)}, {}])

    def test_never_publish_partial_or_malformed_contacts(self):
        for bad in (b"T 1 7 3", b"P", b"T 10 0 0", b"T 3 -1 0", b"T 2 10000 0", b"M 10 10", None):
            lines = iter([b"T 1 2 3", bad, None])
            receive = Mock()
            with self.assertRaises(ProtocolError):
                orbit.read_frames(lambda _: next(lines), receive)
            receive.assert_not_called()

    def test_win32_layout_and_simultaneous_down_move_up(self):
        if ctypes.sizeof(ctypes.c_void_p) == 8:
            self.assertEqual(ctypes.sizeof(orbit.PointerInfo), 96)
            self.assertEqual(ctypes.sizeof(orbit.TouchInfo), 144)
        frame = orbit.touch_frame({0: (200, 100), 1: (3, 5)}, {1: (9, 11), 3: (44, 33)})
        self.assertEqual([(f.pointer.id, f.pointer.flags, f.pointer.pixel.x, f.pointer.pixel.y)
                          for f in frame], [(1, 0x40000, 200, 100), (2, 0x20006, 9, 11), (4, 0x10006, 44, 33)])

    @patch("open_controller_gui.connect")
    @patch("orbit.platform.system", return_value="Windows")
    def test_pairing_and_failed_drag_cancel_native_contacts(self, _host, connect):
        user = Mock()
        user.GetSystemMetrics.side_effect = lambda axis: (1920, 1080)[axis]
        area = DisplayArea((1920, 1080), 400, 10, 1000, 1000)
        session = DesktopSession(mode="orbit", live=True, manual=True, display_area=area)
        conn = connect.return_value.__enter__.return_value
        conn.recv.side_effect = [b"OK\nT 3 9999 0\nF\n", b"T 2 1", b""]
        with patch("orbit.physical_desktop", return_value=nullcontext(user)), self.assertRaises(ProtocolError):
            session.run("012345")
        conn.sendall.assert_called_once_with(b"OCT 012345\n")
        user.InitializeTouchInjection.assert_called_once_with(10, 3)
        events = [call.args[1][0].pointer for call in user.InjectTouchInput.call_args_list]
        self.assertEqual([(p.id, p.flags, p.pixel.x, p.pixel.y) for p in events],
                         [(4, 0x10006, 1399, 10), (4, 0x48000, 1399, 10)])

    @patch("open_controller_gui.connect")
    @patch("orbit.platform.system", return_value="Windows")
    @patch("orbit.windows_touch")
    def test_rejected_connection_never_opens_output(self, output, _host, connect):
        session = DesktopSession(mode="orbit", live=True, manual=True)
        connect.return_value.__enter__.return_value.recv.return_value = b"NO\n"
        with self.assertRaises(ProtocolError):
            session.run("012345")
        output.assert_not_called()

    @patch("orbit.platform.system", return_value="Darwin")
    def test_no_live_orbit_outside_windows(self, _host):
        with self.assertRaises(ValueError):
            DesktopSession(mode="orbit", live=True, manual=True)
