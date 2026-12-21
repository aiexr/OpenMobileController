# OpenMobileController for Android

Developer preview: four landscape pads (D, F, J, K) and the same OC1 pairing code as the iOS sender. Multiple fingers can hold different pads. Each finger stays on the pad it started on until it lifts. Lifting a finger releases its key; cancellation or leaving the app releases all input. This is a companion-controlled input surface, not a USB keyboard device.

## Build

Requires JDK 17+, Android SDK Platform 36, SDK Build Tools 35.0.0, `zip`, and a connected device only when you are ready to try it. No Gradle or emulator is needed.

```sh
bash android/build-preview.sh
bash android/test-bridge.sh
```

The build writes `android/.build/OpenMobileController-preview.apk` and verifies its developer-only debug signature. Use `ANDROID_HOME` or `ANDROID_SDK_ROOT` if your SDK is not in the default Mac location. Set `ANDROID_BUILD_TOOLS` to select another installed matching toolset. The test script uses only the JDK; add `--socket` on a machine allowed to open loopback sockets to also check real transport, heartbeat, and shutdown.

## Connect over USB

Only enable USB debugging on a device you control and trust. This preview makes no server reachable on the phone's LAN; it binds only to device IPv4 localhost. Forward one port over your attached, authorized USB device. The app must remain in the foreground.

```sh
adb -d install -r android/.build/OpenMobileController-preview.apk
adb -d forward tcp:47823 tcp:47823
python3 desktop/open_controller.py --dry-run --port 47823
```

Open **OpenMobileController Preview** on Android and enter its six-digit code into the desktop prompt. Check for down/up pairs, including multiple simultaneous fingers. The desktop CLI's existing `--emit-keys` opt-in enables live output on supported desktop systems. Do not run iOS `iproxy` on the same port while using this bridge. When finished, remove the forward with `adb -d forward --remove tcp:47823` and turn off USB debugging if you no longer need it.

This preview has not been installed or physically exercised. No Play Store build, Linux sender, pointer/gyro, MIDI UI, editable layouts, or wireless mode is included.

## Linux tablet follow-up

Reuse the existing physical key bindings and layout definitions (start with [4K](../layouts/mania-4k.oclayout.json)) and keep the same OC1 authentication and release semantics. A native touch view must distinguish finger IDs, clear state on interruption, and separate input from the protocol. Linux will need its own explicit transport; `adb forward` applies to Android only. Design that transport separately before exposing a listener on anything other than loopback.
