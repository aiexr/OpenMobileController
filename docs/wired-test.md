# Wired test

The first build tests an iPhone sending key edges to a desktop over a data cable. It does not make the iPhone enumerate as a hardware USB keyboard.

## Wire protocol

The app listens on device loopback port 47823 while it is open. The desktop companion connects to a loopback port forwarded over a trusted USB connection. There is no LAN discovery or fallback in this build.

Messages are ASCII lines ending in LF. The companion sends `OC1 <token>` first, using the six-digit code shown by the app. The app answers `OK` or closes the connection. After pairing, the device can send:

| Message | Meaning |
| --- | --- |
| `D KeyD` | Press a physical key. |
| `U KeyD` | Release it. |
| `R` | Release every held key. |
| `P` | Heartbeat, with no input effect. |

This prototype supports `KeyA` through `KeyZ` and `Space`. The companion releases held keys if the session ends or stops responding. The token is session pairing for the local USB path, not authentication for an internet-facing service.

## What to measure

1. Start in the receiver's dry-run mode. Turn off Wi-Fi and Bluetooth, plug in a data cable, pair, and confirm the receiver sees both press and release.
2. Hold D and J, tap F and K repeatedly, and let go in the opposite order. Repeat with the 7K center lane held. The input log should match every edge in order.
3. Unplug while holding a chord and verify it clears. Also check app backgrounding, changing layout, and reconnecting.
4. Only then opt in to emitting input on your own computer. Repeat in the target game and compare with a wired keyboard; log missed events and measure end-to-end delay across repeated trials rather than quoting the USB round-trip time as game latency.

There is no verified physical USB, Windows game support, or latency result yet.
