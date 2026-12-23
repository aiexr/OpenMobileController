# Android

[Download OpenMobileController.apk](https://github.com/aiexr/OpenMobileController/releases/download/mobile-v0.2.1/OpenMobileController.apk) · [Desktop client](../desktop/README.md#desktop-app)

## Install and connect

1. On a phone or tablet running Android 11 or newer, open the APK in **Downloads** and tap **Install**. If prompted, allow installs from that browser or file manager. You can turn this permission off afterward.
2. On your computer, download and extract [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools). Open a terminal in the extracted folder.
3. On Android, turn on **Developer options → USB debugging**. Connect a USB data cable and authorize your computer.
4. Forward the app’s port. Run this again whenever you reconnect the cable.

   **Windows PowerShell**

   ```powershell
   .\adb.exe -d forward tcp:47823 tcp:47823
   ```

   **Mac or Linux**

   ```sh
   ./adb -d forward tcp:47823 tcp:47823
   ```

5. Open OpenMobileController on Android and keep it open. In the [desktop client](../desktop/README.md#desktop-app), check **Options → Use existing USB helper** and enter the six-digit code.
6. Choose an [output](../desktop/README.md#connect) and click **Enable**. For 4K, choose **Keyboard → Enable Keyboard**.

Turn off USB debugging when you’re finished. If an older debug build blocks installation, uninstall that build first. Uninstalling clears its settings.

## Controls

Tap the layout name at the top left. **Edit keys** saves bindings for the current layout. Assigning a key that’s already in use swaps the two controls.

- **4K, 7K and Taiko** — Turn on **Slide** to trigger each pad your finger crosses.
- **IIDX and SDVX** — Choose **Settings → Output → Controller** for analog scratch or lasers.
- **Air Bar** — Swipe up for air. Use **Slider I/O** with a [compatible Windows reader](../docs/gamepad.md#air-bar).
- **Orbit** — Touch or slide around the circle. Set **Display Area** on Windows.
- **Gamepad** — Drag either stick and use the D-pad, face buttons and triggers.
- **Tablet** — Set **Tablet Area** on Android and **Display Area** on the computer. Stylus hover needs a compatible device.
- **Trackpad** — Tap with two fingers to right-click or drag them to scroll.
- **MIDI** — Choose **Piano** to shift octaves or **Drums** to change the grid size and first note. [FL Studio setup](../desktop/README.md#midi-in-fl-studio)

## Build

Install JDK 17+, Android SDK Platform 36, Build Tools 35.0.0 and zip. Set ANDROID_HOME if the SDK is outside ~/Library/Android/sdk. From the repository root, run

```sh
bash android/build.sh
```

The debug APK is in android/.build/OpenMobileController-debug.apk. [Android tests](../docs/development.md#android)
