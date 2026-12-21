# Wired test

The first build tests an iPhone sending key edges to a desktop over a data cable. It does not make the iPhone enumerate as a hardware USB keyboard.

## Wire protocol

The app listens on device loopback port 47823 while it is open. The desktop companion connects to a loopback port forwarded over a trusted USB connection. There is no LAN discovery or fallback in this build.

Messages are ASCII lines ending in LF. The companion sends `OC1 <token>` first, using the six-digit code shown by the app. For keyboard layouts, the app answers `OK` or closes the connection. After pairing, the device can send:

| Message | Meaning |
| --- | --- |
| `D KeyD` | Press a physical key. |
| `U KeyD` | Release it. |
| `R` | Release every held key. |
| `P` | Heartbeat, with no input effect. |

This prototype supports `KeyA` through `KeyZ` and `Space`. The companion releases held keys if the session ends or stops responding. The token is session pairing for the local USB path, not authentication for an internet-facing service.

### MIDI

The MIDI layout answers a valid `OC1` or preview `OCA` request with `OK midi`. Only MIDI and Follow iPhone preview accept that response. A note uses `D Piano60` or `D Drum36` for press and the corresponding `U` for release. Pitches are decimal 0–127 without leading zeros. Heartbeat and reset work as above. Changing instruments or transposing while holding notes sends `R` without re-pairing. Desktop MIDI also accepts the older keyboard handshake and translates physical keys separately.

Orbit uses `OCT <code>` with `OK`, or `OK orbit` for Follow iPhone. A snapshot has up to ten `T id x y` lines followed by `F`. IDs are unique digits 0–9 and stay assigned until lift. Coordinates run from 0 to 9999 across the square around the circle. Omitted fingers lift when the snapshot ends. A lone `F` lifts all fingers. `R` clears contacts. Between snapshots, `P` refreshes stationary contacts every 33 ms.

## What to measure

1. Start in the receiver's dry-run mode. Turn off Wi-Fi and Bluetooth, plug in a data cable, pair, and confirm the receiver sees both press and release.
2. Hold D and J, tap F and K repeatedly, and let go in the opposite order. Repeat with the 7K center lane held. The input log should match every edge in order.
3. Unplug while holding a chord and verify it clears. Also check app backgrounding, changing layout, and reconnecting.
4. Only then opt in to emitting input on your own computer. Repeat in the target game and compare with a wired keyboard; log missed events and measure end-to-end delay across repeated trials rather than quoting the USB round-trip time as game latency.

There is no verified physical USB, Windows game support, or latency result yet.
