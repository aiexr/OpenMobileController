<p align="center"><img src="ios/Assets.xcassets/AppIcon.appiconset/OpenMobileController.png" width="76" height="76" alt="OpenMobileController app icon"></p>

# OpenMobileController

Use your iPhone or iPad as a wired controller for rhythm games, or as a MIDI keyboard and drum pad for [FL Studio](desktop/README.md#midi-in-fl-studio).

<img src="docs/media/ios-4k.png" width="820" alt="Four rhythm game keys on an iPhone">

## Installation

- **iPhone or iPad (iOS 16+)** — [Open in TestFlight](https://testflight.apple.com/join/wZzAumdm) or [build the app in Xcode](ios/README.md#build).
- **Mac, Windows or Linux** — [Run the desktop app from source](desktop/README.md#desktop-app) with Python 3.10 or newer, Tk and the USB helper (`iproxy`).

A full **Android input client** is planned. The [developer preview](android/README.md) only supports four keys (D, F, J, K). You’ll need to build it from source and enable USB debugging.

## Playing a game

**Playing online?** Tablet mode hasn’t been tested while playing osu! online. None of the input modes have been reviewed or tested with anti-cheat software, so it’s unclear whether they’ll trigger it.

1. Open both apps and plug your phone into your computer. Tap **Trust** if asked.
2. Pick a layout on your phone. The one above is **4K**.
3. Choose **Keyboard** on your computer, enter the code from your phone and click **Enable Keyboard**. Switch back to your game.

The four lanes start out as **D F J K**. Tap **Edit bindings** in the top bar, pick a lane and choose its new key. Tap **Save**. Each layout remembers its own keys. On TestFlight build 13, tap **4K → Edit bindings**.

For **Air Bar**, slide across the 16 lanes and swipe up for air. Hold your finger there to sustain it, then swipe down to land.

For analog [SDVX lasers or IIDX scratch](docs/gamepad.md#arcade-layouts), open the layout settings and choose **Output → Controller** on your phone and **Gamepad** on your computer. Live controller output works on Windows and Linux.

For games with a circular playfield and touchscreen support, try [**Orbit**](desktop/README.md#orbit). Choose it on both devices, then open **Display Area** on Windows and draw a square around the circle. Orbit sends each finger as a separate touch. It’s experimental and currently requires an iOS build from source.

## Playing in FL Studio

MIDI output works on Windows and Mac.

Choose **MIDI** on both devices. On Windows, [select a virtual MIDI port](desktop/README.md#midi-in-fl-studio). Enter the pairing code and click **Enable MIDI**. In FL Studio, enable that port under **Options → MIDI settings → Input**. On Mac, look for **OpenMobileController MIDI**.

Select an instrument in the Channel Rack and play it from **Piano**. Tap **− Oct** to go down an octave.

For **Drums**, tap **4 × 4** to change the number of rows and columns. If you’re using FPC, [map the pads](desktop/README.md#midi-in-fl-studio) starting at the bottom left.

## Playing osu! with Apple Pencil

**Tablet** mode is designed for **Apple Pencil on iPad**. You can use it to aim in osu! on a Mac or Windows PC. A finger works too, including on iPhone.

Choose **Tablet** on both devices. On your iPad, **Tablet Area** sets how far you move the Pencil. On your computer, **Display Area** sets which part of the screen you can reach. Enter the pairing code and click **Enable Tablet**.

If your iPad and Pencil support hover, turn on **Follow Pencil hover** in the Tablet settings to aim without touching the screen. Touching down holds the left mouse button until you lift the Pencil.

If the cursor looks choppy, try **Temporal**. If it shakes when you hold still, try **Radial Follow**. These [optional filters](desktop/README.md#tablet-filters) are based on ideas from [shmkle](https://github.com/shmkle/TemporalResampler) and [AbstractQbit](https://github.com/AbstractQbit/AbstractOTDPlugins/tree/master/RadialFollow) for OpenTabletDriver.

[More controls](docs/output-modes.md) · [Handbook](docs/index.md)

## License

[LGPL-3.0](LICENSE) · [Third-party notices](THIRD_PARTY_NOTICES.md)

Coding agents helped develop OpenMobileController.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenMobileController on Ko-fi"></a>
