# Building and checking OpenMobileController

Run these commands from the repository root. The desktop and pairing checks use Python 3.10 or newer. On Windows, use `py -3` in place of `python3`.

## Desktop

```sh
python3 -m unittest discover -s desktop -v
python3 desktop/build_portable.py --output desktop/dist
python3 desktop/dist/open-mobile-controller.pyz --help
python3 desktop/smoke_portable.py desktop/dist/open-mobile-controller.pyz
python3 desktop/smoke_monitor.py desktop/dist/open-mobile-controller-monitor.pyz
```

The [desktop workflow](../.github/workflows/open-controller-desktop.yml) builds native packages on Windows, Linux and macOS. Windows and Linux launch the packaged GUI. macOS verifies the image and mounts it read-only. The workflow discards the packages. Its Mac build has an ad hoc signature and lacks notarization.

Before distributing native builds, review [library redistribution terms](../THIRD_PARTY_NOTICES.md), include matching source and notices, and complete platform signing and notarization. Keep the Windows executable and its accompanying files together.

## iPhone and iPad

The [iOS project](../ios/README.md#build) needs Xcode. For an unsigned compile and local Swift checks on Mac, run the following commands.

```sh
out="$(mktemp -d)"
xcodebuild -project ios/OpenMobileController.xcodeproj -scheme OpenMobileController \
  -destination 'generic/platform=iOS' -configuration Debug -jobs 1 \
  -derivedDataPath "$out/dd" CODE_SIGNING_ALLOWED=NO ALWAYS_SEARCH_USER_PATHS=NO build
./ios/Tests/check-preview-mode-wire.sh
swiftc ios/Sources/TaikoGeometry.swift ios/Tests/TaikoGeometryTests.swift -o "$out/taiko"
"$out/taiko"
swiftc ios/Sources/TaikoGeometry.swift ios/Sources/RhythmBindings.swift ios/Sources/AirBar.swift ios/Tests/RhythmTests.swift -o "$out/rhythm"
"$out/rhythm"
swiftc ios/Sources/PointerGeometry.swift ios/Tests/PointerGeometryTests.swift -o "$out/pointer"
"$out/pointer"
swiftc ios/Sources/MIDIGeometry.swift ios/Tests/MIDIGeometryTests.swift -o "$out/midi"
"$out/midi"
```

The wire check pairs Swift fixtures with the Python receiver. It covers fragmented frames, partial codes and older pairing messages. For physical devices, see [USB checks](usb-quickstart.md).

## Android

[Build the APK](../android/README.md#build), then run `bash android/test-bridge.sh --socket` to check all layouts and exercise pairing, heartbeat and shutdown on loopback. Omit `--socket` for the layout and protocol fixtures alone.

For a signed build, set OMC_ANDROID_KEYSTORE to an absolute keystore path and supply OMC_ANDROID_KEY_PASSWORD through the environment. Run `bash android/build.sh --release`. The script requires the openmobilecontroller alias and uses the same password for the key and store.

## Recording in FL Studio

1. [Connect in MIDI mode](../desktop/README.md#midi-in-fl-studio). Open an empty pattern, select an instrument and set **Global Snap** to **None**.
2. Record **Notes** into the Piano roll with step recording off. Play eight short taps and a two-note chord in one bar.
3. Check for eight individual notes followed by two overlapping notes. Each note should end when the finger lifts.
4. After recording, hold a note and click **Stop** in the desktop client. Repeat by disconnecting the phone. The note should stop in both cases.
