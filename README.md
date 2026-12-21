<p align="center"><img src="ios/Assets.xcassets/AppIcon.appiconset/OpenMobileController.png" width="76" height="76" alt="OpenMobileController app icon"></p>

# OpenMobileController

Use your iPhone or iPad as a wired controller for rhythm games, or as a MIDI keyboard and drum pad for [FL Studio](desktop/README.md#midi-in-fl-studio).

<img src="docs/media/ios-4k.png" width="820" alt="Four rhythm game keys on an iPhone">

## Installation

- **iPhone or iPad (iOS 16+)** — [Open in TestFlight](https://testflight.apple.com/join/wZzAumdm) or [build the app in Xcode](ios/README.md#build).
- **Mac, Windows or Linux** — [Download the desktop app](https://github.com/aiexr/OpenMobileController/releases) and [install the USB helper](desktop/README.md#desktop-app). Older downloads still use the name **OpenController**.

A full **Android input client** is planned. The [developer preview](android/README.md) only supports four keys (D, F, J, K). You’ll need to build it from source and enable USB debugging.

## Playing a game

1. Open both apps and plug your phone into your computer. Tap **Trust** if asked.
2. Pick a layout on your phone. The one above is **4K**.
3. Choose **Keyboard** on your computer, enter the code from your phone and click **Enable Keyboard**. Switch back to your game.

The four lanes start out as **D F J K**. Open the layout menu and tap **Edit bindings** to change them. Each layout remembers its own keys.

For **Air Bar**, slide across the 16 lanes and swipe up for air. Hold your finger there to sustain it, then swipe down to land.

For analog [SDVX lasers or IIDX scratch](docs/gamepad.md#arcade-layouts), choose **Output → Controller** on your phone and **Gamepad** on your computer. This needs the current desktop source on Windows or Linux.

## Playing in FL Studio

For now, you’ll need the [desktop app from source](desktop/README.md#desktop-app) on Windows or Mac.

Choose **MIDI** on both devices. On Windows, [select a virtual MIDI port](desktop/README.md#midi-in-fl-studio). Enter the pairing code and click **Enable MIDI**. In FL Studio, enable that port under **Options → MIDI settings → Input**. On Mac, look for **OpenMobileController MIDI**.

Select an instrument in the Channel Rack and play it from **Piano**. Tap **− Oct** to go down an octave.

For **Drums**, tap **4 × 4** to change the number of rows and columns. If you’re using FPC, [map the pads](desktop/README.md#midi-in-fl-studio) starting at the bottom left.

[More controls](docs/output-modes.md) · [Handbook](docs/index.md)

## License

[LGPL-3.0](LICENSE). Coding agents helped develop OpenMobileController.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenMobileController on Ko-fi"></a>
