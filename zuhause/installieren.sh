#!/bin/bash
# TV&Chill auf Linux, Raspberry Pi oder Homeserver einrichten.
#   ./installieren.sh              einrichten oder auf die neue Version bringen
#   ./installieren.sh --entfernen  wieder entfernen
# Danach startet es bei jedem Einschalten von allein und holt alle vier Stunden das Programm.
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
  rm -f "$DIENST"; systemctl daemon-reload; alt_weg; rm -rf "$ZIEL.neu"
  echo "TV&Chill ist entfernt. Deine Daten liegen noch in /var/lib/private/tvandchill."
  exit 0
fi

PYTHON="$(command -v python3 || true)"
[ -n "$PYTHON" ] || stopp "Es fehlt Python. Installier zuerst das Paket python3, zum Beispiel mit: sudo apt install python3"
"$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 9))' || stopp "Dein Python ist zu alt. TV&Chill braucht mindestens Version 3.9."
"$PYTHON" -c 'import zoneinfo; zoneinfo.ZoneInfo("Europe/Berlin")' 2>/dev/null || stopp "Es fehlen die Zeitzonen. Installier zuerst das Paket tzdata, zum Beispiel mit: sudo apt install tzdata"
QUELLE="$HIER"; [ -d "$QUELLE/werkzeug" ] || QUELLE="$(dirname "$HIER")"
[ -f "$QUELLE/sender.json" ] || stopp "Neben diesem Skript fehlen die anderen Dateien von TV&Chill. Bitte das ganze Paket entpacken."

# Erst fertig danebenlegen, dann tauschen. Geht beim Kopieren etwas schief, läuft die alte Version einfach weiter.
if [ "$QUELLE" != "$ZIEL" ]; then
  rm -rf "$ZIEL.neu"; mkdir -p "$ZIEL.neu"
  cp -R "$QUELLE/sender.json" "$QUELLE/werkzeug" "$QUELLE/seite" "$QUELLE/logos" "$QUELLE/zuhause" "$ZIEL.neu/" || { rm -rf "$ZIEL.neu"; stopp "Das Kopieren hat nicht geklappt. Ist noch genug Platz frei? An deiner bisherigen Version hat sich nichts geändert."; }
  chmod -R a+rX "$ZIEL.neu"
  systemctl stop tvandchill 2>/dev/null || true
  alt_weg; mv "$ZIEL.neu" "$ZIEL"
else
  systemctl stop tvandchill 2>/dev/null || true
fi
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
LAGE=""; LAEUFT=""
for _ in $(seq 40); do
  LAGE="$(TVCHILL_DATEN=/var/lib/tvandchill "$PYTHON" -B "$ZIEL/zuhause/tvandchill.py" --lage 2>/dev/null)" && { LAEUFT=1; break; }
  sleep .5
done
echo
[ -n "$LAEUFT" ] || stopp "TV&Chill ist noch nicht angesprungen. Nachsehen kannst du mit: systemctl status tvandchill"
echo "TV&Chill läuft."; echo "$LAGE"
echo "Die Übersicht öffnest du an einem anderen Gerät im Browser. Nimm dafür dieselbe Adresse ohne epg.xml.gz am Ende."
ANSCHLUSS="$(printf '%s' "$LAGE" | sed -n 's|.*:\([0-9][0-9]*\)/epg.xml.gz.*|\1|p' | head -1)"; ANSCHLUSS="${ANSCHLUSS:-8787}"
if command -v ufw >/dev/null && LANGUAGE=C LC_ALL=C ufw status 2>/dev/null | grep -q "Status: active"; then
  echo "Deine Firewall ist an. Damit der Fernseher drankommt, gib noch ein: sudo ufw allow $ANSCHLUSS/tcp"
elif command -v firewall-cmd >/dev/null && firewall-cmd --state >/dev/null 2>&1 && ! firewall-cmd --query-port="$ANSCHLUSS/tcp" >/dev/null 2>&1; then
  echo "Deine Firewall ist an. Damit der Fernseher drankommt, gib noch ein: sudo firewall-cmd --permanent --add-port=$ANSCHLUSS/tcp && sudo firewall-cmd --reload"
fi
