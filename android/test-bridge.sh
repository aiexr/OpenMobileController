#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
javac -d "$out" src/org/opencontroller/android/{Layout,ControllerBridge,Deck,Geometry}.java tests/*.java
java -cp "$out" org.opencontroller.android.BridgeTest "$@"
