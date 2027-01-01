#!/usr/bin/env python3
"""TV&Chill: baut mehrmals am Tag das Fernsehprogramm.

Liest sender.json, holt die öffentlichen Programm-Quellen, sucht für jeden Sender
das beste Programm heraus und schreibt alles in den Ausgabe-Ordner:

  epg.xml.gz / epg.xml   Programm im XMLTV-Format (das trägt man am Fernseher ein)
  logos.txt              Liste aller Logo-Adressen (Logo-Paket für Fernseher-Apps)
  daten/…                kleine Dateien für die Übersichts-Seite und die Mac-App
  stand.json             wann gebaut wurde und was geklappt hat

Braucht nur Python ab 3.9, keine Zusatz-Pakete.
"""
from __future__ import annotations
import argparse, gzip, json, os, re, shutil, sys, time, urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape, quoteattr
from html import unescape
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import einzelheiten as ez
import fakten
import texte
import uebertragung as ut
from einzelheiten import falten, kern

BERLIN = ZoneInfo("Europe/Berlin")
QUELLEN = {
    "freeepg":    ("FreeEPG",            "https://www.free-epg.de/api/epg/de.xml.gz"),
    "iptvepg":    ("IPTV-EPG",           "https://iptv-epg.org/files/epg-de.xml.gz"),
    "epgshareDE": ("EPGShare Deutschland", "https://epgshare01.online/epgshare01/epg_ripper_DE1.xml.gz"),
    "epgshareAT": ("EPGShare Österreich", "https://epgshare01.online/epgshare01/epg_ripper_AT1.xml.gz"),
    "epgshareCH": ("EPGShare Schweiz",   "https://epgshare01.online/epgshare01/epg_ripper_CH1.xml.gz"),
    "pluto":      ("Pluto TV",           "https://i.mjh.nz/PlutoTV/de.xml.gz"),
    "samsung":    ("Samsung TV Plus",    "https://i.mjh.nz/SamsungTVPlus/de.xml.gz"),
    "iptvAT":     ("IPTV-EPG Österreich", "https://iptv-epg.org/files/epg-at.xml.gz"),
    "iptvCH":     ("IPTV-EPG Schweiz",   "https://iptv-epg.org/files/epg-ch.xml.gz"),
    "iptvUK":     ("IPTV-EPG England",   "https://iptv-epg.org/files/epg-uk.xml.gz"),
    "epgshareUK": ("EPGShare England",   "https://epgshare01.online/epgshare01/epg_ripper_UK1.xml.gz"),
    "epgshareIE": ("EPGShare Irland",    "https://epgshare01.online/epgshare01/epg_ripper_IE1.xml.gz"),
    "epgshareUS": ("EPGShare USA",       "https://epgshare01.online/epgshare01/epg_ripper_US2.xml.gz"),
    "epgshareCA": ("EPGShare Kanada",    "https://epgshare01.online/epgshare01/epg_ripper_CA2.xml.gz"),
    "plexUS":     ("Plex USA",           "https://epgshare01.online/epgshare01/epg_ripper_PLEX1.xml.gz"),
    "samsungUS":  ("Samsung TV Plus USA", "https://i.mjh.nz/SamsungTVPlus/us.xml.gz"),
}
# Große Dateien, aus denen nur wenige Sender gebraucht werden: Der Rest wird übersprungen, das geht zehnmal so schnell.
# Sie zählen auch nicht mit, wenn es darum geht, welche Folge welchen Titel hat
NUR_EINZELNE = {"iptvAT", "iptvCH", "iptvUK", "epgshareUK", "epgshareIE", "epgshareUS", "epgshareCA", "plexUS", "samsungUS"}
# Zählt Folgen oft eins zu hoch. Die Nummern werden erst geprüft (siehe Folgenwissen)
UNSICHERE_FOLGEN = {"epgshareDE"}
# Gleiches Programm wie FreeEPG, aber mit Folge, Paarung und Mitwirkenden: Die kommen bei FreeEPG dazu. Fällt FreeEPG aus, springt sie ganz ein
ERSATZ = {"iptvepg": "freeepg"}
MAX_DATEI = 400 * 1024 * 1024
MAX_DAUER = 120                                  # Sekunden je Versuch
TAGE_VOR, TAGE_ZURUECK = 8, 1
TOLERANZ = 5 * 60
ZU_LANG = 6 * 3600                               # meist ein falsches Ende: kommt erst dran, wenn keine andere Quelle etwas weiß
RESTE = re.compile(r"\s*\(Senderinfo\)\.?|^Infos zur Serie:\s*\.?\s*|Für diesen Beitrag liegen keine weiteren Informationen vor\.?|^No Description Info\.?$")
# Titel, hinter denen keine echte Sendung steckt
PLATZHALTER = re.compile(
    r"sendepause|station off air|sendeschluss|momentan kein programm|kein(e)? (programm|sendung|übertragung|information)"
    r"|aktuell keine .*sendung|\(lang=\)$|no (programme|program|information|data)\b|\bprogramming$|^d\+ event$|to be announced|^tba$"
    r"|^(channel )?off air$|^no (event|game|fixture)s? today|^sign(ing)? off$|^this is (tnt sports|ultra hd)|^welcome to tnt sports box office|programmes coming soon|^upcoming - mlb|^local origination$|^kein geplantes event", re.I)


# ---------------------------------------------------------------- Hilfen

def lies_zeit(x: str | None) -> int | None:
    if not x:
        return None
    m = re.match(r"\s*(\d{12})(\d{2})?\s*([+-]\d{4})?", x)
    if not m:
        return None
    try:
        t = datetime.strptime(m[1] + (m[2] or "00"), "%Y%m%d%H%M%S")
        z = m[3] or "+0000"
        versatz = (int(z[1:3]) * 60 + int(z[3:5])) * (1 if z[0] == "+" else -1)
        return int((t - timedelta(minutes=versatz)).replace(tzinfo=timezone.utc).timestamp())
    except (ValueError, OverflowError):      # ein unsinniges Datum kostet nur diese eine Sendung
        return None

def schreib_zeit(t: int) -> str:
    return datetime.fromtimestamp(t, BERLIN).strftime("%Y%m%d%H%M%S %z")

def sauber(s: str | None, laenge: int = 0) -> str:
    """Steuerzeichen raus, Leerraum glätten, optional kürzen."""
    if not s:
        return ""
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufffe\uffff]", "", s)
    s = re.sub(r"(?:\\r)?\\n|\\r", "\n", s)          # manche Quellen schreiben den Zeilenumbruch als Text
    s = re.sub(r"[ \t\r\f\v]+", " ", s)
    s = re.sub(r"\s*\n\s*", "\n", s).strip()
    if laenge and len(s) > laenge:
        s = s[:laenge].rsplit(" ", 1)[0].rstrip(" ,.;:-") + " …"
    return s


# ---------------------------------------------------------------- Quellen holen

def hole(name: str, url: str, ziel: str, versuche: int = 3) -> dict:
    fehler = ""
    for n in range(versuche):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; epg-fetch/1.0)", "Accept-Encoding": "gzip"})      # FreeEPG: 11 statt 68 MB
            gesamt, anfang = 0, time.time()
            with urllib.request.urlopen(req, timeout=60) as r, open(ziel + ".teil", "wb") as f:
                while block := r.read1(1 << 18):
                    gesamt += len(block)
                    if time.time() - anfang > MAX_DAUER:      # die Zeitgrenze oben gilt nur je Häppchen
                        raise TimeoutError("Quelle ist zu langsam")
                    if gesamt > MAX_DATEI:
                        raise ValueError("Datei ist unerwartet groß")
                    f.write(block)
                soll = r.headers.get("Content-Length")
                if soll and soll.isdigit() and int(soll) != gesamt:
                    raise ValueError("Datei ist unvollständig")
            if gesamt < 1000:
                raise ValueError("Datei ist leer")
            os.replace(ziel + ".teil", ziel)
            return {"ok": True, "bytes": gesamt}
        except Exception as e:  # eine kaputte Quelle darf nie alles stoppen
            fehler = f"{type(e).__name__}: {e}"[:200]
            if n + 1 < versuche:
                time.sleep(4 * (n + 1))
    return {"ok": False, "fehler": fehler}

@contextmanager
def oeffne(pfad: str):
    """Packt aus, wenn nötig auch zweimal: Mancher Server verpackt eine fertige .gz für den Weg noch einmal."""
    with open(pfad, "rb") as f:
        while f.peek(2)[:2] == b"\x1f\x8b": f = gzip.GzipFile(fileobj=f, mode="rb")
        yield f

def einzelne(f, gesucht: set[str]):
    """Nur die Sendungen der gesuchten Sender, ohne den Rest der Datei auszuwerten."""
    rest = b""
    while block := f.read(1 << 20):
        *teile, rest = (rest + block).split(b"</programme>")
        if len(rest) > 1 << 24: raise ValueError("Datei ist kein Fernsehprogramm")
        for x in teile:
            x = x[max(x.rfind(b"<programme"), 0):]
            if (m := re.search(rb"""\schannel=["']([^"'>]*)["']""", x[:400])) and unescape(m[1].decode("utf-8", "replace")) in gesucht:
                try: yield ET.fromstring(x + b"</programme>")
                except ET.ParseError: pass               # eine kaputte Sendung kostet nur diese eine

def lies_quelle(pfad: str, gesucht: set[str], von: int, bis: int, wissen: ez.Folgenwissen | None = None, unsicher: bool = False, schnell: bool = False) -> tuple[dict, str]:
    """Nur die gesuchten Sender lesen. Bricht die Datei ab, bleibt das bis dahin Gelesene."""
    prog: dict[str, list] = defaultdict(list)
    fehler, wurzel = "", None
    def nimm(el, c):
        s, e = lies_zeit(el.get("start")), lies_zeit(el.get("stop"))
        t = sauber(el.findtext("title"), 200)
        if s is not None and t and s < bis and (e is None or e > von):
            prog[c].append(p := eintrag(el, s, e, t, unsicher, schnell))
            return p
    try:
        with oeffne(pfad) as f:
            if schnell:
                for el in einzelne(f, gesucht): nimm(el, el.get("channel"))
                return {c: glaetten(p) for c, p in prog.items()}, ""
            for art, el in ET.iterparse(f, events=("start", "end")):
                if art == "start":
                    if wurzel is None:
                        wurzel = el
                    continue
                if el.tag == "programme":
                    c = el.get("channel")
                    if c in gesucht:
                        if (p := nimm(el, c)) and wissen and not unsicher: wissen.merke(p)
                    elif wissen and not unsicher and el.find("episode-num") is not None and el.find("sub-title") is not None:
                        wissen.merke(folge_nur(el))      # auch andere Sender verraten, welche Folge welchen Titel hat
                    wurzel.clear()
                elif el.tag == "channel":
                    wurzel.clear()
    except Exception as e:
        fehler = f"{type(e).__name__}: {e}"[:200]
    return {c: glaetten(p) for c, p in prog.items()}, fehler

def folge_finden(el, p: dict, unsicher: bool):
    for ep in el.findall("episode-num"):
        text = ep.text or ""
        if f := ez.folge_lesen(ep.get("system") or "", text):
            sicher = not unsicher or re.fullmatch(r"\s*S\d+\s*E\d+\s*", text)
            p.setdefault("f" if sicher else "g", f)

def folge_nur(el) -> dict:
    p = {"t": sauber(el.findtext("title"), 200) or "-", "u": sauber(el.findtext("sub-title"), 200)}
    folge_finden(el, p, False)
    return ez.ordnen(p)

def eintrag(el, s, e, t, unsicher: bool = False, einzeln: bool = False) -> dict:
    p = {"s": s, "e": e, "t": t}
    if x := sauber(el.findtext("sub-title"), 200): p["u"] = x
    if k := ez.arten([sauber(c.text, 40) for c in el.findall("category") if c.text]): p["k"] = k
    if (j := re.match(r"(?:19[2-9]|20)\d+", el.findtext("date") or "")) and j[0][:4] != "1970": p["j"] = j[0][:4]
    if l := ez.LAND.get((el.findtext("country") or "").strip(), ""): p["l"] = l
    folge_finden(el, p, unsicher)
    if (c := el.find("credits")) is not None:
        namen = lambda art: list(dict.fromkeys(x for y in c.findall(art) if (x := sauber(y.text, 60)) and x != "NN" and not re.search(r"[{}]", y.text)))
        if a := namen("actor")[:4]: p["a"] = a
        if r := namen("director"): p["r"] = r[0]
    for x in el.findall("rating"):
        if x.get("system") == "FSK" and (m := re.match(r"\d+", x.findtext("value") or "")): p["fsk"] = int(m[0])
    i = el.find("icon")
    if i is not None and (i.get("src") or "").startswith("https://"): p["b"] = i.get("src")
    if x := ut.zeichen(t, p.get("u", ""), el.findtext("desc") or "", el.find("premiere") is not None and not einzeln): p["w"] = x      # in den englischen Listen heißt „premiere“ nur „neu“
    ez.ordnen(p)
    if x := RESTE.sub("", sauber(el.findtext("desc"))).strip():
        p["d"] = x
        ez.entkleiden(p)
        if "d" in p: p["d"] = re.sub(r"(?<!\.)\.\.$", ".", p["d"])
        if len(p.get("d", "")) > 900: p["d"] = sauber(p["d"], 900)
        if kern(p.get("d", "")) in ("", kern(t), kern(p.get("u", "")) or "-"): p.pop("d", None)   # nur der Titel noch einmal: keine Beschreibung
    return p

def glaetten(p: list) -> list:
    """Sortieren, Doppelte raus, fehlende Enden ergänzen, Überlappungen kürzen."""
    p.sort(key=lambda x: (x["s"], -(x["e"] or 0)))
    aus: list = []
    for x in p:
        if aus and x["s"] == aus[-1]["s"]:
            if platzhalter(aus[-1]) and not platzhalter(x):
                aus[-1] = x
            continue
        aus.append(x)
    for a, b in zip(aus, aus[1:]):
        if a["e"] is None or a["e"] > b["s"]:
            a["e"] = b["s"]
    if aus and aus[-1]["e"] is None:
        aus[-1]["e"] = aus[-1]["s"] + 3600
    return [x for x in aus if 0 < x["e"] - x["s"] <= 36 * 3600]

def platzhalter(p: dict) -> bool:
    return bool(PLATZHALTER.search(p["t"]))


# ---------------------------------------------------------------- Zusammenführen

def zeitversatz(a: list, b: list) -> int:
    """0 = passt. Sonst die Stunden, um die Quelle b daneben liegt."""
    a, b = [x for x in a if not platzhalter(x)], [x for x in b if not platzhalter(x)]
    if len(a) < 8 or len(b) < 8 or len({kern(x["t"]) for x in b}) < 5:
        return 0
    zeiten = defaultdict(set)
    for x in a: zeiten[x["s"] // 600].add(kern(x["t"])[:12])
    titel = [(x["s"], k) for x in b if (k := kern(x["t"])[:12])]
    def gleich(versatz: int) -> int:      # wie viele Sendungen laufen in beiden Quellen zur gleichen Zeit (um versatz verschoben)?
        return sum(any(k in zeiten.get((s + versatz) // 600 + d, ()) for d in (-1, 0, 1)) for s, k in titel)
    null = gleich(0)
    if len(titel) <= 2 * null + 2:        # mehr als ein Drittel passt schon: keine Verschiebung möglich
        return 0
    best, h = max((gleich(v * 3600), v) for v in range(-12, 13) if v)
    return h if best >= 6 and best > 2 * null + 2 else 0

def widersprueche(listen: list[tuple[str, list]]) -> list[tuple[str, str]]:
    """Paare von Quellen, die dasselbe Programm zu verschiedenen Uhrzeiten melden."""
    return [(qa, qb) for i, (qa, a) in enumerate(listen) for qb, b in listen[i + 1:] if qa != qb and zeitversatz(a, b)]

def falsche_zeiten(listen: list, paare: list, ruf: dict) -> list[str]:
    """Welche Quellen fliegen raus? Die mit den meisten Widersprüchen, bei Gleichstand die, die auch bei anderen Sendern auffällt."""
    raus, reihenfolge = [], list(dict.fromkeys(q for q, _ in listen))
    while paare:
        n = defaultdict(int)
        for q in (q for x in paare for q in x): n[q] += 1
        schlimm = max(n, key=lambda q: (n[q], ruf.get(q, 0), reihenfolge.index(q)))
        raus.append(schlimm)
        paare = [x for x in paare if schlimm not in x]
    return raus

def zusammen(listen: list[tuple[str, list]], von: int, bis: int) -> tuple[list, list[str]]:
    """Beste Quelle zuerst, Lücken aus den nächsten füllen. Platzhalter kommen ganz zuletzt."""
    belegt: list[dict] = []
    benutzt: list[str] = []
    def einfuegen(p: dict) -> bool:
        for x in belegt:
            # Kleine Überschneidungen sind erlaubt, aber nie mehr als die halbe Sendung.
            # Sonst stehen Zwei-Minuten-Sendungen doppelt drin oder schneiden einen ganzen Film ab.
            if min(p["e"], x["e"]) - max(p["s"], x["s"]) > min(TOLERANZ, (p["e"] - p["s"]) // 2, (x["e"] - x["s"]) // 2):
                return False
        belegt.append(p)
        return True
    def reste(p: dict) -> list:
        """Von einem überlangen Eintrag nur die Stücke nehmen, für die es sonst nichts gibt und vor denen dieselbe Sendung läuft."""
        stuecke, ab, davor = [], p["s"], True
        for x in sorted((x for x in belegt if x["s"] < p["e"] and x["e"] > p["s"]), key=lambda x: x["s"]):
            if davor: stuecke.append((ab, x["s"]))
            ab, davor = max(ab, x["e"]), kern(x["t"]) == kern(p["t"]) and x["e"] - x["s"] > 3 * 3600
        if davor: stuecke.append((ab, p["e"]))
        return [{**p, "s": s, "e": e} for s, e in stuecke if e - s >= 3600]
    for echt in (True, False):
        for q, liste in listen:
            neu = 0
            for p in liste:
                if (platzhalter(p) or p["e"] - p["s"] > ZU_LANG) != echt and p["e"] > von and p["s"] < bis:
                    neu += sum(einfuegen(x) for x in ([dict(p)] if echt or platzhalter(p) else reste(p)))
            if neu and q not in benutzt:
                benutzt.append(q)
    belegt.sort(key=lambda x: x["s"])
    for a, b in zip(belegt, belegt[1:]):
        if a["e"] > b["s"]:
            a["e"] = b["s"]
    return [x for x in belegt if x["e"] > x["s"]], benutzt

def hinweis_bloecke(titel: str, text: str, von: int, bis: int, stunden: int = 12) -> list:
    tag = datetime.fromtimestamp(von, BERLIN).replace(hour=0, minute=0, second=0, microsecond=0)
    aus, schritt = [], timedelta(hours=stunden)
    while tag.timestamp() < bis:
        ende = (tag + schritt)
        aus.append({"s": int(tag.timestamp()), "e": int(ende.timestamp()), "t": titel, "d": text, "h": 1})
        tag = ende
    return aus

def pausen_benennen(prog: list, text: str) -> list:
    """Platzhalter einheitlich 'Sendepause' nennen und direkt aufeinanderfolgende zusammenfassen."""
    aus: list = []
    for p in prog:
        if platzhalter(p):
            p = {"s": p["s"], "e": p["e"], "t": "Sendepause", "d": text or "Gerade läuft hier keine Übertragung.", "h": 1}
            if aus and aus[-1].get("h") and p["s"] - aus[-1]["e"] <= TOLERANZ and p["e"] - aus[-1]["s"] <= 12 * 3600:
                aus[-1]["e"] = p["e"]
                continue
        aus.append(p)
    return aus

def verschoben(liste: list, stunden: float) -> list:
    v = int(stunden * 3600)
    return [{**p, "s": p["s"] + v, "e": p["e"] + v} for p in liste] if v else liste

def listen_fuer(s: dict, daten: dict, feld: str) -> list[tuple[str, list]]:
    """Ein Eintrag in "quellen" oder "infos" ist [Quelle, Kennung] oder [Quelle, Kennung, Stunden später]"""
    return [(x[0], verschoben(daten[x[0]][x[1]], x[2] if len(x) > 2 else 0)) for x in s.get(feld, []) if daten.get(x[0], {}).get(x[1])]

def programm_fuer(s: dict, listen: list, infos: list, von: int, bis: int, wissen: ez.Folgenwissen | None = None) -> tuple[list, list]:
    prog, benutzt = zusammen(listen, von, bis)
    if prog and s["art"] in ("dauer",) and len({kern(p["t"]) for p in prog}) <= 1:
        prog, benutzt = [], []       # Dauerschleife ohne echte Titel: lieber ein klarer Hinweis
    if prog:
        # Folge, Folgentitel, Mitwirkende: aus allen Quellen zusammentragen, die diesen Sender kennen
        ez.abgleich(prog, [l for _, l in listen + infos])
        for p in prog if wissen else []:
            if not p.get("h") and not (p.get("f") or [0, 0])[1] and (w := wissen.kenne(p)): p["f"] = [w[0], w[1], None]
        # Reicht eine Quelle nur wenige Stunden, steht danach ein ehrlicher Hinweis statt einer Lücke
        ende = prog[-1]["e"]
        while ende < bis:
            weiter = min(bis, ende + 12 * 3600)
            prog.append({"s": ende, "e": weiter, "t": "Programm folgt", "d": "Das Programm für diese Zeit kommt mit einem der nächsten Updates.", "h": 1})
            ende = weiter
        return pausen_benennen(prog, s.get("hinweis", "") if s["art"] == "event" else ""), benutzt
    titel = s.get("titel") or "Kein Programm verfügbar"
    return hinweis_bloecke(titel, texte.hinweis(s), von, bis), []


# ---------------------------------------------------------------- Ausgabe

# Fernseher-Apps vergleichen ihre Senderliste mit den Namen und Kennungen aus dieser Datei. In vielen Listen steht das
# Land davor: „|DE| DAS ERSTE“. Manche Apps lassen das nicht weg und finden „Das Erste“ dann nicht. Deshalb steht jeder
# Name zusätzlich mit Vorsatz drin, immer nach dem richtigen Namen. Angezeigt wird überall der erste.
VORSAETZE = ("DE", "AT", "CH", "MAG")
# Steht bei einem Sender „land“, bekommt er statt dessen nur die Vorsätze dieses Landes. Sonst fände „DE | SKY SPORT F1“ den englischen Sender
LAENDER = {"AT": ("AT",), "CH": ("SH", "CH"), "UK": ("UK",), "US": ("USA", "US"), "CA": ("CA",), "F1": ("F1",)}
ENGLISCH = texte.ENGLISCH

def namen(s: dict) -> list[str]:
    n = [s["name"]] + s.get("alias", [])
    return n + [f"{v} | {x}" for v in LAENDER.get(s.get("land"), VORSAETZE) for x in n]

def kennung(s: dict) -> str:
    """Unter dieser Kennung steht der Sender in der fertigen Datei. „id“ bleibt für alles andere."""
    return s.get("kennung") or s["id"]

def schreibe_xmltv(pfad: str, sender: list, programm: dict, basis: str, stand: int):
    with open(pfad, "w", encoding="utf-8", newline="\n") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE tv SYSTEM "xmltv.dtd">\n')
        f.write(f'<tv date="{schreib_zeit(stand)}" generator-info-name="TV&amp;Chill">\n')
        for s in sender:
            f.write(f'<channel id={quoteattr(kennung(s))}>')
            for n in namen(s):
                f.write(f'<display-name lang="de">{escape(sauber(n))}</display-name>')
            if s.get("logo"):
                f.write(f'<icon src={quoteattr(basis + "logos/" + s["logo"])}/>')
            f.write("</channel>\n")
        for s in sender:
            for p in programm[s["id"]]:
                f.write(f'<programme start="{schreib_zeit(p["s"])}" stop="{schreib_zeit(p["e"])}" channel={quoteattr(kennung(s))}>')
                f.write(f'<title lang="de">{escape(p["t"])}</title>')
                if "u" in p: f.write(f'<sub-title lang="de">{escape(p["u"])}</sub-title>')
                if x := ez.volltext(p): f.write(f'<desc lang="de">{escape(x)}</desc>')
                if "a" in p or "r" in p:
                    f.write("<credits>" + (f'<director>{escape(p["r"])}</director>' if "r" in p else "") + "".join(f"<actor>{escape(x)}</actor>" for x in p.get("a", [])) + "</credits>")
                if "j" in p: f.write(f'<date>{p["j"]}</date>')
                for k in p.get("k", []): f.write(f'<category lang="de">{escape(k)}</category>')
                if "b" in p: f.write(f'<icon src={quoteattr(p["b"])}/>')
                if "l" in p: f.write(f'<country>{escape(p["l"])}</country>')
                if "f" in p:
                    sta, fol, ges = p["f"]
                    f.write(f'<episode-num system="xmltv_ns">{sta - 1 if sta else ""}.{fol - 1 if fol else ""}{f"/{ges}" if ges and fol else ""}.</episode-num>')
                    f.write(f'<episode-num system="onscreen">{f"S{sta}" if sta else ""}{f"E{fol}" if fol else ""}</episode-num>')
                if "fsk" in p: f.write(f'<rating system="FSK"><value>{p["fsk"]}</value></rating>')
                f.write("</programme>\n")
        f.write("</tv>\n")

def json_schreiben(pfad: str, was):
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "w", encoding="utf-8") as f:
        json.dump(was, f, ensure_ascii=False, separators=(",", ":"))

def bauen(a) -> int:
    start = time.time()
    jetzt = int(a.jetzt or start)
    heute = datetime.fromtimestamp(jetzt, BERLIN).replace(hour=0, minute=0, second=0, microsecond=0)
    von, bis = int((heute - timedelta(days=TAGE_ZURUECK)).timestamp()), int((heute + timedelta(days=TAGE_VOR)).timestamp())
    with open(a.sender or os.path.join(a.projekt, "sender.json"), encoding="utf-8-sig") as f:
        sender = json.load(f)["sender"]
    basis = a.adresse.rstrip("/") + "/"
    os.makedirs(a.zwischen, exist_ok=True)

    gesucht: dict[str, set] = defaultdict(set)
    for s in sender:
        for x in s.get("quellen", []) + s.get("infos", []):
            gesucht[x[0]].add(x[1])
    quellen = dict(QUELLEN)
    stand_q = {}
    if not a.ohne_netz:
        # der letzte eigene Stand dient als Reserve, falls Quellen ausfallen
        quellen["letzter"] = ("Letzter Stand", basis + "epg.xml.gz")
        def laden(q):
            if q == "letzter" and a.letzter:         # die Version für zu Hause hat ihren letzten Stand auf der Platte
                try: shutil.copy(a.letzter, os.path.join(a.zwischen, "letzter.xml")); return {"ok": True}
                except OSError as e: return {"ok": False, "fehler": str(e)[:200]}
            return hole(q, quellen[q][1], os.path.join(a.zwischen, q + ".xml"), 1 if q == "letzter" else 2 if q in ERSATZ else 3)
        with ThreadPoolExecutor(4) as ex:
            stand_q = dict(zip(quellen, ex.map(laden, quellen)))
    else:
        stand_q = {q: {"ok": os.path.exists(os.path.join(a.zwischen, q + ".xml"))} for q in quellen}
    gesucht["letzter"] = {x for s in sender for x in (kennung(s), s["id"])}      # der letzte Stand kann noch die alte Kennung haben

    daten, wissen = {}, ez.Folgenwissen()
    for q in quellen:
        if stand_q[q]["ok"]:
            daten[q], fehler = lies_quelle(os.path.join(a.zwischen, q + ".xml"), gesucht[q], von, bis, None if q == "letzter" else wissen, q in UNSICHERE_FOLGEN, q in NUR_EINZELNE)
            if fehler: stand_q[q]["fehler"] = fehler
            if not daten[q]: stand_q[q]["ok"] = False
            stand_q[q]["sender"] = len(daten[q])
        print(f"{quellen[q][0]:22} {'ok' if stand_q[q]['ok'] else 'ruht' if stand_q[q].get('ruht') else 'FEHLT':6} {len(daten.get(q, {})):4} Sender  {stand_q[q].get('fehler', '')}", flush=True)
    alt = daten.pop("letzter", {})
    for e, fuer in ERSATZ.items():
        if stand_q[fuer]["ok"] and not stand_q[fuer].get("fehler"):
            if stand_q[e]["ok"]: ez.anreichern(daten[fuer], daten.pop(e))      # danach nicht mehr gebraucht. Bliebe sie, zählte dieselbe Uhrzeit doppelt
            else: stand_q[e]["ruht"] = True                                    # fehlt sie, fehlen nur Einzelheiten
    for p in (p for q in NUR_EINZELNE - {"iptvAT", "iptvCH"} for liste in daten.get(q, {}).values() for p in liste): texte.untertitel(p)
    for q in daten: ut.vermerken(q, daten[q], platzhalter)
    for q in UNSICHERE_FOLGEN & daten.keys():
        wissen.vergleiche(daten[q])
        wissen.entscheide(daten[q])

    # Erst alle Sender ansehen: welche Quelle liegt mit den Uhrzeiten daneben?
    kaputt = {q for q, x in stand_q.items() if q != "letzter" and not x.get("ruht") and (not x["ok"] or x.get("fehler"))}
    def sammeln():
        listen, paare, ruf = {}, {}, defaultdict(int)
        for s in sender:
            l = listen_fuer(s, daten, "quellen")
            if s.get("quellen") and (any(x[0] in kaputt for x in s["quellen"]) or not any(p["e"] > jetzt and not platzhalter(p) for _, y in l for p in y)):
                # Eine Quelle fehlt: was sie nicht liefert, kommt aus dem letzten eigenen Stand
                if echt := [p for p in alt.get(kennung(s)) or alt.get(s["id"], []) if p["t"] not in (s.get("titel"), "Kein Programm verfügbar", "Programm folgt")]: l.append(("letzter", [ut.zurueck(p) for p in echt] if ut.ist_sport(s) else echt))
            listen[s["id"]] = l, listen_fuer(s, daten, "infos")
            paare[s["id"]] = widersprueche(l + listen[s["id"]][1])
            for x in paare[s["id"]]:
                for q in x: ruf[q] += 1
        return listen, paare, ruf
    listen, paare, ruf = sammeln()
    if ruf:      # Widerspricht eine Quelle bei vielen Sendern, stimmt ihre ganze Uhr nicht: dann komplett weglassen
        (q, n), zweite = max(ruf.items(), key=lambda x: x[1]), sorted(ruf.values())[-2]
        if n >= 20 and n > 1.5 * zweite and q != "letzter":
            daten.pop(q); kaputt.add(q); stand_q[q].update(ok=False, fehler="Die Uhrzeiten stimmen heute nicht")
            print(f"{quellen[q][0]}: Uhrzeiten falsch bei {n} Vergleichen, wird heute weggelassen")
            listen, paare, ruf = sammeln()

    programm, info, warnungen, gute = {}, {}, [], {}
    for s in sender:
        l, i = listen[s["id"]]
        raus = falsche_zeiten(l + i, paare[s["id"]], ruf)
        prog, benutzt = programm_fuer(s, [x for x in l if x[0] not in raus], [x for x in i if x[0] not in raus], von, bis, wissen)
        reserve = "letzter" in benutzt
        gute[s["id"]] = [y for q, y in l + i if q not in raus and q != "letzter"]
        programm[s["id"]] = prog
        warnungen += [f'{s["name"]}: Quelle {w} hatte falsche Uhrzeiten und wurde weggelassen' for w in raus]
        letzte = max((p["e"] for p in prog if not p.get("h")), default=0)
        info[s["id"]] = {"q": benutzt, "bis": letzte, "n": sum(1 for p in prog if not p.get("h")), **({"reserve": 1} if reserve else {})}

    zahl = ut.eintragen(sender, programm, gute)
    deutsch, sport = texte.eindeutschen(sender, programm), fakten.ergaenzen({s["id"]: programm[s["id"]] for s in sender if s.get("land") not in ENGLISCH})
    print(f"Sport: {zahl['live']} mal Live, {zahl['replay']} mal Replay. Eigener Text: {deutsch} mal statt Englisch, {sport} mal beim Sport, {texte.ergaenzen(sender, programm)} mal, wo gar nichts stand")

    # Sicherung: lieber den alten Stand online lassen als eine halbleere Liste veröffentlichen
    soll = [s for s in sender if s["art"] in ("programm", "haupt")]
    da = [s for s in soll if info[s["id"]]["bis"] > jetzt + 6 * 3600]
    print(f"Mit Programm: {len(da)} von {len(soll)}")
    zaehlt = [s for s in soll if s.get("land") not in ENGLISCH] or soll      # fallen nur die Quellen aus England und Amerika aus, geht es für alle anderen weiter
    if sum(s in da for s in zaehlt) < a.mindest * len(zaehlt):
        print("ABBRUCH: zu wenig Programm gefunden. Der letzte gute Stand bleibt online.", file=sys.stderr)
        return 2

    aus = a.ausgabe
    shutil.rmtree(aus, ignore_errors=True)
    os.makedirs(os.path.join(aus, "daten", "sender"))
    schreibe_xmltv(os.path.join(aus, "epg.xml"), sender, programm, basis, jetzt)
    with open(os.path.join(aus, "epg.xml"), "rb") as f, open(os.path.join(aus, "epg.xml.gz"), "wb") as z, \
            gzip.GzipFile(filename="epg.xml", mode="wb", fileobj=z, compresslevel=9, mtime=jetzt) as g:
        shutil.copyfileobj(f, g)
    if os.path.isdir(os.path.join(a.projekt, "logos")) and not a.nur_daten:
        shutil.copytree(os.path.join(a.projekt, "logos"), os.path.join(aus, "logos"), ignore=shutil.ignore_patterns(".*", "Icon?"))
    seite = os.path.join(a.projekt, "seite")
    for d in sorted(os.listdir(seite)) if os.path.isdir(seite) and not a.nur_daten else []:
        if not d.startswith(".") and not d.startswith("Icon"):
            shutil.copy(os.path.join(seite, d), aus)
    if os.path.exists(html := os.path.join(aus, "index.html")):      # die eigene Adresse für geteilte Links einsetzen
        with open(html, encoding="utf-8") as f: text = f.read()
        with open(html, "w", encoding="utf-8") as f: f.write(text.replace("__ADRESSE__", basis))
    logos = sorted({s["logo"] for s in sender if s.get("logo")})
    with open(os.path.join(aus, "logos.txt"), "w", encoding="utf-8") as f:
        f.writelines(f"{basis}logos/{l}\n" for l in logos)
    open(os.path.join(aus, ".nojekyll"), "w").close()

    # Kleine Dateien für die Übersicht: 'jetzt' mit gut drei Tagen Titeln (damit sie auch noch voll ist, wenn ein Update ausfällt), je Sender eine Datei mit allem
    kurz = {}
    for s in sender:
        p = programm[s["id"]]
        kurz[s["id"]] = [kurzform(x) for x in p if x["e"] > jetzt - 3600 * 6 and x["s"] < jetzt + 84 * 3600]
        json_schreiben(os.path.join(aus, "daten", "sender", dateiname(s["id"]) + ".json"),
                       [{k: v for k, v in (("s", x["s"]), ("e", x["e"]), ("t", x["t"]), ("f", "" if x.get("h") else ez.folgentext(x)), ("o", "" if x.get("h") else ez.einordnung(x)),
                          ("d", x.get("d")), ("m", ez.besetzung(x)), ("fsk", x.get("fsk")), ("h", x.get("h"))) if v} for x in p])
    json_schreiben(os.path.join(aus, "daten", "jetzt.json"), kurz)
    echte = [p for l in programm.values() for p in l if not p.get("h")]
    stand = {
        "stand": jetzt, "version": 1, "dauer": round(time.time() - start), "adresse": basis + "epg.xml.gz", "logos": basis + "logos.txt",
        "zahlen": {"sender": len(sender), "mitProgramm": sum(1 for s in sender if info[s["id"]]["n"]), "sollProgramm": len(soll), "istProgramm": len(da),
                   "mitLogo": sum(1 for s in sender if s.get("logo")), "sendungen": len(echte), "mitBeschreibung": sum(1 for p in echte if p.get("d")), "mitFolge": sum(1 for p in echte if p.get("f") or p.get("u")),
                   "bytes": os.path.getsize(os.path.join(aus, "epg.xml.gz"))},
        "bis": max((i["bis"] for i in info.values()), default=0),
        "quellen": [{"id": q, "name": quellen[q][0], "ok": stand_q[q]["ok"], "ruht": bool(stand_q[q].get("ruht")), **({"halb": 1} if stand_q[q]["ok"] and stand_q[q].get("fehler") else {}), "sender": stand_q[q].get("sender", 0)} for q in QUELLEN],
        "fehlen": [s["name"] for s in soll if s not in da], "warnungen": warnungen[:50],
        "sender": [{"id": s["id"], "name": s["name"], "gruppe": s["gruppe"], "art": s["art"], "logo": s.get("logo"), "datei": dateiname(s["id"]), **({"alias": s["alias"]} if s.get("alias") else {}),
                    **info[s["id"]]} for s in sender],
    }
    json_schreiben(os.path.join(aus, "stand.json"), stand)
    print(json.dumps(stand["zahlen"], ensure_ascii=False), f"in {time.time() - start:.0f} s")
    for w in warnungen[:20]: print("Hinweis:", w)
    if stand["fehlen"]: print("Ohne aktuelles Programm:", ", ".join(stand["fehlen"]))
    return 0

def kurzform(p: dict) -> list:
    """Für die Liste: Anfang, Ende, Titel, Hinweis ja/nein, Folge, Anfang der Beschreibung"""
    if p.get("h"): return [p["s"], p["e"], p["t"], 1]
    x = [p["s"], p["e"], p["t"], 0, ez.folgentext(p), sauber(p.get("d", "").replace("\n", " "), 150)]
    while x[-1] in ("", 0): x.pop()
    return x

def dateiname(i: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", falten(i.replace("+", "-plus"))).strip("-")

def argumente() -> argparse.ArgumentParser:
    hier = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--projekt", default=hier)
    p.add_argument("--ausgabe", default=os.path.join(hier, "ausgabe"))
    p.add_argument("--zwischen", default=os.path.join(hier, "zwischen"))
    p.add_argument("--adresse", default="http://localhost:8787/", help="unter dieser Adresse liegt das Ergebnis später")
    p.add_argument("--sender", default="", help="andere sender.json benutzen")
    p.add_argument("--letzter", default="", help="letzter Stand als Datei statt aus dem Netz")
    p.add_argument("--nur-daten", action="store_true", help="Logos und Übersichts-Seite nicht in die Ausgabe kopieren")
    p.add_argument("--ohne-netz", action="store_true", help="schon geladene Quellen im Zwischen-Ordner benutzen")
    p.add_argument("--jetzt", type=int, help="nur für Tests: Zeitpunkt als Unix-Zeit")
    p.add_argument("--mindest", type=float, default=0.7, help="Anteil der Sender, die Programm haben müssen")
    return p

if __name__ == "__main__":
    sys.exit(bauen(argumente().parse_args()))
