"""Synthetic controller output checks, including real named memory on Windows."""
import mmap
import sys
import unittest
from unittest import mock

import air_bar
import open_controller_gamepad as gamepad
import open_controller_gui as gui
from open_controller import ProtocolError
from test_gamepad import fake_connection


class AirBarTests(unittest.TestCase):
    def test_snapshot_and_reset(self):
        emit = mock.Mock()
        frames = iter([b"P", b"S 80000001 3F", b"R", b"S 12345678 00", None])
        air_bar.read_frames(lambda _: next(frames), emit)
        self.assertEqual(emit.call_args_list, [mock.call(0x80000001, 63), mock.call(0, 0), mock.call(0x12345678, 0)])

    def test_rejects_invalid_frames(self):
        for bad in (b"S 00000000 40", b"S 0000000 01", b"S FFFFFFFF 03 ", b"D KeyA", b"S 80000000 ff"):
            emit = mock.Mock()
            with self.subTest(bad=bad), self.assertRaises(ProtocolError):
                air_bar.read_frames(lambda _: bad, emit)
            emit.assert_not_called()

    def test_only_uses_input_fields_and_cleans_up_on_exception(self):
        data = bytearray(38) + bytearray([155]) * (1024 - 38)
        with mock.patch.object(air_bar.mmap, "mmap") as mapping:
            mapping.return_value.__enter__.return_value = data
            with self.assertRaises(TimeoutError), air_bar.windows_slider() as emit:
                emit(0x80000001, 3)
                self.assertEqual(data[:6], bytes([1, 1, 0, 0, 0, 0]))
                self.assertEqual(data[6:38], bytes([255]) + bytes(30) + bytes([255]))
                raise TimeoutError
        self.assertEqual(data[:38], bytes(38))
        self.assertEqual(set(data[38:]), {155})

    @unittest.skipUnless(sys.platform == "win32", "Win32 named mapping")
    def test_windows_reader_sees_input(self):
        import uuid
        name = "Local\\OpenMobileController-test-" + uuid.uuid4().hex
        with mock.patch.object(air_bar, "BUFFER_NAME", name), mmap.mmap(-1, 1024, tagname=name) as reader:
            reader[40] = 77
            with air_bar.windows_slider() as emit:
                emit(4, 7)
                self.assertEqual(reader[8], 255)
                self.assertEqual(sum(reader[:6]), 3)
            self.assertEqual(reader[:38], bytes(38))
            self.assertEqual(reader[40], 77)

    @mock.patch.object(gui.platform, "system", return_value="Windows")
    def test_requires_pairing_and_opt_in(self, _host):
        with mock.patch.object(air_bar, "windows_slider") as output:
            for live, answer in [(True, b"OK slider\n"), (False, b"OK\nS 00000001 01\n")]:
                session = gui.DesktopSession(live=live, manual=True, mode="slider")
                with mock.patch.object(gui, "connect", return_value=fake_connection(answer)):
                    if live:
                        with self.assertRaises(ProtocolError):
                            session.run("012345")
                    else:
                        session.run("012345")
            output.assert_not_called()
            conn = fake_connection(b"OK\nS 00000001 01\nR\n")
            with mock.patch.object(gui, "connect", return_value=conn):
                gui.DesktopSession(live=True, manual=True, mode="slider").run("012345")
            conn.sendall.assert_called_once_with(b"OCS 012345\n")
            self.assertEqual(output.return_value.__enter__.return_value.call_args_list,
                             [mock.call(1, 1), mock.call(0, 0)])


class ControllerTests(unittest.TestCase):
    def setUp(self):
        api = self.api = mock.Mock()
        api.GetVJDStatus.return_value = 1
        api.GetVJDButtonNumber.return_value = 14

        def axis_limit(value):
            def limit(device, axis, result):
                result._obj.value = value
                return True
            return limit

        api.GetVJDAxisMin.side_effect = axis_limit(1)
        api.GetVJDAxisMax.side_effect = axis_limit(32768)
        patcher = mock.patch.object(gamepad, "_vjoy_api", return_value=api)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_axes_buttons_and_release_on_disconnect(self):
        conn = fake_connection(b"OK\nB A 1\nJ L -32767 32767\nB LT 1\n")
        with mock.patch.object(gui.platform, "system", return_value="Windows"), mock.patch.object(gui, "connect", return_value=conn):
            gui.DesktopSession(live=True, manual=True, mode="gamepad").run("012345")
        self.assertEqual(self.api.SetAxis.call_args_list, [mock.call(1, 1, 0x30), mock.call(32768, 1, 0x31)])
        self.assertEqual(self.api.SetBtn.call_args_list, [mock.call(1, 1, 1), mock.call(1, 1, 7)])
        self.assertEqual(self.api.ResetVJD.call_count, 2)
        self.api.RelinquishVJD.assert_called_once_with(1)

    def test_never_resets_busy_device(self):
        self.api.GetVJDStatus.return_value = 2
        with self.assertRaises(OSError), gamepad.windows_gamepad():
            self.fail("should not acquire")
        self.api.AcquireVJD.assert_not_called()
        self.api.ResetVJD.assert_not_called()

    def test_release_on_axis_error(self):
        self.api.SetAxis.return_value = False
        with self.assertRaises(OSError), gamepad.windows_gamepad() as emit:
            emit(gamepad.Stick("L", 10, 20))
        self.api.RelinquishVJD.assert_called_once_with(1)
        self.assertEqual(self.api.ResetVJD.call_count, 2)
