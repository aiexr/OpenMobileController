#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
sdk="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}"
tools="$sdk/build-tools/${ANDROID_BUILD_TOOLS:-35.0.0}"
platform="$sdk/platforms/android-36/android.jar"
release=false
if [[ "${1:-}" == "--release" ]]; then
  shift
  release=true
  : "${OMC_ANDROID_KEYSTORE:?Set the path to the release keystore}"
  : "${OMC_ANDROID_KEY_PASSWORD:?Set the Android signing password}"
fi
if [[ $# -gt 1 || "${1:-}" == -* ]]; then
  echo "Usage: bash android/build.sh [--release] [output-directory]" >&2
  exit 2
fi
out="${1:-.build}"
mkdir -p "$out"
out="$(cd "$out" && pwd)"
for required in "$tools/aapt2" "$tools/d8" "$tools/zipalign" "$tools/apksigner" "$platform"; do
  if [[ ! -f "$required" ]]; then
    printf 'Missing Android SDK component: %s\n' "$required" >&2
    exit 1
  fi
done
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/classes" "$tmp/dex"
javac --release 8 -classpath "$platform" -d "$tmp/classes" src/org/opencontroller/android/*.java
(cd "$tmp/classes" && jar cf "$tmp/classes.jar" .)
"$tools/d8" --min-api 30 --lib "$platform" --output "$tmp/dex" "$tmp/classes.jar"
mkdir -p "$tmp/res/drawable-nodpi"
cp ../ios/Assets.xcassets/AppIcon.appiconset/OpenMobileController.png "$tmp/res/drawable-nodpi/controller.png"
"$tools/aapt2" compile --dir "$tmp/res" -o "$tmp/resources.zip"
"$tools/aapt2" link -I "$platform" --manifest AndroidManifest.xml -o "$tmp/unsigned.apk" "$tmp/resources.zip"
(cd "$tmp/dex" && zip -q -D "$tmp/unsigned.apk" classes.dex)
"$tools/zipalign" -f 4 "$tmp/unsigned.apk" "$tmp/aligned.apk"
if "$release"; then
  apk="$out/OpenMobileController.apk"
  "$tools/apksigner" sign --ks "$OMC_ANDROID_KEYSTORE" --ks-key-alias openmobilecontroller \
    --ks-pass env:OMC_ANDROID_KEY_PASSWORD --key-pass env:OMC_ANDROID_KEY_PASSWORD \
    --out "$apk" "$tmp/aligned.apk"
else
  apk="$out/OpenMobileController-debug.apk"
  if [[ ! -f "$out/debug.keystore" ]]; then
    keytool -genkeypair -keystore "$out/debug.keystore" -storepass android -keypass android \
      -alias androiddebugkey -dname "CN=OpenMobileController Android Debug" -keyalg RSA -keysize 2048 -validity 3650
  fi
  "$tools/apksigner" sign --ks "$out/debug.keystore" --ks-key-alias androiddebugkey \
    --ks-pass pass:android --key-pass pass:android --out "$apk" "$tmp/aligned.apk"
fi
"$tools/apksigner" verify "$apk"
printf 'APK: %s\n' "$apk"
