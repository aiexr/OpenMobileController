<p align="center"><img src="docs/media/opencontroller-mark.svg" width="76" height="76" alt="OpenController mark"></p>

# OpenController

A wired controller for iPhone and iPad, built for low-latency input.

[First USB test](docs/usb-quickstart.md) · [Desktop releases](https://github.com/aiexr/OpenController/releases) · [Build the iOS app](ios/README.md#build)

<p align="center">
  <img src="docs/media/ios-4k.png" width="820" alt="OpenController's iPhone 4K layout with four rhythm pads labeled D, F, J, and K">
</p>

## Get started

For a first test, choose **Keyboard** on the desktop and **4K** on the iPhone.
Enter the phone's six-digit code, click **Test Input**, and hold and release
**D**. Look for **D pressed**, then **D released**. This never sends input to
other apps. On a desktop build with the demo, **Try without a phone** shows a simulated mode switch and reconnect. [USB helper setup, build matching, and a no-phone check](docs/usb-quickstart.md).

<p align="center">
  <img src="docs/media/desktop-macos.png" width="392" alt="OpenController Mac desktop preview in Keyboard mode, with a pairing field and Test Input and Enable Keyboard buttons">
</p>

## Compatibility

The iPhone app requires iOS 16+ and is in internal beta, not a public
TestFlight download. If you don't have it, [build it in Xcode](ios/README.md#build).
Earlier Windows/Linux downloads and older phone builds use explicit matching
modes. **Follow iPhone** requires support on both ends and is preview-only.
See the [build matrix](docs/usb-quickstart.md#match-the-builds).

OpenController sends software input through a desktop companion; it does not act as a USB keyboard. Games can handle software input differently. See [desktop setup](desktop/README.md) for permissions and platform requirements.

## Documentation

[Handbook](docs/index.md) · [Input modes and roadmap](docs/output-modes.md) · [Wired testing](docs/wired-test.md)

## License

[LGPL-3.0](LICENSE)

<a href="https://ko-fi.com/aiexr"><img src="docs/media/ko-fi.png" width="145" alt="Support OpenController on Ko-fi"></a>

# AI use disclaimer

Coding agents were used to develop this software.
