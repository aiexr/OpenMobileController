# Gamepad mode

Select **Gamepad** in the mobile layout menu. The landscape deck has ABXY, a four-button D-pad, two analog sticks, LB/RB, digital LT/RT, and Back/Start. Each finger owns the control it touches first. A stick starts centered at the finger's landing point and moves on both axes as you drag; lift to center it. Buttons stay held until you lift, even if you slide across another control. Use separate fingers to combine controls, including D-pad directions. Per-layout **Tap haptics** are optional.

## Desktop app

1. Connect your device over USB. On Android, [forward the port with ADB](../android/README.md#install-and-connect). On iPhone or iPad, tap **Trust** if prompted.
2. Open the [desktop app](../desktop/README.md#desktop-app). For Apple devices it starts `iproxy` if installed. If you already forward local port `47823` to the phone, check **Options → Use existing USB helper**.
3. Choose **Gamepad**, enter the six-digit code from the phone, and click **Test Input**. Press a button or move a stick to see it on your computer.

Mac supports preview only. Windows uses vJoy device 1. On Linux, click **Stop**, re-enter the code, and click **Enable Gamepad** to play. The Linux package includes `evdev`; live output requires write access to `/dev/uinput`. Preview does not. None of the native packages require a separate Python installation.

## Arcade layouts

Pick **SDVX** or **IIDX**, open **Settings** on Android or tap the sliders on iOS and choose **Output → Controller**. On the desktop choose **Gamepad**, enter the code and click **Enable Gamepad**. Switching from Keyboard to Controller requires reconnecting. Switch back to Keyboard to show **Edit keys** or **Edit bindings**.

On Windows, configure [vJoy](https://github.com/shauleiz/vJoy) device 1 with X and Y axes and at least seven buttons. The receiver looks for `vJoyInterface.dll` in `%ProgramFiles%\vJoy\x64`. For the full Gamepad layout, enable Rx and Ry and 14 buttons. On Linux, use the uinput setup below.

| Control | Gamepad input |
| --- | --- |
| IIDX turntable | Left stick X |
| IIDX keys 1–7 | A, B, X, Y, LB, RB, LT |
| SDVX VOL-L and VOL-R | Left stick X and Y |
| SDVX BT-A through BT-D | A, B, X, Y |
| SDVX FX-L and FX-R | LB, RB |

Use the game's rotary or analog scratch setting. The axes wrap continuously and keep their position when you lift. For SDVX choose **Laser mode → Swipe** to drag sideways or **Turn** to rotate a knob. OpenMobileController presents a generic controller. Games that require a specific USB device identity may not recognize it.

## Air Bar

Choose **Air Bar** on your phone. Drag across the lanes. Swipe up for air, hold for sustained air and swipe down to land. In **Keyboard** output each column sends a key, and air sends Space by default.

For a compatible Windows slider reader, close other slider senders. Choose **Output → Slider I/O** on the phone, then **Air Bar → Enable Air Bar** on the desktop after entering the code. This uses the [Brokenithm shared input format](https://github.com/tindy2013/Brokenithm-Android-Server/blob/master/src/struct.h). It requires a compatible reader and does not enumerate as a physical USB HID or serial arcade controller. It sends touch on/off for 32 cells and derives six air levels from swipe height. There is no hardware pressure sensing or light feedback.

The USB companion requests `OCS <code>` and expects `OK`. Follow device detects `OK slider`. Each snapshot is `S XXXXXXXX YY`, with eight uppercase hex digits for 32 cells starting at the upper right and two for the six low-to-high air bits. Heartbeats use `P`. Reset (`R`) and disconnect clear player input.

## Command line (optional)

For the Python 3.10+ receiver, set up [USB forwarding](../desktop/README.md) from IPv4 loopback to port `47823` on the phone. Leave the app in the foreground. From the repository root, run:

```sh
python3 desktop/open_controller_gamepad.py
```

Enter the six-digit code shown on the phone. Preview works on Linux, macOS, and Windows with Python 3.10 or newer. It prints only validated button and stick lines and does not create a virtual device. Use `--port` if your local USB forward uses a different port. Switching to a different mode or backgrounding the phone ends the session; run the matching companion again to reconnect. Touches held before pairing are not carried into the new session.

### Live controller output from the command line

```sh
python3 desktop/open_controller_gamepad.py --emit-gamepad
```

Windows needs the vJoy setup above. On Linux, install Python `evdev` and ensure the current process can access `/dev/uinput`. After the phone accepts the pairing code, the Linux companion creates one **OpenMobileController Gamepad** virtual device. It reports generic Linux gamepad controls, not another controller's identity. There is no keyboard or mouse fallback. The CLI does not install software, change permissions, or elevate itself.

On Linux, ABXY map to `BTN_SOUTH/EAST/WEST/NORTH`; shoulders and digital triggers use `BTN_TL/TR/TL2/TR2`; Back and Start use `BTN_SELECT/START`. The left stick is `ABS_X/Y`, the right stick is `ABS_RX/RY`, and the D-pad is `ABS_HAT0X/Y` (`-1`, `0`, `1`; opposite directions on one axis cancel). Both axes of a stick update in the same input report. No stick-click buttons, analog triggers, or force feedback are exposed. See the [Linux gamepad input specification](https://www.kernel.org/doc/html/latest/input/gamepad.html) and [python-evdev uinput documentation](https://python-evdev.readthedocs.io/en/stable/tutorial.html#injecting-input).

## OCG wire protocol

The desktop makes one TCP connection to `127.0.0.1` through the USB forward. The foreground app accepts at most one peer at a time. No LAN listener, discovery, or alternate transport is used. The desktop writes `OCG <code>\n`, where `<code>` is exactly six ASCII digits (leading zeroes allowed). The phone must answer exactly `OK\n`. Keyboard (OC1) and pointer (OC2) sessions do not pair with this CLI. This pairing is for the trusted local USB path, not a remote authentication service.

After pairing, only the phone sends lines. Lines are ASCII with LF, exactly one space between fields, and at most 17 bytes before LF:

| Line | Meaning |
| --- | --- |
| `B A 1`, `B A 0` | Press or release one of `A B X Y LB RB LT RT BACK START UP DOWN LEFT RIGHT`. |
| `J L -32767 32767` | Set X and Y together for stick `L` or `R`. Each value is an integer in `[-32767, 32767]`; positive is right/down. `0` is center. No plus sign, leading zeroes, or negative zero. |
| `P` | Heartbeat; no output. |
| `R` | Neutralize and end the session. |

The device starts neutral. Releasing or cancelling touches, changing the deck's layout, or hiding/showing the header neutralizes affected controls without dropping the connection. A mode switch or backgrounding closes the connection. `R`, EOF, a bad frame, a timeout, or stopping the receiver neutralizes the virtual gamepad and closes it. The idle limit is 15 seconds without a complete line by default; once a line starts, it has at most two seconds to complete. The pairing reply also has a five-second overall deadline.

## Validation

From the repository root, `python3 -m unittest discover -s desktop -p test_gamepad.py -v` exercises the CLI using loopback and fake uinput, with no input device creation. The [iOS geometry test](../ios/README.md#trackpad-and-tablet) also checks OCG formatting and stick math. These tests do not establish physical USB behavior, actual Linux device access or recognition, or the feel of the touch deck on an iPhone.
