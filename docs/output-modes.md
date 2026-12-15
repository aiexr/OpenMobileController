# Input modes

A layout says where controls are and how they feel. A binding says what they
send. Keep those separate so a shared layout is useful even when people use
different keys, games, or computers. Layout files describe controls; they don't
run scripts or install drivers.

| Mode | What the phone controls | Status |
| --- | --- | --- |
| Keyboard | Pads and rotary gestures mapped to key presses and releases. Useful for rhythm games, fighters, shortcuts, and accessible layouts. | iPhone prototype. |
| Trackpad | Relative movement, click/drag, and two-finger scrolling. | Optional output on macOS, Windows and Linux. Physical USB testing pending. |
| Tablet | Absolute pointer coordinates on a selected display or area, plus click/drag. | Optional output on macOS and Windows. Pencil hover is opt-in on supported iPads. No pressure or tilt. |
| MIDI | Phone pads send MIDI note on/off to a named virtual input in a DAW. | Mac preview; FL Studio and end-to-end test pending. |
| [Gamepad](gamepad.md) | Buttons, two analog sticks, digital triggers, and a D-pad. | Experimental desktop and CLI previews. Optional virtual gamepad on Linux. |
