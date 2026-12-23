<p align="center"><img src="ios/Assets.xcassets/AppIcon.appiconset/OpenMobileController.png" width="76" height="76" alt="OpenMobileController app icon"></p>

# OpenMobileController

Use your iPhone or iPad as a wired controller for your computer.

<img src="docs/media/ios-4k.png" width="820" alt="4K layout with D, F, J and K pads on iPhone">

## Features

- **Rhythm games** — 4K, 7K, Taiko, IIDX, SDVX and [Air Bar](docs/gamepad.md#air-bar), each with its own key bindings
- **[Gamepad](docs/gamepad.md#arcade-layouts)** — dual sticks, analog SDVX lasers and IIDX scratch on Windows and Linux
- **[Tablet](desktop/README.md#trackpad-and-tablet-on-macos-and-windows)** — aim in osu! with Apple Pencil on iPad. Adjust the active area and [import OpenTabletDriver settings](desktop/README.md#import-opentabletdriver-settings) on Mac or Windows
- **[MIDI](desktop/README.md#midi-in-fl-studio)** — piano with octave buttons and a resizable drum grid for FL Studio on Mac and Windows
- **[Trackpad](desktop/README.md#trackpad-and-tablet-on-macos-and-windows)** — tap to click, scroll with two fingers or aim by tilting your phone
- **[Orbit](desktop/README.md#orbit)** — multitouch for circular playfields on Windows (experimental, requires an iOS build from source)

**Online play** — Tablet mode hasn’t been tested while playing osu! online. None of the modes have been reviewed or tested with anti-cheat software, so compatibility is unknown.

## Installation

The mobile app sends your input. The desktop client connects to it over USB.

| Device | What to install |
| --- | --- |
| **Phone or tablet · Server** | [TestFlight for iPhone and iPad](https://testflight.apple.com/join/wZzAumdm) (iOS 16+) or [mobile source](https://github.com/aiexr/OpenMobileController/releases/tag/mobile-v0.2.0) |
| **Computer · Client** | [Download the desktop client](https://github.com/aiexr/OpenMobileController/releases/download/desktop-v0.2.0/OpenMobileController-Desktop.zip) for Mac, Windows or Linux. Requires Python 3.10+ and Tk. |

**Android 11+** — The [Android preview](android/README.md) supports D, F, J and K over ADB. It requires a source build and USB debugging. More layouts are planned.

### Start the desktop client

For iPhone and iPad, [install `iproxy`](desktop/README.md#desktop-app) on your computer. On Mac, run `brew install libusbmuxd`.

Unzip the desktop client and run the following command from the extracted folder.

| Mac or Linux | Windows |
| --- | --- |
| `python3 open-mobile-controller-monitor.pyz` | `py -3 open-mobile-controller-monitor.pyz` |

### Connect over USB

1. Plug in your phone or tablet, unlock it and open OpenMobileController. Tap **Trust** if prompted.
2. Enter the six-digit code from the mobile app in the desktop client.
3. For **4K**, choose **Keyboard → Enable Keyboard** on the computer. For **Tablet** or **MIDI**, select the same mode on both devices and click **Enable Tablet** or **Enable MIDI**.

**4K** defaults to **D F J K**. To change a key, tap **4K → Edit bindings** on TestFlight build 13. Newer source builds put **Edit bindings** in the top bar.

[All input modes](docs/output-modes.md) · [USB setup](docs/usb-quickstart.md) · [Build from source](desktop/README.md#desktop-app)

## License

[LGPL-3.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

Coding agents helped develop OpenMobileController.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenMobileController on Ko-fi"></a>
