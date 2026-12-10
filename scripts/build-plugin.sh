#!/usr/bin/env bash
# Build build/VoiceOver.iinaplugin/{Info.json,main.js,pref.html}.
# IINA plugins can't rely on require(), so main.js = lib.js + main.src.js concatenated.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/build/VoiceOver.iinaplugin"
rm -rf "$OUT"; mkdir -p "$OUT"
cp "$ROOT/iina-plugin/src/Info.json" "$OUT/Info.json"
cp "$ROOT/iina-plugin/src/pref.html" "$OUT/pref.html"
cat "$ROOT/iina-plugin/VoiceOver.iinaplugin/lib.js" <(echo) "$ROOT/iina-plugin/src/main.src.js" > "$OUT/main.js"
node --check "$OUT/main.js"
echo "built $OUT"
