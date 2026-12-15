# Desktop receiver

Python 3.10 or newer. OpenController has a single-session CLI and a desktop app for the USB prototype, not a system driver. CLI dry run works without generating any OS keyboard events.

1. Plug in and unlock your iPhone, trust your own computer if prompted, and open OpenController on the phone.
2. If `iproxy` is already installed, run `iproxy 47823:47823` in one terminal (argument syntax can vary by version; check its help). Keep the local proxy bound to 127.0.0.1. Select the iPhone by device ID if more than one is attached. The CLI does not install or start the proxy.
3. In a second terminal at the repository root, run `python3 desktop/open_controller.py --dry-run` (on Windows, `py -3 desktop/open_controller.py --dry-run`).
4. Type the six-digit code from the iPhone. Press and release pads to see the edges. Disconnect the cable or stop the receiver to test release cleanup.

The local socket is always IPv4 loopback, never a LAN listener. The code authorizes a foreground phone session; it is not a substitute for trusting the computer and its local processes. There is no Wi-Fi fallback, macro support, or automatic reconnection. A dropped connection or 15 seconds without a complete message releases held keys and ends the session.

The desktop app opens in **Follow iPhone**. Plug in and unlock the phone, leave OpenController in the mode you want, enter the six-digit code, and click **Test Input**. The desktop shows the detected mode and previews events without controlling other apps. When you change modes on the phone or stop testing, click **Test Input** again to reconnect. The code stays masked in the open desktop window and is not saved to disk. After you try a control, **Set up Trackpad** (or the matching mode) stops the test and selects that output. Only **Enable Trackpad** starts live input. If a mode is preview-only on your computer, the app tells you which systems support it.

If Follow iPhone can't identify the mode, check the code and unlock the phone. If **Test Keyboard** appears, choose **4K** on the phone and click **Test Keyboard**. Hold **D**, then release. This starts a fresh preview, not live input. If the button isn't there, select **Keyboard** manually and click **Test Input**.

## Take your 4K keys with you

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

For a first test, choose **Keyboard** on the desktop and **4K** on the phone.
Hold and release **D**; the preview should show **D pressed**, then **D released**.
**Try without a phone** runs an offline demo of a Keyboard-to-Trackpad
reconnect. No cable, USB helper, or input permission is needed.

Open the **OpenController** desktop app. If you're running the source instead,
use a Python installation with Tk:

```sh
python3 desktop/open_controller_gui.py
```

1. Plug in and unlock your iPhone, then open OpenController on it.
2. Select **Keyboard**, **Gamepad** (experimental), **Trackpad**,
   **Tablet**, or **MIDI**. The source app offers Trackpad on macOS, Windows
   and Linux. Tablet is available on macOS and Windows. MIDI is Mac-only.
   Choose the matching phone mode for Gamepad, Trackpad or Tablet; MIDI uses
   a button layout on the phone.
3. Enter the phone's six-digit code. Choose **Test Input** (called
   **Preview MIDI** in MIDI mode) to check the connection without sending
   input, or **Enable** to send live input in the selected mode.
4. Use **Stop** or unplug to release any input OpenController was holding.

The desktop app starts and stops `iproxy` automatically if installed. On macOS,
`brew install libusbmuxd` installs it. If you've started `iproxy` yourself on
port 47823, select **Use existing USB helper**. Windows and Linux need a working
local `iproxy` setup or manual forwarding. The app won't install drivers, change
permissions on its own, or listen on your network.

On Mac, the app shows read-only Accessibility status for its current process.
Choose **Allow Input Control…** to explicitly request permission and open
System Settings if needed. Enable OpenController (or the Python launcher when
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

### Experimental Gamepad

Choose **Gamepad** on both devices, enter the phone code, and press Return
or **Test Input**. The preview shows the last button, digital trigger or
stick position without creating a device or sending keys. macOS and Windows
are preview-only.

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
python3 desktop/dist/open-controller.pyz --help
python3 desktop/smoke_portable.py desktop/dist/open-controller.pyz
python3 desktop/dist/open-controller-monitor.pyz
```

The two portable archives require Python 3.10 or later on macOS, Windows, or Linux.
On Windows, replace `python3` with `py -3`. The monitor also needs Tk and a
graphical session. Linux key output from the portable CLI still needs evdev and
existing uinput access. The phone still needs the separate USB forwarding step;
neither package includes iproxy. The desktop app starts it when it is installed.

The manually triggered **OpenController desktop builds** workflow produces
`OpenController-Windows-x64.exe`, `OpenController-Linux-x64.tar.gz`, and
`OpenController-macOS-arm64.dmg` (containing `OpenController.app`), and tests the
portable archives. The macOS app is ad-hoc signed, not notarized; Gatekeeper
may still block it until you explicitly allow that app. These are not
installers and do not establish compatibility with all OS versions or
architectures. Hosted smoke checks on Windows and Linux do not verify physical
USB, permission prompts, or input delivery; macOS GUI startup needs a hands-on
check in a logged-in desktop session.

### MIDI output on macOS

```sh
python3 desktop/open_controller.py --emit-midi
```

Connect the iPhone by USB using the existing forwarding step, start the
receiver, then select **OpenController MIDI** in FL Studio's MIDI input
settings. Use an existing phone layout with keyboard pad bindings. This mode
creates a temporary CoreMIDI source and sends MIDI instead of desktop keys; no
keyboard accessibility access is needed.

Pads map through consecutive MIDI note numbers in physical order: Q–P, A–L,
Z–M, then Space. Set **Base note** (Q, 0–101), **Channel** (1–16), and
**Velocity** (note-on, 1–127) before starting a session. Defaults are 48, 1,
and 100. Use `--midi-base`, `--midi-channel`, and `--midi-velocity` in the CLI.
In the app, **Preview MIDI** shows mapped note numbers and on/off state
without opening a CoreMIDI source or sending notes. **Enable MIDI** opens
the live source **OpenController MIDI** for the duration of the session.
Releasing a pad, receiving release-all, stopping, or losing the connection
releases held notes. No MIDI faders, knobs, or external hardware are required
or emulated by this mode.

To check CoreMIDI from the current process without a phone, pairing code, or
notes:

```sh
python3 desktop/open_controller.py --check-midi
```

This briefly creates and removes the virtual source. Success only confirms
that CoreMIDI opened and removed it, not that a DAW can receive notes. Failures
identify the operation and report the OSStatus when available. `-10833` means
the process could not connect to the MIDI service; retry from a regular
Terminal in your logged-in Mac desktop session. Accessibility permission is
not needed for MIDI. Neither mode configures IAC or other system MIDI routes.

#### One-bar FL Studio verification (manual)

1. Use an empty, unsaved pattern and an instrument channel. Start a live
   **Enable MIDI** session with a phone pad layout. In FL Studio's MIDI
   settings, select **OpenController MIDI** under **Input** and enable it.
2. Set **Global Snap** to **None**. Record **Notes** into the Piano roll with
   step-sequencer recording disabled.
3. Within one bar, play eight quick, separate taps on one pad, then press
   two different pads together and release both for a two-note chord.
   Stop recording and inspect the Piano roll: expect eight distinct short
   notes and two overlapping chord notes at the mapped pitches. Verify the
   releases produce note offs: notes should end, not extend through the rest
   of the pattern or stay held.
4. Outside the take, hold a pad and use **Stop** or disconnect the phone.
   Verify the held note stops and the source is removed. Discard the unsaved
   pattern. Preview and the CLI readiness check do not replace this live test.

### Native GUI downloads

- **Windows x64:** Download and run `OpenController-Windows-x64.exe`. No Python
  installation is required. You still need a working USB device setup with
  `iproxy`; if using an existing local proxy, check **Use existing USB helper**.
- **Linux x64:** Extract `OpenController-Linux-x64.tar.gz` and run
  `./OpenController/OpenController` from the extracted directory. Keep the
  bundled files together. Built on Ubuntu 22.04 for a compatible glibc-based
  desktop with an available X11/XWayland display. No system Python is required.
  The package bundles `evdev`. Live Keyboard, relative Trackpad and experimental
  Gamepad require write access to `/dev/uinput`. Use **Test Input** without
  that permission. Install your distribution's `iproxy` separately or use an
  existing local proxy. Live absolute Tablet is not supported.
- **macOS arm64:** Open `OpenController-macOS-arm64.dmg` and copy
  `OpenController.app` to **Applications**, then launch the copy. macOS may
  block this unnotarized preview on first launch. Check the release checksum
  before using any per-app approval; leave system-wide protections enabled.
  For live Keyboard, Trackpad or Tablet, use **Allow Input Control…** to grant
  Accessibility access to that copy. MIDI and Test Input do not need it. The
  USB helper is separate.
- Gamepad is preview-only on macOS and Windows; Linux can opt into live output.
  Windows supports live Keyboard, Trackpad and Tablet. No package installs a
  USB helper or changes permissions. The hosted Windows and Linux builds check
  GUI startup, not physical USB or gameplay.

### Verify a Follow iPhone download before shipping

Build from the exact reviewed commit on each native runner using
`open-controller-desktop.yml`. The Windows and Linux smoke tests launch the
actual packaged GUI and verify that Follow iPhone is the default, live output
is disabled in that mode, and explicit Keyboard still exposes its Enable
button without sending any keys. The portable monitor smoke test exercises the
synthetic mode switch and reconnect path. Check `BuildCommit.txt` in each
artifact against the intended commit. This does not exercise real USB or
operating-system input.
