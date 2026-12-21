#!/bin/sh
set -eu

root=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/opencontroller-wire.XXXXXX")
trap 'rm -rf "$work"' EXIT HUP INT TERM

swiftc -module-cache-path "$work/modules" \
  "$root/ios/Sources/TaikoGeometry.swift" \
  "$root/ios/Sources/RhythmBindings.swift" \
  "$root/ios/Sources/LayoutPicker.swift" \
  "$root/ios/Sources/Orbit.swift" \
  "$root/ios/Sources/AirBar.swift" \
  "$root/ios/Sources/MIDIGeometry.swift" \
  "$root/ios/Sources/PointerGeometry.swift" \
  "$root/ios/Tests/PreviewModeWire.swift" -o "$work/wire"
"$work/wire" > "$work/fixtures.json"
python3 "$root/desktop/check_preview_mode_wire.py" < "$work/fixtures.json"
