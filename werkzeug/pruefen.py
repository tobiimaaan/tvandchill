#!/usr/bin/env python3
"""Prüfungen für TV&Chill.
Ohne Angabe: Rechenregeln und sender.json prüfen.  Mit --datei: eine fertige epg.xml.gz prüfen."""
import argparse, gzip, json, os, re, sys, tempfile, unittest
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauen as b
import einzelheiten as ez
HIER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
H = 3600
T0 = int(datetime(2026, 12, 27, 0, 0, tzinfo=b.BERLIN).timestamp())
def p(s, e, t, **k): return {"s": T0 + int(s * H), "e": T0 + int(e * H), "t": t, **k}
def reihe(start, titel, dauer=1): return [p(start + i * dauer, start + (i + 1) * dauer, t) for i, t in enumerate(titel)]

class Regeln(unittest.TestCase):
    def test_zeiten(self):
        self.assertEqual(b.lies_zeit("20261227201500 +0100"), b.lies_zeit("20261227191500 +0000"))
        self.assertEqual(b.lies_zeit("20261227191500"), b.lies_zeit("20261227191500 +0000"))
        self.assertEqual(b.lies_zeit("202612271915 +0000"), b.lies_zeit("20261227191500 +0000"))
        for kaputt in ("", None, "quatsch", "20261399999999 +0000", "00010101000000 +0100", "99991231235959 -0100"): self.assertIsNone(b.lies_zeit(kaputt))
        self.assertEqual(b.schreib_zeit(b.lies_zeit("20261227191500 +0000")), "20261227201500 +0100")
        self.assertEqual(b.schreib_zeit(b.lies_zeit("20270627181500 +0000")), "20270627201500 +0200")
    def test_sommerzeit_tage(self):
        for tag in (datetime(2027, 3, 27, tzinfo=b.BERLIN), datetime(2026, 10, 24, tzinfo=b.BERLIN)):
            von = int(tag.timestamp()); bl = b.hinweis_bloecke("x", "y", von, von + 3 * 86400)
            self.assertTrue(all(x["e"] == y["s"] for x, y in zip(bl, bl[1:])))
            self.assertTrue(all(x["e"] > x["s"] for x in bl)); self.assertGreaterEqual(bl[-1]["e"], von + 3 * 86400)
    def test_glaetten(self):
        g = b.glaetten([p(2, 4, "B"), p(1, 3, "A"), p(1, 3, "A"), {"s": T0 + 5 * H, "e": None, "t": "C"}])
        self.assertEqual([(x["t"], (x["s"] - T0) / H, (x["e"] - T0) / H) for x in g], [("A", 1, 2), ("B", 2, 4), ("C", 5, 6)])
    def test_echte_sendung_schlaegt_pause(self):
        g, q = b.zusammen([("x", [p(0, 6, "Sendepause")]), ("y", [p(2, 4, "Fußball: Hertha")])], T0, T0 + 24 * H)
        self.assertEqual([x["t"] for x in g], ["Fußball: Hertha"]); self.assertEqual(q, ["y"])
    def test_luecken_fuellen(self):
        g, q = b.zusammen([("x", reihe(0, "AB")), ("y", reihe(1, "BCD"))], T0, T0 + 24 * H)
        self.assertEqual([x["t"] for x in g], list("ABCD")); self.assertEqual(q, ["x", "y"])
        self.assertTrue(all(u["e"] <= v["s"] for u, v in zip(g, g[1:])))
    def test_falsche_zeitzone_fliegt_raus(self):
        titel = [f"Sendung {chr(65 + i)}{i}" for i in range(20)]
        def raus(l, ruf={}): return b.falsche_zeiten(l, b.widersprueche(l), ruf)
        gut = reihe(0, titel)
        for versatz in (1, -1, 2, 8):
            f = reihe(versatz, titel)
            self.assertEqual(raus([("falsch", f), ("r1", gut), ("r2", gut)]), ["falsch"])
            self.assertEqual(raus([("r1", gut), ("falsch", f), ("r1", gut)]), ["falsch"])                  # dieselbe Quelle zweimal in der Liste
            self.assertEqual(raus([("falsch", f), ("r1", gut)], {"falsch": 90, "r1": 40}), ["falsch"])     # Gleichstand: die anderen Sender entscheiden
            self.assertEqual(raus([("f1", f), ("r1", gut), ("f2", reihe(versatz + 3, titel)), ("r2", gut)]), ["f2", "f1"])
        self.assertEqual(raus([("r1", gut), ("r2", gut)]), []); self.assertEqual(raus([]), [])
    def test_kurze_sendungen(self):
        m = 1 / 60
        film, wetter = [p(20, 22, "Langer Film")], [p(20, 20 + 4 * m, "Wetter"), p(21.5, 21.5 + 2 * m, "Kurz"), p(22, 22 + 4 * m, "Wetter")]
        self.assertEqual([(x["t"], round((x["e"] - x["s"]) / 60)) for x in b.zusammen([("a", film), ("b", wetter)], T0, T0 + 48 * H)[0]], [("Langer Film", 120), ("Wetter", 4)])
        self.assertEqual(len(b.zusammen([("a", [p(6, 6 + 2 * m, "Bluey")]), ("b", [p(6 + m / 2, 6 + 5 * m, "Bluey")])], T0, T0 + 24 * H)[0]), 1)
    def test_falsches_ende(self):
        g, _ = b.zusammen([("a", [p(0, 17, "Tatort")]), ("b", [p(0, 1.5, "Tatort"), p(1.5, 4, "Früh"), *reihe(4, "ABC")])], T0, T0 + 24 * H)
        self.assertEqual([(x["t"], (x["e"] - x["s"]) / H) for x in g], [("Tatort", 1.5), ("Früh", 2.5), ("A", 1), ("B", 1), ("C", 1)])
        g, _ = b.zusammen([("a", [p(0, 20, "Marathon")]), ("b", [p(0, 6, "Marathon")])], T0, T0 + 24 * H); self.assertEqual([(x["s"], x["e"]) for x in g], [(T0, T0 + 6 * H), (T0 + 6 * H, T0 + 20 * H)])
        g, _ = b.zusammen([("a", [p(0, 20, "Marathon")])], T0, T0 + 24 * H); self.assertEqual([(x["s"], x["e"]) for x in g], [(T0, T0 + 20 * H)])
    def test_serienmarathon_ist_kein_versatz(self):
        a = reihe(0, ["Two and a Half Men"] * 20); self.assertEqual(b.zeitversatz(a, reihe(1, ["Two and a Half Men"] * 20)), 0)
    def test_platzhalter(self):
        for t in ("Sendepause", "Station Off Air", "D+ Event", "myTeamTV: Momentan kein Programm", "Beyblade Burst Programming", "Aktuell keine UHD-Sendung im Programm"):
            self.assertTrue(b.PLATZHALTER.search(t), t)
        for t in ("Tagesschau", "Tatort", "Das Programm der Woche", "Programmhinweise", "No Time to Die", "Pause", "TBA Records Live"):
            self.assertFalse(b.PLATZHALTER.search(t), t)
    def test_hinweis_und_event(self):
        s = {"id": "a", "name": "A", "art": "film", "titel": "Filme rund um die Uhr", "hinweis": "Kein Programm verfügbar.", "quellen": []}
        g, q = b.programm_fuer(s, [], [], T0, T0 + 48 * H)
        self.assertEqual({x["t"] for x in g}, {"Filme rund um die Uhr"}); self.assertEqual(len(g), 4); self.assertEqual(q, [])
        s = {"id": "b", "name": "B", "art": "event", "hinweis": "Nur bei Spielen.", "quellen": [["x", "1"]]}
        d = {"x": {"1": reihe(0, ["Station Off Air", "D+ Event", "Fußball", "Sendepause"])}}
        g, _ = b.programm_fuer(s, b.listen_fuer(s, d, "quellen"), b.listen_fuer(s, d, "infos"), T0, T0 + 48 * H)
        self.assertEqual([x["t"] for x in g][:3], ["Sendepause", "Fußball", "Sendepause"]); self.assertEqual({x["t"] for x in g[3:]}, {"Programm folgt"}); self.assertEqual(g[-1]["e"], T0 + 48 * H); self.assertEqual(g[0]["e"] - g[0]["s"], 2 * H)
    def test_abgebrochene_datei(self):
        with tempfile.NamedTemporaryFile("w", suffix=".xml", delete=False, encoding="utf-8") as f:
            f.write('<tv><channel id="a"/><programme channel="a" start="20261227100000 +0100" stop="20261227110000 +0100"><title>Gut &amp; schön</title></programme><programme channel="a" sta')
        d, fehler = b.lies_quelle(f.name, {"a"}, T0, T0 + 86400); os.unlink(f.name)
        self.assertEqual(d["a"][0]["t"], "Gut & schön"); self.assertTrue(fehler)
    def test_sonderzeichen(self):
        self.assertEqual(b.sauber("a\x00b\x0b  c\n\n d"), "ab c\nd"); self.assertTrue(b.sauber("wort " * 300, 100).endswith("…"))

class Einzelheiten(unittest.TestCase):
    def test_folge_lesen(self):
        for s, x, soll in (("onscreen", "S07E02", [7, 2, None]), ("onscreen", "S3 E24/24", [3, 24, 24]), ("onscreen", "E312", [None, 312, None]), ("onscreen", "S14", [14, None, None]),
                           ("onscreen", "S03E317", [3, 17, None]), ("onscreen", "S1 E197", [1, 197, None]), ("onscreen", "S1 E125", [1, 125, None]), ("onscreen", "S1 E1 P1/2", [1, 1, None]), ("xmltv_ns", "2.23.", [3, 24, None]), ("xmltv_ns", ".9/12.", [None, 10, 12]), ("xmltv_ns", "2..", [3, None, None]),
                           ("onscreen", "", None), ("onscreen", "Quatsch", None), ("xmltv_ns", "", None), ("pluto", "5b58", None), ("original-air-date", "2020", None)):
            self.assertEqual(ez.folge_lesen(s, x), soll, (s, x))
    def test_aus_titel(self):
        for t, titel, f in (("Sherlock (S03/E01)", "Sherlock", [3, 1, None]), ("Schloss Einstein (1084/1130)", "Schloss Einstein (1084/1130)", [None, 1084, 1130]), ("Fit für Ehe (Folge 5)", "Fit für Ehe (Folge 5)", [None, 5, None]),
                            ("Terra X", "Terra X", None), ("Fack Ju Göhte 3", "Fack Ju Göhte 3", None), ("24/7", "24/7", None), ("Nachrichten (27/12)", "Nachrichten (27/12)", None), ("Lucha Libre (Folge 52/2026)", "Lucha Libre (Folge 52/2026)", None),
                            ("My Season (2014/2015)", "My Season (2014/2015)", None), ("Bundesliga (24/25)", "Bundesliga (24/25)", None), ("21 Jump Street - S02:E11 - Die Flucht", "21 Jump Street - Die Flucht", [2, 11, None])):
            p = ez.ordnen({"t": t}); self.assertEqual((p["t"], p.get("f")), (titel, f))
        self.assertEqual(ez.ordnen({"t": "Pingu", "u": "S1:E26 Folge 26"}), {"t": "Pingu", "f": [1, 26, None]})
        self.assertEqual(ez.ordnen({"t": "Lynley", "u": "(S3E3) Denn sie dürsten"}), {"t": "Lynley", "f": [3, 3, None], "u": "Denn sie dürsten"})
        self.assertEqual(ez.ordnen({"t": "Tatort", "u": "Tatort"}), {"t": "Tatort"}); self.assertEqual(ez.ordnen({"t": "Telegiornale", "u": "27/12/2026, 12:30"}), {"t": "Telegiornale"})
        for u, soll in (("vom 13.12.2016, 09:00 Uhr", None), ("vom 26.12.2026, 12:25:00 Uhr", None), ("Meine Schmusedecke: \\", None), ("Folge 1: Folge 1: Tim Fischer", "Folge 1: Tim Fischer"), ("Staffel 2", None), ("Der Fall vom 13.12.2016", "Der Fall vom 13.12.2016")):
            self.assertEqual(ez.ordnen({"t": "Sendung", "u": u}).get("u"), soll, u)
        self.assertEqual(ez.ordnen({"t": "Tagesschau vor 20 Jahren", "u": "vom 27.12.2006"})["u"], "vom 27.12.2006")
    def test_gleiche_sendung(self):
        for a, c in (("Navy CIS", "Navy CIS: Der Fall"), ("Tatort: Dann sind wir Helden", "Tatort"), ("Die Simpsons", "DIE SIMPSONS")): self.assertTrue(ez.gleiche_sendung(a, c), (a, c))
        for a, c in (("Tatort: A geht um", "Tatort: Der Stille"), ("ZIB", "Wetter"), ("", "x"), ("Es", "Espresso")): self.assertFalse(ez.gleiche_sendung(a, c), (a, c))
    def test_text(self):
        x = {"t": "Klinik", "f": [3, 24, None], "u": "Transplantation", "k": ["Arztserie"], "l": "Deutschland", "j": "1987", "d": "Christas Verdacht.", "a": ["A B", "C D", "E F"], "r": "G H"}
        self.assertEqual(ez.volltext(x), "Staffel 3, Folge 24: Transplantation. Arztserie, Deutschland 1987.\nChristas Verdacht.\nMit A B, C D und E F. Regie: G H.")
        self.assertEqual(ez.volltext({"t": "x"}), ""); self.assertEqual(ez.volltext({"t": "x", "d": "Nur Text", "h": 1}), "Nur Text")
        self.assertEqual(ez.folgentext({"f": [None, 3, 8]}), "Folge 3 von 8"); self.assertEqual(ez.folgentext({"u": "Wer war es?"}), "Wer war es?"); self.assertEqual(ez.infozeile({"u": "Wer war es?"}), "Wer war es?")
        y = {**x, "d": ez.volltext(x)}; ez.entkleiden(y); self.assertEqual(y, x)
    def test_eigener_stand_waechst_nicht(self):
        """Schreiben und wieder einlesen darf nichts verändern"""
        s = {"id": "a", "name": "A & B", "art": "programm"}
        prog = [p(0, 1, "Klinik <1>", f=[3, 24, None], u="Der \"Fall\"", k=["Arztserie"], l="Deutschland", j="1987", d="Text & mehr.\nZweite Zeile.", a=["A B"], r="G H", fsk=12), p(1, 2, "Film", d="Nur Text."), p(2, 3, "Krimi", k=["Krimi"], l="Schweden", j="2026", d="Text.")]
        with tempfile.TemporaryDirectory() as o:
            f = os.path.join(o, "e.xml"); b.schreibe_xmltv(f, [s], {"a": prog}, "https://x/", T0); d, fehler = b.lies_quelle(f, {"a"}, T0 - 1, T0 + 86400)
        self.assertEqual(fehler, ""); self.assertEqual(d["a"], prog)
    def test_namen_und_kennung(self):
        """Der richtige Name steht vorn, die Vorsätze dahinter, und die eigene Kennung gilt überall in der Datei"""
        s = {"id": "ZDF.de", "kennung": "zdf.de", "name": "ZDF", "alias": ["ZDF HD"], "art": "programm"}
        with tempfile.TemporaryDirectory() as o:
            f = os.path.join(o, "e.xml"); b.schreibe_xmltv(f, [s], {"ZDF.de": [p(0, 1, "Film")]}, "https://x/", T0); w = ET.parse(f).getroot()
        n = [d.text for d in w.findall("channel/display-name")]
        self.assertEqual(n[:3], ["ZDF", "ZDF HD", "DE | ZDF"]); self.assertEqual(len(n), len(set(n))); self.assertIn("AT | ZDF HD", n)
        self.assertEqual({w.find("channel").get("id"), w.find("programme").get("channel")}, {"zdf.de"})
    def test_abgleich(self):
        a = [p(0, .5, "Serie"), p(.5, 1, "Serie"), p(1, 2, "Anderes")]
        c = [p(0, .5, "Serie", u="Eins", f=[1, 1, None]), p(.5, 1, "Serie", u="Zwei", f=[1, 2, None]), p(1, 2, "Fremd", u="Falsch")]
        ez.abgleich(a, [c]); self.assertEqual([x.get("u") for x in a], ["Eins", "Zwei", None]); self.assertEqual(a[1]["f"], [1, 2, None])
    def test_abgleich_nie_von_der_nachbarfolge(self):
        a = [p(0, 1/30, "Serie"), p(1/30, 1/15, "Serie"), p(1, 2, "Charité", u="Hoffnung", d="Staffel zwei.")]
        c = [p(1/36, 1/16, "Serie", u="Eins", f=[1, 1, None], k=["Krimiserie"]), p(1.12, 2, "Charité", u="Neue Zeit", f=[4, 1, None], a=["X Y"])]
        ez.abgleich(a, [c]); self.assertEqual([x.get("u") for x in a], [None, "Eins", "Hoffnung"]); self.assertEqual(a[0].get("k"), ["Krimiserie"]); self.assertNotIn("a", a[2]); self.assertNotIn("f", a[2])
    def test_zaehlfehler(self):
        w = ez.Folgenwissen()
        for i in range(1, 9): w.merke({"t": "Yellowstone", "u": f"Folgentitel {i} lang", "f": [3, i, None]})
        l = {"x": [{"t": "Yellowstone", "u": f"Folgentitel {i} lang", "g": [3, i + 1, 10]} for i in range(1, 9)] + [{"t": "Yellowstone", "u": "Ganz neue Folge", "g": [3, 10, 10]}, {"t": "Unbekannt", "u": "Irgendwas hier", "g": [2, 5, 9]}]}
        w.vergleiche(l); w.entscheide(l)
        self.assertEqual([x["f"][1] for x in l["x"][:8]], list(range(1, 9))); self.assertEqual(l["x"][8]["f"], [3, None, None]); self.assertEqual(l["x"][9]["f"], [2, None, None]); self.assertFalse(any("g" in x for x in l["x"]))
    def test_arten(self):
        self.assertEqual(ez.arten(["Series", "Animated", "Série d'animation"]), ["Serie", "Animation"]); self.assertEqual(ez.arten(["Entertainment _ Animation"]), ["Unterhaltung", "Animation"])

LISTE = os.path.join(HIER, "sender.json")      # mit --sender eine andere

class Senderliste(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(LISTE, encoding="utf-8-sig") as f: cls.s = json.load(f)["sender"]
    def test_vollstaendig(self):
        for s in self.s:
            for k in ("id", "name", "gruppe", "art"): self.assertTrue(s.get(k), s)
            self.assertIn(s["art"], ("programm", "haupt", "event", "dauer", "keins", "film"))
            if s["art"] in ("programm", "haupt"): self.assertTrue(s.get("quellen"), s["name"])
            for x in s.get("quellen", []) + s.get("infos", []): self.assertIn(x[0], b.QUELLEN); self.assertTrue(x[1]); self.assertLessEqual(len(x), 3)
    def test_eindeutig(self):
        self.assertEqual(len({s["id"] for s in self.s}), len(self.s)); self.assertEqual(len({b.dateiname(s["id"]) for s in self.s}), len(self.s))
        besitzer = {}
        for s in self.s:
            for n in [s["name"]] + s.get("alias", []):
                k = b.kern(n.replace("+", " plus "))
                self.assertIn(besitzer.setdefault(k, s["id"]), (s["id"],), f"Name doppelt: {n}")
        besitzer = {}
        for s in self.s:       # Groß und klein zählt für viele Apps nicht. Auch die „id“ eines anderen Senders ist tabu.
            for k in {b.kennung(s).lower(), s["id"].lower()}: self.assertEqual(besitzer.setdefault(k, s["id"]), s["id"], f"Kennung doppelt: {k}")
    def test_feste_kennung(self):
        """„fest“: In der Fernseher-App von Hand zugeordnet. Ändert sich die Kennung, ist der Sender dort leer"""
        for s in self.s:
            if "fest" in s: self.assertEqual(b.kennung(s), s["fest"], f"{s['name']}: Kennung ist fest vergeben")
    def test_logos_da(self):
        fehlt = [s["name"] for s in self.s if s.get("logo") and not any(os.path.exists(os.path.join(o, "logos", s["logo"])) for o in (HIER, os.path.dirname(os.path.abspath(LISTE))))]
        self.assertEqual(fehlt, [])
    def test_nichts_privates(self):
        with open(LISTE, encoding="utf-8-sig") as f: t = f.read()
        self.assertIsNone(re.search(r"https?://|@|username|password|:\d{4,5}\b", t))

def datei_pruefen(pfad: str) -> int:
    fehler, ids, letzte, jetzt = [], {}, {}, datetime.now(timezone.utc).timestamp()
    abdeckung, n, namen = defaultdict(float), 0, 0
    for _, el in ET.iterparse(gzip.open(pfad)):
        if el.tag == "channel":
            if el.get("id") in ids: fehler.append(f"Sender doppelt: {el.get('id')}")
            ids[el.get("id")] = [d.text for d in el.findall("display-name")]; namen += len(ids[el.get("id")])
        elif el.tag == "programme":
            n += 1; c = el.get("channel"); s, e = b.lies_zeit(el.get("start")), b.lies_zeit(el.get("stop"))
            if c not in ids: fehler.append(f"Unbekannter Sender {c}")
            if not el.findtext("title"): fehler.append(f"Sendung ohne Titel bei {c}")
            if e <= s: fehler.append(f"Ende vor Anfang bei {c}")
            if s < letzte.get(c, 0): fehler.append(f"Überlappung bei {c} um {el.get('start')}")
            letzte[c] = e; abdeckung[c] += max(0, min(e, jetzt + 24 * H) - max(s, jetzt)) / H; el.clear()
    leer = [i for i in ids if i not in letzte]
    if leer: fehler.append(f"{len(leer)} Sender ganz leer: {leer[:5]}")
    duenn = [i for i in ids if abdeckung[i] < 12]
    print(f"{len(ids)} Sender, {namen} Namen, {n} Einträge, {os.path.getsize(pfad) / 1e6:.1f} MB. Weniger als 12 von den nächsten 24 Stunden gefüllt: {len(duenn)}")
    if duenn: print("  ", ", ".join(duenn[:60]))
    for f in fehler[:20]: print("FEHLER:", f)
    return 1 if fehler else 0

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--datei"); a.add_argument("--sender"); x, rest = a.parse_known_args()
    LISTE = x.sender or LISTE
    sys.exit(datei_pruefen(x.datei)) if x.datei else unittest.main(argv=[sys.argv[0]] + rest)
