"""Sport: Läuft das gerade wirklich, oder ist es eine alte Übertragung?

Vor dem Titel steht dann „Live“ oder „Replay“. Dafür wird jeder Eintrag beim Einlesen gekennzeichnet:
  w = "L"  eine Quelle sagt: live
  w = "R"  eine Quelle sagt ausdrücklich: Wiederholung
  w = "N"  die Quelle meldet Live-Sendungen zuverlässig und sagt hier nichts davon
Sagt eine Quelle „live“, gilt das mehr als das Schweigen der anderen. Widerspricht sich etwas oder ist nichts sicher,
steht gar nichts davor. Lieber keine Angabe als eine falsche.
"""
from __future__ import annotations
import re
from collections import Counter, defaultdict
from datetime import datetime
from einzelheiten import kern

FOLGT = re.compile(r"^(es folgt|demnächst|gleich)\b", re.I)                  # „Es folgt: LIVE PL“ ist nur die Ankündigung
LIVE = re.compile(r"^live\b(?! (delayed|from)\b)|\blive\s*[-–:]", re.I)
ALT = re.compile(r"^(wiederholung|wdh\.?|replay)\s*[:–-]|\breplay:|\b(wiederholung|wh\.|wdh\.)\s*(vom|v\.)\s*\d|\bspiel in voller länge", re.I)
# Diese Sender-Familien schreiben „Live“ immer dazu. Bei allen anderen zählt es nur, wenn in der Liste überhaupt etwas als live gekennzeichnet ist.
MELDET = {"freeepg": re.compile(r"(SkySport)(?!Austria)|(SPORT1)\+?\.de|(SPORTDIGITAL)|.*(myTeamTV)")}

PAAR = re.compile(r"(?:^|: |, | \| )([^:|]{2,60}?)\s+(?:[-–@]|vs\.?|gegen)\s+([^:|,(]{2,60})")
WORT = re.compile(r"(der|die|das|ein|eine|und|wie|in|im|mit|von|vom|als|was|the|episode|folge|teil|gruppe|gruppenphase|konferenz|tag|(halb|viertel|achtel)?finale|\d+\. ?(runde|tag|lauf|etappe|session)|sky sport spezial)\b"
                  r"|(wm|em|bundesliga|weltcup|darts|snooker|tennis|golf|fußball|handball|volleyball|basketball|eishockey|masters|live|(wm|em) (19|20)\d\d)\s*$", re.I)      # „Blitz - die Game Week“ ist kein Spiel
KURZ = re.compile(r"\b[A-Z0-9]{2,4} ?[-–@] ?[A-Z0-9]{2,4}\b")
ORT = re.compile(r"^(aus (dem|der|den)|vom|from( the)?) .{0,90}?(stadi|arena|park\b|circuit|speedway|raceway|course|center|centre|garden|halle|field|ring\b|road|cottage|dome|dom\b|forum|court|autodrom|strecke|kurs)", re.I | re.M)
RUNDE = re.compile(r"spieltag|\brunde\b|finale?s?\b|\bweek \d|\bspiel \d|\(?(19|20)\d\d/\d\d|@|gruppenphase|\b[we]m (19|20)\d\d|\d\. tag\b|supercup|\bcup\b|pokal", re.I)
REIHE = re.compile(r"weltcup|superprestige|trophy|world snooker tour|snooker: |\bUCI\b", re.I)
RENNEN = re.compile(r"\brennen\b|\brace\b|qualifying|freies training|\bsprint\b|\d\. lauf|abfahrt|slalom|super-g|\bhs ?\d|etappe|zeitfahren|massenstart|staffel(lauf|rennen)|verfolgung|\d\. (runde|tag)\b|(halb|viertel|achtel)?finale\b|turniertag", re.I)
# Sendungen über Sport: da ist „alt oder neu“ keine Frage
SENDUNG = re.compile(r"(hin|rück)runde \d|report|review|vorschau|preview|rückblick|stor(y|ies)\b|\bdoku|magazin|wrapped|official film|kompakt\b|torparade|alle (tore|spiele)|features|\btalk|podcast|best of|rewind|playing through|backstage|gute freunde|ps profis|all in\b|originals|tennisgötter|weg nach|news\b|countdown|history|spieltags-sprint|schnelldurchlauf|road to|analysen?\b|vorbericht|game ?day|warm-?up|spezial\b(?!-)|\bhighlights\b(?!.* [-–@] |.*[A-Z]@)", re.I)
TURNIER = re.compile(r"championship|world cup|\bcup\b|\bwm\b|\bem\b|grand prix|\bgp\b|finale?|masters|open\b|olymp", re.I)

NIE_LIVE = re.compile(r"spezial\b(?!-)|\bdoku|highlights|best of|rückblick|review|classic match|\bretro\b", re.I)      # steht da trotzdem „Live“, ist es ein Versehen
LIGA = [("2bl", r"\b2\. ?(bl\b|(fußball-)?bundesliga)"), ("bl", r"\bbl\b|bundesliga"), ("pl", r"\bpl\b|premier league"), ("cl", r"\bcl\b|\bucl\b|champions league"), ("el", r"\bu?el\b|europa league"), ("del", r"\bdel\b"), ("nfl", r"\bnfl\b")]

def ist_sport(s: dict) -> bool:
    return bool(re.match(r"(Mehr )?Sport\b|Kampfsport$|Formel 1$", s.get("gruppe", "")) or re.search(r"sport|dazn", s["name"], re.I))

def zeichen(titel: str, unter: str, text: str, premiere: bool) -> str:
    if FOLGT.search(titel): return ""
    if ALT.search(titel) or ALT.search(unter) or ALT.search(text): return "R"
    return "L" if premiere or LIVE.search(titel) or LIVE.search(unter) else ""

def vermerken(quelle: str, listen: dict, leer):
    """„N“ in alle Listen eintragen, die Live-Sendungen kennzeichnen. leer(p) erkennt Sendepausen."""
    # Es zählen nur Live-Spiele, keine Live-Nachrichten. Kennzeichnet eine Liste kaum etwas, sagt ihr Schweigen nichts aus.
    live = {kanal: sum(p.get("w") == "L" and not ist_sendung(p) for p in liste) for kanal, liste in listen.items()}
    familie = {kanal: m[m.lastindex] for kanal in listen if (r := MELDET.get(quelle)) and (m := r.match(kanal))}
    zusammen = Counter()
    for kanal, name in familie.items(): zusammen[name] += live[kanal]
    for kanal, liste in listen.items():
        if zusammen[familie[kanal]] >= 8 if kanal in familie else live[kanal] >= 3:
            for p in liste:
                if not p.get("w") and not leer(p) and not FOLGT.search(p["t"]): p["w"] = "N"

def ohne(t: str) -> str:
    """Der Titel ohne „Live“ und „Replay“"""
    return re.sub(r"\s+", " ", re.sub(r"^(live|replay|wiederholung|wdh\.?)\b\s*[:–-]?\s*|\blive\b(?=\s*[-–:])|\breplay:", "", t, flags=re.I)).strip() or t

def zurueck(p: dict) -> dict:
    """Aus dem eigenen letzten Stand: „Replay“ wieder abnehmen, sonst passt der Titel nicht mehr zu den Quellen"""
    return {**p, "t": ohne(p["t"]), "w": "R"} if re.match(r"replay\b", p["t"], re.I) else p

def davor(wort: str, t: str) -> str:
    """„PL: Hull - Leeds“ wird „Replay PL: Hull - Leeds“, „Hull - Leeds“ wird „Replay: Hull - Leeds“"""
    t = ohne(t)
    return f"{wort} {t}" if re.match(r"[^:]{2,40}: ", t) else f"{wort}: {t}"

def _alles(p: dict) -> str:
    return p["t"] + " | " + p.get("u", "")

def _verein(t: str) -> str:
    return kern(re.sub(r"\b([A1]?FC|[SVT]C|FK|SK|BK|IF)\b", "", t)) or kern(t)

def gegner(p: dict):
    """Wer spielt gegen wen? Gleich geschrieben, damit dasselbe Spiel auf zwei Sendern erkannt wird."""
    for x in (ohne(p["t"]), p.get("u", "")):
        if m := PAAR.search(x):
            a, b = _verein(m[1]), _verein(m[2])
            if len(a) > 1 and len(b) > 1 and not WORT.match(m[1]) and not WORT.match(m[2]): return a, b
    if (m := re.search(r"(\w+)-konferenz", _alles(p), re.I)) and (l := next((n for n, r in LIGA if re.search(r, _alles(p), re.I)), None)): return "konferenz", kern(m[1]) + l
    return None

def _dasselbe(a, b) -> bool:
    return any(x in y or y in x for x in a for y in b)

def ist_sendung(p: dict) -> bool:
    """Doku, Magazin, Rückblick"""
    return bool(SENDUNG.search(_alles(p)) or "Dokumentation" in p.get("k", []))

def ist_uebertragung(p: dict) -> bool:
    x = _alles(p)
    kurz = KURZ.search(x)
    if kurz and re.search(r"top 5 .*spieltag", x, re.I): return True          # „Die Top 5 der Hinrunde: Platz 1 (H96 - BSC, 14. Spieltag)“
    if ist_sendung(p): return False
    return bool((gegner(p) or kurz) and RUNDE.search(x + " " + p.get("d", "")[:200]) or ORT.search(p.get("d", "")) or RENNEN.search(x) or REIHE.search(p["t"]))

def _jahr_vorbei(p: dict) -> bool:
    jahre = [2000 + int(m[2]) if m[2] else int(m[1]) for m in re.finditer(r"\b((?:19[5-9]|20[0-4])\d)(?:[/–-](?:20)?(\d\d))?\b(?! ?(?:k?m|meter)\b)", _alles(p), re.I)]
    return bool(jahre) and max(jahre) < datetime.fromtimestamp(p["s"] - 31 * 86400).year

def lange_her(p: dict) -> bool:
    """„PDC World Darts Championship 2014“: Das Jahr im Titel ist vorbei"""
    if " - " in p["t"] or re.search(r" - .*\b(19|20)\d\d\b", p.get("u", "")) or SENDUNG.search(_alles(p)): return False      # „Ein Sommer in Italien - Die WM 1990“ ist ein Film darüber
    return _jahr_vorbei(p) and bool(TURNIER.search(_alles(p)))

def _turniertag(p: dict):
    """„WTA Finals: A - B, FAGE WTA Finals in Indian Wells (USA), 3. Tag“ wird („wtafinals“, „indianwells“), 3"""
    m, n = re.match(r"([^:]{2,40}): .*\bin ([A-ZÄÖÜ][^,(]{2,40}) \(\w", ohne(p["t"])), re.search(r"\b(\d+)\. tag\b", _alles(p), re.I)
    return ((kern(m[1]), kern(m[2])), int(n[1])) if m and n else (None, 0)

def _einmalig(p: dict, g):
    """Was es nur einmal gibt: dieses Spiel an diesem Spieltag, diese Etappe. „Darts: WM“ läuft dagegen jeden Abend."""
    m = re.search(r"\b\d+\. ?(spieltag|tag|etappe|lauf)\b|\b(week|woche|spiel) \d+", _alles(p), re.I)
    if g and m: return g, kern(m[0])
    if g and g[0] != "konferenz" and "@" not in _alles(p): return g, ""
    return (kern(ohne(p["t"])), kern(p.get("u", ""))) if m else None

def _gemeinsam(p: dict, x: dict) -> int:
    return min(p["e"], x["e"]) - max(p["s"], x["s"])

def _zugleich(p: dict, x: dict) -> bool:
    return abs(p["s"] - x["s"]) <= 600 and 2 * _gemeinsam(p, x) >= max(p["e"] - p["s"], x["e"] - x["s"])

def _zeichen_fuer(p: dict, g, liste) -> set:
    """Was sagen alle Quellen zusammen über diese Sendung? liste: alles, was sie für diesen Sender gekennzeichnet haben.
    „U“ = unklar: Da ist etwas live, aber Zeit oder Gegner passen nicht genau."""
    w = {p["w"]} if p.get("w") else set()
    for x in liste:
        if _gemeinsam(p, x) <= 0: continue
        h = gegner(x)
        if x["w"] == "L":
            passt = not (g and h) or _dasselbe(g, h)
            if ist_sendung(p): continue
            if passt and (_zugleich(p, x) or g and g == h and abs(p["s"] - x["s"]) <= 1200): w.add("L")
            elif 2 * _gemeinsam(p, x) >= min(p["e"] - p["s"], x["e"] - x["s"]): w.add("U")
        elif _zugleich(p, x):
            if x["w"] == "N" and (not (g and h) or _dasselbe(g, h)): w.add("N")
            if x["w"] == "R" and (h and h == g or kern(ohne(x["t"])) == kern(ohne(p["t"]))): w.add("R")
    return w

def eintragen(sender: list, programm: dict, listen: dict) -> dict:
    """Schreibt „Live“ oder „Replay“ vor die Titel der Sportsender. listen: je Sender die Listen, die ihn kennen."""
    alle, einmal, tage = [], defaultdict(list), defaultdict(list)
    for s in sender:
        if not ist_sport(s): continue
        raster = defaultdict(dict)                             # je Stunde: was läuft da?
        for x in (x for liste in listen.get(s["id"], []) for x in liste if x.get("w")):
            for h in range(x["s"] // 3600, (max(x["e"], x["s"] + 1) - 1) // 3600 + 1): raster[h][id(x)] = x
        for p in programm[s["id"]]:
            if p.get("h") or FOLGT.search(p["t"]): continue
            g = gegner(p)
            w = _zeichen_fuer(p, g, {i: x for h in range(p["s"] // 3600, (max(p["e"], p["s"] + 1) - 1) // 3600 + 1) for i, x in raster.get(h, {}).items()}.values())
            alle.append((p, w, g))
            if "L" in w and (k := _einmalig(p, g)): einmal[k].append((p, w))
            k, n = _turniertag(p)
            if k: tage[k].append((n, p, w))
    # Manche Quelle lässt „Live“ einfach stehen. Das fällt auf, wenn etwas Einmaliges an zwei Tagen live wäre …
    for liste in einmal.values():
        if max(p["s"] for p, _ in liste) - min(p["s"] for p, _ in liste) > 14 * 3600:
            for _, w in liste: w.add("?")
    # … oder wenn ein späterer Turniertag schon gezeigt wird, bevor er stattgefunden haben kann
    for liste in tage.values():
        for n, p, w in liste:
            if "L" in w and any(m > n and x["s"] < p["s"] + (m - n) * 86400 - 14 * 3600 for m, x, _ in liste): w.add("?")
    for p, w, g in alle:
        if "L" in w and ("R" in w or NIE_LIVE.search(p["t"])): w.add("?")
    live, frueher, orte = defaultdict(list), {}, defaultdict(list)
    for p, w, g in alle:
        if "L" in w and "?" not in w:
            if g:
                live[g].append((p["s"], p["e"]))
                if m := ORT.search(p.get("d", "")): orte[kern(p["d"][m.start():].split("\n")[0])].append(p)
            k = kern(ohne(p["t"])); frueher[k] = min(p["s"], frueher.get(k, p["s"]))
    zahl = {"live": 0, "replay": 0}
    for p, w, g in alle:
        zeiten = live.get(g, ()) if g else ()
        alt = _jahr_vorbei(p) or bool(NIE_LIVE.search(p["t"]))      # „Classic Match“, „(2013/14)“
        if "?" in w:
            p["t"] = ohne(p["t"]); continue
        if "L" in w or "R" not in w and not alt and not ist_sendung(p) and any(abs(p["s"] - s) <= 1200 for s, _ in zeiten): wort = "Live"
        elif "R" in w and not ist_sendung(p) or lange_her(p): wort = "Replay"
        elif "U" in w or not alt and any(s < p["e"] and p["s"] < e or p["s"] < s <= p["s"] + 4 * 3600 for s, e in zeiten): continue      # läuft gerade oder gleich woanders live: unklar
        elif "N" in w and (ist_uebertragung(p) or not ist_sendung(p) and (any(s < p["s"] for s, _ in zeiten) or frueher.get(kern(ohne(p["t"])), p["s"]) < p["s"])): wort = "Replay"
        else: continue
        if wort == "Live" and not g and not p.get("u") and len(k := kern(ohne(p["t"]))) <= 4 and (m := ORT.search(p.get("d", ""))):
            # „Live: PL“ sagt nicht, wer spielt. Ein anderer Sender zeigt dieselbe Liga aus demselben Stadion und weiß es.
            if x := next((x for x in orte.get(kern(p["d"][m.start():].split("\n")[0]), ()) if abs(x["s"] - p["s"]) <= 4500 and kern(ohne(x["t"]).split(":")[0]) == k), None): p["t"] = x["t"]
        if wort == "Replay" or not LIVE.search(p["t"]) or re.match(r"live\b", p["t"], re.I): p["t"] = davor(wort, p["t"])
        zahl[wort.lower()] += 1
    return zahl
