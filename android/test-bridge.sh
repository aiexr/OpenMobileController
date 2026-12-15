#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
javac -d "$out" src/org/opencontroller/android/ControllerBridge.java tests/BridgeTest.java
java -cp "$out" org.opencontroller.android.BridgeTest "$@"
