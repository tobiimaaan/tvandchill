<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="marke/logo-dunkel.svg">
    <img src="marke/logo-hell.svg" alt="TV&amp;Chill" width="480">
  </picture>
</h1>

Eine digitale TV-Zeitung (EPG) für alle deutschen Sender. Mit Logos, Beschreibung, Staffel und Folge. Beim Sport steht dabei, ob es **Live** ist oder ein **Replay**.
Sie erneuert sich mehrmals am Tag von allein.

![So sieht TV&Chill aus](marke/uebersicht.png)

**Hier gibt es keinen fertigen Link. Du richtest dir deine eigene TV-Zeitung ein und bekommst deine eigene Adresse für den Fernseher.** Das kostet nichts und dauert ein paar Minuten.

## Welcher Weg passt zu dir?

| | [1. Bei GitHub](#weg-1-bei-github) | [2. Am Computer](#weg-2-am-computer) | [3. Raspberry Pi oder Homeserver](#weg-3-raspberry-pi-oder-homeserver) |
| --- | --- | --- | --- |
| Läuft auf | GitHub, im Internet | Mac, Windows, Linux | Raspberry Pi, Linux, Docker |
| Muss zu Hause etwas an sein? | Nein | Ja, der Computer | Ja, das kleine Gerät |
| Klappt in mehreren Haushalten? | Ja | Nein, nur in deinem Heimnetz | Nein, nur in deinem Heimnetz |

Du willst es nicht selbst machen? Dann lass dir von einer KI helfen: [Fertige Texte zum Einfügen](#mit-einer-ki-einrichten).

## Weg 1: Bei GitHub

1. Melde dich bei [GitHub](https://github.com) an. Ein Konto kostet nichts.
2. Öffne [diese Seite](https://github.com/new?template_owner=tobiimaaan&template_name=tvandchill&owner=@me&name=tvandchill&visibility=public). Damit machst du dir deine eigene Kopie. Nimm nicht den Knopf „Fork“, dort läuft das tägliche Update nicht.
3. Als Name soll dort `tvandchill` stehen, und darunter soll „Public“ ausgewählt sein. Wenn nicht, stell es so ein. Klick dann unten auf den grünen Knopf.
4. Geh in deiner Kopie auf „Settings“ (am Handy hinter den drei Punkten), dann auf „Pages“. Wähl bei „Source“ den Punkt „GitHub Actions“. Das speichert sich von allein. Die Vorschläge darunter brauchst du nicht.
5. Geh oben auf „Actions“, links auf „Programm bauen“, dann rechts auf „Run workflow“ und nochmal auf den grünen Knopf.
6. Nach etwa zwei Minuten kommt ein grüner Haken. Klick den Lauf an. Unten steht deine Adresse.

Ab jetzt holt GitHub alle vier Stunden von allein das neue Programm.

> Steht dort schon ein Lauf mit rotem Kreuz? Das ist normal. Da war Schritt 4 noch nicht gemacht.

**Willst du deinen Link geheim halten?** Sonst kann ihn jeder erraten, der deinen GitHub-Namen kennt.

1. Denk dir ein geheimes Wort aus, zum Beispiel drei zufällige Wörter und eine Zahl: `lampe-tiger-brot-27`. Nimm nur kleine Buchstaben, Ziffern und Bindestriche. Schreib es dir auf.
2. Geh in deiner Kopie auf „Settings“, dann „Secrets and variables“, dann „Actions“. Klick auf „New repository secret“.
3. Schreib bei „Name“ `GEHEIMES_WORT` hinein und bei „Secret“ dein Wort. Klick auf „Add secret“.
4. Starte „Programm bauen“ nochmal, so wie in Schritt 5 oben.

In deiner Adresse steht das Wort danach vor `epg.xml.gz`, mit einem Schrägstrich dazwischen. Beispiel: `…/tvandchill/lampe-tiger-brot-27/epg.xml.gz`. Die alte Adresse ohne das Wort geht dann nicht mehr.

## Weg 2: Am Computer

| Dein Computer | Herunterladen |
| --- | --- |
| Mac mit Apple-Chip (M1 und neuer) | [TVandChill-Mac-Apple.zip](https://github.com/tobiimaaan/tvandchill/releases/latest/download/TVandChill-Mac-Apple.zip) |
| Mac mit Intel-Chip | [TVandChill-Mac-Intel.zip](https://github.com/tobiimaaan/tvandchill/releases/latest/download/TVandChill-Mac-Intel.zip) |
| Windows 10 und 11 | [TVandChill-Windows.zip](https://github.com/tobiimaaan/tvandchill/releases/latest/download/TVandChill-Windows.zip) |
| Linux | siehe [Weg 3](#weg-3-raspberry-pi-oder-homeserver) |

**Mac:** Doppelklick auf die Datei, dann „TVandChill“ in den Ordner „Programme“ ziehen und starten.
Beim ersten Mal sagt der Mac, dass er die App nicht prüfen konnte. Klick auf „Fertig“. Öffne dann gleich die Systemeinstellungen und dort „Datenschutz & Sicherheit“. Geh nach unten und klick auf „Dennoch öffnen“. Der Mac fragt noch einmal nach und will dein Mac-Passwort. Das ist nur einmal nötig. Ist der Knopf nicht da, starte TVandChill noch einmal. Er bleibt nur etwa eine Stunde stehen.

**Windows:** Rechtsklick auf die Datei, „Alle extrahieren“. Schieb den Ordner dorthin, wo er bleiben soll. Darin „TVandChill“ doppelt anklicken.
Beim ersten Mal kommt ein blaues Fenster. Klick auf „Weitere Informationen“, dann „Trotzdem ausführen“. Fragt die Firewall, erlaub den Zugriff. Sonst kommt der Fernseher nicht dran. Dafür brauchst du ein Konto mit Administrator-Rechten.
Windows hält neue Netze erst einmal für fremd. Stell dein Netz zu Hause darum um: Einstellungen, „Netzwerk und Internet“, dann WLAN oder Ethernet, dein Netz anklicken und „Privates Netzwerk“ auswählen.
Steht in der Meldung „Smart App Control“ und es gibt keinen Knopf zum Weitermachen? Dann lässt dein Windows nur Programme mit bezahlter Unterschrift zu. Schalte den Schutz nicht extra dafür ab. Nimm lieber [Weg 1](#weg-1-bei-github).

Die Meldungen kommen, weil ich keine bezahlte Unterschrift von Apple und Microsoft habe. Der ganze Quelltext liegt hier offen.

Danach geht im Browser deine Übersicht auf. Oben steht deine Adresse. Mach den Haken bei „Beim Einschalten des Computers mitstarten“ an, dann musst du an nichts mehr denken.

> Gib dem Computer in deinem Router eine feste Adresse. Bei der FRITZ!Box heißt das „Diesem Netzwerkgerät immer die gleiche IPv4-Adresse zuweisen“. Sonst ändert sich deine Adresse irgendwann.

## Weg 3: Raspberry Pi oder Homeserver

**Raspberry Pi, Linux-Computer, Mini-Server:**

```bash
curl -fsSL https://github.com/tobiimaaan/tvandchill/releases/latest/download/TVandChill-Linux.tar.gz | tar xz && TVandChill/installieren.sh
```

Am Ende steht deine Adresse da. TV&Chill startet ab jetzt bei jedem Einschalten mit. Eine neue Version holst du mit demselben Befehl. Wieder entfernen: `TVandChill/installieren.sh --entfernen`

**Docker (Synology, Unraid, Portainer und andere):** Nimm die Datei [docker-compose.yml](docker-compose.yml) und starte sie:

```bash
docker compose up -d
```

Öffne dann `http://<adresse-des-servers>:8787` im Browser. Dort steht deine Adresse für den Fernseher.

Beides braucht nur Python ab 3.9 oder Docker, etwa 220 MB Arbeitsspeicher und 500 MB freien Platz.

## Mit einer KI einrichten

**Die KI darf an deinem Computer arbeiten** (Claude Code, Codex, Gemini CLI, Grok und andere). Füg diesen Text ein:

```text
Richte mir TV&Chill ein. Das ist eine digitale TV-Zeitung (EPG) für alle deutschen Sender: https://github.com/tobiimaaan/tvandchill
Lies dort zuerst die Datei EINRICHTEN.md und halte dich daran.
Frag mich als Erstes, ob ich sie bei GitHub haben möchte (eigener Link im Internet) oder bei mir zu Hause (Mac, Windows, Linux, Raspberry Pi oder Homeserver).
Mach dann alles, was du selbst machen kannst. Frag mich, bevor du etwas installierst oder öffentlich ins Internet stellst. Passwörter gebe ich immer selbst ein.
Prüf am Ende, ob meine Adresse wirklich ein Programm liefert, und zeig sie mir.
Erklär mir alles auf Deutsch und in einfachen Worten.
```

**Die KI kann nur schreiben** (ChatGPT, Grok, Gemini oder Claude im Browser und am Handy). Füg diesen Text ein:

```text
Hilf mir, TV&Chill einzurichten. Das ist eine digitale TV-Zeitung (EPG) für alle deutschen Sender: https://github.com/tobiimaaan/tvandchill
Lies zuerst die README und die Datei EINRICHTEN.md dort. Wenn du keine Internetseiten öffnen kannst, sag mir das, dann füge ich dir den Text ein. Rate nicht.
Frag mich als Erstes, ob ich sie bei GitHub haben möchte (eigener Link im Internet) oder bei mir zu Hause (Mac, Windows, Linux, Raspberry Pi oder Homeserver).
Sag mir dann immer nur einen Schritt und warte, bis ich „fertig“ schreibe. Sag genau, worauf ich klicken muss.
Frag mich nie nach Passwörtern. Am Ende prüfen wir zusammen, ob meine Adresse funktioniert.
Schreib auf Deutsch und in einfachen Worten.
```

**Du willst nur bestimmte Sender?** Häng das noch an:

```text
Ich möchte nicht alle Sender, sondern nur meine. Hier ist meine Liste: …
Pass die Datei sender.json so an, wie es in EINRICHTEN.md unter „Eigene Senderliste“ steht, und prüf sie danach.
```

## Am Fernseher eintragen

Such in deiner Fernseher-App in den Einstellungen nach „EPG“, „XMLTV“ oder „Programmführer“. Trag dort deine Adresse ein. Sie endet auf `epg.xml.gz`.

Gibt es dort einen Punkt für Senderlogos, stell ihn auf „aus dem Programmführer“. Dann kommen auch die Logos von hier.

## Wenn etwas klemmt

| Das siehst du | Das hilft |
| --- | --- |
| GitHub: rotes Kreuz, „Noch ein Schalter fehlt“ | Schritt 4 von Weg 1 nachholen, dann „Run workflow“ |
| GitHub: „404“ bei deiner Adresse | Zwei Minuten warten. Dann prüfen, ob die Kopie „Public“ ist und `tvandchill` heißt. Hast du ein geheimes Wort eingetragen? Dann gehört es in die Adresse |
| Zu Hause: der Fernseher findet die Adresse nicht | Ist der Computer an? Sind beide im selben WLAN, nicht im Gäste-WLAN? |
| Windows: der Fernseher kommt nicht dran, und die Firewall fragt nicht mehr | Öffne „Windows-Sicherheit“, „Firewall & Netzwerkschutz“, „Zugriff von App durch Firewall zulassen“. Such TVandChill und setz den Haken bei „Privat“. Prüf auch, ob dein Netz auf „Privates Netzwerk“ steht. Hilft das nicht, klick TVandChill dort an und dann auf „Entfernen“. Starte den Computer neu und öffne TVandChill. Dann fragt Windows noch einmal |
| Zu Hause: die Seite sagt, dass kein Programm ankam | Internet prüfen, dann „Update jetzt starten“. Sonst versucht es TV&Chill von allein wieder |
| Ein Sender zeigt nur einen kurzen Hinweis | Für manche Kanäle gibt es nirgends ein Programm |

## Gut zu wissen

- Hier gibt es nur Programmdaten und Logos. Keine Sender, keine Streams, keine Zugänge.
- Das Programm kommt aus frei zugänglichen Quellen: free-epg.de, iptv-epg.org, epgshare01.online und i.mjh.nz. Die Logos kommen zum großen Teil aus [tv-logo/tv-logos](https://github.com/tv-logo/tv-logos).
- Namen und Logos gehören den jeweiligen Sendern und Anbietern. Dieses Projekt ist privat und gehört zu keinem von ihnen.
- Du darfst TV&Chill kopieren und für dich anpassen.

<details>
<summary>Was in den Ordnern steckt</summary>

| Datei | Wofür |
| --- | --- |
| `EINRICHTEN.md` | Genaue Anleitung für KI-Helfer und alle, die es technisch mögen |
| `sender.json`, `logos/` | Alle Sender mit Namen, Logo und den passenden Programm-Quellen |
| `werkzeug/bauen.py` | Holt die Quellen, sucht das beste Programm heraus, schreibt die fertige Datei |
| `werkzeug/einzelheiten.py` | Trägt Staffel, Folge, Beschreibung und Mitwirkende zusammen |
| `werkzeug/uebertragung.py` | Schreibt beim Sport „Live“ oder „Replay“ vor den Titel, aber nur wenn es sicher ist |
| `werkzeug/pruefen.py` | Prüfungen. Schlägt eine fehl, bleibt der letzte gute Stand online |
| `zuhause/` | Die Version für zu Hause, dazu `Dockerfile` und `docker-compose.yml` |
| `seite/`, `marke/` | Die Übersicht und das Logo von TV&Chill |
| `App/` | Kleine Mac-App um deine Übersicht bei GitHub (`App/bauen.sh`) |
| `.github/workflows/` | Der tägliche Ablauf und das Bauen der Apps |

</details>
