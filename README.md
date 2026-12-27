<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="marke/logo-dunkel.svg">
    <img src="marke/logo-hell.svg" alt="TV&amp;Chill" width="480">
  </picture>
</h1>

Eine digitale TV-Zeitung (EPG) für alle deutschen Sender. Mit Logos, Beschreibung, Staffel und Folge.
Es erneuert sich jeden Tag von allein.

**Adresse für den Fernseher (XMLTV):**

```
https://tobiimaaan.github.io/tvandchill/epg.xml.gz
```

**Übersicht zum Anschauen:** https://tobiimaaan.github.io/tvandchill/

**Nur die Logos:** https://tobiimaaan.github.io/tvandchill/logos.txt

## Was drin ist

| Datei | Wofür |
| --- | --- |
| `sender.json` | Alle Sender mit Namen, Logo und den passenden Programm-Quellen |
| `logos/` | Ein Bild je Sender |
| `werkzeug/bauen.py` | Holt die Quellen, sucht das beste Programm heraus, schreibt die fertige Datei |
| `werkzeug/einzelheiten.py` | Trägt Staffel, Folge, Beschreibung und Mitwirkende zusammen |
| `werkzeug/pruefen.py` | Prüfungen. Schlägt eine fehl, bleibt der letzte gute Stand online |
| `seite/` | Die Übersicht |
| `marke/` | Das Logo von TV&Chill |
| `App/` | Kleine Mac-App um die Übersicht (`App/bauen.sh`) |
| `.github/workflows/programm.yml` | Der tägliche Ablauf |

## Gut zu wissen

- Hier gibt es nur Programmdaten und Logos. Keine Sender, keine Streams, keine Zugänge.
- Das Programm kommt aus frei zugänglichen Quellen: free-epg.de, epgshare01.online und i.mjh.nz. Die Logos kommen zum großen Teil aus [tv-logo/tv-logos](https://github.com/tv-logo/tv-logos).
- Namen und Logos gehören den jeweiligen Sendern und Anbietern. Dieses Projekt ist privat und gehört zu keinem von ihnen.
- Für manche Kanäle gibt es nirgends ein Programm. Dort steht ein kurzer Hinweis.

## Selbst bauen

```
python3 werkzeug/bauen.py
python3 werkzeug/pruefen.py
```

Braucht nur Python ab 3.11.

Für eine eigene Kopie auf GitHub: erst unter „Settings“, „Pages“ die Quelle „GitHub Actions“ wählen, dann hochladen.
