#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
"$ROOT/scripts/build-plugin.sh"
DEST="$HOME/Library/Application Support/com.colliderli.iina/plugins"
mkdir -p "$DEST"
rm -rf "$DEST/VoiceOver.iinaplugin-dev"
ln -s "$ROOT/build/VoiceOver.iinaplugin" "$DEST/VoiceOver.iinaplugin-dev"
echo "linked -> $DEST/VoiceOver.iinaplugin-dev (restart IINA)"
