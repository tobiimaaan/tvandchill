"""Einzelheiten zu einer Sendung: Staffel, Folge, Folgentitel, Art, Land, Jahr, Mitwirkende.

Keine Quelle liefert alles. Darum wird zur besten Quelle dazugeholt, was andere Quellen
über dieselbe Sendung wissen (gleicher Sender, gleiche Zeit, gleicher Titel).

Kürzel in einer Sendung:  s/e Anfang/Ende  t Titel  u Folgentitel  d Beschreibung
  f [Staffel, Folge, von]  g dasselbe, aber noch ungeprüft  k Arten  j Jahr  l Land  a Schauspieler  r Regie  fsk Altersfreigabe  b Bild
"""
from __future__ import annotations
import re, unicodedata
from collections import defaultdict

def falten(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower().replace("ß", "ss"))
    return "".join(c for c in s if not unicodedata.combining(c))

def kern(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", falten(s))

LAENDER = {
    "deutschland": "D DE BRD GER Deutschland Germany", "DDR": "DDR", "USA": "USA US", "Österreich": "A AT Österreich",
    "Schweiz": "CH Schweiz", "Großbritannien": "GB UK SCOT Großbritannien", "Frankreich": "F FR Frankreich", "Italien": "I IT Italien",
    "Spanien": "E ES Spanien", "Kanada": "CDN CA Kan. Kanada", "Japan": "J JP Jap. Japan", "Australien": "AUS AU Australien",
    "Neuseeland": "NZ", "Irland": "IRL IE Irl.", "Belgien": "B BE", "Niederlande": "NL", "Luxemburg": "L LUX LU", "Dänemark": "DK Dän.",
    "Schweden": "S SE", "Norwegen": "N NO Norw.", "Finnland": "FIN FI", "Island": "IS", "Polen": "PL Pol.", "Tschechien": "CZ CS",
    "Slowakei": "SK", "Ungarn": "H HU Ung.", "Türkei": "TR TRK Türk.", "Griechenland": "GR", "Portugal": "P PT", "Russland": "RUS RU Russl.",
    "Ukraine": "UA", "China": "CHN CN", "Hongkong": "HK", "Taiwan": "TWN TW", "Südkorea": "COR KR ROK", "Indien": "IND IN Ind.",
    "Israel": "IL", "Südafrika": "SA ZA Südafr.", "Mexiko": "MEX MX Mex.", "Brasilien": "BR Bras.", "Argentinien": "ARG AR Argent.",
    "Kroatien": "HR Kroat.", "Serbien": "SRB RS Serbien", "Rumänien": "RO", "Bulgarien": "BUL BG", "Singapur": "SIN SG Sing.",
    "Katar": "Katar", "Zypern": "ZYP CY Zyp.",
}
LAND = {k: ("Deutschland" if name == "deutschland" else name) for name, ks in LAENDER.items() for k in ks.split(" ")}
LAND["VR China"] = "China"
LAND.update({name: name for name in list(LAND.values())})      # der eigene letzte Stand nennt die Länder schon auf Deutsch

_ARTEN = """series=Serie|serie=Serie|animated=Animation|animation=Animation|comedy=Comedy|adventure=Abenteuer|kids=Kinder|children=Kinder
family=Familie|movie=Film|film=Film|documentary=Dokumentation|doku=Dokumentation|magazines=Magazin|magazine=Magazin|reports=Reportage|detective=Krimi|crime=Krimi
episode=|sciencefiction=Science-Fiction|sci-fi=Science-Fiction|dokus=Dokumentation|serien=Serie|filme=Film|shows=Show|natur und tiere=Natur
general=|other=|sonstiges=|special=|entertainment=Unterhaltung|eroticism=Erotik|informations=Information|soccer=Fußball|football=Fußball|sports=Sport|sport=Sport
news=Nachrichten|news & information=Nachrichten|information magazine=Magazin|science fiction=Science-Fiction|classic sci-fi & fantasy=Science-Fiction|game show=Spielshow
late night comedies=Comedy|foreign comedies=Comedy|dark humor & black comedies=Comedy|human interest=Reality|independent drama=Drama|biographical drama=Drama
romance=Romantik|romantic comedy=Liebeskomödie|home & lifestyle=Ratgeber|food & cooking=Kochen|cooking=Kochen|dating show=Datingshow|anime series=Anime|anime action & adventure=Anime
paranormal=Mystery|educational=Wissen|dramedy=Drama|inspirational drama=Drama|espionage action=Action|ages 0-2=Kinder|tourism=Reise|travel=Reise|fashion=Mode|music=Musik
nature=Natur|history=Geschichte|science=Wissen|religion=Religion|shopping=Einkaufen|talk show=Talkshow|talk=Talk|jobs=|mutfak=Kochen|weather=Wetter|crimeserie=Krimiserie
politics=Politik|education=Wissen|lifestyle=Lifestyle|horror=Horror|war=Kriegsfilm|motor sport=Motorsport|cartoon=Zeichentrick|cartoons=Zeichentrick|biography=Biografie"""
ARTEN = dict(x.split("=") for z in _ARTEN.split("\n") for x in z.split("|"))
FREMD = re.compile(r"\b(série|dessins|de|programme|jeunesse|film d|téléfilm|spettacolo)\b", re.I)
GENAU = re.compile(r"serie|film|doku|magazin|show|soap|krimi|reportage|reihe|komödie|sitcom|nachrichten|sport|fußball|konzert|talk", re.I)

def arten(liste: list[str]) -> list[str]:
    """Deutsche Wörter für die Art der Sendung, Unbrauchbares raus."""
    aus = []
    for x in liste:
        for y in re.split(r"\s*_\s*", x):
            y = ARTEN.get(y.lower().strip(), y.strip())
            if y and not FREMD.search(y) and y not in aus:
                aus.append(y)
    return aus[:3]


# ---------------------------------------------------------------- Staffel und Folge lesen

def _gut(staffel, folge, von=None, kurz=False):
    s, f, v = (int(x) if x not in (None, "") else None for x in (staffel, folge, von))
    if s == 0: s = None
    if f == 0: f = None
    if kurz and s and f and f > 100 and str(f).startswith(str(s)) and len(str(f)) == len(str(s)) + 2:
        f = f % 100 or None                # S03E317 heißt Staffel 3, Folge 17. Aber „S1 E197“ ist wirklich Folge 197
    if s and not (s <= 99 or 1950 <= s <= 2100): s = None
    if f and f > 99999: f = None
    if v and (not f or v < f): v = None
    return [s, f, v] if s or f else None

def folge_lesen(system: str, text: str):
    text = (text or "").strip()
    if system == "xmltv_ns":
        t = [re.match(r"\s*(\d+)", x) for x in (text + "..").split(".")[:2]]
        v = re.match(r"\s*\d+\s*/\s*(\d+)", (text + "..").split(".")[1])
        return _gut(int(t[0][1]) + 1 if t[0] else None, int(t[1][1]) + 1 if t[1] else None, v[1] if v else None)
    if system == "onscreen":
        if m := re.match(r"S(\d+)(?:\s*[/.:-]?\s*E(\d+)(?:\s*/\s*(\d+))?)?", text, re.I): return _gut(m[1], m[2], m[3], bool(re.fullmatch(r"S\d\dE\d{3,4}", text, re.I)))
        if m := re.match(r"E(?:p\.?)?\s*(\d+)(?:\s*/\s*(\d+))?", text, re.I): return _gut(None, m[1], m[2])
    return None

NUR_DATUM = re.compile(r"vom \d\d?\.\s?\d\d?\.\s?\d{4}(,? \d\d?[:.]\d\d([:.]\d\d)?( Uhr)?)?")
_SE = r"S(\d{1,2})\s*[/.:-]?\s*E(\d{1,4})"
def aus_text(t: str):
    """Findet Angaben wie (S06/E03), (3/8), Folge 12 im Text. Gibt (Folge, bereinigter Text) zurück."""
    if m := re.match(r"Staffel (\d{1,2})\s*[-–,/:]\s*(?:Folge|Episode) (\d{1,4})\b\s*[-–:,]?\s*", t, re.I): return _gut(m[1], m[2]), t[m.end():]
    if m := re.search(r"\s*[(\[]\s*" + _SE + r"\s*[)\]]\s*|(?:^|\s)" + _SE + r"(?=\s|$)", t, re.I):
        f = _gut(m[1] or m[3], m[2] or m[4])
        rest = re.sub(r"\s+", " ", t[:m.start()] + " " + t[m.end():]).strip(" -–:,")
        rest = re.sub(r"\s[-–]\s+[-–]\s", " - ", rest)
        return f, rest
    if m := re.search(r"\((\d{1,4})\s*/\s*(\d{1,4})\)", t):
        saison = int(m[2]) == int(m[1]) + 1 and re.search(r"Saison|Season|Liga|League|Cup|Pokal", t, re.I)      # (2014/2015) und „Bundesliga (24/25)“ sind Jahre
        if 0 < int(m[1]) <= int(m[2]) < 1900 and not saison: return _gut(None, m[1], m[2]), t
    if m := re.search(r"(?:^|[\s(])(?:Folge|Episode|Ep\.)\s*(\d{1,5})(?!\d*\s*/\s*\d)\b", t): return _gut(None, m[1]), t
    return None, t

WERBUNG = re.compile(r"teleshopping|dauerwerbesendung|werbesendung|verkaufssendung", re.I)
def ordnen(p: dict) -> dict:
    """Angaben aus Titel und Folgentitel herausziehen und Doppeltes streichen."""
    f, rest = aus_text(p["t"])
    if f:
        p.setdefault("f", f)
        if len(rest) >= 2: p["t"] = rest
    if u := p.pop("u", ""):
        u = re.sub(r"\s+", " ", u.replace("\u200b", "").replace('\\"', '"')).strip(" ,;:-–")
        if u.endswith("\\"): u = ""               # von der Quelle am Anführungszeichen abgerissen
        f, rest = aus_text(u)
        if f:
            p.setdefault("f", f)
            u = rest
            if p["f"][1]:                         # die Nummer steht schon vorne dran
                u = re.sub(r"^(Folge|Episode|Ep\.)\s*\d+\s*[:–-]\s*|\s*[:|–-]\s+(Folge|Episode|Ep\.)\s*\d+$", "", u, flags=re.I)
                if re.fullmatch(r"\(?(Folge|Episode|Ep\.)\s*\d+\)?", u, re.I): u = ""
        if re.fullmatch(r"[\d\s/.:,()-]*", u) or re.fullmatch(r"\d+\. Staffel|Staffel \d+", u): u = ""
        if NUR_DATUM.fullmatch(u) and not re.search(r"vor \d+ Jahren", p["t"]): u = ""      # Tagesschau „vom 13.12.2016“ läuft heute
        if u and kern(u) != kern(p["t"]): p["u"] = u[:160]
    if WERBUNG.fullmatch(p["t"]): p.pop("l", ""), p.pop("j", "")      # „Teleshopping, Indien 2002“: Land und Jahr sind da immer geraten
    return p


# ---------------------------------------------------------------- Quellen abgleichen

def _anfang(t: str) -> str:
    return kern(re.split(r"\s*[:(–]|\s-\s", t)[0])

def gleiche_sendung(a: str, b: str) -> bool:
    x, y = kern(a), kern(b)
    if not x or not y: return False
    if x == y: return True
    if min(len(x), len(y)) >= 4 and (x in y or y in x): return True
    x, y = _anfang(a), _anfang(b)
    # gleicher Anfang reicht nur, wenn höchstens einer der Titel einen Zusatz hat: "Tatort: A" ist nicht "Tatort: B"
    return len(x) >= 4 and x == y and (x == kern(a) or y == kern(b))

def ergaenze(p: dict, x: dict, folge: bool = True):
    """Fehlendes aus x übernehmen. Was schon da ist, bleibt. Ohne folge nur, was für die ganze Serie gilt."""
    if not folge: x = {k: v for k, v in x.items() if k in ("k", "l", "fsk")}
    if x.get("d") and len(p.get("d", "")) < 60 and len(x["d"]) > len(p.get("d", "")) + 20: p["d"] = x["d"]
    if x.get("u") and not p.get("u") and kern(x["u"]) not in kern(p["t"]):
        p["u"] = x["u"]
        if x.get("gegen"): p["gegen"] = x["gegen"]
    if x.get("f"):
        if not p.get("f"): p["f"] = list(x["f"])
        elif x["f"][1] and (not p["f"][1] and p["f"][0] in (None, x["f"][0]) or not p["f"][0] and p["f"][1] == x["f"][1]): p["f"] = list(x["f"])
    for k in ("j", "l", "a", "r", "fsk", "b"):
        if x.get(k) and not p.get(k): p[k] = x[k]
    if x.get("k"):
        eigen = p.get("k", [])
        if not eigen or (not GENAU.search(eigen[0]) and GENAU.search(x["k"][0])):
            p["k"] = list(dict.fromkeys(x["k"] + eigen))[:3]

def anreichern(ziel: dict, quelle: dict):
    """Zwei Quellen mit demselben Programm: Einzelheiten zur selben Sendung übernehmen. Bilder nicht, die machen die Datei nur groß."""
    for kanal, liste in ziel.items():
        da = {x["s"]: x for x in quelle.get(kanal, ())}
        for p in liste:
            if (x := da.get(p["s"])) and gleiche_sendung(p["t"], x["t"]):
                ergaenze(p, {k: v for k, v in x.items() if k != "b"})
                if x.get("w") and not p.get("w"): p["w"] = x["w"]

def abgleich(prog: list, listen: list[list]) -> int:
    """Zu jeder Sendung in prog die passende aus den anderen Listen suchen. Gibt die Zahl der Treffer zurück."""
    treffer = 0
    raster = []
    for liste in listen:
        r = defaultdict(list)
        for x in liste: r[x["s"] // 600].append(x)
        raster.append(r)
    for i, p in enumerate(prog):
        if p.get("h"): continue
        nachbarn = [n for n in (prog[i - 1] if i else None, prog[i + 1] if i + 1 < len(prog) else None) if n and not n.get("h")]
        grenze, da = min(600, max(120, (p["e"] - p["s"]) // 2)), False
        for r in raster:
            nah = [x for d in (-1, 0, 1) for x in r.get(p["s"] // 600 + d, ()) if x is not p and abs(x["s"] - p["s"]) <= grenze and gleiche_sendung(p["t"], x["t"])]
            if nah:
                u = kern(p.get("u", ""))
                gleich = [x for x in nah if u and (v := kern(x.get("u", ""))) and (u in v or v in u)]
                x = min(gleich or nah, key=lambda x: abs(x["s"] - p["s"]))
                weit = abs(x["s"] - p["s"])
                # Läuft dieselbe Serie mehrmals hintereinander, darf nichts von der Folge davor oder danach kommen
                fremd = not gleich and (u and x.get("u") and weit >= 300 or any(abs(x["s"] - n["s"]) < weit and gleiche_sendung(n["t"], x["t"]) for n in nachbarn))
                ergaenze(p, x, not fremd)
                da = True
        treffer += da
    return treffer


# ---------------------------------------------------------------- Lesbarer Text

def folgentext(p: dict) -> str:
    """„Staffel 3, Folge 24: Transplantation“"""
    s, f, v = p.get("f") or (None, None, None)
    teile = ([f"Staffel {s}"] if s else []) + ([f"Folge {f}" + (f" von {v}" if v and not s else "")] if f else [])
    a = ", ".join(teile)
    u = p.get("u", "")
    return f"{a}: {u}" if a and u else a or u

def einordnung(p: dict) -> str:
    """„Arztserie, Deutschland 1987“"""
    k = next((x for x in p.get("k", []) if GENAU.search(x)), (p.get("k") or [""])[0])
    ort = " ".join(x for x in (p.get("l", ""), p.get("j", "")) if x)
    return ", ".join(x for x in (k, ort) if x)

def _satz(t: str) -> str:
    return t if not t or t[-1] in ".!?…" else t + "."

def infozeile(p: dict) -> str:
    return " ".join(_satz(x) for x in (folgentext(p), einordnung(p)) if x)

def besetzung(p: dict) -> str:
    a = p.get("a") or []
    mit = "Mit " + (", ".join(a[:-1]) + " und " + a[-1] if len(a) > 1 else a[0]) if a else ""
    return " ".join(_satz(x) for x in (mit, "Regie: " + p["r"] if p.get("r") else "") if x)

def volltext(p: dict) -> str:
    """Beschreibung, wie sie am Fernseher steht."""
    if p.get("h"): return p.get("d", "")
    return "\n".join(x for x in (infozeile(p), p.get("d", ""), besetzung(p)) if x)

def entkleiden(p: dict):
    """Gegenstück zu volltext: für den Fall, dass der eigene letzte Stand wieder eingelesen wird."""
    z = (p.get("d") or "").split("\n")
    if z and z[0] == infozeile(p): z = z[1:]
    if z and z[-1] == besetzung(p): z = z[:-1]
    if z: p["d"] = "\n".join(z)
    else: p.pop("d", None)


# ---------------------------------------------------------------- Folgennummern absichern

class Folgenwissen:
    """Merkt sich, welche Folge welchen Titel hat, und prüft damit unsichere Angaben.

    EPGShare Deutschland zählt bei vielen Serien eine Folge zu hoch, bei anderen stimmt es.
    Diese Angaben stehen deshalb zuerst nur als Vermutung in p["g"]. Sie werden mit den
    zuverlässigen Quellen verglichen: erst dieselbe Folge, dann dieselbe Serie.
    Bleibt es unklar, wird nur die Staffel genannt. Lieber keine Zahl als eine falsche.
    """
    def __init__(self):
        self.folgen = defaultdict(set)      # (Serie, Folgentitel) -> {(Staffel, Folge)}
        self.serie = defaultdict(lambda: defaultdict(int))

    @staticmethod
    def _schluessel(p):
        u = kern(p.get("u", ""))
        return (_anfang(p["t"]), u) if len(u) > 5 else None

    def merke(self, p: dict):
        f, k = p.get("f"), self._schluessel(p)
        if k and f and f[1]: self.folgen[k].add((f[0], f[1]))

    def kenne(self, p: dict):
        """Die eindeutige Folge zu diesem Titel oder None."""
        k = self._schluessel(p)
        v = self.folgen.get(k) if k else None
        if not v: return None
        mit = {x for x in v if x[0]}
        v = mit or v
        return next(iter(v)) if len(v) == 1 else None

    def vergleiche(self, listen: dict):
        """Zählt je Serie, wie weit die Vermutungen daneben liegen."""
        for liste in listen.values():
            for p in liste:
                if (g := p.get("g")) and g[1] and (w := self.kenne(p)) and (not g[0] or not w[0] or g[0] == w[0]):
                    self.serie[_anfang(p["t"])][g[1] - w[1]] += 1

    @staticmethod
    def _mehrheit(z, mindestens: int, anteil: float):
        n = sum(z.values())
        if n < mindestens: return None
        d, m = max(z.items(), key=lambda x: x[1])
        return d if m >= anteil * n and d in (0, 1) else None

    def entscheide(self, listen: dict):
        for liste in listen.values():
            for p in liste:
                g = p.pop("g", None)
                if (g or p.get("f")) and (w := self.kenne(p)):
                    p["f"] = [w[0] or (g or p["f"])[0], w[1], None]
                    continue
                if not g or p.get("f"): continue
                d = self._mehrheit(self.serie.get(_anfang(p["t"]), {}), 4, .9)
                ende = d and g[2] and g[1] == g[2]      # am Staffelende zählt die Quelle nicht weiter: vorletzte und letzte Folge heißen gleich
                if g[1] and d is not None and g[1] - d >= 1 and not ende: p["f"] = [g[0], g[1] - d, None]
                elif g[0]: p["f"] = [g[0], None, None]
