# Desktop receiver

Python 3.10 or newer. This is a single-session CLI for the USB prototype, not a GUI or a system driver. Dry run works without generating any OS keyboard events.

1. Plug in and unlock your iPhone, trust your own computer if prompted, and open Open Controller on the phone.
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

### Input monitor

With Python's optional Tk support installed, run `python3 desktop/open_controller_gui.py`.
Enter the phone's code, choose **Pair & Start**, and press a pad on the phone to see the
input under **Test input**. The window never sends keys to the OS; use the CLI's
explicit opt-in for gameplay. The monitor has not been visually tested across platforms.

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
neither package includes iproxy.

The manually triggered **Open Controller desktop builds** workflow packages
unsigned executables for macOS (Apple silicon), Windows (x64), and Ubuntu 22.04
Linux (x64), plus the portable archives. Its native builds are not installers
and do not establish compatibility with all OS versions or architectures.
