# Original design brief

This document predates the mobile apps. See [input modes](output-modes.md) for current support.

An iPhone can be whatever controller its owner lays out. Make a layout, map its controls to a desktop input device, then upload it so other people can download and remix it. Start wired: iPhone sends touch events over USB to a Windows or Mac companion, which presents the chosen input type to the game.

## Layouts and outputs are separate

A layout describes what the player touches: buttons, pads, sliders, or a scratch/turn zone. A mapping describes what the game receives: keyboard keys, relative mouse movement, or supported virtual gamepad buttons and axes. Keep mappings editable per game, so the same layout can work with different hosts and bindings. Share layouts as versioned data, not executable scripts or macros. Start with import/export, then add a community gallery where people can publish, discover, and remix layouts.

| Starter layout | Input to prove |
| --- | --- |
| IIDX | Seven keys, scratch in both directions, and simultaneous holds and repeats. |
| SDVX | Four BT, two FX, and two independent laser controls; bind to the inputs the host player accepts. |
| osu! | A configurable pointer surface; compare absolute positioning with relative mouse movement, plus independent tap buttons. |
| Orbit | Eight outer buttons as a starter; a full layout adds simultaneous inner-ring touch zones and slides, which need a host input mode that accepts them. Prioritize an iPad-size canvas for the full layout. |
| ONGEKI | Six color buttons, two side hits, and a horizontal lever. Test whether a spring-centered slider and large edge pads are comfortable on iPad while holding other inputs. |
| pop’n music | Nine large buttons in the arcade’s staggered layout, mapped to separate keys. |
| Taiko | Four large zones for left/right center and rim; test fast alternating hits and simultaneous touches. |
| Fighting games | One all-button layout: directions on the left, Up under the thumb, and interchangeable four-button (Tekken-style) or six-button (Street Fighter Classic-style) action banks. |

## First milestone: real wired input

Prove one USB-connected iPhone on Windows with a desktop companion. Use the IIDX layout to send key-down and key-up directly from multitouch. Check fast repeats, chords, jitter, missed events, and automatic release of held keys when disconnected. Compare in the actual game against a wired keyboard. Explore Apple device USB transport through usbmux first; USB tethering is a possible fallback. Neither path makes the phone itself enumerate as a USB keyboard.

Keep the layout schema and input messages independent of operating system. Test iOS to Windows first, then add a Linux companion using uinput. macOS is still a host target. Android is a phone client target; evaluate its wired transport separately rather than assuming the iOS method ports over. Do not claim game compatibility or latency numbers until measured. Keep gameplay input local; the layout gallery should never sit in the timing path.

## Desktop editor

Use [OpenTabletDriver](https://github.com/OpenTabletDriver/OpenTabletDriver) as the reference: a native utility with a visible active area, selectable output modes, and direct bindings. Show the selected phone and layout, a live view of which controls are pressed, and the binding for the selected control. Keep the layout gallery separate from the editor and from the input process.

## Platform UI

- iOS and iPadOS: use system Liquid Glass for chrome such as pairing, layout selection, and settings on supported systems. Keep the play surface opaque with clear press states. Use native material or a solid surface for older systems and Reduce Transparency.
- Android: use Jetpack Compose with Material 3 for pairing, the editor, and settings. Keep the input surface visually consistent with iOS rather than copying glass.
- Windows, Linux, and macOS: share the same compact layout-and-bindings editor. Qt Widgets are a candidate for the real desktop utility; respect the host theme and keep input adapters separate. The current Tk input monitor is a test tool, not that editor.
