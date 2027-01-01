#!/usr/bin/env python3
"""Prüfungen für TV&Chill.
Ohne Angabe: Rechenregeln und sender.json prüfen.  Mit --datei: eine fertige epg.xml.gz prüfen."""
import argparse, copy, gzip, io, json, os, re, sys, tempfile, unittest
import xml.etree.ElementTree as ET
from collections import defaultdict
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bauen as b
import einzelheiten as ez
import fakten
import texte
import uebertragung as ut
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
        for t in ("Sendepause", "Station Off Air", "D+ Event", "myTeamTV: Momentan kein Programm", "Beyblade Burst Programming", "blue Sport 1 Live(lang=)", "Aktuell keine UHD-Sendung im Programm"):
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
    def test_verpackung(self):
        """Ungepackt, einmal gepackt und auf dem Weg noch einmal gepackt: Es kommt immer dasselbe an"""
        x = b"<tv/>" * 9
        with tempfile.TemporaryDirectory() as o:
            for inhalt in (x, gzip.compress(x), gzip.compress(gzip.compress(x)), b""):
                with open(os.path.join(o, "q"), "wb") as f: f.write(inhalt)
                with b.oeffne(os.path.join(o, "q")) as f: self.assertEqual(f.read(), x if inhalt else b"")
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
        for u, f, soll in (("Staffel 2 - Folge 2", [2, 2, None], None), ("Staffel 2, Folge 3: Der Fall", [2, 3, None], "Der Fall"), ("Road to the Americas - Episode 1", [None, 1, None], "Road to the Americas"), ("Das Finale: Folge 10", [None, 10, None], "Das Finale")):
            x = ez.ordnen({"t": "Sendung", "u": u}); self.assertEqual((x.get("f"), x.get("u")), (f, soll), u)
        self.assertEqual(ez.ordnen({"t": "Tatort", "u": "Tatort"}), {"t": "Tatort"}); self.assertEqual(ez.ordnen({"t": "Telegiornale", "u": "27/12/2026, 12:30"}), {"t": "Telegiornale"})
        for u, soll in (("vom 13.12.2016, 09:00 Uhr", None), ("vom 26.12.2026, 12:25:00 Uhr", None), ("Meine Schmusedecke: \\", None), ("Folge 1: Folge 1: Tim Fischer", "Folge 1: Tim Fischer"), ("Staffel 2", None), ("Der Fall vom 13.12.2016", "Der Fall vom 13.12.2016")):
            self.assertEqual(ez.ordnen({"t": "Sendung", "u": u}).get("u"), soll, u)
        self.assertEqual(ez.ordnen({"t": "Tagesschau vor 20 Jahren", "u": "vom 27.12.2006"})["u"], "vom 27.12.2006")
        self.assertEqual(ez.ordnen({"t": "Teleshopping", "l": "Indien", "j": "2002", "d": "Neues"}), {"t": "Teleshopping", "d": "Neues"}); self.assertEqual(ez.ordnen({"t": "Bel Ami 2000", "l": "Österreich", "j": "1966"})["j"], "1966")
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
    def test_anreichern(self):
        """Folge und Paarung kommen dazu, Bilder nicht. Was schon da ist oder nicht dieselbe Sendung ist, bleibt"""
        a = {"x": [p(20, 24, "World Darts Championship 26/27"), p(1, 2, "Film", d="Ein langer Text, der auf jeden Fall so stehen bleiben muss, wie er ist."), p(2, 3, "Anderes")], "nur hier": [p(1, 2, "A")]}
        ez.anreichern(a, {"x": [p(20, 24, "World Darts Championship 26/27", u="Tag 14 - Session 2", b="https://x/y.jpg", w="L"), p(1, 2, "Film", d="Kurz.", a=["A B"]), p(2, 3, "Fremd", u="Falsch")]})
        self.assertEqual(a["x"][0], p(20, 24, "World Darts Championship 26/27", u="Tag 14 - Session 2", w="L")); self.assertEqual((a["x"][1]["a"], a["x"][1]["d"][:9]), (["A B"], "Ein lange")); self.assertNotIn("u", a["x"][2])
    def test_fakten(self):
        """Eigener Text nur, wo keiner steht, nur beim richtigen Sport und nie veraltet"""
        t = lambda titel, **k: fakten.text_fuer(p(20, 24, titel, **k))
        self.assertIn("Luke Littler", t("World Darts Championship 26/27")); self.assertIn("Luke Littler", t("Live: Darts - WM")); self.assertIn("LASK", t("Replay Fußball: Österreichische Bundesliga")); self.assertIn("1963", t("Bundesliga 26/27")); self.assertIn("Arsenal", t("Live PL: Hull City - Leeds United, 18. Spieltag"))
        for x in ("Handball: Bundesliga", "2. Bundesliga: A - B", "Premier League Darts", "Bundesliga Features 25/26", "Fußball: Bundesliga Classic", "Es folgt: LIVE NBA", "Tatort", "Darts Features", "Volleyball: Champions League"): self.assertEqual(t(x), "", x)
        alt = t("Replay: PDC World Darts Championship 2014"); self.assertIn("1994", alt); self.assertNotIn("Titelverteidiger", alt)
        self.assertNotIn("Titelverteidiger", fakten.text_fuer(p(20 + 24 * 30, 24 + 24 * 30, "World Darts Championship 26/27")))
        lang = "Ein Text vom Sender, der lang genug ist und deshalb genau so stehen bleibt, wie er ist."
        g = {"a": [p(1, 2, "Serie A 26/27"), p(2, 3, "Serie A 26/27", d=lang), p(3, 4, "Live NBA: A @ B", d="Aus der Arena."), p(4 + 24 * 400, 5 + 24 * 400, "Frauen Bundesliga 27/28")]}
        self.assertEqual(fakten.ergaenzen(g), 3); self.assertEqual(g["a"][1]["d"], lang); self.assertTrue(g["a"][2]["d"].startswith("Aus der Arena.\nDie NBA"))
        vorher = copy.deepcopy(g); self.assertEqual(fakten.ergaenzen(g), 0); self.assertEqual(g, vorher)      # beim zweiten Mal kommt nichts dazu
        for _, immer, zuletzt, bis in fakten.FAKTEN: self.assertTrue(immer.endswith(".") and (not zuletzt or zuletzt.endswith(".") and bis))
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

class LiveOderReplay(unittest.TestCase):
    """Vor dem Titel steht „Live“ oder „Replay“, aber nur wenn es sicher ist"""
    def titel(self, *kanaele, namen=None):
        """Je Sender: (Programm, weitere Listen). Gibt die fertigen Titel zurück."""
        sender = [{"id": str(i), "name": (namen or {}).get(i, f"Sky Sport {i}"), "gruppe": "Sport" if i not in (namen or {}) else "Allgemein"} for i in range(len(kanaele))]
        ut.eintragen(sender, {str(i): k[0] for i, k in enumerate(kanaele)}, {str(i): list(k[1:]) for i, k in enumerate(kanaele)})
        return [[x["t"] for x in k[0]] for k in kanaele]
    def test_zeichen(self):
        for t in ("Live PL: A - B", "LIVE Rögle BK - HV71", "LIVE: Köln - Bremen", "Darts Live - WM", "NFL LIVE - Football"): self.assertEqual(ut.zeichen(t, "", "", False), "L", t)
        for t in ("Es folgt: LIVE PL", "Es folgt Live Eishockey: NHL", "NFL GameDay Live", "PL: A - B", "Deliverance"): self.assertEqual(ut.zeichen(t, "", "", False), "", t)
        self.assertEqual(ut.zeichen("Rennen", "Live delayed Part 3", "", False), ""); self.assertEqual(ut.zeichen("Rennen", "", "", True), "L")
        self.assertEqual(ut.zeichen("Le Mans", "", "Live-Übertragung der 24 Stunden von Le Mans.", False), "")      # steht dort auch bei Wiederholungen
        for d in ("(Wh. v. 23.12.26) Galatasaray - Musspor", "SHL (27. Spieltag) (Wiederholung vom 30.12.26).", "A - B | 21. Spieltag | Das Spiel in voller Länge."): self.assertEqual(ut.zeichen("A - B", "", d, False), "R", d)
        self.assertEqual(ut.zeichen("Wiederholung: FIFA WM 2026 USA - Paraguay", "", "", False), "R")
    def test_titel(self):
        for wort, t, soll in (("Replay", "PL: Hull City - FC Liverpool", "Replay PL: Hull City - FC Liverpool"), ("Replay", "HV71 - Örebro HK", "Replay: HV71 - Örebro HK"), ("Live", "LIVE Rögle BK - HV71", "Live: Rögle BK - HV71"),
                              ("Live", "Live PL: A - B", "Live PL: A - B"), ("Replay", "Wiederholung: FIFA WM 2026 USA - Paraguay", "Replay: FIFA WM 2026 USA - Paraguay"), ("Replay", "Replay PL: A - B", "Replay PL: A - B"), ("Live", "FIS Ski Alpin Weltcup", "Live: FIS Ski Alpin Weltcup")):
            self.assertEqual(ut.davor(wort, t), soll)
    def test_erst_live_dann_replay(self):
        a = [p(1, 3, "Live PL: Hull City - FC Liverpool, 17. Spieltag", w="L"), p(5, 7, "PL: Hull City - FC Liverpool, 17. Spieltag", w="N"), p(8, 9, "PL: PL Stories (Pep)", w="N"), p(9, 10, "BL: SC Freiburg - Hinrunde 26-27", w="N"), p(10, 11, "BL: Dein Spieltags-Sprint (14)", w="N"), p(11, 12, "Es folgt: LIVE PL")]
        self.assertEqual(self.titel((a,))[0], ["Live PL: Hull City - FC Liverpool, 17. Spieltag", "Replay PL: Hull City - FC Liverpool, 17. Spieltag", "PL: PL Stories (Pep)", "BL: SC Freiburg - Hinrunde 26-27", "BL: Dein Spieltags-Sprint (14)", "Es folgt: LIVE PL"])
    def test_eine_quelle_sagt_live(self):
        """„Live“ gewinnt: egal ob es eine andere Quelle oder ein anderer Sender meldet"""
        a, q = [p(1, 3, "Fußball: Premier League", u="Hull City - FC Liverpool, 17. Spieltag", w="N")], [p(1.05, 3, "Live: PL", w="L")]
        self.assertEqual(self.titel((a, q))[0], ["Live Fußball: Premier League"])
        a, c = [p(1, 3, "Hull City - FC Liverpool, 17. Spieltag", w="N")], [p(1.1, 3, "Live PL: Hull City - FC Liverpool, 17. Spieltag", w="L")]
        self.assertEqual(self.titel((a,), (c,))[0], ["Live: Hull City - FC Liverpool, 17. Spieltag"])
    def test_unklar_bleibt_unklar(self):
        a = [p(1, 3, "Bundesliga 26/27"), p(3, 5, "Hertha - Köln, 3. Spieltag"), p(5, 7, "FIS Ski Alpin Weltcup"), p(7, 8, "Sendepause", h=1), p(8, 9, "World Darts Championship 26/27")]
        self.assertEqual(self.titel((a,))[0], [x["t"] for x in a])
        n = [p(5, 7, "Ski", w="N")]; self.assertEqual(self.titel(([p(5, 7, "FIS Ski Alpin Weltcup")], n))[0], ["Replay: FIS Ski Alpin Weltcup"])      # hier weiß es eine Quelle
    def test_nur_sport(self):
        a = [p(1, 3, "Hull City - FC Liverpool, 17. Spieltag", w="N")]; self.assertEqual(self.titel((a,), namen={0: "Das Erste"})[0], ["Hull City - FC Liverpool, 17. Spieltag"])
    def test_altes_jahr(self):
        for t, soll in (("PDC World Darts Championship 2014", True), ("World Darts Championship 2024/2025", True), ("World Darts Championship 26/27", False), ("World Darts Championship 2026", False), ("UCI Cyclo-cross World Cup 2026-27", False), ("UCI Cyclo-cross World Cup 2023-24", True), ("Rudern: World Cup, 2000 m Einer", False), ("Fußball: Ein Sommer in Italien - Die WM 1990", False), ("FC Bayern World Squad 2025", False)):
            self.assertEqual(ut.lange_her(p(1, 2, t)), soll, t)
        self.assertFalse(ut.lange_her(p(1, 2, "Fußball", u="Ein Sommer in Italien - Die WM 1990")))
    def test_spiel_oder_sendung(self):
        for t in ("BL: 90in30: BVB - HSV, 1. Spieltag", "NHL: Highlights EDM@BOS", "NBA: Miami Heat @ Boston Celtics", "F1: Rennen - GP Belgien", "PL: Classic Match: A City - B United (2015/16)", "2. BL: Die Top 5 der Hinrunde 2026/27: Platz 1 (H96 - BSC, 14. Spieltag)", "US Open: A. Zverev (GER) - B. Shelton (USA), Finale Herren"): self.assertTrue(ut.ist_uebertragung(p(1, 2, t)), t)
        for t in ("NFL: Blitz - die Game Week im Schnelldurchlauf", "F1: Discover Kimi - Kindheit", "IndyCar: All in - Photo finish", "BL: SC Freiburg - Hinrunde 26-27", "Tennis: ATP Finals: Review Turin", "Racing on the Edge - Episode 8", "NBA: Action", "2. BL: Torparade 14. Spieltag"): self.assertFalse(ut.ist_uebertragung(p(1, 2, t)), t)
        self.assertTrue(ut.ist_uebertragung(p(1, 2, "ratiopharm ulm - PAOK Thessaloniki", d="ratiopharm ulm - PAOK Thessaloniki, 2026/2027, Hauptrunde Spieltag 11.")))
    def test_vermerken(self):
        def l(n): return {"A": [p(i, i + 1, "Live: X - Y", w="L") for i in (5, 6, 7)] + [p(2, 3, "X - Y"), p(3, 4, "Sendepause")], "B": [p(1, 2, "X - Y")], "SkySportF1.de": [p(1, 2, "F1: Rennen")], "SkySport1.de": [p(i, i + 1, "Live: X - Y", w="L") for i in range(n)], "SkySportNews.de": [p(i, i + 1, "Live Sky Sport News: Der Morgen", w="L") for i in range(20)], "SPORT1.de": [p(1, 2, "Live: X - Y", w="L"), p(2, 3, "X - Y")]}
        for n, soll in ((8, "N"), (7, None)):      # schreibt die Quelle „Live“ kaum noch dazu, zählt ihr Schweigen nicht mehr
            x = l(n); ut.vermerken("freeepg", x, b.platzhalter); self.assertEqual([[y.get("w") for y in x[k]] for k in ("A", "B", "SkySportF1.de", "SPORT1.de")], [["L", "L", "L", "N", None], [None], [soll], ["L", None]])
        x = {"NFL": [p(i, i + 1, "NFL GameDay Live: Week 16", w="L") for i in range(9)] + [p(9, 12, "Chargers @ Chiefs, Week 16")]}; ut.vermerken("x", x, b.platzhalter); self.assertNotIn("w", x["NFL"][-1])
    def test_live_bleibt_in_der_quelle_stehen(self):
        """Manche Quelle vergisst, „Live“ wieder wegzunehmen. Dann steht lieber gar nichts davor"""
        o = "FAGE WTA Finals in Indian Wells (USA)"
        a = [p(1, 3, f"Live WTA Finals: M. Kostyuk (UKR) - J. Pegula (USA), {o}, 3. Tag", w="L"), p(4, 6, f"WTA Finals: A. Sabalenka - M. Andreeva, {o}, 4. Tag", w="N")]      # Tag 4 kommt drei Stunden nach Tag 3: alles alt
        self.assertEqual(self.titel((a,))[0], [f"WTA Finals: M. Kostyuk (UKR) - J. Pegula (USA), {o}, 3. Tag", f"Replay WTA Finals: A. Sabalenka - M. Andreeva, {o}, 4. Tag"])
        a = [p(1, 3, "Live United Cup: Kroatien - Kasachstan, 1. Tag in Perth (AUS)", w="L"), p(22, 24, "Live United Cup: Italien - Norwegen, 2. Tag in Perth (AUS)", w="L")]      # so ist es richtig
        self.assertEqual(self.titel((copy.deepcopy(a),))[0], [x["t"] for x in a])
        self.assertEqual(self.titel(([p(1, 3, "Live BL: Sky Sport Spezial - Next Level", w="L")],))[0], ["BL: Sky Sport Spezial - Next Level"])
        a = [p(1, 3, "Live BL: Bayern - Dortmund, 8. Spieltag", w="L")], [p(48, 50, "Live BL: tipico Topspiel: Bayern - Dortmund, 8. Spieltag", w="L")]      # auf einem anderen Sender, etwas anderer Titel
        self.assertEqual(self.titel((a[0],), (a[1],)), [["BL: Bayern - Dortmund, 8. Spieltag"], ["BL: tipico Topspiel: Bayern - Dortmund, 8. Spieltag"]])
    def test_live_jeden_tag(self):
        """Was jeden Abend läuft, darf jeden Abend „Live“ sein"""
        for t in ("Live Darts: WM", "Live: PENNY DEL - Konferenz", "Live Darts: WM 2027 - 3. Runde", "Live Tennis: ATP Turin - Gruppenphase", "Live MLB: New York Yankees @ Boston Red Sox", "Live PL: Samstags-Konferenz", "Live NHL: Winter Classic: Colorado Avalanche @ Utah Mammoth"):
            self.assertEqual(self.titel(([p(i, i + 3, t, w="L") for i in (1, 25, 49)],))[0], [t] * 3, t)
        a = [p(1, 3, "Live BL: Bayern - Dortmund, Next Level", w="L"), p(48, 50, "Live BL: Bayern - Dortmund, Next Level", w="L")]
        self.assertEqual(self.titel((a,))[0], ["BL: Bayern - Dortmund, Next Level"] * 2)
    def test_spaeter_eingestiegen(self):
        """Ein anderer Sender steigt erst später ins laufende Spiel ein: nie „Replay“"""
        self.assertEqual(self.titel(([p(1, 3.5, "Live: Deutschland - Schweden", w="L")],), ([p(1.5, 3.5, "Deutschland - Schweden")],), ([p(1.5, 3.5, "Deutschland - Schweden, 3. Spieltag", w="N")],))[1:], [["Deutschland - Schweden"], ["Deutschland - Schweden, 3. Spieltag"]])
    def test_andere_anfangszeit(self):
        """Die andere Liste fasst Vorbericht und Spiel zusammen und sagt „Live“"""
        q = [p(2, 4.25, "Live: Köln - Bremen", w="L")]
        self.assertEqual(self.titel(([p(2, 2.25, "Vorbericht"), p(2.25, 4.25, "Köln - Bremen, 17. Spieltag", w="N")], q))[0], ["Vorbericht", "Live: Köln - Bremen, 17. Spieltag"])
        self.assertEqual(self.titel(([p(2, 2.75, "Vorbericht"), p(2.75, 4.25, "2. BL: Topspiel, 17. Spieltag, KOE - BRE", w="N")], q))[0][1], "2. BL: Topspiel, 17. Spieltag, KOE - BRE")
    def test_nie_replay_wenn_etwas_live_ist(self):
        n = "Deutschland - Schweden, 3. Spieltag"
        self.assertEqual(self.titel(([p(1, 4, n, w="N")],), ([p(1.5, 3.5, "Live: " + n, w="L")],))[0], [n])                         # beginnt früher als der andere Sender
        self.assertEqual(self.titel(([p(1, 5, n, w="N")], [p(2, 3.75, "Live: " + n, w="L")]))[0], [n])                              # eine Liste fasst vier Stunden zusammen
        self.assertEqual(self.titel(([p(1, 3, "Borussia Dortmund - Hamburger SV, 3. Spieltag", w="N")], [p(1, 3, "Live: BVB - HSV", w="L")]))[0], ["Borussia Dortmund - Hamburger SV, 3. Spieltag"])      # anders geschrieben
        self.assertEqual(self.titel(([p(1, 1.5, "PL: Vorbericht: " + n, w="N")],), ([p(1.6, 3.5, "Live PL: " + n, w="L")],))[0], ["PL: Vorbericht: " + n])
        self.assertEqual(self.titel(([p(1, 3, "Hertha - Bochum, 3. Spieltag")], [p(1, 3, "Köln - Bremen", w="N")]))[0], ["Hertha - Bochum, 3. Spieltag"])      # die andere Liste meint etwas anderes
    def test_altes_spiel_neben_dem_neuen(self):
        self.assertEqual(self.titel(([p(1, 2, "PL: Classic Match: Everton - Manchester City (2013/14)", w="N")],), ([p(1.25, 3.25, "Live PL: Everton - Manchester City, 18. Spieltag", w="L")],))[0], ["Replay PL: Classic Match: Everton - Manchester City (2013/14)"])
        self.assertEqual(self.titel(([p(1, 3, "BL: Samstags-Konferenz, 14. Spieltag", w="N")],), ([p(1, 3, "Live PL: Samstags-Konferenz", w="L")],))[0], ["Replay BL: Samstags-Konferenz, 14. Spieltag"])
    def test_zweites_spiel(self):
        """Dieselben Gegner spielen zwei Tage später wieder: Ohne Hinweis bleibt es offen"""
        self.assertEqual(self.titel(([p(1, 3, "Live: Eisbären Berlin - Adler Mannheim", w="L")],), ([p(49, 51, "Eisbären Berlin - Adler Mannheim", u="Halbfinale, Spiel 2")],))[1], ["Eisbären Berlin - Adler Mannheim"])
        self.assertIsNone(ut.gegner(p(1, 2, "Snooker: Masters - Halbfinale")))
    def test_nachbarn_faerben_nicht_ab(self):
        a, q, x = [p(2, 4.25, "Köln - Bremen, 17. Spieltag")], [p(1.9, 2.2, "Wiederholung: Doppelpass kompakt", w="R")], [p(2, 4.25, "Live: Köln - Bremen", w="L")]
        self.assertEqual(self.titel((copy.deepcopy(a), q))[0], ["Köln - Bremen, 17. Spieltag"]); self.assertEqual(self.titel((copy.deepcopy(a), q, x))[0], ["Live: Köln - Bremen, 17. Spieltag"])
        self.assertEqual(self.titel(([p(2, 2.25, "Doppelpass Highlights der Woche")], x))[0], ["Doppelpass Highlights der Woche"])
        self.assertEqual(self.titel(([p(2, 4.25, "Hertha - Bochum, 3. Spieltag")], x))[0], ["Hertha - Bochum, 3. Spieltag"])      # die Listen sind sich nicht einig
    def test_keine_uebertragung(self):
        for t, k in (("Going Pro (7)", ["Dokumentation"]), ("scooore Brasilien! Der Rückblick", []), ("PL: Match of the Week: Die Analyse", []), ("Die PS Profis: Rennen Posche 964", []), ("scooore Libertadores! Road to the Final", [])): self.assertEqual(self.titel(([p(1, 2, t, w="R", k=k)],))[0], [t])
    def test_konferenz(self):
        self.assertEqual(self.titel(([p(1, 3, "Live PL: Samstags-Konferenz", w="L")],), ([p(1, 3, "Fußball: England, Premier League", u="Samstags-Konferenz, 17. Spieltag")],))[1], ["Live Fußball: England, Premier League"])
    def test_wer_spielt(self):
        """„Live: PL“ sagt zu wenig. Ein anderer Sender zeigt dasselbe Stadion und nennt das Spiel"""
        d = "Aus dem St. James' Park in Newcastle upon Tyne."
        self.assertEqual(self.titel(([p(1, 3, "Live PL: Newcastle United - Nottingham Forest", w="L", d=d)],), ([p(1, 3, "Live: PL", w="L", d=d)],), ([p(1, 3, "Live: PL", w="L", d="Aus dem Old Trafford Stadion.")],))[1:], [["Live PL: Newcastle United - Nottingham Forest"], ["Live: PL"]])
    def test_letzter_stand(self):
        """Der eigene letzte Stand springt ein, wenn eine Quelle ausfällt: „Replay“ darf nicht doppelt davor stehen"""
        a = [ut.zurueck(p(1, 2, "Replay PL: A City - B United, 3. Spieltag")), ut.zurueck(p(2, 3, "Replay: HV71 - Örebro"))]
        self.assertEqual([x["t"] for x in a], ["PL: A City - B United, 3. Spieltag", "HV71 - Örebro"]); self.assertEqual(self.titel((a,))[0], ["Replay PL: A City - B United, 3. Spieltag", "Replay: HV71 - Örebro"])

class Texte(unittest.TestCase):
    """Jede Sendung bekommt einen Text auf Deutsch, und zwar einen, der stimmt"""
    UK, US, DE = ({"id": x, "name": n, "gruppe": g, "art": "programm", **({"land": l} if l else {})} for x, n, g, l in (("a", "Sky Sports Mix", "Sport England", "UK"), ("b", "ESPN", "Sport USA", "US"), ("c", "ZDF", "Allgemein", "")))
    def text(self, s, t, **k):
        x = p(1, 2, t, **k); texte.untertitel(x) if s.get("land") in b.ENGLISCH else None
        texte.eindeutschen([s], {s["id"]: [x]}); texte.ergaenzen([s], {s["id"]: [x]}); return x
    def test_alle_tabellen_sind_deutsch(self):
        saetze = [z for t in (texte.SENDUNGEN, texte.DEUTSCHE, texte.HINWEISE, texte.GENRE) for x in t for z in x[1:]] + [x[2] for x in texte.KANAL if len(x) > 2] + list(texte.ERKLAERT.values())
        self.assertGreater(len(saetze), 300)
        for z in saetze: self.assertRegex(z, r"^[A-ZÄÖÜ0-9„].*[.!?“]$"); self.assertNotRegex(z, r"  |\.\.|IPTV"); self.assertNotRegex(z, r"\b(the|and|with|from|live coverage)\b")
    def test_englisch_wird_deutsch(self):
        x = self.text(self.UK, "Live: Premier League", u="Arsenal v Everton", d="Live coverage of the match from the Emirates Stadium.", k=["Soccer"])
        self.assertEqual(x["u"], "Arsenal - Everton"); self.assertIn("Arsenal gegen Everton", x["d"]); self.assertIn("höchste Liga in England", x["d"]); self.assertNotIn("coverage", x["d"])
        x = self.text(self.US, "College Football", d="The Army Black Knights take on the Virginia Tech Hokies in the Military Bowl."); self.assertEqual(x["u"], "Army Black Knights - Virginia Tech Hokies"); self.assertIn("Army Black Knights gegen Virginia Tech Hokies", x["d"])
        for u, soll in (("Round 12: Ireland v Wales", "Runde 12: Irland - Wales"), ("India Women v New Zealand Women - 2nd ODI", "Indien Frauen - Neuseeland Frauen - 2. ODI"), ("Brazil", "Brasilien"), ("Ireland Lions v Leinster", "Ireland Lions - Leinster")): self.assertEqual(self.text(self.UK, "Rugby", u=u)["u"], soll)
        self.assertIn("Giants gegen Lions.", self.text(self.US, "NFL Football", u="Giants vs Lions -- Week 12")["d"])
        self.assertEqual(self.text(self.UK, "Rugby", d="Das ist schon ein deutscher Text über das Spiel.")["d"], "Das ist schon ein deutscher Text über das Spiel.")
    def test_kein_englischer_satz_unter_dem_titel(self):
        for u in ("A look back at the best of the recent action from the top flight", "Coverage of the NFL Network show that switches between today's games", "Twice a runner-up, Nathan Outteridge returns to fight for SailGP's biggest prize"): self.assertNotIn("u", self.text(self.UK, "Rugby", u=u))
        for u in ("Landscaping a Home with a Nod to Automotive", "The Best of Both Worlds"): self.assertEqual(self.text(self.UK, "Rugby", u=u)["u"], u)
    def test_kein_kampf_wo_keiner_ist(self):
        for t, u in (("Truck U", "Truck U - Patina C-10"), ("Graveyard Carz", "Commando Cuda vs Magnum Force"), ("Lewis Moody v MND", ""), ("NFL Football", "TBA vs. TBA"), ("GOLF Films", "Hogan - Perfection")): self.assertNotIn("gegen", self.text(self.US, t, u=u)["d"].split(".")[0], t)
        self.assertNotIn("gegen", self.text(self.US, "Frankly Hockey", d="Insider Frank Seravalli and host John Buccigross team up for a daily show on all things hockey.")["d"])
        self.assertEqual(self.text(self.US, "Truck U", u="Truck U - Patina C-10")["u"], "Patina C-10"); self.assertNotIn("u", self.text(self.US, "Cafe Racer", u="Cafe Racer 210"))
    def test_richtige_sportart(self):
        boxen = {**self.US, "name": "DAZN Ringside", "gruppe": "Kampfsport"}
        self.assertIn("Boxen: Miller gegen Ibeh.", self.text(boxen, "Miller vs Ibeh")["d"]); self.assertNotIn("Tennis", self.text({**boxen, "name": "Fight Network"}, "ISKA 2026: US Open - Part 2/3")["d"])
        self.assertNotIn("Actionsport", self.text({**self.DE, "name": "World of Freesports"}, "World Rowing Shanghai Sprints 2026")["d"]); self.assertNotIn("E-Sport", self.text({**self.DE, "name": "World of Freesports"}, "WORLD OF FREESPORTS 2026")["d"])
        self.assertNotIn("höchste Liga", self.text(self.UK, "Premier League 2")["d"])
    def test_deutsche_sender_behalten_ihren_text(self):
        self.assertEqual(self.text(self.DE, "Irgendwas", d="The old text")["d"], "The old text")
        a, c = p(1, 2, "Young Sheldon", f=[2, 6, 0], d="Sheldon hat einen Plan, und der geht gründlich schief."), p(5, 6, "Young Sheldon", f=[2, 6, 0])
        texte.ergaenzen([self.DE, {**self.DE, "id": "d"}], {"c": [a], "d": [c]}); self.assertEqual(c["d"], a["d"])      # dieselbe Folge läuft anderswo mit Text
    def test_italienisch_auf_schweizer_sendern(self):
        ch = {"id": "e", "name": "MySports 10", "gruppe": "Schweiz", "land": "CH", "art": "programm"}
        x = self.text(ch, "Ciclismo: CRO Race 2025", d="La 10ª edizione della CRO Race mette in mostra le bellezze della Croazia."); self.assertEqual(x["t"], "Radsport: CRO Race 2025"); self.assertTrue(texte.ist_deutsch(x["d"]), x)
        for t in ("Reto Berra - La rockstar tra l'outsider", "Roger Federer - Der Maestro"): self.assertNotIn("gegen", self.text(ch, t)["d"])
        self.assertIn("HC Davos gegen La Chaux-de-Fonds", self.text(ch, "Eishockey: HC Davos - La Chaux-de-Fonds")["d"])
        for d in ("Route: La Punt / Zuoz / Château de Tarasp / Scuol", "Eredivisie, 17. Spieltag - Deutsch/Englisch.", "Der Gast kommt aus The Hague."): self.assertEqual(self.text(ch, "Sport", d=d)["d"], d)
    def test_nie_leer(self):
        for s in (self.UK, self.US, self.DE, {**self.DE, "name": "Xyz TV"}):
            for t in ("Qwertz", "-", "123", "Wonka", "A vs. B", "Live", "Replay: X"): self.assertTrue(texte.ist_deutsch(self.text(s, t)["d"]), (s["name"], t))
    def test_hinweise(self):
        self.assertEqual(texte.hinweis({"name": "X", "hinweis": "Eigener Hinweis."}), "Eigener Hinweis."); leer = "Für diesen Sender ist kein Programm verfügbar."
        self.assertEqual(texte.hinweis({"name": "Xyzabc"}), leer)
        for n, g in (("Sky Sport Premier League", "Sport"), ("Sky Sports Action", "Sport England"), ("Premier Sports 1", "Sport England")): self.assertEqual(texte.hinweis({"id": "x", "name": n, "gruppe": g, "art": "programm"}), leer, n)
        self.assertIn("Actionfilme", texte.hinweis({"id": "x", "name": "Sky Cinema Action", "gruppe": "Film", "art": "programm"}))

class EnglischeQuellen(unittest.TestCase):
    XML = b'<tv><channel id="a&amp;b"/><programme start="20261227100000 +0000" stop="20261227110000 +0000" channel="a&amp;b"><title>Live: Ja &amp; Nein</title><premiere/></programme>' \
          b'<programme channel="weg" start="20261227100000 +0000" stop="20261227110000 +0000"><title>Nein</title></programme><programme channel="a&amp;b" start="20261227110000 +0000"><title>kaputt</programme>' \
          b'<programme channel="a&amp;b" start="20261227120000 +0000" stop="20261227130000 +0000"><title>Alter Kampf</title><premiere/></programme></tv>'
    def test_nur_gesuchte(self):
        self.assertEqual([x.findtext("title") for x in b.einzelne(io.BytesIO(self.XML), {"a&b"})], ["Live: Ja & Nein", "Alter Kampf"])
    def test_premiere_heisst_dort_nicht_live(self):
        with tempfile.TemporaryDirectory() as o:
            with open(os.path.join(o, "x.xml"), "wb") as f: f.write(self.XML)
            d, fehler = b.lies_quelle(os.path.join(o, "x.xml"), {"a&b"}, T0, T0 + 24 * H, schnell=True)
        self.assertEqual(fehler, ""); self.assertEqual([x.get("w", "") for x in d["a&b"]], ["L", ""])
    def test_namen(self):
        self.assertEqual(b.namen({"name": "ESPN", "land": "US"}), ["ESPN", "USA | ESPN", "US | ESPN"]); self.assertIn("DE | ZDF", b.namen({"name": "ZDF"}))
        self.assertIn("SH | 3+", b.namen({"name": "3+", "land": "CH"}))

LISTE = os.path.join(HIER, "sender.json")      # mit --sender eine andere

class Senderliste(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(LISTE, encoding="utf-8-sig") as f: cls.s = json.load(f)["sender"]
    def test_vollstaendig(self):
        for s in self.s:
            for k in ("id", "name", "gruppe", "art"): self.assertTrue(s.get(k), s)
            self.assertIn(s["art"], ("programm", "haupt", "event", "dauer", "keins", "film"))
            self.assertIn(s.get("land", "AT"), b.LAENDER, s["name"])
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
            if not el.findtext("desc"): fehler.append(f"Sendung ohne Beschreibung bei {c}: {el.findtext('title')}")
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
