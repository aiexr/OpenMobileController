# Input modes

A layout says where controls are and how they feel. A binding says what they
send. Keep those separate so a shared layout is useful even when people use
different keys, games, or computers. Layout files describe controls; they don't
run scripts or install drivers.

| Mode | What the phone controls | Status |
| --- | --- | --- |
| Keyboard | Pads and rotary gestures mapped to key presses and releases. Useful for rhythm games, fighters, shortcuts, and accessible layouts. | iPhone prototype. |
| Trackpad | Relative movement, click/drag, and two-finger scrolling. | Mac preview; physical USB pointer test pending. |
| Tablet | Absolute pointer coordinates on a selected display or area, plus click/drag. | Mac preview. No pressure, tilt, or pen-device emulation promised. |
| MIDI | Phone pads send MIDI note on/off to a named virtual input in a DAW. | Mac preview; FL Studio and end-to-end test pending. |
| Gamepad | Buttons, sticks, triggers, and D-pad reported as a controller device where the host supports it. | Planned. |

Start Windows gamepad testing with an Xbox-compatible device and a game that
actually sees it. An Xbox-style or PlayStation-style phone layout is not the
same as an emulated device. Consider DualShock-style output separately from
the touch layout. The first goal is PC game support, not connecting an iPhone
directly to a console. Do not silently install drivers.

Windows has [XInput and GameInput](https://learn.microsoft.com/en-us/windows/win32/xinput/)
for games to read controllers. The [archived ViGEmBus](https://github.com/nefarius/ViGEmBus)
demonstrates Xbox 360 and DualShock 4 targets, but is not a default dependency.
Any virtual-device backend needs separate platform testing and a supported
installation path.
