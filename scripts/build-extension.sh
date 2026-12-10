#!/usr/bin/env bash
# Pack the YouTube browser extension: build/voiceover-youtube-<version>.zip (Chrome, and
# Firefox via about:debugging or AMO signing). Load browser-extension/src unpacked for development.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$ROOT/browser-extension/src"
for f in "$SRC"/*.js; do node --check "$f"; done
VER="$(python3 -c 'import json,sys;print(json.load(open(sys.argv[1]))["version"])' "$SRC/manifest.json")"
OUT="$ROOT/build/voiceover-youtube-$VER.zip"
mkdir -p "$ROOT/build"
rm -f "$ROOT"/build/voiceover-youtube-*.zip
(cd "$SRC" && zip -qr -X "$OUT" . -x '.*')
echo "$OUT"
