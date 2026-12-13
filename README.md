<p align="center"><img src="docs/media/opencontroller-mark.svg" width="76" height="76" alt="OpenController mark"></p>

# OpenController

Turn your iPhone or iPad into a wired controller. Start with four rhythm pads, switch to a Taiko drum or an arcade layout, or use the whole screen as a trackpad on your Mac.

[Desktop releases](https://github.com/aiexr/OpenController/releases) · [Build the iOS app](ios/README.md#build) · [Desktop setup](desktop/README.md)

<p align="center">
  <img src="docs/media/ios-4k.png" width="820" alt="OpenController's iPhone 4K layout with four rhythm pads labeled D, F, J, and K">
  <br><sub>4K on iPhone · simulator capture</sub>
</p>

## Get started

1. Open the desktop app and connect your unlocked iPhone or iPad over USB. Follow [desktop setup](desktop/README.md) to install the separate `iproxy` helper.
2. Choose matching modes in both apps. Keyboard offers 4K, 7K, Taiko, IIDX and SDVX layouts; Trackpad and Tablet need their matching phone modes.
3. Enter the on-screen pairing code and try a few presses in **Test Input**. Choose **Enable** when you're ready for OpenController to send input to the app in front.

<p align="center">
  <img src="docs/media/desktop-macos.png" width="392" alt="OpenController Mac desktop preview in Keyboard mode, with a pairing field and Test Input and Enable Keyboard buttons">
  <br><sub>Desktop preview on macOS</sub>
</p>

## Compatibility

The iOS app needs iOS 16+ and is currently in internal beta. You can also [build it from source](ios/README.md#build).

| Desktop build | Input modes |
| --- | --- |
| macOS, Apple silicon | Keyboard; Trackpad, Tablet and MIDI previews |
| Windows, x64 | Keyboard |
| Linux, x64 | Keyboard |

OpenController sends software input through a desktop companion; it does not act as a USB keyboard. Games can handle software input differently. See [desktop setup](desktop/README.md) for permissions and platform requirements.

## Documentation

[Handbook](docs/index.md) · [Input modes and roadmap](docs/output-modes.md) · [Wired testing](docs/wired-test.md)

## License

[LGPL-3.0](LICENSE)

# AI use disclaimer

Coding agents were used to develop this software.
