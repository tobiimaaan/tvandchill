#!/bin/bash
# TV&Chill auf Linux, Raspberry Pi oder Homeserver einrichten.
#   ./installieren.sh              einrichten oder auf die neue Version bringen
#   ./installieren.sh --entfernen  wieder entfernen
# Danach startet es bei jedem Einschalten von allein und holt einmal am Tag das Programm.
set -eu
HIER="$(cd "$(dirname "$0")" && pwd)"
ZIEL=/opt/tvandchill
DIENST=/etc/systemd/system/tvandchill.service
stopp() { echo "$1" >&2; exit 1; }

command -v systemctl >/dev/null || stopp "Dieses System hat kein systemd. Starte TV&Chill dann so: python3 zuhause/tvandchill.py --dienst"
if [ "$(id -u)" != 0 ]; then
  command -v sudo >/dev/null || stopp "Bitte als Administrator (root) starten."
  echo "Zum Einrichten brauche ich einmal dein Passwort für diesen Computer."
  exec sudo bash "$HIER/$(basename "$0")" "$@"
fi
# Nur löschen, was wirklich von hier ist
alt_weg() { if [ -e "$ZIEL" ]; then [ -f "$ZIEL/zuhause/tvandchill.py" ] || stopp "In $ZIEL liegt etwas anderes. Ich fasse es nicht an."; rm -rf "$ZIEL"; fi; }

if [ "${1:-}" = "--entfernen" ]; then
  systemctl disable --now tvandchill 2>/dev/null || true
  rm -f "$DIENST"; systemctl daemon-reload; alt_weg
  echo "TV&Chill ist entfernt. Deine Daten liegen noch in /var/lib/private/tvandchill."
  exit 0
fi

PYTHON="$(command -v python3 || true)"
[ -n "$PYTHON" ] || stopp "Es fehlt Python. Gib zuerst ein: sudo apt install python3"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || stopp "Dein Python ist zu alt. TV&Chill braucht mindestens Version 3.9."
"$PYTHON" -c 'import zoneinfo; zoneinfo.ZoneInfo("Europe/Berlin")' 2>/dev/null || stopp "Es fehlen die Zeitzonen. Gib zuerst ein: sudo apt install tzdata"
QUELLE="$HIER"; [ -d "$QUELLE/werkzeug" ] || QUELLE="$(dirname "$HIER")"
[ -f "$QUELLE/sender.json" ] || stopp "Neben diesem Skript fehlen die anderen Dateien von TV&Chill. Bitte das ganze Paket entpacken."

systemctl stop tvandchill 2>/dev/null || true
[ "$QUELLE" = "$ZIEL" ] || { alt_weg; mkdir -p "$ZIEL"; cp -R "$QUELLE/sender.json" "$QUELLE/werkzeug" "$QUELLE/seite" "$QUELLE/logos" "$QUELLE/zuhause" "$ZIEL/"; chmod -R a+rX "$ZIEL"; }
cat > "$DIENST" <<EOF
[Unit]
Description=TV&Chill, die TV-Zeitung für zu Hause
Wants=network-online.target
After=network-online.target

[Service]
ExecStart=$PYTHON -B $ZIEL/zuhause/tvandchill.py --dienst
Environment=TVCHILL_DATEN=/var/lib/tvandchill TVCHILL_SYSTEMD=1
DynamicUser=yes
StateDirectory=tvandchill
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
NoNewPrivileges=yes
Nice=10
Restart=on-failure
RestartSec=20

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now tvandchill
LAGE="$(mktemp)"
for _ in $(seq 40); do TVCHILL_DATEN=/var/lib/tvandchill "$PYTHON" -B "$ZIEL/zuhause/tvandchill.py" --lage >"$LAGE" 2>/dev/null && break; sleep .5; done
echo
if [ -s "$LAGE" ]; then echo "TV&Chill läuft."; cat "$LAGE"; else echo "Es braucht noch einen Moment. Nachsehen kannst du mit: systemctl status tvandchill"; fi
rm -f "$LAGE"
echo "Die Übersicht öffnest du an einem anderen Gerät im Browser. Nimm dafür dieselbe Adresse ohne epg.xml.gz am Ende."
if command -v ufw >/dev/null && ufw status 2>/dev/null | grep -q "Status: active"; then echo "Deine Firewall ist an. Gib noch ein: sudo ufw allow 8787/tcp"; fi
