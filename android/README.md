# Android preview

Four pads on Android 11 or newer. **D F J K** supports chords. Each finger holds its original key until it lifts. Leaving the app releases all four keys.

The Android app runs the **server**. The [desktop client](../desktop/README.md) receives input over USB. The preview only includes 4K. The other layouts are planned.

## Build

The [mobile source download](https://github.com/aiexr/OpenMobileController/releases/tag/mobile-v0.2.0) includes the app and build script. From the extracted folder, run the following command with JDK 17+, Android SDK Platform 36, Build Tools 35.0.0 and `zip` installed.

```sh
bash android/build-preview.sh
```

The script writes a debug-signed `android/.build/OpenMobileController-preview.apk`. It looks for the SDK in `~/Library/Android/sdk` on Mac. Set `ANDROID_HOME` or `ANDROID_SDK_ROOT` for another location and `ANDROID_BUILD_TOOLS` for another installed toolset.

## Install and connect

1. Install [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools) on the computer.
2. Turn on USB debugging, plug in the phone and authorize your own computer.
3. Install the APK and forward the USB connection. Skip the first command if you already installed the APK on the phone.

   ```sh
   adb -d install -r android/.build/OpenMobileController-preview.apk
   adb -d forward tcp:47823 tcp:47823
   ```

4. Open **OpenMobileController Preview**. In the desktop client, turn on **Options → Use existing USB helper** and enter the code from the phone.
5. Choose **Keyboard → Enable Keyboard** to play. **Follow device → Test Input** previews the keys without typing.

Keep the phone app open. After reconnecting the cable, run the forwarding command again. Only one helper can use port 47823 at a time.

When finished, run `adb -d forward --remove tcp:47823` and turn off USB debugging if you no longer need it.

[Android bridge checks](../docs/development.md#android)
