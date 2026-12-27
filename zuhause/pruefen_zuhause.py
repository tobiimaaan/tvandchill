#!/usr/bin/env python3
"""Prüfungen für die Version zu Hause. Alles spielt sich in einem eigenen, leeren Ordner auf diesem Computer ab."""
from __future__ import annotations
import gzip, http.client, json, os, shutil, sys, tempfile, threading, time, unittest, zlib
ORDNER = tempfile.mkdtemp(prefix="tvchill-pruefung-")
os.environ.update(TVCHILL_DATEN=ORDNER, TVCHILL_NUR_HIER="1", TVCHILL_OHNE_FENSTER="1")
for k in ("TVCHILL_ADRESSE", "TVCHILL_PORT", "TVCHILL_DOCKER"): os.environ.pop(k, None)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tvandchill as t

def stand(nummer: int, text: str = "Film") -> str:
    o = os.path.join(ORDNER, "stand", str(nummer)); os.makedirs(os.path.join(o, "daten", "sender"))
    xml = f'<?xml version="1.0"?>\n<tv><channel id="A"><icon src="{t.PLATZ}logos/a.png"/></channel>\n' + f'<programme channel="A"><title>{text} ü</title></programme>\n' * 3000 + "</tv>"
    for n, x in (("epg.xml", xml), ("stand.json", json.dumps({"adresse": t.PLATZ + "epg.xml.gz"})), ("logos.txt", t.PLATZ + "logos/a.png\n"), ("daten/jetzt.json", "{}"), ("daten/sender/a.json", "[]")):
        with open(os.path.join(o, *n.split("/")), "w", encoding="utf-8", newline="\n") as f: f.write(x)
    with gzip.open(os.path.join(o, "epg.xml.gz"), "wb") as f: f.write(xml.encode())
    t.teile_schreiben(o)
    open(os.path.join(o, "fertig"), "w").close()
    return xml

class Zuhause(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.xml = stand(int(time.time()) - 60)
        os.makedirs(os.path.join(ORDNER, "logos"))
        with open(os.path.join(ORDNER, "logos", "gross.png"), "wb") as f: f.write(os.urandom(8_000_000))
        t.port = lambda: cls.s.server_port
        cls.s = t.Server(("127.0.0.1", 0), t.Seite); t.Seite.dienst = cls.d = t.Dienst()
        threading.Thread(target=cls.s.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls):
        cls.s.shutdown(); cls.s.server_close(); shutil.rmtree(ORDNER, ignore_errors=True)
    def hole(self, pfad, host="192.168.1.20:8787", art="GET", **kopf):
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=10)
        c.request(art, pfad, headers={"Host": host, **{k.replace("_", "-"): v for k, v in kopf.items()}}); r = c.getresponse(); x = r.read(); c.close()
        return r.status, x, r.headers

    def test_adresse_steckt_in_der_datei(self):
        for host in ("192.168.1.20:8787", "raspberrypi.local:9000", "[fd00::1]:8787"):
            soll = self.xml.replace(t.PLATZ, f"http://{host}/").encode()
            code, x, k = self.hole("/epg.xml.gz", host); self.assertEqual((code, gzip.decompress(x)), (200, soll))
            d = zlib.decompressobj(31); self.assertEqual(d.decompress(x), soll); self.assertTrue(d.eof); self.assertEqual(d.unused_data, b"")      # ein einziges Stück, das versteht jeder Fernseher
            self.assertEqual(int(k["Content-Length"]), len(x)); self.assertEqual(self.hole("/epg.xml", host)[1], soll)
        self.assertEqual(self.hole("/logos.txt")[1], b"http://192.168.1.20:8787/logos/a.png\n")
        self.assertIn(b"http://localhost:", self.hole("/logos.txt", 'boese"><script>')[1])
    def test_seite(self):
        code, x, _ = self.hole("/"); self.assertEqual(code, 200); self.assertIn(b"const LOKAL = '1' === '1'", x); self.assertNotIn(b"__ADRESSE__", x)
        for p in ("/schrift.css", "/logo.svg", "/daten/jetzt.json", "/daten/sender/a.json", "/stand.json", "/logos/zdf.png"): self.assertEqual(self.hole(p)[0], 200, p)
        code, x, k = self.hole("/epg.xml.gz", art="HEAD"); self.assertEqual((code, x), (200, b"")); self.assertGreater(int(k["Content-Length"]), 100)
        self.assertEqual(self.hole("/epg.xml.gz", If_Modified_Since=k["Last-Modified"])[0], 304)
    def test_nichts_fremdes(self):
        for p in ("/../sender.json", "/..%2f..%2fetc/passwd", "/logos/..%2f..%2fsender.json", "/einstellungen.json", "/protokoll.txt", "/daten/..%2ffertig", "/logos/%2e%2e/%2e%2e/einstellungen.json", "/logos/..%5c..%5csender.json",
                  "/c:/windows/win.ini", "/.git/config", "/werkzeug/bauen.py", "/logos//etc/hosts.txt", "/%00.html"): self.assertEqual(self.hole(p)[0], 404, p)
    def test_knoepfe(self):
        self.assertEqual(self.hole("/lokal/erneuern", art="POST")[0], 403)                                             # ohne eigene Kopfzeile
        self.assertEqual(self.hole("/lokal/erneuern", "boese-seite.com", "POST", X_TVChill="1")[0], 403)               # fremder Name
        self.assertFalse(self.d.sofort.is_set())
        self.assertEqual(self.hole("/lokal/erneuern", art="POST", X_TVChill="1")[0], 200); self.assertTrue(self.d.sofort.is_set()); self.d.sofort.clear()
        self.assertEqual(self.hole("/lokal/gibtsnicht", "localhost:8787", "POST", X_TVChill="1")[0], 404)
        self.assertEqual(self.hole("/lokal/beenden", art="POST", X_TVChill="1")[0], 403)                               # kommt über einen Reverse Proxy
        x = json.loads(self.hole("/lokal.json", "boese-seite.com")[1]); self.assertEqual((x["hier"], x["ordner"], x["autostart"]), (False, "", None))
        os.environ["TVCHILL_ADRESSE"] = "https://tv.example.org/"
        try: self.assertEqual(self.hole("/lokal/beenden", "localhost:8787", "POST", X_TVChill="1")[0], 403)
        finally: del os.environ["TVCHILL_ADRESSE"]
        alt, t.DOCKER = t.DOCKER, True
        try: self.assertEqual(self.hole("/lokal/beenden", "localhost:8787", "POST", X_TVChill="1")[0], 403)
        finally: t.DOCKER = alt
    def test_angehaengter_befehl(self):
        """Eine fremde Webseite darf nur einfachen Text schicken. Hängt sie daran einen zweiten Befehl, bleibt er ungelesen"""
        import socket
        echt = b"POST /lokal/erneuern HTTP/1.1\r\nHost: localhost:8787\r\nX-TVChill: 1\r\nContent-Length: 0\r\n\r\n"
        def sende(kopf, text):
            with socket.create_connection(("127.0.0.1", self.s.server_port), timeout=5) as c:
                r = b""
                try:
                    c.sendall(kopf.replace(b"LAENGE", str(len(text)).encode()) + text)
                    while x := c.recv(65536): r += x
                except ConnectionError: pass                             # der Rest wurde weggeworfen, genau so soll es sein
            return r
        for kopf, text in ((b"POST /x HTTP/1.1\r\nHost: localhost:8787\r\nContent-Type: text/plain\r\nContent-Length: LAENGE\r\n\r\n", b"x" * 4096 + echt), (b"POST /x HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n", echt),
                           (b"GET /stand.json HTTP/1.1\r\nHost: x\r\nContent-Length: LAENGE\r\n\r\n", echt)):
            r = sende(kopf, text); self.assertLessEqual(r.count(b"HTTP/1.1 "), 1); self.assertFalse(self.d.sofort.is_set(), kopf)
        self.assertEqual(sende(echt, b"").count(b"HTTP/1.1 200"), 1); self.assertTrue(self.d.sofort.is_set()); self.d.sofort.clear()      # der echte Knopf geht weiter
        c = http.client.HTTPConnection("127.0.0.1", self.s.server_port, timeout=10)      # und normales Laden behält seine Verbindung
        for _ in range(2): c.request("GET", "/logos.txt"); r = c.getresponse(); r.read(); self.assertIsNone(r.getheader("Connection")); self.assertEqual(r.getheader("X-Frame-Options"), "DENY")
        c.close()
    def test_lage(self):
        x = json.loads(self.hole("/lokal.json", "192.168.1.20:8787")[1]); self.assertEqual((x["lokal"], x["adresse"]), (1, "http://192.168.1.20:8787/")); self.assertGreater(x["stand"], 0)
        alt, t.heim_ip = t.heim_ip, lambda: ""
        try:
            self.assertEqual(json.loads(self.hole("/lokal.json", "localhost:8787")[1])["adresse"], "")
            t.heim_ip = lambda: "192.168.178.20"
            self.assertEqual(json.loads(self.hole("/lokal.json", "localhost:8787")[1])["adresse"], f"http://192.168.178.20:{self.s.server_port}/")
        finally: t.heim_ip = alt
    def test_plan(self):
        for i in range(40):
            n = self.d.plan() - int(os.path.basename(t.staende()[0])); self.assertGreaterEqual(n, 3.5 * 3600); self.assertLess(n, 4 * 3600)      # Samsung reicht nur fünf Stunden weit
        alt, t.staende = t.staende, lambda: []
        try: self.assertEqual(self.d.plan(), 0)
        finally: t.staende = alt
    def test_fehler_und_aufraeumen(self):
        for n in (100, 200, 300): stand(n)
        os.makedirs(os.path.join(ORDNER, "stand", "400")); os.makedirs(os.path.join(ORDNER, "stand", "meins"), exist_ok=True)
        alt, t.subprocess.Popen = t.subprocess.Popen, lambda *a, **k: type("P", (), {"wait": lambda s, x=0: 2, "poll": lambda s: 2})()
        try: self.d.einmal()
        finally: t.subprocess.Popen = alt
        self.assertIn("zu wenig Programm", self.d.fehler); self.assertFalse(self.d.laeuft); self.assertAlmostEqual(self.d.naechstes, time.time() + 600, delta=5)
        self.assertEqual(sorted(os.listdir(os.path.join(ORDNER, "stand"))), sorted(["300", "meins", os.path.basename(t.staende()[0])]))      # Unbekanntes bleibt liegen
        self.assertEqual(self.hole("/epg.xml.gz")[0], 200)
        self.d.fehler, self.d.versuche = "", 0
    def test_eigene_liste(self):
        pfad = os.path.join(ORDNER, "sender.json"); gut = {"id": "A.de", "name": "A", "gruppe": "G", "art": "keins"}
        def pruefe(x):
            with open(pfad, "w", encoding="utf-8") as f: f.write(x if isinstance(x, str) else json.dumps({"sender": x}))
            try: t.pruefe_liste(); return ""
            except RuntimeError as e: return str(e)
        try:
            self.assertEqual(pruefe([gut]), ""); self.assertEqual(pruefe("\ufeff" + json.dumps({"sender": [gut]})), "")      # Windows-Editor setzt ein unsichtbares Zeichen davor
            self.assertIn("Zeile 3", pruefe('{"sender": [\n{"id": "A"}\n,]}')); self.assertIn("fehlt die Liste", pruefe("[]")); self.assertIn("„art“", pruefe([{**gut, "art": "quatsch"}]))
            self.assertIn("beim 2. Sender (A)", pruefe([gut, gut])); self.assertIn("„name“", pruefe([{**gut, "name": ""}])); self.assertIn("beim 1. Sender", pruefe(["x"])); self.assertIn("Quelle", pruefe([{**gut, "quellen": ["freeepg"]}])); self.assertIn("freepg", pruefe([{**gut, "quellen": [["freepg", "ZDF.de"]]}]))
            self.assertIn("„alias“", pruefe([{**gut, "alias": "ZDF HD"}])); self.assertIn("„alias“", pruefe([{**gut, "alias": None}])); self.assertIn("„alias“", pruefe([{**gut, "alias": [5]}])); self.assertEqual(pruefe([{**gut, "alias": ["ZDF HD"], "titel": None}]), "")
            for k in ("titel", "hinweis", "logo"): self.assertIn(f"„{k}“", pruefe([{**gut, k: 5}]))
            self.assertIn("A-de fast gleich wie A.de", pruefe([gut, {**gut, "id": "A-de", "name": "B"}])); self.assertEqual(pruefe([gut, {**gut, "id": "A+.de", "name": "A+"}]), "")
            for q in ("freeepg", {}, None, [["freeepg", "ZDF.de", "1"]]): self.assertIn("Quelle", pruefe([{**gut, "quellen": q}]), q)
            self.assertEqual(pruefe([{**gut, "quellen": [["freeepg", "ZDF.de", 1.5]]}]), "")
            self.assertGreater(t.eigene_liste(), 0)
        finally: os.remove(pfad)
        t.pruefe_liste(); self.assertEqual(t.eigene_liste(), 0)
        with open(os.path.join(t.WURZEL, "werkzeug", "bauen.py"), encoding="utf-8") as f: kopf = f.read().split("QUELLEN = {")[1].split("}")[0]
        for q in t.QUELLEN: self.assertIn(f'"{q}":', kopf)
        self.assertEqual(kopf.count('": '), len(t.QUELLEN), kopf)
    def test_mitstarten(self):
        if os.name == "nt" and not os.environ.get("CI"): self.skipTest("fasst die Registrierung nicht an")
        alt = {k: os.environ.get(k) for k in ("HOME", "XDG_CONFIG_HOME")}
        os.environ["HOME"] = os.path.join(ORDNER, "heim"); os.environ.pop("XDG_CONFIG_HOME", None)
        try:
            self.assertIs(t.autostart_ist_an(), False); t.autostart(True); self.assertIs(t.autostart_ist_an(), True)
            if os.name != "nt":
                with open(t.autostart_datei(), encoding="utf-8") as f: self.assertIn("--dienst", f.read())
            t.autostart(False); t.autostart(False); self.assertIs(t.autostart_ist_an(), False)
        finally:
            for k, v in alt.items(): os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
    def test_uhr_ging_vor(self):
        spaet = int(time.time()) + 86400; stand(spaet)
        def bau(befehl, **k): stand(int(os.path.basename(befehl[-1]))); return type("P", (), {"wait": lambda s, x=0: 0, "poll": lambda s: 0})()
        self.assertEqual(self.d.plan(), 0)
        alt, t.subprocess.Popen = t.subprocess.Popen, bau
        try: self.d.einmal()
        finally: t.subprocess.Popen = alt
        self.assertEqual(self.d.fehler, ""); self.assertNotIn(str(spaet), os.listdir(os.path.join(ORDNER, "stand"))); self.assertGreater(self.d.plan(), time.time()); self.assertEqual(t.Dienst().liste, 0)
    def test_langsamer_fernseher(self):
        import socket
        alt, t.Seite.timeout = t.Seite.timeout, 1
        try:
            with socket.create_connection(("127.0.0.1", self.s.server_port)) as c:
                c.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536); c.sendall(b"GET /logos/gross.png HTTP/1.0\r\nHost: x\r\n\r\n"); da = 0
                while x := c.recv(131072): da += len(x); time.sleep(.04)
            self.assertGreater(da, 8_000_000)
        finally: t.Seite.timeout = alt
    def test_fremdes_programm(self):
        import socket
        with socket.create_server(("127.0.0.1", 0)) as s:
            s.settimeout(1)
            def rede():
                while True:
                    try: c, _a = s.accept(); c.sendall(b"220 Hallo, ich bin etwas anderes\r\n"); c.close()
                    except socket.timeout: return
                    except OSError: pass
            faden = threading.Thread(target=rede, daemon=True); faden.start()
            p = s.getsockname()[1]; self.assertIsNone(t.frage(p)); self.assertTrue(t.besetzt(p))
            faden.join(10)                                               # Linux hält den Anschluss offen, solange noch jemand darauf wartet
        self.assertFalse(t.besetzt(p))
    def test_anschluss_belegt(self):
        s = t.oeffne_server(); self.assertIsNone(s)                      # läuft schon: kein zweites Mal starten
        t.merke(port=1234); self.assertEqual(t.einstellungen()["port"], 1234)
        with open(os.path.join(ORDNER, "einstellungen.json"), "w") as f: f.write("kaputt")
        self.assertEqual(t.einstellungen(), {})

if __name__ == "__main__": unittest.main()
