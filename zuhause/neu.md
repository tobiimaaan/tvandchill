Die Version für zu Hause. Sie holt alle vier Stunden das Programm und gibt dir eine eigene Adresse in deinem Heimnetz.

| Dein Gerät | Datei |
| --- | --- |
| Mac mit Apple-Chip (M1 und neuer) | `TVandChill-Mac-Apple.zip` |
| Mac mit Intel-Chip | `TVandChill-Mac-Intel.zip` |
| Windows 10 und 11 | `TVandChill-Windows.zip` |
| Linux und Raspberry Pi | `TVandChill-Linux.tar.gz` |

Beim ersten Start fragen Mac und Windows nach, weil die Apps keine bezahlte Unterschrift haben. Was du dann anklickst, steht in der [Anleitung](https://github.com/tobiimaaan/tvandchill#weg-2-am-computer).

**Neu in 1.2:**

- **Sicherer:** Eine fremde Webseite konnte TV&Chill bisher mit einem Trick beenden oder das Mitstarten umschalten. Das geht nicht mehr. Hol dir darum bitte die neue Version.
- **Öfter frisch:** Das Programm kommt jetzt alle vier Stunden neu. So haben auch Pluto TV und ähnliche Sender den ganzen Tag Programm.
- **Sport:** Vor dem Titel steht „Live“ oder „Replay“, wenn es sicher ist.
- **Eigene Senderliste:** Bei Schreibfehlern steht jetzt genau da, welcher Sender gemeint ist.

Deine Adresse bleibt gleich. Starte einfach die neue Version, sie löst die alte ab. Unter Linux nimmst du denselben Befehl wie beim Einrichten. Mit Docker: `docker compose pull && docker compose up -d`

Du brauchst deine Adresse auch in anderen Haushalten? Dann nimm [Weg 1](https://github.com/tobiimaaan/tvandchill#weg-1-bei-github).
