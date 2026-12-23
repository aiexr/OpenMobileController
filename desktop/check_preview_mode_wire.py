"""Read the Swift preview-fixture output; no live USB or system outputs."""
from __future__ import annotations

import json
import sys
from unittest import mock

import open_controller_gui as gui
from open_controller import MIDI_PAD_OFFSETS


def check(scenarios: list[dict[str, str]]) -> None:
    expected = {
        "keyboard": "D released",
        "slider": "Air Bar: 2 cells, air 3/6",
        "midi": "MIDI preview: note 36 off",
        "legacy_midi": f"MIDI preview: note {43 + MIDI_PAD_OFFSETS['KeyD']} off",
        "trackpad": "Scroll: 2, -4",
        "tablet": "Position: 0, 9999",
        "orbit": "Orbit: 0 active",
        "gamepad": "Gamepad preview: Right stick X -32767, Y 4",
    }
    wanted = {("auto", mode) for mode in expected if mode != "legacy_midi"} | {
        (mode, None) for mode in expected
    }
    assert len(scenarios) == len(wanted)
    assert wanted == {(case["mode"], case.get("detected")) for case in scenarios}
    for case in scenarios:
        mode = case["mode"]
        detected = case.get("detected")
        session = gui.DesktopSession(live=False, manual=True, mode=mode.removeprefix("legacy_"), midi_settings=(43, 5, 70))
        connection = mock.MagicMock()
        connection.__enter__.return_value = connection

        # Deliberately fragment every read, including the handshake, without
        # using sockets. Respect the bounded recv size chosen by each parser.
        pending = bytearray(case["frames"].encode("ascii"))

        def recv(limit: int) -> bytes:
            size = min(limit, 3)
            part = bytes(pending[:size])
            del pending[:size]
            return part

        connection.recv.side_effect = recv
        forbidden = AssertionError("Test Input enabled real device output")
        with (
            mock.patch.object(gui, "connect", return_value=connection),
            mock.patch.object(gui, "live_keyboard", side_effect=forbidden),
            mock.patch.object(gui, "live_pointer_output", side_effect=forbidden),
            mock.patch.object(gui.orbit, "windows_touch", side_effect=forbidden),
            mock.patch.object(gui.air_bar, "windows_slider", side_effect=forbidden),
            mock.patch.object(gui, "windows_midi", side_effect=forbidden),
            mock.patch.object(gui, "mac_midi", side_effect=forbidden),
            mock.patch.object(gui.gamepad, "linux_gamepad", side_effect=forbidden),
        ):
            session.run("012345")
        connection.sendall.assert_called_once_with(case["hello"].encode("ascii"))
        assert session.paired.is_set(), mode
        assert session.detected_mode == detected, (mode, session.detected_mode)
        assert session.last_input_status() == expected[detected or mode], (mode, session.last_input_status())
        assert not pending, mode
        print(f"PASS {mode}" if not detected else f"PASS Follow device → {detected}")


if __name__ == "__main__":
    check(json.load(sys.stdin))
