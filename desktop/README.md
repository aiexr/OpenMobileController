# Desktop receiver

Python 3.10 or newer. This is a single-session CLI for the USB prototype, not a GUI or a system driver. Dry run works without generating any OS keyboard events.

1. Plug in and unlock your iPhone, trust your own computer if prompted, and open OpenController on the phone.
2. If `iproxy` is already installed, run `iproxy 47823:47823` in one terminal (argument syntax can vary by version; check its help). Keep the local proxy bound to 127.0.0.1. Select the iPhone by device ID if more than one is attached. The receiver does not install or start the proxy.
3. In a second terminal at the repository root, run `python3 desktop/open_controller.py --dry-run` (on Windows, `py -3 desktop/open_controller.py --dry-run`).
4. Type the six-digit code from the iPhone. Press and release pads to see the edges. Disconnect the cable or stop the receiver to test release cleanup.

The local socket is always IPv4 loopback, never a LAN listener. The code authorizes a foreground phone session; it is not a substitute for trusting the computer and its local processes. There is no Wi-Fi fallback, macro support, or automatic reconnection. A dropped connection or 15 seconds without a complete message releases held keys and ends the session.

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

Open the **OpenController** desktop app. If you're running the source instead,
use a Python installation with Tk:

```sh
python3 desktop/open_controller_gui.py
```

1. Plug in and unlock your iPhone, then open OpenController on it.
2. Select **Keyboard**, **Trackpad**, **Tablet**, or **MIDI**. Choose the
   matching phone mode for Trackpad or Tablet; MIDI uses a button layout on
   the phone. These three new outputs are Mac previews.
3. Enter the phone's six-digit code. Choose **Test Input** to check the
   connection without sending input, or **Enable** to use the selected mode.
   Trackpad and Tablet must match the mode selected on the phone; a mismatch
   can reject pairing. MIDI appears in your DAW as **OpenController MIDI**
   while enabled.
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
`OpenController-macOS-arm64.dmg` (containing `OpenController.app`), plus the
portable archives. The native packages are unsigned and not notarized; macOS
Gatekeeper may block the app until you explicitly allow it. These are not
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
Z–M, then Space. Q defaults to note number 48 on channel 1 at velocity 100.
Set `--midi-base`, `--midi-channel`, or `--midi-velocity` to change those
values. Releasing a pad, receiving release-all, or losing the connection
releases the associated notes. No MIDI faders, knobs, or external hardware are
required or emulated by this mode.

### Windows and Linux native GUI downloads

- **Windows x64:** Download and run `OpenController-Windows-x64.exe`. No Python
  installation is required. You still need a working USB device setup with
  `iproxy`; if using an existing local proxy, check **Use existing USB helper**.
- **Linux x64:** Extract `OpenController-Linux-x64.tar.gz` and run
  `./OpenController/OpenController` from the extracted directory. Keep the
  bundled files together. Built on Ubuntu 22.04 for a compatible glibc-based
  desktop with an available X11/XWayland display. No system Python is required.
  The package bundles `evdev`, but live keyboard output still requires write
  access to `/dev/uinput`. Use **Test Input** without that permission. Install
  your distribution's `iproxy` separately or use an existing local proxy.
- **macOS arm64:** Open `OpenController-macOS-arm64.dmg` and copy
  `OpenController.app` to a convenient location. The unsigned, unnotarized app
  may need explicit approval in macOS privacy/security settings. Live keyboard
  and pointer output need Accessibility permission for the app itself; MIDI
  and Test Input do not. The USB helper is separate.
- Windows and Linux packages support keyboard mode. Live Trackpad, Tablet and MIDI modes
  are currently Mac-only. Neither package installs USB helpers or changes
  permissions. The hosted release build checks GUI startup; that is not a
  physical USB or gameplay test.
