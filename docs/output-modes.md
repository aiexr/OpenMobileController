# Input modes

A layout says where controls are and how they feel. A binding says what they
send. Keep those separate so a shared layout is useful even when people use
different keys, games, or computers. Layout files describe controls; they don't
run scripts or install drivers.

| Mode | What the phone controls | Status |
| --- | --- | --- |
| Keyboard | Pads and rotary gestures mapped to key presses and releases. Useful for rhythm games, fighters, shortcuts, and accessible layouts. | Android and iOS. Live output on Mac, Windows and Linux. |
| Trackpad | Relative movement, click/drag, and two-finger scrolling. | Optional output on macOS, Windows and Linux. Physical USB testing pending. |
| Tablet | Absolute pointer on the main display or a rectangle within it. [Optional filters](../desktop/README.md#tablet-filters). | Optional output on macOS and Windows. Optional stylus hover on supported Android devices and iPads. No pressure or tilt. |
| [Orbit](../desktop/README.md#orbit) | Circular multitouch surface mapped to a display rectangle. | Experimental Windows touch output. Contact count preview on all desktops. |
| [MIDI](../desktop/README.md#midi-in-fl-studio) | Piano with octave controls and a resizable drum grid. | Live output on macOS and Windows. Physical USB and FL Studio recording still need testing. |
| [Gamepad](gamepad.md) | Buttons, two analog sticks, digital triggers, and a D-pad. | Experimental desktop and CLI previews. Optional virtual gamepad on Windows (vJoy) or Linux (uinput). |
| [Air Bar](gamepad.md#air-bar) | 16 lanes and swipe-based air input. | Keyboard on all desktop systems. Slider I/O on Windows with a compatible reader. |
