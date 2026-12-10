#!/bin/sh
# Build the Android app: JVM unit tests + APK. Prints the APK path; a copy named with the
# version goes to build/voiceover-stremio-android-<version>.apk.
set -e
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/android-app"
export JAVA_HOME="${JAVA_HOME_ANDROID:-/Applications/Android Studio.app/Contents/jbr/Contents/Home}"
[ -f local.properties ] || echo "sdk.dir=$HOME/Library/Android/sdk" > local.properties
./gradlew -q test assembleDebug
VER=$(sed -n 's/.*versionName = "\(.*\)".*/\1/p' app/build.gradle.kts)
mkdir -p "$ROOT/build"
cp app/build/outputs/apk/debug/app-debug.apk "$ROOT/build/voiceover-stremio-android-$VER.apk"
echo "$ROOT/build/voiceover-stremio-android-$VER.apk"
