<p align="center"><img src="docs/media/opencontroller-mark.svg" width="76" height="76" alt="OpenController mark"></p>

# OpenController

Use your iPhone or iPad as a wired controller. The desktop app turns taps and swipes into keystrokes or pointer movements. Some games ignore input sent by software.

[Desktop releases](https://github.com/aiexr/OpenController/releases) · [USB setup](docs/usb-quickstart.md)

<p align="center">
  <img src="docs/media/ios-4k.png" width="820" alt="OpenController's iPhone 4K layout with four rhythm pads labeled D, F, J, and K">
</p>

## First USB test

Install the desktop app and [USB helper](desktop/README.md#desktop-app). TestFlight is internal only. To install the app yourself, [build it in Xcode](ios/README.md#build) for iOS 16 or later.

1. Connect your unlocked phone with a USB data cable. Keep OpenController open.
2. Choose **Keyboard** on the computer and **4K** on the phone.
3. Enter the phone's six-digit code and click **Test Input**.
4. Hold **D** on the phone, then let go. Look for **D pressed** and **D released** on the computer. Click **Stop**.

**Test Input** won't type into other apps. **Enable Keyboard** sends keystrokes to the active app and requires Accessibility permission on macOS.

<p align="center">
  <img src="docs/media/desktop-macos.png" width="392" alt="OpenController Mac desktop preview in Keyboard mode, with a pairing field and Test Input and Enable Keyboard buttons">
</p>

If you see **Try without a phone**, click it to preview a switch to Trackpad. **Follow iPhone** is preview-only and requires support on both devices. [Match modes manually on older builds](docs/usb-quickstart.md#match-the-builds).

## Documentation

[Handbook](docs/index.md) · [Input modes](docs/output-modes.md) · [Desktop permissions](desktop/README.md) · [Wired testing](docs/wired-test.md)

## License

[LGPL-3.0](LICENSE). Coding agents helped develop OpenController.

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenController on Ko-fi"></a>
