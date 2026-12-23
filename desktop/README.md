# Desktop client

[Download for Mac, Windows and Linux](https://github.com/aiexr/OpenMobileController/releases/download/desktop-v0.2.0/OpenMobileController-Desktop.zip) · [iPhone and iPad](../ios/README.md) · [Android](../android/README.md)

<img src="../docs/media/desktop-macos.png" width="448" alt="Pairing code field and Follow device output on Mac">

## Desktop app

The client connects to the server on your phone or tablet over USB. The portable download needs **Python 3.10+ with Tk**. For iPhone and iPad, it also needs `iproxy`. For Android, use [ADB instead](../android/README.md#install-and-connect).

| Computer | iPhone and iPad USB helper | Run from the unzipped folder |
| --- | --- | --- |
| Mac | `brew install libusbmuxd` | `python3 open-mobile-controller-monitor.pyz` |
| Windows | Put `iproxy.exe` on your PATH | `py -3 open-mobile-controller-monitor.pyz` |
| Ubuntu | `sudo apt install python3-tk libusbmuxd-tools` | `python3 open-mobile-controller-monitor.pyz` |

**Running from source?** From the repository root, run `python3 desktop/open_controller_gui.py` or `py -3 desktop/open_controller_gui.py` on Windows.

## Connect

1. Open the mobile app and connect the unlocked device with a USB data cable.
2. Enter its six-digit code in **Pairing code**.
3. Choose the **Output** you need and click **Enable** for that mode. Click **Stop** to release held controls.

| Output | Mobile layout | Live input |
| --- | --- | --- |
| Keyboard | 4K, 7K, Taiko, IIDX, SDVX, Air Bar | Mac, Windows, Linux |
| Trackpad | Trackpad | Mac, Windows, Linux |
| Tablet | Tablet | Mac, Windows |
| MIDI | Piano, Drums | Mac, Windows |
| [Gamepad](../docs/gamepad.md) | Gamepad, analog IIDX or SDVX | Windows with vJoy, Linux with uinput |
| [Air Bar](../docs/gamepad.md#air-bar) | Air Bar in Slider I/O mode | Windows with a compatible reader |
| [Orbit](#orbit) | Orbit | Windows, experimental |

**Follow device** previews the current layout. **Test Input** shows what the client receives without controlling other apps. After a layout change, click it again. If the client can’t detect an older build, select the output manually.

Leave **Options → Use existing USB helper** off unless you’ve already forwarded port 47823. The client starts `iproxy` for Apple devices. The pairing code stays in memory while the window is open.

## Input permissions

- **Mac** — For Keyboard, Trackpad or Tablet, click **Allow Input Control…**. Under **Privacy & Security → Accessibility**, enable the app named in the message. If it’s missing, click **+**, press **Shift–Command–G** and enter the app path. Restart the client if needed. Allowing **Python** also grants access to other scripts launched through it.
- **Windows** — Run the game and client as normal users. Some games ignore software input.
- **Linux** — Live keyboard, mouse and gamepad output need `evdev` and write access to `/dev/uinput`.

## 4K bindings

The mobile app saves each layout’s keys. For a separate desktop profile, choose **Keyboard → 4K bindings…**, name the profile and assign four different keys. **Save as…** writes a JSON file. On another computer, use **Load… → Apply**.

A desktop profile translates D, F, J and K and ignores other keys. Keep the phone on the default 4K bindings while using it. Click **Use phone keys** to clear the override.

## Trackpad and Tablet on macOS and Windows

**Trackpad** moves the cursor relative to your finger. **Tablet** maps each point on the touch surface to a fixed point on the main display. Both send mouse input. Tablet doesn’t send pen pressure.

- **Tablet Area** on the iPad sets where the Pencil works.
- **Display Area** on the computer sets where the cursor can go. Drag to draw a rectangle, Shift-drag to move it, or enter its size and center. Click **Apply**.

### Tablet filters

Both filters start off. Change them before starting a Tablet session.

| Setting | What it does |
| --- | --- |
| **Temporal resampling** | Fills gaps between reports at a target rate. Pick a preset or type 1–1000 Hz, such as `144` or `360 Hz`. This adds about one report of delay. |
| **Radial Follow smoothing** | Reduces small movements when the Pencil is still. Start with **Light** or use **Strong** for more smoothing. |

### Import OpenTabletDriver settings

Choose **Tablet → Import OTD…** and open `settings.json` or a single profile. Select your tablet and review the preview. Click **Apply** to use the settings until the client closes.

- **Display** uses the saved width, height and center. For another monitor, **Fit to main display** keeps the aspect ratio and centers the rectangle. Leave it unchecked to keep the current mapping.
- **Temporal Resampler** imports the target frequency.
- **Radial Follow** approximates the inner and outer radii and smoothing coefficient using the profile’s tablet or screen dimensions.

The file stays on your computer. OpenMobileController skips soft knee, leak, hardware rotation, bindings and other plugins. **Tablet Area** stays on the mobile device. [Filter credits](../THIRD_PARTY_NOTICES.md#tablet-filters)

## MIDI in FL Studio

1. Choose **MIDI** on both devices. On Windows, create a virtual port with a tool such as [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html), click **Refresh** and select that port.
2. Enter the pairing code and click **Enable MIDI**.
3. In [FL Studio → Options → MIDI settings](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/envsettings_midi.htm), enable the port under **Input** as a generic controller. On Mac, choose **OpenMobileController MIDI**. Leave the matching output off.
4. Select an instrument in the Channel Rack. **Piano** starts at MIDI note 60. For **Drums**, load [FPC](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/plugins/FPC.htm). Choose **Map notes for entire bank** and tap the 4 × 4 pads in order from the bottom left. For bank B, change **Note 36** to **52** and repeat.

**Velocity** sets the note strength. **Legacy base** only affects older keyboard layouts. On Windows, **Microsoft GS Wavetable Synth** plays without a DAW.

## Orbit

Choose **Orbit** on both devices. On Windows, open **Display Area**, draw a square around the circular playfield and click **Apply → Enable Orbit**. **Fit square** centers the largest square on the main display.

Orbit sends up to ten independent Windows touches. The game handles hit detection and needs touchscreen support. Games expecting a serial touch panel need a separate adapter. Live game compatibility is unverified.

## Command line

Forward the USB connection first. For iOS, run `iproxy 47823:47823` in a separate terminal bound to localhost. The CLI prompts for the pairing code. Press **Ctrl+C** to stop.

```sh
python3 open-mobile-controller.pyz --dry-run
python3 open-mobile-controller.pyz --help
```

| Input | Preview or setup | Live output |
| --- | --- | --- |
| Keyboard | `--dry-run` | `--emit-keys` |
| Pointer | `--pointer trackpad` or `--pointer tablet` | `--emit-pointer trackpad` or `--emit-pointer tablet` |
| MIDI | `--check-midi`, Windows `--list-midi-ports` | `--emit-midi`, Windows also needs `--midi-port N` |

Tablet accepts `--tablet-hz 240` and `--tablet-smoothing light` or `strong`. The CLI ignores desktop 4K profiles.

[USB troubleshooting](../docs/usb-quickstart.md) · [Gamepad setup](../docs/gamepad.md) · [Build and verification](../docs/development.md)
