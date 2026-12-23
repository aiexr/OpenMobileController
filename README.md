<p align="center"><img src="ios/Assets.xcassets/AppIcon.appiconset/OpenMobileController.png" width="76" height="76" alt="OpenMobileController app icon"></p>

# OpenMobileController

Use your phone or tablet as a USB controller for Mac, Windows or Linux.

[Android APK](https://github.com/aiexr/OpenMobileController/releases/download/mobile-v0.2.1/OpenMobileController.apk) · [iPhone and iPad](https://testflight.apple.com/join/wZzAumdm) · [Desktop client](https://github.com/aiexr/OpenMobileController/releases/download/desktop-v0.2.0/OpenMobileController-Desktop.zip)

## Features

- **Rhythm games** — Remap the keys for 4K, 7K, Taiko, IIDX, SDVX and [Air Bar](docs/gamepad.md#air-bar).
- **[Tablet](desktop/README.md#trackpad-and-tablet-on-macos-and-windows)** — Aim in osu! with Apple Pencil on iPad. Set the active area, map it to part of your screen or [import an OpenTabletDriver profile](desktop/README.md#import-opentabletdriver-settings).
- **[MIDI](desktop/README.md#midi-in-fl-studio)** — Play piano or drums in FL Studio. Jump between octaves or resize the drum grid up to 8×8.
- **[Gamepad](docs/gamepad.md#arcade-layouts)** — Use dual sticks, analog SDVX lasers or an IIDX turntable on Windows and Linux.
- **[Trackpad](desktop/README.md#trackpad-and-tablet-on-macos-and-windows)** — Tap to click, scroll with two fingers or tilt your phone to aim.
- **[Orbit](desktop/README.md#orbit)** — Send multiple touches to a circular playfield on Windows. Experimental. Available in the Android APK and iOS source builds.

Tablet and MIDI output work on Mac and Windows. [All supported outputs](desktop/README.md#connect)

**Online play** — Tablet hasn’t been tested in osu! online. No mode has been reviewed or tested with anti-cheat software. Compatibility is unknown.

## Screenshots

### iOS

<a href="docs/media/ios-4k.png"><img src="docs/media/ios-4k.png" width="32%" alt="4K pads"></a>
<a href="docs/media/ios-sdvx.png"><img src="docs/media/ios-sdvx.png" width="32%" alt="SDVX buttons and lasers"></a>
<a href="docs/media/ios-tablet.png"><img src="docs/media/ios-tablet.png" width="32%" alt="Tablet active area"></a>

### Android

<a href="docs/media/android-drums.png"><img src="docs/media/android-drums.png" width="49%" alt="MIDI drum pads"></a>
<a href="docs/media/android-piano.png"><img src="docs/media/android-piano.png" width="49%" alt="Piano keyboard and octave controls"></a>

## Installation

### Phone or tablet · Server

- **Android 11+** — [Download OpenMobileController.apk](https://github.com/aiexr/OpenMobileController/releases/download/mobile-v0.2.1/OpenMobileController.apk). Open it in Downloads, tap **Install**, then [set up USB debugging and ADB](android/README.md#install-and-connect).
- **iPhone or iPad · iOS 16+** — [Join the beta in TestFlight](https://testflight.apple.com/join/wZzAumdm) and tap **Install**.

### Computer · Client

[Download the desktop client](https://github.com/aiexr/OpenMobileController/releases/download/desktop-v0.2.0/OpenMobileController-Desktop.zip), unzip it and [run it on your computer](desktop/README.md#desktop-app). You’ll need Python 3.10+ with Tk and either ADB for Android or iproxy for Apple devices.

### Connect over USB

1. Plug in your device and open OpenMobileController. Tap the layout name to switch controls.
2. Enter the six-digit code in the desktop client. For Android, check **Options → Use existing USB helper**.
3. Choose the matching **Output** and click **Enable**. For 4K, choose **Keyboard → Enable Keyboard**.

[Android setup](android/README.md) · [iPhone and iPad setup](ios/README.md) · [Desktop setup](desktop/README.md)

## License

[LGPL-3.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

Coding agents helped develop OpenMobileController.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenMobileController on Ko-fi"></a>
