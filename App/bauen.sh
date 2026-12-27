#!/bin/bash
# Baut die Mac-App "TV&Chill" nach ~/Applications/TV&Chill.app
# Sie zeigt dein eigenes Programm von GitHub. Welches das ist, liest sie aus der Herkunft dieses Ordners.
set -euo pipefail
HIER="$(cd "$(dirname "$0")" && pwd)"; WURZEL="$(cd "$HIER/.." && pwd)"
ZIEL="${1:-$HOME/Applications/TV&Chill.app}"
PROJEKT="${TVCHILL_PROJEKT:-$(git -C "$WURZEL" remote get-url origin 2>/dev/null | sed -E 's#^(https://github.com/|git@github.com:)##; s#\.git$##')}"
[[ "$PROJEKT" =~ ^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$ ]] || { echo "Ich weiß nicht, zu welchem GitHub-Projekt die App gehört. Starte so: TVCHILL_PROJEKT=deinname/tvandchill App/bauen.sh"; exit 1; }
ADRESSE="https://$(echo "${PROJEKT%%/*}" | tr '[:upper:]' '[:lower:]').github.io/${PROJEKT#*/}/"
# Ist der eigene Link mit einem geheimen Wort geschützt, steht es in der Datei .geheimes-wort. Sie bleibt auf diesem Mac.
WORT="${TVCHILL_WORT:-$(tr -d '[:space:]' < "$WURZEL/.geheimes-wort" 2>/dev/null || true)}"
[ -z "$WORT" ] || ADRESSE="$ADRESSE$WORT/"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
A="$TMP/TV&Chill.app"; mkdir -p "$A/Contents/MacOS" "$A/Contents/Resources/seite" "$A/Contents/Resources/de.lproj"
swiftc -O -target arm64-apple-macosx13.0 "$HIER/main.swift" -o "$A/Contents/MacOS/TV-Chill" -framework Cocoa -framework WebKit || { echo "Das Programm ließ sich nicht übersetzen."; exit 1; }
cp "$HIER/AppIcon.icns" "$A/Contents/Resources/AppIcon.icns"
cp "$WURZEL"/seite/{index.html,schrift.css,logo.svg,symbol-klein.png,symbol-start.png} "$A/Contents/Resources/seite/"
sed -e "s#__ADRESSE__#$ADRESSE#" -e "s#__PROJEKT__#$PROJEKT#" "$HIER/Info.plist" > "$A/Contents/Info.plist"; printf 'APPL????' > "$A/Contents/PkgInfo"
printf '"CFBundleDisplayName" = "TV&Chill"; "CFBundleName" = "TV&Chill";\n' > "$A/Contents/Resources/de.lproj/InfoPlist.strings"
xattr -cr "$A"; codesign --force --sign - "$A" 2>/dev/null
mkdir -p "$(dirname "$ZIEL")"; rm -rf "$ZIEL"; ditto "$A" "$ZIEL"
echo "Fertig: $ZIEL"
