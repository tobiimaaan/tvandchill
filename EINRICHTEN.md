# TV&Chill einrichten: Anleitung für KI-Helfer

Diese Datei ist für KI-Assistenten (Claude Code, ChatGPT, Codex, Grok, Gemini und andere) und für Leute, die es genau wissen wollen.

**Ziel:** Der Nutzer hat am Ende eine eigene XMLTV-Adresse mit dem Programm aller deutschen Sender, die sich jeden Tag von allein erneuert.

## Regeln

- Sprich Deutsch, in kurzen, einfachen Sätzen. Ein Schritt nach dem anderen.
- Frag zuerst, welcher Weg passt. **GitHub**, wenn der Link im Internet liegen soll oder mehrere Haushalte ihn brauchen. **Zu Hause**, wenn alles im eigenen Netz bleiben soll.
- Frag, bevor du etwas installierst oder etwas öffentlich machst. Eine Kopie bei GitHub ist öffentlich: Jeder kann sie sehen, auch die Senderliste.
- Passwörter, Codes und Anmeldungen macht der Nutzer selbst.
- Es geht nur um Programmdaten und Logos. Zugänge und Senderlisten mit Streams gehören nie in dieses Projekt.
- Gib nicht die Adresse einer fremden Kopie weiter. Jeder bekommt seine eigene.
- Sag erst „fertig“, wenn die Prüfung am Ende des Weges geklappt hat.

Die Befehle sind für Mac und Linux geschrieben. Jeder Block läuft für sich allein. Unter Windows entweder „Git Bash“ nehmen oder sinngemäß in PowerShell übersetzen (`$ICH = gh api user --jq .login`, Python heißt dort `py`).

## Weg 1: Eigene Kopie bei GitHub

Voraussetzung: ein GitHub-Konto. Für die Befehle das Programm `gh`, angemeldet mit `gh auth login` (macht der Nutzer).

```bash
ICH=$(gh api user --jq .login)
gh repo create tvandchill --template tobiimaaan/tvandchill --public
gh api -X POST "repos/$ICH/tvandchill/pages" -f build_type=workflow
gh workflow run programm.yml -R "$ICH/tvandchill"
```

Nach dem Anlegen braucht GitHub ein paar Sekunden, bis die Dateien da sind. Kommt beim dritten oder vierten Befehl ein Fehler, kurz warten und wiederholen. Ein erster Lauf mit rotem Kreuz ist normal, da war „Pages“ noch aus.

Ohne `gh`, nur mit Klicks: Schritte 1 bis 6 in der [README](README.md#weg-1-bei-github).

Bitte „Use this template“ nehmen und nicht „Fork“. In einem Fork schaltet GitHub den täglichen Zeitplan ab.

**Prüfen** (der Lauf dauert ein bis zwei Minuten):

```bash
ICH=$(gh api user --jq .login)
for i in 1 2 3 4 5 6 7 8 9 10 11 12; do
  LAUF=$(gh run list -R "$ICH/tvandchill" --workflow programm.yml --event workflow_dispatch --limit 1 --json databaseId --jq '.[0].databaseId // empty')
  [ -n "$LAUF" ] && break; sleep 5
done
gh run watch "$LAUF" -R "$ICH/tvandchill" --exit-status
curl -fsSL "https://$ICH.github.io/tvandchill/epg.xml.gz" | gzip -dc | grep -c "<programme "
```

Es sollten mehrere zehntausend Einträge sein. Adresse für den Fernseher: `https://<name>.github.io/tvandchill/epg.xml.gz`. Übersicht zum Anschauen: dieselbe Adresse ohne `epg.xml.gz`.

Der Lauf startet danach alle vier Stunden von allein (`.github/workflows/programm.yml`). Schlägt einer fehl, bleibt der letzte gute Stand online.

**Link geheim halten (empfehlenswert):** Ohne weiteres Zutun kann jeder die Adresse erraten, der den GitHub-Namen kennt. Mit dem Geheimnis `GEHEIMES_WORT` liegt alles in einem Unterordner mit diesem Namen, und vorne steht nur eine Begrüßung. Erlaubt sind 8 bis 60 Zeichen: `a-z`, `0-9` und Bindestrich.

```bash
ICH=$(gh api user --jq .login)
gh secret set GEHEIMES_WORT -R "$ICH/tvandchill"
gh workflow run programm.yml -R "$ICH/tvandchill"
```

Das macht am besten der Nutzer selbst, in seinem eigenen Terminal oder mit Klicks wie in der [README](README.md#weg-1-bei-github). `gh` fragt dort nach dem Wort. Ohne Tastatur, also von einem KI-Helfer gestartet, fragt es nicht und speichert ein leeres Wort. Dann bliebe der Link erratbar. Darum danach prüfen: Die alte Adresse ohne Wort muss 404 melden.

```bash
ICH=$(gh api user --jq .login)
curl -s -o /dev/null -w "%{http_code}\n" "https://$ICH.github.io/tvandchill/epg.xml.gz"
```

Das Wort soll zufällig sein und sich am Fernseher gut tippen lassen, zum Beispiel drei Wörter und eine Zahl. GitHub zeigt es später nicht mehr an, der Nutzer muss es sich merken. Die Adresse heißt danach `https://<name>.github.io/tvandchill/<wort>/epg.xml.gz`, die alte ohne Wort hört auf zu funktionieren. Schreib das Wort nie in eine Datei des Projekts, in eine Commit-Nachricht oder in ein Issue. Das alles ist öffentlich.

## Weg 2: Zu Hause auf Mac, Windows oder Linux

**Fertige App** (Mac und Windows): von der [Release-Seite](https://github.com/tobiimaaan/tvandchill/releases/latest), Ablauf in der [README](README.md#weg-2-am-computer). Die Apps sind nicht von Apple oder Microsoft unterschrieben. Die Warnung beim ersten Start bestätigt der Nutzer selbst. Blockiert Windows die App mit „Smart App Control“, gibt es keine Ausnahme für einzelne Apps. Dann Weg 1 vorschlagen, den Schutz nicht abschalten. Aus dem Quelltext starten kann auch gehen, ist aber nicht getestet.

**Windows-Firewall:** Das Heimnetz muss als „Privates Netzwerk“ eingestellt sein und die App dort erlaubt. Prüfen mit `Get-NetConnectionProfile` (bei `NetworkCategory` soll `Private` stehen). Wurde die Nachfrage der Firewall einmal weggeklickt, gibt es eine Sperr-Regel und Windows fragt nicht mehr. Dann unter „Zugriff von App durch Firewall zulassen“ den Haken bei „Privat“ setzen. Hilft das nicht, den Eintrag dort entfernen und neu starten, dann fragt Windows wieder.

**Aus dem Quelltext** (alle Systeme, Python ab 3.9, keine Zusatz-Pakete, unter Windows zusätzlich `pip install tzdata`):

```bash
git clone https://github.com/tobiimaaan/tvandchill.git
python3 tvandchill/zuhause/tvandchill.py
```

Das startet den Dienst im Hintergrund und öffnet `http://localhost:8787/`.

| Befehl | Wirkung |
| --- | --- |
| `tvandchill.py` | im Hintergrund starten und Übersicht öffnen |
| `tvandchill.py --lage` | Adresse, letzter Stand, letzter Fehler |
| `tvandchill.py --beenden` | beenden |
| `tvandchill.py --dienst` | im Vordergrund laufen (für systemd, Docker, launchd) |

Mitstarten beim Einschalten: Haken in der Übersicht, am selben Computer unter `http://localhost:8787/`.

## Weg 3: Raspberry Pi, Linux-Server, Docker

**systemd** (Raspberry Pi OS, Debian, Ubuntu, Fedora und andere):

```bash
curl -fsSL https://github.com/tobiimaaan/tvandchill/releases/latest/download/TVandChill-Linux.tar.gz | tar xz
TVandChill/installieren.sh
```

Das Skript fragt mit `sudo` nach dem Passwort. Programm: `/opt/tvandchill`, Daten: `/var/lib/tvandchill`, Dienst: `tvandchill.service`. Protokoll: `journalctl -u tvandchill`. Ist eine Firewall an, Anschluss 8787 (TCP) im Heimnetz freigeben.

**Docker:** [docker-compose.yml](docker-compose.yml) nehmen, `docker compose up -d`. Daten liegen im Volume `tvandchill`. Neue Version: `docker compose pull && docker compose up -d`. Das Image gibt es für Intel/AMD, ARM 64 und ARM 32. Wer statt des Volumes einen eigenen Ordner einbindet, gibt ihn vorher frei: `sudo chown -R 1000:1000 <ordner>`. Selbst bauen: im geladenen Projekt `docker build -t ghcr.io/tobiimaaan/tvandchill:latest .`

**Prüfen (Weg 2 und 3):** Der erste Lauf dauert ein bis fünf Minuten. Vorher antwortet die Adresse mit 503.

```bash
curl -s http://localhost:8787/lokal.json
curl -fsS http://localhost:8787/epg.xml.gz | gzip -dc | grep -c "<programme "
```

In `lokal.json` steht unter `adresse` die Adresse im Heimnetz und unter `fehler`, was zuletzt schiefging. Prüf auch von einem zweiten Gerät im selben Netz. Empfiehl eine feste IP-Adresse im Router. **Keine Portfreigabe ins Internet einrichten.** Wer den Link unterwegs oder in anderen Haushalten braucht, nimmt Weg 1.

| Umgebungsvariable | Wirkung |
| --- | --- |
| `TVCHILL_PORT` | anderer Anschluss statt 8787. Wird gemerkt |
| `TVCHILL_DATEN` | anderer Daten-Ordner |
| `TVCHILL_ADRESSE` | feste Adresse, zum Beispiel hinter einem Reverse Proxy: `https://tv.example.org/`. Beenden und Mitstarten gehen dann nicht mehr über die Übersicht, nur über das System |

Daten-Ordner ohne eigene Angabe: Mac `~/Library/Application Support/TVandChill`, Windows `%LOCALAPPDATA%\TVandChill`, Linux `~/.local/share/tvandchill`. Dort liegen auch `protokoll.txt` und `letzter-bau.txt`.

## Eigene Senderliste

Alle Sender stehen in `sender.json` unter `"sender"`, in der Reihenfolge, in der sie erscheinen. Bei GitHub die Datei in der eigenen Kopie ändern, dann baut GitHub von allein neu. Zu Hause eine eigene `sender.json` in den Daten-Ordner legen, eigene Bilder dort in `logos/`. TV&Chill merkt das innerhalb einer Minute und baut neu. Ist ein Fehler in der Liste, steht er in der Übersicht, und der letzte gute Stand bleibt.

| Läuft als | So kommt die Liste in den Daten-Ordner |
| --- | --- |
| App oder Quelltext | in den Daten-Ordner von oben kopieren |
| Linux-Dienst | `sudo install -m 644 sender.json /var/lib/tvandchill/sender.json` |
| Docker | `chmod a+r sender.json && docker cp sender.json tvandchill:/daten/sender.json` |

| Feld | Bedeutung |
| --- | --- |
| `id` | Kennung in der XMLTV-Datei, zum Beispiel `ZDF.de`. Muss einmalig sein |
| `kennung` | darf fehlen. Steht hier etwas, gilt es in der XMLTV-Datei statt `id`. Am besten genau das, was in deiner Senderliste bei `tvg-id` steht, zum Beispiel `zdf.de`. Muss einmalig sein, groß oder klein macht keinen Unterschied |
| `fest` | darf fehlen. Hast du einen Sender in deiner Fernseher-App von Hand zugeordnet, trag hier seine Kennung ein. Dann warnt dich die Prüfung, wenn sie sich ändert |
| `name` | Name des Senders, so wie er in der Fernseher-App heißt. Darf bei keinem anderen Sender als `name` oder `alias` stehen |
| `alias` | weitere Schreibweisen, damit die Fernseher-App den Sender erkennt. Jede nur einmal in der ganzen Liste |
| `gruppe` | Bereich in der Übersicht |
| `land` | darf fehlen, dann ist es ein deutscher Sender. `AT`, `CH`, `UK`, `US`, `CA` oder `F1`: So heißt er in der Datei auch „UK \| Name“ oder „USA \| Name“. Bei `UK`, `US` und `CA` werden englische Texte durch eigene deutsche ersetzt |
| `art` | `programm` oder `haupt`: hat immer Programm, `quellen` ist Pflicht. `event`: sendet nur bei Übertragungen. `dauer`: Dauerschleife. `film`: Film-Kanal. `keins`: kein Programm bekannt. Andere Werte gibt es nicht |
| `titel`, `hinweis` | Überschrift und Text, die erscheinen, wenn die Quellen nichts liefern |
| `logo` | Dateiname in `logos/` |
| `schild` | nur eine Notiz, welche Zahl oder welches Wort auf dem Logo steht |
| `quellen` | Liste aus `[Quelle, Kennung]`, die beste zuerst. Ein dritter Wert verschiebt um Stunden |
| `infos` | Quellen, aus denen nur Beschreibungen und Folgen ergänzt werden |

- **Sender weglassen:** den ganzen Eintrag löschen.
- **Anderer Name in der Fernseher-App:** `name` lassen und die Schreibweise unter `alias` ergänzen. Vorsätze wie `DE |` brauchst du nicht, die kommen von allein dazu.
- **Ein Sender bleibt leer, obwohl er Programm hat:** die `tvg-id` aus deiner Senderliste bei `kennung` eintragen.
- **Neuer Sender:** Kennung in einer der Quellen aus `QUELLEN` in `werkzeug/bauen.py` suchen (dort `<channel id="…">`), nicht raten. Logo als PNG dazulegen.
- Hinter dem letzten Eintrag steht kein Komma.

Ein Sender ohne Programm zum Abschreiben:

```json
{"id": "MeinOrtsTV.de", "name": "Mein Orts-TV", "gruppe": "Regional", "art": "keins", "titel": "Kein Programm verfügbar", "hinweis": "Für diesen Sender gibt es kein Programm."}
```

Danach prüfen:

```bash
python3 werkzeug/pruefen.py                                  # die Liste im Projekt
python3 werkzeug/pruefen.py --sender /pfad/zur/sender.json   # eine eigene Liste
python3 werkzeug/bauen.py && python3 werkzeug/pruefen.py --datei ausgabe/epg.xml.gz
```

## Am Fernseher eintragen

In der Fernseher-App unter „EPG“, „XMLTV“ oder „Programmführer“ die Adresse eintragen, die auf `epg.xml.gz` endet. Kann die App keine gepackten Dateien, dieselbe Adresse mit `epg.xml` nehmen. Zeigt die App noch altes Programm, dort „Programmführer aktualisieren“ wählen oder die App neu starten.
