"""Kurze Texte für Sport, zu dem kein Sender eine Beschreibung liefert: Was ist das, seit wann gibt es das, wer hat zuletzt gewonnen?

Jede Zeile in FAKTEN:  Muster für den Titel | was immer stimmt | was nur bis zum Datum stimmt | dieses Datum
Nach dem Datum fällt der zweite Teil von allein weg. Dann nachschlagen, wer gewonnen hat, und hier eintragen.
Nur Geprüftes eintragen. Stand der Sieger: 27.12.2026
"""
from __future__ import annotations
import re
from datetime import datetime
from zoneinfo import ZoneInfo
import uebertragung as ut

KURZ = 70                      # bis zu dieser Länge gilt eine Beschreibung als leer, zum Beispiel „Aus dem MKM Stadium in Hull, England.“
KEIN_SPIEL = re.compile(r"classic|features|originals|\bdoku|\bstory|magazin|podcast|\btalk\b|rückblick", re.I)

FAKTEN = [(re.compile(muster, re.I), immer, zuletzt, int(datetime.strptime(bis, "%d.%m.%Y").replace(tzinfo=ZoneInfo("Europe/Berlin")).timestamp()) if bis else 0) for muster, immer, zuletzt, bis in (
    (r"\bdarts\b.*\bwm\b|world darts championship",
     "Die Darts-WM der PDC gibt es seit 1994. Gespielt wird im Alexandra Palace in London, den alle nur „Ally Pally“ nennen. Rekordsieger ist Phil Taylor mit 14 Titeln.",
     "Titelverteidiger ist Luke Littler aus England. Er gewann das letzte Finale mit 7:1 gegen Gian van Veen. Das nächste Finale ist am 3. Januar 2027.", "04.01.2027"),
    (r"^(?!.*(concacaf|volleyball|rugby|darts)).*nations league",
     "Die Nations League gibt es seit 2018. Hier spielen die Nationalmannschaften aus Europa gegeneinander.",
     "Zuletzt gewann Portugal: 2025 im Elfmeterschießen gegen Spanien. Damit hat Portugal als erstes Land zwei Titel.", "01.06.2027"),
    (r"^(fußball: )?la ?liga \d",
     "LaLiga ist die höchste Liga in Spanien. Es gibt sie seit 1929. Rekordmeister ist Real Madrid.", "Meister 2026 wurde der FC Barcelona.", "01.05.2027"),
    (r"^(fußball: )?serie a\b",
     "Die Serie A ist die höchste Liga in Italien. Rekordmeister ist Juventus Turin.", "Meister 2026 wurde Inter Mailand.", "01.05.2027"),
    (r"^(fußball: )?ligue 1\b",
     "Die Ligue 1 ist die höchste Liga in Frankreich. Rekordmeister ist Paris Saint-Germain.", "Auch 2026 wurde Paris Meister, zum fünften Mal hintereinander.", "01.05.2027"),
    (r"^(fußball: )?(premier league\b(?! 2\b)|pl: )(?!.*darts)",
     "Die Premier League ist die höchste Liga in England. Unter diesem Namen gibt es sie seit 1992.", "Meister 2026 wurde der FC Arsenal, zum ersten Mal seit 22 Jahren.", "01.05.2027"),
    (r"^(fußball: )?bundesliga\b",
     "Die Bundesliga gibt es seit 1963. Rekordmeister ist der FC Bayern München.", "Auch 2026 wurden die Bayern Meister.", "01.04.2027"),
    (r"^(fußball: )?frauen[ -]bundesliga",
     "Die Bundesliga der Frauen gibt es seit 1990.", "Meister 2026 wurde der FC Bayern München, zum vierten Mal hintereinander und ohne eine einzige Niederlage.", "01.04.2027"),
    (r"österreichische bundesliga|admiral bundesliga",
     "Die höchste Liga in Österreich. Rekordmeister ist Rapid Wien.", "Meister 2026 wurde der LASK aus Linz, zum ersten Mal seit 61 Jahren.", "01.05.2027"),
    (r"^(fußball: )?(uefa )?champions league\b",
     "In der Champions League spielen die besten Vereine aus Europa. Rekordsieger ist Real Madrid.", "Sieger 2026 wurde Paris Saint-Germain: im Elfmeterschießen gegen den FC Arsenal.", "01.05.2027"),
    (r"^(fußball: )?(uefa )?europa league\b",
     "Die Europa League ist nach der Champions League der zweitwichtigste Wettbewerb für Vereine in Europa. Rekordsieger ist der FC Sevilla.", "Sieger 2026 wurde Aston Villa: 3:0 gegen den SC Freiburg.", "01.05.2027"),
    (r"^(fußball: )?(uefa )?conference league\b",
     "Die Conference League gibt es seit 2021. Sie ist der dritte Wettbewerb für Vereine in Europa.", "Sieger 2026 wurde Crystal Palace: 1:0 gegen Rayo Vallecano.", "01.05.2027"),
    (r"uefa supercup", "Im Supercup trifft der Sieger der Champions League auf den Sieger der Europa League.", "", ""),
    (r"^saudi pro league\b", "Die höchste Liga in Saudi-Arabien.", "Meister 2026 wurde Al-Nassr mit Cristiano Ronaldo.", "01.05.2027"),
    (r"^(eishockey: )?nhl\b",
     "Die NHL ist die stärkste Eishockey-Liga der Welt. Es gibt sie seit 1917. Gespielt wird um den Stanley Cup.", "2026 holten ihn die Carolina Hurricanes.", "01.06.2027"),
    (r"^(basketball: )?nba\b",
     "Die NBA ist die stärkste Basketball-Liga der Welt. Es gibt sie seit 1946.", "Meister 2026 wurden die New York Knicks, zum ersten Mal seit 53 Jahren.", "01.06.2027"),
    (r"world snooker tour",
     "Auf der World Snooker Tour spielen die besten Profis der Welt. Höhepunkt ist jedes Jahr die WM in Sheffield.", "Weltmeister 2026 wurde Wu Yize aus China: 18:17 im Finale gegen Shaun Murphy.", "30.04.2027"),
    (r"superprestige",
     "Der Superprestige ist eine Rennserie im Cyclocross. Dabei fahren Radprofis durch Matsch und Sand und über Hindernisse.", "Die Gesamtwertung gewannen zuletzt Niels Vandeputte und Aniek van Alphen.", "01.02.2027"),
    (r"x2o.*trophy",
     "Die X2O Trophy ist eine Rennserie im Cyclocross. Dabei fahren Radprofis durch Matsch und Sand und über Hindernisse.", "Die Gesamtwertung gewannen zuletzt Joris Nieuwenhuis und Lucinda Brand.", "01.02.2027"),
    (r"vierschanzentournee",
     "Die Vierschanzentournee gibt es seit 1953. Gesprungen wird in Oberstdorf, Garmisch-Partenkirchen, Innsbruck und Bischofshofen.", "Zuletzt gewann Domen Prevc aus Slowenien. In diesem Winter springen zum ersten Mal auch die Frauen mit.", "07.01.2027"),
)]

def text_fuer(p: dict) -> str:
    t = ut.ohne(p["t"])
    if p.get("h") or ut.FOLGT.search(p["t"]) or KEIN_SPIEL.search(ut._alles(p)): return ""
    for muster, immer, zuletzt, bis in FAKTEN:
        if muster.search(t) and immer not in p.get("d", ""):      # steht schon drin, wenn der eigene letzte Stand einspringt
            return f"{immer} {zuletzt}" if zuletzt and p["s"] < bis and not ut._jahr_vorbei(p) else immer      # „WM 2014“: Wer heute Titelverteidiger ist, passt da nicht hin
    return ""

def ergaenzen(programm: dict) -> int:
    """Hängt den Text an, wo keine oder nur eine sehr kurze Beschreibung steht. Gibt zurück, wie oft."""
    zahl = 0
    for p in (p for liste in programm.values() for p in liste):
        if len(d := p.get("d", "")) < KURZ and (x := text_fuer(p)):
            p["d"] = f"{d}\n{x}" if d else x; zahl += 1
    return zahl
