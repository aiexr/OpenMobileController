from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

import open_controller_gui as gui
from rhythm_profile import Profile


class ProfileTests(TestCase):
    def test_strict_format(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "4k.json"
            sample = Profile("夜 4K", ("Z", "X", "Space", "M"))
            sample.save(path)
            self.assertEqual(Profile.load(path), sample)
            text = path.read_text(encoding="utf-8")
            for invalid in (
                text.replace('"X"', '"Z"'), text.replace('"Z"', '"Ctrl+A"'),
                text.replace('"X"', '["X"]'), text.replace('"M"', 'null'),
                text.replace('"Space"', '"Space", "D"'), text.replace('夜', '\\n'),
                text.replace("4k-v1", "4k-v2"), '{"live":true,' + text[1:],
                '{"name":"other",' + text[1:], " " * 4097, "[" * 2000,
            ):
                path.write_text(invalid, encoding="utf-8")
                with self.assertRaises(ValueError):
                    Profile.load(path)

    def test_mapping_release_and_non_lane_filter(self):
        phone = mock.MagicMock()
        phone.__enter__.return_value = phone
        phone.recv.side_effect = [b"OK\nD KeyS\nD KeyD\nD KeyF\nU KeyD\n", b""]
        emit = mock.Mock()
        layout = Profile("Chords", ("F", "Space", "K", "L"))
        with (mock.patch.object(gui, "connect", return_value=phone),
              mock.patch.object(gui, "live_keyboard", return_value=nullcontext(emit))):
            gui.DesktopSession(live=True, manual=True, profile=layout).run("012345")
        self.assertEqual(emit.call_args_list, [
            mock.call("KeyF", True), mock.call("Space", True),
            mock.call("KeyF", False), mock.call("Space", False),
        ])
        for mode in ("auto", "tablet", "gamepad", "midi", "trackpad"):
            with self.assertRaises(ValueError):
                gui.DesktopSession(live=False, manual=True, mode=mode, profile=layout)
