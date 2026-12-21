<p align="center"><img src="docs/media/opencontroller-mark.svg" width="76" height="76" alt="OpenController mark"></p>

# OpenController

Use your iPhone or iPad as a wired controller for rhythm games, or as a MIDI keyboard and drum pad for [FL Studio](desktop/README.md#midi-in-fl-studio).

<img src="docs/media/ios-4k.png" width="820" alt="Four rhythm game keys on an iPhone">

## Installation

- **iPhone or iPad** — [Build the app in Xcode](ios/README.md#build) for iOS 16 or later. TestFlight is invite-only.
- **Mac, Windows or Linux** — [Download the desktop app](https://github.com/aiexr/OpenController/releases) and [install the USB helper](desktop/README.md#desktop-app).

## Playing a game

1. Open both apps and plug your phone into your computer. Tap **Trust** if asked.
2. On your phone, choose **4K**, **7K**, **Taiko**, **IIDX** or **SDVX**.
3. Choose **Keyboard** on your computer, enter the code from your phone and click **Enable Keyboard**. Switch back to your game.

For 4K, set the lanes in your game to **D F J K**, from left to right.

## Playing in FL Studio

For now, you’ll need the [desktop app from source](desktop/README.md#desktop-app) on Windows or Mac.

Choose **MIDI** on both devices. On Windows, [select a virtual MIDI port](desktop/README.md#midi-in-fl-studio). Enter the pairing code and click **Enable MIDI**. In FL Studio, enable that port under **Options → MIDI settings → Input**. On Mac, look for **OpenController MIDI**.

Select an instrument in the Channel Rack and play it from **Piano**. Tap **− Oct** to go down an octave.

For **Drums**, tap **4 × 4** to change the number of rows and columns. If you’re using FPC, [map the pads](desktop/README.md#midi-in-fl-studio) starting at the bottom left.

[More controls](docs/output-modes.md) · [Android preview](android/README.md) · [Handbook](docs/index.md)

## License

[LGPL-3.0](LICENSE). Coding agents helped develop OpenController.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenController on Ko-fi"></a>
