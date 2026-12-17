#!/usr/bin/env bash
# Build the Panelcare Android APK from the SAME source as the website.
#
# Single source of truth: docs/ (index.html + data.json + vendor/).
# This script copies those exact files into the APK at build time, so a
# web bug fix is automatically the Android fix — rebuild and resend.
# The only Android-specific code is the thin shell in android/.
#
# No Gradle/Capacitor: aapt2 + javac + d8 + apksigner directly.
# Toolchain lives in ~/workspace/tools/android-build (JDK 17 + Android SDK
# build-tools 34). Signing key lives OUTSIDE this public repo in
# ~/workspace/panelcare-signing/ — updates must use the same key.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
TOOLS=$HOME/workspace/tools/android-build
export JAVA_HOME=$TOOLS/jdk
export PATH=$JAVA_HOME/bin:$PATH
BT=$TOOLS/sdk/build-tools/34.0.0
ANDROID_JAR=$TOOLS/sdk/platforms/android-34/android.jar
KEYSTORE=$HOME/workspace/panelcare-signing/panelcare.keystore
BUILD=$ROOT/android/build
OUT=$ROOT/android/panelcare.apk

rm -rf "$BUILD"
mkdir -p "$BUILD/assets/www" "$BUILD/classes" "$BUILD/dex" "$BUILD/res"

# 1. Shared web app -> APK assets (the single source)
cp docs/index.html docs/data.json "$BUILD/assets/www/"
cp -r docs/vendor "$BUILD/assets/www/"

# 2. Resources + manifest
"$BT/aapt2" compile --dir android/res -o "$BUILD/res/res.zip"
"$BT/aapt2" link -o "$BUILD/unsigned.apk" \
  -I "$ANDROID_JAR" \
  --manifest android/AndroidManifest.xml \
  -A "$BUILD/assets" \
  "$BUILD/res/res.zip"

# 3. Java shell -> dex
"$JAVA_HOME/bin/javac" -encoding UTF-8 -source 8 -target 8 -cp "$ANDROID_JAR" \
  -d "$BUILD/classes" $(find android/src -name '*.java')
"$BT/d8" --lib "$ANDROID_JAR" --output "$BUILD/dex" \
  $(find "$BUILD/classes" -name '*.class')
(cd "$BUILD/dex" && zip -q "$BUILD/unsigned.apk" classes.dex)

# 4. Align + sign (key generated once, kept outside the repo)
if [ ! -f "$KEYSTORE" ]; then
  mkdir -p "$(dirname "$KEYSTORE")"
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$KEYSTORE" \
    -storepass panelcare -keypass panelcare -alias panelcare \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Panelcare, O=Panelcare, C=IN"
fi
"$BT/zipalign" -f 4 "$BUILD/unsigned.apk" "$BUILD/aligned.apk"
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass pass:panelcare \
  --out "$OUT" "$BUILD/aligned.apk"
"$BT/apksigner" verify "$OUT"
echo "APK: $OUT ($(du -h "$OUT" | cut -f1))"
