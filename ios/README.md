# iPhone and iPad

[Install with TestFlight](https://testflight.apple.com/join/wZzAumdm) · [Desktop client](../desktop/README.md) · [Build in Xcode](#build)

The iPhone or iPad runs the **server**. Keep the app open, plug in a USB data cable and enter the six-digit code on your computer. If the app says **Paused**, tap it and choose **Connect**.

## Layouts and keys

Tap the layout name to switch. Use the sliders beside it for settings. In TestFlight build 13, settings and **Edit bindings** are in the layout menu.

| Layout | Default keys |
| --- | --- |
| 4K | D F J K |
| 7K | S D F Space J K L |
| Taiko | D and K for the rims, F and J for the head |
| IIDX | S D F Space J K L, Q and E for scratch |
| SDVX | D F J K for BT, C and M for FX, Q E and U O for lasers |
| Air Bar | A S D F G H J K Q W E R T Y U I, Space for air |

- **Remap a key** — Tap **Edit bindings** (or **Edit keys**), tap a control, choose A–Z or Space and save. Picking a key that’s already assigned swaps the two. Each layout saves its own bindings.
- **Slide across pads** — Turn on **Slide** to trigger each pad you cross. With Slide off, a finger holds its first pad until it lifts.
- **Hide the toolbar** — Swipe left on it. Swipe right or tap **Show controls** to bring it back.
- **Tap haptics** — Choose Light, Medium or Firm in the layout settings on supported devices.

## Arcade controls

| Layout | Gesture | Settings |
| --- | --- | --- |
| IIDX | Rotate a finger around the platter. Reverse direction to scratch back. | **Turntable** moves the platter to either side. |
| SDVX | Drag sideways in **Swipe** mode. **Lever** repeats while held off center. | **Laser sensitivity** sets how far to drag. Analog mode also supports **Turn**. |
| Air Bar | Slide across 16 lanes. Swipe up, hold for air and swipe down to land. | [Slider I/O](../docs/gamepad.md#air-bar) works with a compatible Windows reader. |
| Orbit | Tap, hold or slide inside the circle with up to ten fingers. | [Set the playfield on Windows](../desktop/README.md#orbit). Requires a source build. |

For analog lasers or scratch, choose **Output → Controller** and [Gamepad on the computer](../docs/gamepad.md#arcade-layouts). Switch to **Output → Keyboard** to edit key bindings.

## MIDI

Choose **MIDI** on both devices and [connect to FL Studio](../desktop/README.md#midi-in-fl-studio).

- **Piano** starts at middle C (MIDI note 60). **− Oct** and **+ Oct** shift the keyboard by one octave.
- **Drums** starts at 4 × 4. Tap the grid size to set 1–8 rows and columns. Tap **Note 36** to change the first pad’s note.

## Trackpad and Tablet

**Trackpad** uses one finger to move and two to scroll. Tap with one finger for a left click or two for a right click. Hold the left button while moving another finger to drag.

**Gyro Aim** is in Trackpad settings. Choose a sensitivity, then press **Hold to aim** and rotate the phone. Motion sampling stops when you lift your finger.

**Tablet** maps the teal rectangle in **Tablet Area** to the [display area on your computer](../desktop/README.md#trackpad-and-tablet-on-macos-and-windows). A position of 50% centers the rectangle. **Reset** restores the whole surface.

On an iPad with Apple Pencil hover support and iPadOS 16.1 or newer, turn on **Follow Pencil hover** to aim without clicking. Touch down to hold the left mouse button and lift to release. Tablet sends mouse input without pressure or tilt.

## Build

Open `OpenMobileController.xcodeproj` in Xcode, select your signing team and an available bundle identifier, then run on an iPhone or iPad with iOS 16 or later.

[Unsigned build and Swift checks](../docs/development.md#iphone-and-ipad)
