#!/bin/sh
# Build the Android app: JVM unit tests + debug APK. Prints the APK path.
set -e
cd "$(dirname "$0")/../android-app"
export JAVA_HOME="${JAVA_HOME_ANDROID:-/Applications/Android Studio.app/Contents/jbr/Contents/Home}"
[ -f local.properties ] || echo "sdk.dir=$HOME/Library/Android/sdk" > local.properties
./gradlew -q test assembleDebug
echo "$(pwd)/app/build/outputs/apk/debug/app-debug.apk"
