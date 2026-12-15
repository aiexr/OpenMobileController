<p align="center"><img src="docs/media/opencontroller-mark.svg" width="76" height="76" alt="OpenController mark"></p>

# OpenController

Use your iPhone or iPad as a wired controller. The desktop app turns taps into keystrokes. The phone doesn't act as a hardware keyboard, so some games may ignore its input.

[Desktop releases](https://github.com/aiexr/OpenController/releases) · [Build the iOS app](ios/README.md#build) · [Desktop setup](desktop/README.md#desktop-app)

<p align="center">
  <img src="docs/media/ios-4k.png" width="820" alt="OpenController's iPhone 4K layout with four rhythm pads labeled D, F, J, and K">
</p>

## First USB test

You'll need both apps and the separate [`iproxy` USB helper](desktop/README.md#desktop-app). The iOS app requires iOS 16 or later. TestFlight is internal only, so you may need to [build it in Xcode](ios/README.md#build).

1. Connect your unlocked device with a USB data cable. Keep OpenController open on both devices.
2. Choose **Keyboard** on the computer and **4K** on the phone.
3. Enter the phone's six-digit code on the computer and click **Test Input**.
4. Hold **D**, then let go. Check for **D pressed** and **D released** on the computer. Click **Stop**.

**Test Input** won't type into other apps. To send keys to the active app, enter the code again and choose **Enable Keyboard**. On macOS, this requires Accessibility permission.

<p align="center">
  <img src="docs/media/desktop-macos.png" width="392" alt="OpenController Mac desktop preview in Keyboard mode, with a pairing field and Test Input and Enable Keyboard buttons">
</p>

On builds with **Try without a phone**, use it to preview a Keyboard-to-Trackpad switch offline. With compatible apps on both devices, **Follow iPhone** detects the mode for preview. [Check which USB setup to use](docs/usb-quickstart.md#match-the-builds).

## Compatibility

The Apple silicon Mac, Windows x64 and Linux x64 builds support **Keyboard** with [4K, 7K, Taiko, IIDX and SDVX layouts](ios/README.md). The Mac app also previews Trackpad, Tablet and MIDI. For Trackpad and Tablet, choose the same mode on both devices.

The [desktop source](desktop/README.md#desktop-app) also supports optional pointer output and experimental Gamepad previews. The [Android sender](android/README.md) is a separate 4K developer preview.

[Handbook](docs/index.md) · [Input modes](docs/output-modes.md) · [Wired testing](docs/wired-test.md)

## License

[LGPL-3.0](LICENSE). Coding agents helped develop OpenController.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenController on Ko-fi"></a>
