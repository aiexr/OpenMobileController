# iOS controller

OpenMobileController sends button presses from an iPhone or iPad to the desktop companion. Choose a keyboard layout, Trackpad, Tablet, Gamepad or MIDI from the layout menu. The keyboard layouts start with these keys.

| Layout | Keys |
| --- | --- |
| 4K | D F J K |
| 7K | S D F Space J K L |
| Taiko | Head: F (left), J (right). Rim: D (left), K (right). |
| IIDX | Seven staggered keys: S D F Space J K L. Scratch: Q/E. |
| SDVX | BT: D F J K. FX: C/M. Left laser: Q/E. Right laser: U/O. |
| Air Bar | A S D F G H J K Q W E R T Y U I, with Space for air. |

Tap **Edit bindings** in the top bar (**Edit keys** on smaller screens). Tap a control, choose A–Z or Space, and tap **Save**. Picking an assigned key swaps the two controls. **Restore defaults** applies to this layout when you save. If you use the desktop 4K profile editor, choose **Use phone keys** first. For IIDX, SDVX and Air Bar, tap the sliders beside the layout name and choose **Output → Keyboard** to make the button appear.

**Air Bar** always follows your finger across the 16 lanes. Swipe up to leave the ground. Hold to sustain air, lower your finger to land, or lift to release. Other fingers can keep playing the slider. [Slider I/O](../docs/gamepad.md#air-bar) sends both rows and six levels of air to compatible Windows software.

On the other keyboard layouts, fingers stay assigned to the pad where they landed unless you turn on sliding. Taiko uses a bottom-centered half drum: hit the red head or blue rim on either side. The area outside the drum does not send input. Multiple pads can be held together. **Slide: Off** keeps each finger on its first pad until lift. Turn **Slide: On** to hit every pad the finger crosses in order. The app remembers the setting separately for each layout.

## Build

Open `OpenMobileController.xcodeproj` in Xcode. The project targets iOS 16+. To install on a device, choose your own development signing team and an available bundle identifier. To compile without signing, run from this directory:

```sh
out="$(mktemp -d)"
xcodebuild -project OpenMobileController.xcodeproj -scheme OpenMobileController \
  -destination 'generic/platform=iOS' -configuration Debug -jobs 1 \
  -derivedDataPath "$out/dd" CODE_SIGNING_ALLOWED=NO \
  ALWAYS_SEARCH_USER_PATHS=NO build
```

## MIDI

Choose **MIDI** in the layout menu, then [connect the desktop app](../desktop/README.md#midi-in-fl-studio). You can switch instruments while playing.

- **Piano** starts at middle C (C5 in FL Studio, MIDI note 60). Play chords or slide between keys. Tap **− Oct** or **+ Oct** to move a full octave at a time.
- **Drums** starts at 4 × 4. Tap the grid size to set **Rows** and **Columns** independently from 1 to 8. **Note 36** changes the first pad’s pitch. The app remembers your grid and starting note.

Changing instruments, octaves or drum settings releases any notes you’re holding.

## Top bar

Tap the current layout name to switch layouts. The checkmark shows what you’re playing. Tap the sliders beside the name for output, haptics and other settings for that layout. In TestFlight build 13, those settings are still in the layout menu.

Tap the left arrow or swipe the top bar left to hide it. Tap **Show controls** or swipe it right to bring the bar back. Tap the USB status to open connection options, or tap the pairing code to copy it directly, even while disconnected.

## Connect

1. Connect the unlocked device by USB and trust the computer if prompted.
2. Keep the app in the foreground. If the status is **Paused** or **USB Error**, open the connection menu and choose **Connect** or **Retry** to listen on device loopback port `47823`.
3. While **Waiting**, choose **Connect Desktop…** for setup instructions for the current layout. In the [desktop app](../desktop/README.md#desktop-app), enter the six-digit code shown on the phone. If both builds support **Follow iPhone**, click **Test Input** to preview the current mode. After switching modes on the phone, click **Test Input** again to reuse the code.
4. For live output or older builds, select the matching desktop mode explicitly. The code changes when the app session restarts. Input is sent only once the status shows **Connected**.

[Gamepad](../docs/gamepad.md) supports preview on Mac, Windows, and Linux. For live output choose **Enable Gamepad** on Windows with vJoy or on Linux with access to `/dev/uinput`.

Choose **Disconnect** to release held input and stop listening. The listener stays paused when you leave and return to the app; choose **Connect** to listen again. Changing layouts does not pause listening, but switching desktop modes requires pairing the desktop again.

This is not USB keyboard emulation: a desktop process must forward the connection and translate presses into OS input events. There is no LAN, Bluetooth, background play, or custom layout import in this build. USB forwarding and touch latency must still be verified on physical devices.

To run the Taiko geometry checks on a Mac, from this directory:

```sh
out="$(mktemp -d)"
swiftc Sources/TaikoGeometry.swift Tests/TaikoGeometryTests.swift -o "$out/taiko-tests"
"$out/taiko-tests"
swiftc Sources/TaikoGeometry.swift Sources/RhythmBindings.swift Sources/AirBar.swift Tests/RhythmTests.swift -o "$out/rhythm-tests"
"$out/rhythm-tests"
```

## Arcade controls

For IIDX, use a circular finger motion on the platter and reverse direction to scratch back. In Keyboard mode, detents send Q or E by default. Fast bursts may exceed the keyboard pulse rate; a short queue favors fresh input and drops the previous direction when you reverse. Bind both directions in your game or emulator. To swap its side without changing the key map, tap the sliders beside **IIDX** and choose **Turntable: Move Right** or **Turntable: Move Left**.

For SDVX, tap the sliders and choose **Laser mode**. **Swipe** sends relative pulses as you drag horizontally. **Lever** sends repeated pulses while held off center and springs back to center on release. Returning to neutral, reversing direction, or lifting releases the previous direction immediately. **Laser sensitivity** is also saved. The left and right controls work independently of each other and the note pads. These are the keyboard options.

To send analog input instead, choose **Output → Controller** in IIDX or SDVX and connect in [Gamepad](../docs/gamepad.md#arcade-layouts) mode. For SDVX choose **Turn** for circular movement or **Swipe** for horizontal control. Compatibility and timing vary by game and host; rotary timing has not been measured on hardware.

## Trackpad and Tablet

In Trackpad mode, tap with one finger for a left click or two for a right click. Move with one finger and scroll with two. Hold the left-click button with one finger and move on the pad with another to drag.

In Tablet mode, open **Tablet Area** to adjust the teal area that maps to your computer’s main display. Touch inside it to press and drag, then lift to release. The position sliders move the area through the space left over in each direction. At 50% it’s centered. Full width or height disables the corresponding position slider. Changes save immediately. **Reset** restores the full canvas and **Done** closes the editor.

To move the cursor without pressing, choose **Tablet** and tap the sliders beside it. Turn on **Follow Pencil hover**. Hover over the teal area to aim, then touch down to drag. This setting is off by default and requires an iPad and Apple Pencil that support hover on iPadOS 16.1 or later. It doesn’t change how finger input works.

Tablet sends no pressure data or native gestures such as pinch-to-zoom and Spaces swipes.

Pair the desktop with the matching pointer mode (`--pointer trackpad|tablet` previews events, and `--emit-pointer trackpad|tablet` enables cursor output on macOS and Windows, or Trackpad only on Linux). These sessions use OC2; keyboard layouts keep using OC1. Switching between keyboard and pointer modes or between Trackpad and Tablet releases input and closes the current session, so reconnect the desktop with the matching mode. Physical USB and desktop pointer behavior are not covered by the geometry tests.

## Orbit

Choose **Orbit** for a circular multitouch surface. Tap, hold or slide anywhere
inside the circle. To line it up with your game, set [Display Area on Windows](../desktop/README.md#orbit).
Each finger keeps its own position until you lift it.

To verify pointer frame limits, relative/scroll transitions and absolute mapping on a Mac:

```sh
out="$(mktemp -d)"
swiftc Sources/PointerGeometry.swift Tests/PointerGeometryTests.swift -o "$out/pointer-tests"
"$out/pointer-tests"
```

## Tap haptics

Tap the sliders and choose **Tap haptics**. Turn on **Enabled** and choose Light, Medium, or Firm. Each layout remembers its own settings, and haptics are off by default. Feedback is for deliberate presses, including a Trackpad click or a Tablet pen-down, not every movement, held repeat, or slide crossing. iOS controls whether the device can play the feedback.

### Gyro Aim (Trackpad)

In Trackpad mode tap the sliders, choose **Gyro Aim**, enable it, and choose Low, Normal, or High sensitivity. It is off by default. Pair with the desktop, then hold **Hold to aim** and rotate the phone in landscape. Lift to stop. Touch, scroll, and drag continue to work. Device motion is only sampled while you hold the button in a connected foreground session. The desktop receives the usual relative pointer moves, not raw motion data. Physical direction and feel are not covered by the deterministic tests.

## Check matching desktop and iOS pairing without devices

From the repository root on a Mac with Swift and Python 3.10 or newer as `python3`:

```sh
./ios/Tests/check-preview-mode-wire.sh
out="$(mktemp -d)"
swiftc ios/Sources/MIDIGeometry.swift ios/Tests/MIDIGeometryTests.swift -o "$out/midi-tests"
"$out/midi-tests"
```

The check pairs the Swift phone modes with the Python desktop's preview
readers, including fragmented frames, wrong or partial codes, and legacy
explicit mode compatibility. It cannot confirm physical USB or driver output.
