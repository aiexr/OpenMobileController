# USB connection

For Android, follow [Connect with ADB](../android/README.md#install-and-connect). The steps below cover iPhone and iPad.

Install OpenMobileController on your computer and your iPhone or iPad (iOS 16+).
[Open in TestFlight](https://testflight.apple.com/join/wZzAumdm) on your iPhone or iPad, or
[build the app in Xcode](../ios/README.md#build) on a Mac.

## Mac (Apple silicon)

1. Install `iproxy` with `brew install libusbmuxd`, then
   [run the desktop app](../desktop/README.md#desktop-app).
2. Connect the unlocked iPhone or iPad with a **data cable**, trust your
   computer if prompted, and keep OpenMobileController in the foreground.
   Leave **Options → Use existing USB helper** off unless you started your own helper.
3. Choose **Keyboard** on the desktop and **4K** on the phone for a first test,
   even with an older iPhone build. Enter the phone's six-digit code and choose
   **Test Input**. Press and hold **D**, then release. The status should change
   from **D pressed** to **D released**. This does not type into another app and
   does not require Accessibility.
4. Select **Stop** when finished. **Enable Keyboard** is a separate opt-in for
   sending keys to the foreground app and requires Accessibility on macOS.

If the phone says **Paused**, tap its USB status and choose **Connect**. If
Test Input cannot pair, check the code, data cable, and **Keyboard + 4K**
selection before changing permissions. Accessibility will not fix pairing.

## Match the builds

| What you have | How to test |
| --- | --- |
| Desktop and iPhone builds that both include Follow device | Select **Follow device → Test Input**. Change layouts on the phone, then choose **Test Input** again to reuse the masked code. Follow device never enables live output. |
| New desktop companion, no phone | Click **Options → Try without a phone**. It previews a sample Keyboard input, then a Trackpad reconnect, without opening USB or sending input to another app. |

## Scripted check from source (no phone or desktop window)

From the repository root on Mac or Linux, with Python 3.10 or newer (no Tk,
dependencies, driver, or phone needed):

```sh
out="$(mktemp -d)"
python3 desktop/build_portable.py --output "$out"
python3 desktop/smoke_monitor.py "$out/open-mobile-controller-monitor.pyz"
```

Expected: `Packaged monitor: offline demo and Stop; synthetic USB mode discovery, input, layout switch, reconnect, and Stop passed.`
It exercises the actual portable monitor with a simulated Tablet and Trackpad,
including switching layouts and reconnecting. It does not install or run the native app.
