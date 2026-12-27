#!/usr/bin/env python3
"""TV&Chill: baut einmal am Tag das Fernsehprogramm.

Liest sender.json, holt die öffentlichen Programm-Quellen, sucht für jeden Sender
das beste Programm heraus und schreibt alles in den Ausgabe-Ordner:

  epg.xml.gz / epg.xml   Programm im XMLTV-Format (das trägt man am Fernseher ein)
  logos.txt              Liste aller Logo-Adressen (Logo-Paket für Fernseher-Apps)
  daten/…                kleine Dateien für die Übersichts-Seite und die Mac-App
  stand.json             wann gebaut wurde und was geklappt hat

Braucht nur Python ab 3.11, keine Zusatz-Pakete.
"""
from __future__ import annotations
import argparse, gzip, json, os, re, shutil, sys, time, urllib.request
import xml.etree.ElementTree as ET
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from xml.sax.saxutils import escape, quoteattr
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import einzelheiten as ez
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
}
# Zählt Folgen oft eins zu hoch. Die Nummern werden erst geprüft (siehe Folgenwissen)
UNSICHERE_FOLGEN = {"epgshareDE"}
# Gleiche Daten wie FreeEPG: wird nur gebraucht, wenn FreeEPG ausfällt
ERSATZ = {"iptvepg": "freeepg"}
MAX_DATEI = 400 * 1024 * 1024
MAX_DAUER = 120                                  # Sekunden je Versuch
TAGE_VOR, TAGE_ZURUECK = 8, 1
TOLERANZ = 5 * 60
RESTE = re.compile(r"\s*\(Senderinfo\)\.?|^Infos zur Serie:\s*\.?\s*|Für diesen Beitrag liegen keine weiteren Informationen vor\.?")
# Titel, hinter denen keine echte Sendung steckt
PLATZHALTER = re.compile(
    r"sendepause|station off air|sendeschluss|momentan kein programm|kein(e)? (programm|sendung|übertragung|information)"
    r"|aktuell keine .*sendung|no (programme|program|information|data)\b|\bprogramming$|^d\+ event$|to be announced|^tba$", re.I)


# ---------------------------------------------------------------- Hilfen

def lies_zeit(x: str | None) -> int | None:
    if not x:
        return None
    m = re.match(r"\s*(\d{12})(\d{2})?\s*([+-]\d{4})?", x)
    if not m:
        return None
    try:
        t = datetime.strptime(m[1] + (m[2] or "00"), "%Y%m%d%H%M%S")
    except ValueError:
        return None
    z = m[3] or "+0000"
    versatz = (int(z[1:3]) * 60 + int(z[3:5])) * (1 if z[0] == "+" else -1)
    return int((t - timedelta(minutes=versatz)).replace(tzinfo=timezone.utc).timestamp())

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
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; epg-fetch/1.0)"})
            gesamt, anfang = 0, time.time()
            with urllib.request.urlopen(req, timeout=60) as r, open(ziel + ".teil", "wb") as f:
                while block := r.read1(1 << 18):
                    gesamt += len(block)
                    if time.time() - anfang > MAX_DAUER:      # die Zeitgrenze oben gilt nur je Häppchen
                        raise TimeoutError("Quelle ist zu langsam")
                    if gesamt > MAX_DATEI:
                        raise ValueError("Datei ist unerwartet groß")
                    f.write(block)
            if gesamt < 1000:
                raise ValueError("Datei ist leer")
            os.replace(ziel + ".teil", ziel)
            return {"ok": True, "bytes": gesamt}
        except Exception as e:  # eine kaputte Quelle darf nie alles stoppen
            fehler = f"{type(e).__name__}: {e}"[:200]
            if n + 1 < versuche:
                time.sleep(4 * (n + 1))
    return {"ok": False, "fehler": fehler}

def oeffne(pfad: str):
    with open(pfad, "rb") as f:
        gz = f.read(2) == b"\x1f\x8b"
    return gzip.open(pfad) if gz else open(pfad, "rb")

def lies_quelle(pfad: str, gesucht: set[str], von: int, bis: int, wissen: ez.Folgenwissen | None = None, unsicher: bool = False) -> tuple[dict, str]:
    """Nur die gesuchten Sender lesen. Bricht die Datei ab, bleibt das bis dahin Gelesene."""
    prog: dict[str, list] = defaultdict(list)
    fehler, wurzel = "", None
    try:
        with oeffne(pfad) as f:
            for art, el in ET.iterparse(f, events=("start", "end")):
                if art == "start":
                    if wurzel is None:
                        wurzel = el
                    continue
                if el.tag == "programme":
                    c = el.get("channel")
                    if c in gesucht:
                        s, e = lies_zeit(el.get("start")), lies_zeit(el.get("stop"))
                        t = sauber(el.findtext("title"), 200)
                        if s is not None and t and s < bis and (e is None or e > von):
                            p = eintrag(el, s, e, t, unsicher)
                            prog[c].append(p)
                            if wissen and not unsicher: wissen.merke(p)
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

def eintrag(el, s, e, t, unsicher: bool = False) -> dict:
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

def uebereinstimmung(a: list, b: list, versatz: int) -> int:
    """Wie viele Sendungen laufen in beiden Quellen zur gleichen Zeit (um versatz verschoben)?"""
    zeiten = defaultdict(set)
    for x in a:
        zeiten[x["s"] // 600].add(kern(x["t"])[:12])
    n = 0
    for x in b:
        s, k = (x["s"] + versatz) // 600, kern(x["t"])[:12]
        if k and any(k in zeiten.get(s + d, ()) for d in (-1, 0, 1)):
            n += 1
    return n

def zeitversatz(a: list, b: list) -> int:
    """0 = passt. Sonst die Stunden, um die Quelle b daneben liegt."""
    a, b = [x for x in a if not platzhalter(x)], [x for x in b if not platzhalter(x)]
    if len(a) < 8 or len(b) < 8 or len({kern(x["t"]) for x in b}) < 5:
        return 0
    null = uebereinstimmung(a, b, 0)
    best, h = max((uebereinstimmung(a, b, v * 3600), v) for v in range(-12, 13) if v)
    return h if best >= 6 and best > 2 * null + 2 else 0

def zusammen(listen: list[tuple[str, list]], von: int, bis: int) -> tuple[list, list[str], list[str]]:
    """Beste Quelle zuerst, Lücken aus den nächsten füllen. Platzhalter kommen ganz zuletzt."""
    warnung = []
    if len(listen) > 1:  # Quellen mit falscher Zeitzone aussortieren: die Mehrheit gewinnt
        falsch = defaultdict(int)
        for i, (qa, a) in enumerate(listen):
            for qb, b in listen[i + 1:]:
                if zeitversatz(a, b):
                    falsch[qa] += 1; falsch[qb] += 1
        if falsch:
            schlimm = max(falsch.values())
            # bei Gleichstand (nur zwei Quellen) wird der hinteren misstraut
            raus = [q for q, _ in listen if falsch[q] == schlimm][-1]
            listen = [x for x in listen if x[0] != raus]
            warnung.append(raus)
    belegt: list[dict] = []
    benutzt: list[str] = []
    def einfuegen(p: dict) -> bool:
        for x in belegt:
            tol = min(TOLERANZ, (p["e"] - p["s"]) // 2, (x["e"] - x["s"]) // 2)      # sonst stehen Zwei-Minuten-Sendungen doppelt drin
            if p["s"] < x["e"] - tol and p["e"] > x["s"] + tol:
                return False
        belegt.append(p)
        return True
    for echt in (True, False):
        for q, liste in listen:
            neu = 0
            for p in liste:
                if platzhalter(p) != echt and p["e"] > von and p["s"] < bis:
                    neu += einfuegen(dict(p))
            if neu and q not in benutzt:
                benutzt.append(q)
    belegt.sort(key=lambda x: x["s"])
    for a, b in zip(belegt, belegt[1:]):
        if a["e"] > b["s"]:
            a["e"] = b["s"]
    return [x for x in belegt if x["e"] > x["s"]], benutzt, warnung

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

def programm_fuer(s: dict, daten: dict, von: int, bis: int, wissen: ez.Folgenwissen | None = None) -> tuple[list, list, list]:
    # Ein Eintrag in "quellen" ist [Quelle, Kennung] oder [Quelle, Kennung, Stunden später]
    listen = [(x[0], verschoben(daten[x[0]][x[1]], x[2] if len(x) > 2 else 0)) for x in s.get("quellen", []) if daten.get(x[0], {}).get(x[1])]
    prog, benutzt, warnung = zusammen(listen, von, bis) if listen else ([], [], [])
    if prog and s["art"] in ("dauer",) and len({kern(p["t"]) for p in prog}) <= 1:
        prog, benutzt = [], []       # Dauerschleife ohne echte Titel: lieber ein klarer Hinweis
    if prog:
        # Folge, Folgentitel, Mitwirkende: aus allen Quellen zusammentragen, die diesen Sender kennen
        weitere = [verschoben(daten[x[0]][x[1]], x[2] if len(x) > 2 else 0) for x in s.get("infos", []) if daten.get(x[0], {}).get(x[1])]
        ez.abgleich(prog, [l for _, l in listen] + weitere)
        for p in prog if wissen else []:
            if not p.get("h") and not (p.get("f") or [0, 0])[1] and (w := wissen.kenne(p)): p["f"] = [w[0], w[1], None]
        # Reicht eine Quelle nur wenige Stunden, steht danach ein ehrlicher Hinweis statt einer Lücke
        ende = prog[-1]["e"]
        while ende < bis:
            weiter = min(bis, ende + 12 * 3600)
            prog.append({"s": ende, "e": weiter, "t": "Programm folgt", "d": "Das Programm für diese Zeit kommt mit einem der nächsten Updates.", "h": 1})
            ende = weiter
        return pausen_benennen(prog, s.get("hinweis", "") if s["art"] == "event" else ""), benutzt, warnung
    titel = s.get("titel") or "Kein Programm verfügbar"
    return hinweis_bloecke(titel, s.get("hinweis") or "Für diesen Sender ist kein Programm verfügbar.", von, bis), [], warnung


# ---------------------------------------------------------------- Ausgabe

def schreibe_xmltv(pfad: str, sender: list, programm: dict, basis: str, stand: int):
    with open(pfad, "w", encoding="utf-8", newline="\n") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE tv SYSTEM "xmltv.dtd">\n')
        f.write(f'<tv date="{schreib_zeit(stand)}" generator-info-name="TV&amp;Chill">\n')
        for s in sender:
            f.write(f'<channel id={quoteattr(s["id"])}>')
            for n in [s["name"]] + s.get("alias", []):
                f.write(f'<display-name lang="de">{escape(sauber(n))}</display-name>')
            if s.get("logo"):
                f.write(f'<icon src={quoteattr(basis + "logos/" + s["logo"])}/>')
            f.write("</channel>\n")
        for s in sender:
            for p in programm[s["id"]]:
                f.write(f'<programme start="{schreib_zeit(p["s"])}" stop="{schreib_zeit(p["e"])}" channel={quoteattr(s["id"])}>')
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
    with open(os.path.join(a.projekt, "sender.json"), encoding="utf-8") as f:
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
            return hole(q, quellen[q][1], os.path.join(a.zwischen, q + ".xml"), 1 if q == "letzter" else 3)
        sofort = [q for q in quellen if q not in ERSATZ]
        with ThreadPoolExecutor(4) as ex:
            stand_q = dict(zip(sofort, ex.map(laden, sofort)))
        for q, fuer in ERSATZ.items():   # nur holen, wenn die Haupt-Quelle ausfällt
            stand_q[q] = {"ok": False, "ruht": True} if stand_q[fuer]["ok"] else laden(q)
    else:
        stand_q = {q: {"ok": os.path.exists(os.path.join(a.zwischen, q + ".xml"))} for q in quellen}
    gesucht["letzter"] = {s["id"] for s in sender}

    daten, wissen = {}, ez.Folgenwissen()
    for q in quellen:
        if stand_q[q]["ok"]:
            daten[q], fehler = lies_quelle(os.path.join(a.zwischen, q + ".xml"), gesucht[q], von, bis, None if q == "letzter" else wissen, q in UNSICHERE_FOLGEN)
            if fehler: stand_q[q]["fehler"] = fehler
            if not daten[q]: stand_q[q]["ok"] = False
        print(f"{quellen[q][0]:22} {'ok' if stand_q[q]['ok'] else 'ruht' if stand_q[q].get('ruht') else 'FEHLT':6} {len(daten.get(q, {})):4} Sender  {stand_q[q].get('fehler', '')}", flush=True)
    alt = daten.pop("letzter", {})
    for q in UNSICHERE_FOLGEN & daten.keys():
        wissen.vergleiche(daten[q])
        wissen.entscheide(daten[q])

    programm, info, warnungen = {}, {}, []
    for s in sender:
        prog, benutzt, warn = programm_fuer(s, daten, von, bis, wissen)
        reserve = False
        if not benutzt and s.get("quellen"):
            echt = [p for p in alt.get(s["id"], []) if not platzhalter(p) and p["t"] not in (s.get("titel"), "Kein Programm verfügbar", "Programm folgt")]
            if any(p["e"] > jetzt for p in echt):
                prog, benutzt, reserve = echt, ["letzter"], True
        programm[s["id"]] = prog
        warnungen += [f'{s["name"]}: Quelle {w} hatte falsche Uhrzeiten und wurde weggelassen' for w in warn]
        letzte = max((p["e"] for p in prog if not p.get("h")), default=0)
        info[s["id"]] = {"q": benutzt, "bis": letzte, "n": sum(1 for p in prog if not p.get("h")), **({"reserve": 1} if reserve else {})}

    # Sicherung: lieber den alten Stand online lassen als eine halbleere Liste veröffentlichen
    soll = [s for s in sender if s["art"] in ("programm", "haupt")]
    da = [s for s in soll if info[s["id"]]["bis"] > jetzt + 6 * 3600]
    print(f"Mit Programm: {len(da)} von {len(soll)}")
    if len(da) < a.mindest * len(soll):
        print("ABBRUCH: zu wenig Programm gefunden. Der letzte gute Stand bleibt online.", file=sys.stderr)
        return 2

    aus = a.ausgabe
    shutil.rmtree(aus, ignore_errors=True)
    os.makedirs(os.path.join(aus, "daten", "sender"))
    schreibe_xmltv(os.path.join(aus, "epg.xml"), sender, programm, basis, jetzt)
    with open(os.path.join(aus, "epg.xml"), "rb") as f, open(os.path.join(aus, "epg.xml.gz"), "wb") as z, \
            gzip.GzipFile(filename="epg.xml", mode="wb", fileobj=z, compresslevel=9, mtime=jetzt) as g:
        shutil.copyfileobj(f, g)
    if os.path.isdir(os.path.join(a.projekt, "logos")):
        shutil.copytree(os.path.join(a.projekt, "logos"), os.path.join(aus, "logos"), ignore=shutil.ignore_patterns(".*", "Icon?"))
    seite = os.path.join(a.projekt, "seite")
    for d in sorted(os.listdir(seite)) if os.path.isdir(seite) else []:
        if not d.startswith(".") and not d.startswith("Icon"):
            shutil.copy(os.path.join(seite, d), aus)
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
        "quellen": [{"id": q, "name": quellen[q][0], "ok": stand_q[q]["ok"], "ruht": bool(stand_q[q].get("ruht")), "sender": len(daten.get(q, {}))} for q in QUELLEN],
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

if __name__ == "__main__":
    hier = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--projekt", default=hier)
    p.add_argument("--ausgabe", default=os.path.join(hier, "ausgabe"))
    p.add_argument("--zwischen", default=os.path.join(hier, "zwischen"))
    p.add_argument("--adresse", default="https://tobiimaaan.github.io/tvandchill/")
    p.add_argument("--ohne-netz", action="store_true", help="schon geladene Quellen im Zwischen-Ordner benutzen")
    p.add_argument("--jetzt", type=int, help="nur für Tests: Zeitpunkt als Unix-Zeit")
    p.add_argument("--mindest", type=float, default=0.7, help="Anteil der Sender, die Programm haben müssen")
    sys.exit(bauen(p.parse_args()))
