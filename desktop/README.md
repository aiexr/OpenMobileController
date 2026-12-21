# Desktop receiver

Python 3.10 or newer. OpenMobileController has a single-session CLI and a desktop app for the USB prototype, not a system driver. CLI dry run works without generating any OS keyboard events.

1. Plug in and unlock your iPhone, trust your own computer if prompted, and open OpenMobileController on the phone.
2. If `iproxy` is already installed, run `iproxy 47823:47823` in one terminal (argument syntax can vary by version; check its help). Keep the local proxy bound to 127.0.0.1. Select the iPhone by device ID if more than one is attached. The CLI does not install or start the proxy.
3. In a second terminal at the repository root, run `python3 desktop/open_controller.py --dry-run` (on Windows, `py -3 desktop/open_controller.py --dry-run`).
4. Type the six-digit code from the iPhone. Press and release pads to see the edges. Disconnect the cable or stop the receiver to test release cleanup.

The local socket is always IPv4 loopback, never a LAN listener. The code authorizes a foreground phone session; it is not a substitute for trusting the computer and its local processes. There is no Wi-Fi fallback, macro support, or automatic reconnection. A dropped connection or 15 seconds without a complete message releases held keys and ends the session.

The desktop app opens in **Follow iPhone**. Plug in and unlock the phone, leave OpenMobileController in the mode you want, enter the six-digit code, and click **Test Input**. The desktop shows the detected mode and previews events without controlling other apps. When you change modes on the phone or stop testing, click **Test Input** again to reconnect. The code stays masked in the open desktop window and is not saved to disk. After you try a control, **Set up Trackpad** (or the matching mode) stops the test and selects that output. Only **Enable Trackpad** starts live input. If a mode is preview-only on your computer, the app tells you which systems support it.

If Follow iPhone can't identify the mode, check the code and unlock the phone. If **Test Keyboard** appears, choose **4K** on the phone and click **Test Keyboard**. Hold **D**, then release. This starts a fresh preview, not live input. If the button isn't there, select **Keyboard** manually and click **Test Input**.

## Take your 4K keys with you

The iOS app saves bindings on the phone for all six rhythm layouts. Tap **Edit bindings** in the phone’s top bar. If you loaded a desktop 4K profile, click **Use phone keys** to stop overriding the phone’s bindings.

The separate desktop 4K profile editor below is only in the source build.

Choose **Keyboard → 4K bindings…** in the desktop app. Name the layout and pick four different keys (A–Z or Space), left to right. **Save as…** writes a small JSON file with just the name, format and four keys. On another computer, use **Load…**, check the lanes, then **Apply**. Neither loading nor applying starts input.

Select **4K** on the phone. **Test Input** shows the new keys; **Enable Keyboard** sends them. The phone reports keys, not lane IDs: while the profile is active, D/F/J/K are translated even on other pads and all other keys are ignored. Stop and choose **Use phone keys** before changing layouts. Closing the desktop app resets the mapping. Follow iPhone and the CLI always show the original keys.

## Optional local key output

Only on your own computer, rerun with `--emit-keys` instead of `--dry-run` to send real keyboard input. These key events go to the foreground application; press Ctrl+C to stop. No operating system settings are changed by the receiver.

- macOS: Uses CoreGraphics keyboard events. If macOS has not granted event-posting access to the process, the receiver exits instead of asking for permission.
- Windows: Uses SendInput with physical scan codes. It is not a hardware HID device. Some games or elevated applications may ignore injected input.
- Linux: Live input uses the optional [Python evdev](https://python-evdev.readthedocs.io/en/stable/tutorial.html#injecting-input) package and requires existing write access to `/dev/uinput`. The receiver will not change permissions or start with elevated privileges on your behalf. Dry run needs neither.

The protocol and cleanup paths are tested with mock sockets and no key injection. Physical USB transport, OS key delivery, and game jitter still need hands-on tests.

```sh
python3 -m unittest discover -s desktop -v
```

### Desktop app

<img src="../docs/media/desktop-macos.png" width="470" alt="OpenMobileController on Mac with Follow iPhone selected">

On GitHub, choose **Code → Download ZIP** and extract the folder. Open a terminal
in the folder that contains this project's main README.

Install Python 3.10 or newer with Tk and the USB helper `iproxy`. On Mac,
run `brew install libusbmuxd`. On Ubuntu, run
`sudo apt install python3-tk libusbmuxd-tools`. On Windows, install Python with
Tcl/Tk and put `iproxy.exe` on your PATH. Then launch the companion.

```sh
python3 desktop/open_controller_gui.py
```

On Windows, use `py -3 desktop/open_controller_gui.py`.

1. Plug in and unlock your iPhone, then open OpenMobileController on it.
2. Select **Keyboard**, **Gamepad** (experimental), **Trackpad**,
   **Tablet**, or **MIDI**. The source app offers Trackpad on macOS, Windows
   and Linux. Tablet and MIDI are available on macOS and Windows.
   Windows also offers **Air Bar** and **Orbit**. Choose the matching mode on your phone.
3. Enter the phone's six-digit code. Choose **Test Input** (called
   **Preview MIDI** in MIDI mode) to check the connection without sending
   input, or **Enable** to send live input in the selected mode.
4. Use **Stop** or unplug to release any input OpenMobileController was holding.

The desktop app starts and stops `iproxy` automatically. If you've started `iproxy` yourself on
port 47823, select **Options → Use existing USB helper**. Windows and Linux need a working
local `iproxy` setup or manual forwarding. The app won't install drivers, change
permissions on its own, or listen on your network.

On Mac, choose Keyboard, Trackpad or Tablet to see the Accessibility status.
Choose **Allow Input Control…** to explicitly request permission and open
System Settings if needed. Enable OpenMobileController (or the Python launcher when
running from source) in **Privacy & Security → Accessibility**, then return
and try Enable again. macOS may require restarting the app after changing
permission; Test Input never requests or needs it. Windows games may ignore
software-generated input. Linux keyboard output requires the optional `evdev`
package and existing
`/dev/uinput` access.

### Trackpad on Linux

Choose **Trackpad** on both devices. **Test Input** or `--pointer trackpad`
previews without creating a device. **Enable Trackpad** or `--emit-pointer
trackpad` creates a temporary virtual mouse for relative motion, left and
right clicks, dragging and two-axis scrolling. Stop or disconnect to release
held buttons and close the device. Absolute Tablet is not supported for live
output on Linux; the CLI can still preview it with `--pointer tablet`.

The Linux x64 desktop preview includes relative Trackpad and bundles `evdev`.
Running from source requires installing `evdev` separately. Live output also
requires existing write access to `/dev/uinput`; Test Input does not. The app
does not change permissions. USB and pointer delivery have not been verified
on hardware.

### Trackpad and Tablet on macOS and Windows

Choose the same mode on the iPhone and computer. **Test Input** previews
motion and clicks without moving the cursor. Choose **Enable Trackpad** for
relative movement or **Enable Tablet** for absolute positioning on the
primary display. Both modes support left and right clicks, dragging and
scrolling. Tablet sends mouse input, not pen pressure.

**Display Area** on your computer sets where the pointer lands. Drag a
rectangle on the preview of your main display or enter its width, height
and center coordinates. Shift-drag to move it. **Full display** resets it.
Click **Apply** to use it. The **Tablet Area** on your iPad still controls
which part of the iPad senses the Pencil.

For the CLI, use the USB forwarding step above and preview with `--pointer
trackpad` or `--pointer tablet`. To send real input on your own computer,
use `--emit-pointer trackpad` or `--emit-pointer tablet` instead. Stop with
Ctrl+C. A mode mismatch ends the session; match the modes and reconnect.

The Windows source uses Win32 [SendInput](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-sendinput)
with [INPUT](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-input)
and [MOUSEINPUT](https://learn.microsoft.com/en-us/windows/win32/api/winuser/ns-winuser-mouseinput).
Use it only with a normal, non-elevated foreground app on your local desktop.
Windows may reject input; the receiver does not request elevation or install
an input driver. The Windows x64 desktop preview includes both modes, but
pointer delivery over USB has not been verified on real hardware.

#### Tablet filters

Choose **Tablet** under **Output** to see both filters. They start off. You
can use either one or both, in **Test Input** and **Enable Tablet**.

- **Temporal resampling** fills in positions between reports. Try **240 Hz**
  if motion looks uneven on a high refresh rate display. The rate is a target.
  Waiting for the next position adds about one report of delay.
- **Radial Follow smoothing** reduces small movements and limits how far
  the cursor trails on fast jumps. Start with **Light** and try **Strong**
  if the cursor still shakes.

The desktop app smooths first, then interpolates using arrival times over USB.
It uses the exact contact and lift positions for clicks and drags. The
[original OpenTabletDriver plugins](../THIRD_PARTY_NOTICES.md#tablet-filters)
have additional settings. Our version skips prediction and measures the
radius as a fraction of the active area. You don't need to install a driver.

For the CLI, add `--tablet-hz 240` or `--tablet-smoothing light` to
`--pointer tablet` or `--emit-pointer tablet`. Available rates are 120, 240
and 480 Hz. Smoothing accepts `light` or `strong`.

### Orbit

Choose **Orbit** on your iPhone or iPad and in the Windows desktop app.
Open **Display Area** and drag a square around the playfield. If the circle
fills the height of a widescreen monitor, try **Fit square**. Click **Apply**,
enter the pairing code, then click **Enable Orbit**. Tablet and Orbit each
remember their own rectangle until you quit the desktop app.

Orbit sends up to ten simultaneous contacts through Windows touch input.
The eight numbered segments are guides. The game decides which zones you hit.
It needs touchscreen support. A reader that expects a serial touch panel
needs a separate adapter. Live input is experimental and hasn’t been verified
with a simulator or a physical device. **Follow iPhone** can preview the
contact count on Mac, Windows or Linux.

### Experimental Gamepad

Choose **Gamepad** on both devices, enter the phone code, and press Return
or **Test Input**. The preview shows the last button, digital trigger or
stick position without creating a device or sending keys. macOS supports preview only.

On Windows, configure vJoy device 1, then choose **Enable Gamepad**. See [controller setup](../docs/gamepad.md#arcade-layouts) for the axes and buttons. The separate **Air Bar** output works with a [Brokenithm-compatible reader](../docs/gamepad.md#air-bar).

On Linux, **Stop** the preview, enter the current code and choose **Enable
Gamepad** for a temporary generic virtual controller. Live output requires
write access to `/dev/uinput`. The Linux package includes `evdev`; install it
separately only if running from Python source or the portable Python archive.
There is no keyboard fallback. Stop, closing the window, disconnects and
session errors reset the controller and close it.

Synthetic checks from the repository root (no phone, window or input device):

```sh
python3 -m unittest discover -s desktop -p 'test_gamepad.py' -v
python3 -m unittest discover -s desktop -v
python3 -I -S -c "import sys; sys.path.insert(0, 'desktop'); import packaged_gui"
```

### Packages

From the repository root:

```sh
python3 desktop/build_portable.py --output desktop/dist
python3 desktop/dist/open-mobile-controller.pyz --help
python3 desktop/smoke_portable.py desktop/dist/open-mobile-controller.pyz
python3 desktop/dist/open-mobile-controller-monitor.pyz
```

The two portable archives require Python 3.10 or later on macOS, Windows, or Linux.
On Windows, replace `python3` with `py -3`. The monitor also needs Tk and a
graphical session. Linux key output from the portable CLI still needs evdev and
existing uinput access. The phone still needs the separate USB forwarding step;
neither package includes iproxy. The desktop app starts it when it is installed.

The **OpenMobileController desktop builds** workflow checks native packages
on Windows, Linux and Mac. It verifies the source revision and
[third-party notices](../THIRD_PARTY_NOTICES.md) inside each package, then
discards the builds. The Mac build is ad-hoc signed and lacks notarization.
Keep Gatekeeper enabled.

### MIDI in FL Studio

Connect over USB [as above](#desktop-app) and choose **MIDI** on both devices. **Preview MIDI** shows note numbers without playing them. If you preview first, click **Stop** and re-enter the code.

1. On **Windows**, create a virtual MIDI port called `OpenMobileController` in a utility such as [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html). Keep it running. Click **Refresh** in OpenMobileController and select that port. On **Mac**, the app creates its own **OpenMobileController MIDI** input when you connect.
2. Enter the pairing code and click **Enable MIDI**. In FL Studio, open [Options → MIDI settings](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/envsettings_midi.htm). Under **Input**, select the port, choose **(generic controller)** and turn on **Enable**. Leave the matching **Output** off to avoid feedback.
3. Select an instrument in the Channel Rack. Try **Piano** on your phone. The first white key plays middle C (MIDI 60). Tap **− Oct** to drop to 48.
4. For drums, load [FPC](https://www.image-line.com/fl-studio-learning/fl-studio-online-manual/html/plugins/FPC.htm) and choose **Drums** on your phone. With a 4 × 4 grid, use **Map notes for entire bank** in FPC and tap pads 1–16 in order, starting at the bottom left. Save the note layout in FPC. For a second bank, change **Note 36** to **52** and repeat for bank B.

If you used the previous Mac build, enable **OpenMobileController MIDI** in FL Studio in place of **OpenController MIDI**. On Windows, you can keep your existing virtual port.

To play on Windows without a DAW, select **Microsoft GS Wavetable Synth** if available. This plays drums on channel 10. For FL Studio, use the virtual port so both instruments go to your chosen channel.

**Channel** (1–16) and **Velocity** (1–127) default to 1 and 100. **Legacy base** only affects older keyboard layouts. It sets the Q pad to MIDI note 48 by default (range 0–101). Q–P, A–L, Z–M and Space follow in order. Stopping or losing the connection releases held notes.

#### Command line

With USB forwarding running, use `--emit-midi` for live notes. On Windows, list the ports first and replace `1` below with your port number.

```sh
py -3 desktop/open_controller.py --list-midi-ports
py -3 desktop/open_controller.py --emit-midi --midi-port 1
```

On Mac, run `python3 desktop/open_controller.py --emit-midi`. Both platforms accept `--midi-channel`, `--midi-velocity` and `--midi-base`. Replace `--emit-midi` with `--check-midi` to open and close the output without sending notes or connecting a phone.

If CoreMIDI reports `-10833`, retry from Terminal while logged into your Mac. MIDI works without Accessibility permission.

#### One-bar FL Studio verification (manual)

1. Use an empty, unsaved pattern and an instrument channel. Start a live
   **Enable MIDI** session with **Piano** and enable the matching input in FL Studio.
2. Set **Global Snap** to **None**. Record **Notes** into the Piano roll with
   step-sequencer recording disabled.
3. Within one bar, play eight quick, separate taps on one pad, then press
   two different pads together and release both for a two-note chord.
   Stop recording and inspect the Piano roll: expect eight distinct short
   notes and two overlapping chord notes at the mapped pitches. Verify the
   releases produce note offs: notes should end, not extend through the rest
   of the pattern or stay held.
4. Outside the take, hold a pad and use **Stop** or disconnect the phone.
   Verify the held note stops and the desktop closes its output. Discard the unsaved
   pattern. Preview and the CLI readiness check do not replace this live test.

### Native package checks

Run `open-controller-desktop.yml` on the reviewed commit. The Windows and Linux
jobs open the packaged GUI and check the controls without sending input. The
Mac job mounts the disk image read-only. These jobs do not check USB hardware,
permissions or live input.

Before distributing native builds, review the bundled libraries and their
redistribution terms, include matching source and notices, and complete
platform signing and notarization. Keep the Windows executable and its
accompanying files together.
