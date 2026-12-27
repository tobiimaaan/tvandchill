#!/bin/bash
# Baut die Mac-App "TV&Chill" nach ~/Applications/TV&Chill.app
set -euo pipefail
HIER="$(cd "$(dirname "$0")" && pwd)"; WURZEL="$(cd "$HIER/.." && pwd)"
ZIEL="${1:-$HOME/Applications/TV&Chill.app}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
A="$TMP/TV&Chill.app"; mkdir -p "$A/Contents/MacOS" "$A/Contents/Resources/seite" "$A/Contents/Resources/de.lproj"
swiftc -O -target arm64-apple-macosx13.0 "$HIER/main.swift" -o "$A/Contents/MacOS/TV-Chill" -framework Cocoa -framework WebKit || { echo "Das Programm ließ sich nicht übersetzen."; exit 1; }
cp "$HIER/AppIcon.icns" "$A/Contents/Resources/AppIcon.icns"
cp "$WURZEL"/seite/{index.html,schrift.css,logo.svg,symbol-klein.png,symbol-start.png} "$A/Contents/Resources/seite/"
cp "$HIER/Info.plist" "$A/Contents/Info.plist"; printf 'APPL????' > "$A/Contents/PkgInfo"
printf '"CFBundleDisplayName" = "TV&Chill"; "CFBundleName" = "TV&Chill";\n' > "$A/Contents/Resources/de.lproj/InfoPlist.strings"
xattr -cr "$A"; codesign --force --sign - "$A" 2>/dev/null
mkdir -p "$(dirname "$ZIEL")"; rm -rf "$ZIEL"; ditto "$A" "$ZIEL"
echo "Fertig: $ZIEL"
