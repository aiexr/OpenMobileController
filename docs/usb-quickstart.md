# First USB test

You need OpenMobileController on both ends. TestFlight is invite-only. If you have the source, [build it in Xcode](../ios/README.md#build)
and sign it for your own iPhone or iPad (iOS 16+). A desktop download alone
cannot turn your phone into a controller.

## Mac (Apple silicon)

1. Open the DMG and copy `OpenMobileController.app` to Applications. For an older
   ZIP, extract it first. Launch the copy. The native preview needs no Python.
   It is ad-hoc signed and lacks notarization. If macOS blocks it, keep
   Gatekeeper enabled and check the source of your copy.
2. Install the separate USB helper if it isn't already installed:
   `brew install libusbmuxd`. Connect an unlocked phone with a **data cable**,
   trust your computer if prompted, and keep OpenMobileController in the foreground.
   The desktop app starts the local helper when you test; leave **Options → Use existing
   USB helper** off unless you started your own helper.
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
| Mac native USB preview built from `85f71be` + older iPhone build | Select the matching mode manually. For the first test, use **Keyboard + 4K**. |
| Desktop and iPhone builds that both include Follow iPhone | Select **Follow iPhone → Test Input**. Change layouts on the phone, then choose **Test Input** again to reuse the masked code. Follow iPhone never enables live output. |
| Earlier Windows x64 EXE / Linux x64 GUI tarball | Start with explicit **Keyboard + 4K**, with a working local USB helper. These older downloads do not include Follow iPhone. [Host setup and other modes](../desktop/README.md#desktop-app). |
| New desktop companion, no phone | Click **Options → Try without a phone**. It previews a sample Keyboard input, then a Trackpad reconnect, without opening USB or sending input to another app. |

The matching native Windows/Linux builds and public iPhone distribution are
not established by this preview. Native window startup and physical USB were
not confirmed for the exact `85f71be` Mac ZIP.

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
