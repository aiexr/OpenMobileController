# iOS controller

OpenController sends button presses from an iPhone or iPad to the desktop companion. The app has five landscape layouts:

| Layout | Keys |
| --- | --- |
| 4K | D F J K |
| 7K | S D F Space J K L |
| Taiko | Head: F (left), J (right). Rim: D (left), K (right). |
| IIDX | Seven staggered keys: S D F Space J K L. Scratch: Q/E. |
| SDVX | BT: D F J K. FX: C/M. Left laser: Q/E. Right laser: U/O. |

Fingers stay assigned to the pad where they landed. Taiko uses a bottom-centered half drum: hit the red head or blue rim on either side. The area outside the drum does not send input. Multiple pads can be held together. **Slide: Off** keeps each finger on its first pad until lift. Turn **Slide: On** to hit every pad the finger crosses in order. The app remembers the setting separately for each layout.

## Build

Open `OpenController.xcodeproj` in Xcode. The project targets iOS 16+. To install on a device, choose your own development signing team and an available bundle identifier. To compile without signing, run from this directory:

```sh
out="$(mktemp -d)"
xcodebuild -project OpenController.xcodeproj -scheme OpenController \
  -destination 'generic/platform=iOS' -configuration Debug -jobs 1 \
  -derivedDataPath "$out/dd" CODE_SIGNING_ALLOWED=NO \
  ALWAYS_SEARCH_USER_PATHS=NO build
```

## Connect

1. Connect the unlocked device by USB and trust the computer if prompted.
2. Open the app and leave it in the foreground. It listens on device loopback port `47823`.
3. Use the desktop companion's USB forwarding setup to reach that port and enter the six-digit code shown on the phone. The code changes when the app session restarts. Pads send no events until the status shows **USB companion connected**.

This is not USB keyboard emulation: a desktop process must forward the connection and translate presses into OS input events. There is no LAN, Bluetooth, background play, or custom layout import in this build. USB forwarding and touch latency must still be verified on physical devices.

To run the Taiko geometry checks on a Mac, from this directory:

```sh
out="$(mktemp -d)"
swiftc Sources/TaikoGeometry.swift Tests/TaikoGeometryTests.swift -o "$out/taiko-tests"
"$out/taiko-tests"
```

## Arcade controls

For IIDX, turn a finger around the scratch pad. To swap its side without changing the key map, open the layout menu while in IIDX and choose **Turntable: Move Right** or **Turntable: Move Left**.

For SDVX, select **Laser mode** from the layout menu. **Swipe** sends relative pulses as you drag horizontally. **Lever** sends repeated pulses while held off center and returns to center on release. **Laser sensitivity** is also saved. The left and right controls work independently of each other and the note pads. There is no Absolute or Assist mode: this build sends key presses, not analog or absolute axes. Bind the keys from the table in the destination game. Compatibility and timing vary by game and host; rotary timing has not been measured on hardware.
