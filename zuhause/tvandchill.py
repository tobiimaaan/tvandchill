#!/usr/bin/env python3
"""TV&Chill für zu Hause: die TV-Zeitung läuft auf dem eigenen Computer, Raspberry Pi oder Homeserver.

Ohne Zusatz:   startet TV&Chill im Hintergrund und öffnet die Übersicht im Browser
  --dienst     läuft im Vordergrund (für Docker, systemd und den Autostart)
  --beenden    beendet das laufende TV&Chill
  --lage       zeigt die Adresse für den Fernseher und wann zuletzt erneuert wurde

Etwa alle vier Stunden wird das Programm neu geholt. Im Heimnetz liegt es dann unter
http://<dieser-computer>:8787/epg.xml.gz

Eigene Senderliste: eine Datei sender.json in den Daten-Ordner legen, eigene Bilder dort in logos/.
Braucht nur Python ab 3.9, keine Zusatz-Pakete.
"""
from __future__ import annotations
import argparse, gzip, http.client, http.server, ipaddress, json, os, random, re, shutil, signal, socket, subprocess, sys, threading, time, urllib.request, webbrowser, zlib
from datetime import datetime
from email.utils import formatdate
from urllib.parse import unquote, urlsplit

VERSION = "1.3"
FERTIG = bool(getattr(sys, "frozen", False))                       # als fertige App gepackt?
WURZEL = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLATZ = "http://tvandchill.invalid/"                               # steht in den gebauten Dateien, beim Ausliefern kommt die echte Adresse hinein
PORT = 8787
DOCKER = os.environ.get("TVCHILL_DOCKER") == "1"
NUR_HIER = os.environ.get("TVCHILL_NUR_HIER") == "1"               # nur dieser Computer darf zugreifen (für Tests)
TYPEN = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".json": "application/json; charset=utf-8",
         ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".webp": "image/webp", ".txt": "text/plain; charset=utf-8", ".xml": "application/xml; charset=utf-8", ".gz": "application/gzip"}


# ---------------------------------------------------------------- Daten-Ordner und Einstellungen

def daten_ordner() -> str:
    if x := os.environ.get("TVCHILL_DATEN"): return os.path.abspath(x)
    zuhause = os.path.expanduser("~")
    if sys.platform == "darwin": return os.path.join(zuhause, "Library", "Application Support", "TVandChill")
    if os.name == "nt": return os.path.join(os.environ.get("LOCALAPPDATA") or os.path.join(zuhause, "AppData", "Local"), "TVandChill")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.join(zuhause, ".local", "share"), "tvandchill")

DATEN = daten_ordner()

def einstellungen() -> dict:
    try:
        with open(os.path.join(DATEN, "einstellungen.json"), encoding="utf-8") as f: x = json.load(f)
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError): return {}

def merke(**neu):
    x = {**einstellungen(), **neu}
    ziel = os.path.join(DATEN, "einstellungen.json")
    with open(ziel + ".neu", "w", encoding="utf-8") as f: json.dump(x, f, ensure_ascii=False, indent=1)
    os.replace(ziel + ".neu", ziel)

def port() -> int:
    for x in (os.environ.get("TVCHILL_PORT"), einstellungen().get("port")):
        if str(x or "").isdigit() and 0 < int(x) < 65536: return int(x)
    return PORT

def notiz(text: str):
    """Eine Zeile ins Protokoll. Bei 1 MB fängt es von vorn an."""
    zeile = f"{datetime.now():%d.%m.%Y %H:%M:%S}  {text}"
    if sys.stdout:
        try: print(zeile, flush=True)
        except (OSError, ValueError): pass
    try:
        pfad = os.path.join(DATEN, "protokoll.txt")
        if os.path.exists(pfad) and os.path.getsize(pfad) > 1_000_000: os.replace(pfad, os.path.join(DATEN, "protokoll-alt.txt"))
        with open(pfad, "a", encoding="utf-8") as f: f.write(zeile + "\n")
    except OSError: pass


# ---------------------------------------------------------------- Adresse im Heimnetz

_ip = ("", 0.0)
def heim_ip() -> str:
    """Die Adresse dieses Computers im Heimnetz, höchstens alle 30 Sekunden neu gesucht. Es wird dabei nichts verschickt."""
    global _ip
    if time.monotonic() > _ip[1]: _ip = (suche_ip(), time.monotonic() + 30)
    return _ip[0]

def suche_ip() -> str:
    funde = []
    for ziel in ("192.168.178.1", "192.168.1.1", "10.0.0.1", "172.16.0.1", "1.1.1.1"):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect((ziel, 9)); funde.append(s.getsockname()[0])
        except OSError: pass
    if not any(ip.startswith("192.168.") for ip in funde):          # zum Beispiel, wenn ein VPN dazwischen hängt
        try: funde += [x[4][0] for x in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)]
        except OSError: pass
    netze = [ipaddress.ip_network(n) for n in ("192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12")]
    for n in netze:
        for ip in funde:
            if ipaddress.ip_address(ip) in n: return ip
    return ""

def ist_hier(name: str) -> bool:
    return name in ("localhost", "127.0.0.1", "[::1]", "::1")

def basis_fuer(host: str) -> str:
    """Unter welcher Adresse hat jemand gefragt? Genau die kommt auch in die Datei, dann stimmen die Logo-Adressen immer."""
    if x := os.environ.get("TVCHILL_ADRESSE"): return x.rstrip("/") + "/"
    return f"http://{host}/" if re.fullmatch(r"[A-Za-z0-9._-]{1,200}(:\d{1,5})?|\[[0-9a-fA-F:.]{2,60}\](:\d{1,5})?", host or "") else f"http://localhost:{port()}/"

def adresse_zum_zeigen(host: str) -> str:
    """Diese Adresse trägt man am Fernseher ein. Leer, wenn wir sie nicht kennen können."""
    basis = basis_fuer(host)
    name = urlsplit(basis).hostname or ""
    if os.environ.get("TVCHILL_ADRESSE"): return basis
    if not ist_hier(name) and re.fullmatch(r"[\d.]+|.*:.*", name): return basis      # eine Zahlen-Adresse, die offensichtlich funktioniert
    if not DOCKER and (ip := heim_ip()): return f"http://{ip}:{port()}/"            # im Container sähe man nur die Adresse des Containers
    return "" if ist_hier(name) else basis

def vertraut(host: str) -> bool:
    """Schutz vor fremden Webseiten, die sich als dieser Computer ausgeben: Knöpfe gehen nur über Heimnetz-Namen."""
    name = (urlsplit("//" + (host or "")).hostname or "").lower()
    try: ipaddress.ip_address(name); return True
    except ValueError: pass
    eigen = urlsplit(os.environ.get("TVCHILL_ADRESSE", "")).hostname
    return bool(name) and (name == eigen or "." not in name or name.endswith((".local", ".fritz.box", ".lan", ".home", ".home.arpa", ".internal", ".localhost")))


# ---------------------------------------------------------------- Programm bauen

def staende() -> list[str]:
    """Alle fertigen Stände, der neueste zuerst. Jeder Bau bekommt seinen eigenen Ordner, so ist nie etwas halb fertig zu sehen."""
    ordner = os.path.join(DATEN, "stand")
    try: namen = [n for n in os.listdir(ordner) if n.isdigit()]
    except OSError: return []
    return [p for n in sorted(namen, key=int, reverse=True) if os.path.exists(os.path.join(p := os.path.join(ordner, n), "fertig"))]

def eigene_liste() -> float:
    """Wann die eigene Senderliste zuletzt geändert wurde. 0, wenn es keine gibt."""
    try: return os.path.getmtime(os.path.join(DATEN, "sender.json"))
    except OSError: return 0

QUELLEN = ("freeepg", "iptvepg", "epgshareDE", "epgshareAT", "epgshareCH", "pluto", "samsung", "iptvAT", "iptvCH", "iptvUK", "epgshareUK", "epgshareIE", "epgshareUS", "epgshareCA", "plexUS", "samsungUS")

def bauwerkzeug():
    """werkzeug/bauen.py, wird erst geladen, wenn es gebraucht wird"""
    ordner = os.path.join(WURZEL, "werkzeug")
    if ordner not in sys.path: sys.path.insert(0, ordner)
    import bauen
    return bauen

def pruefe_liste():
    """Schreibfehler in der eigenen Senderliste so melden, dass man sie findet."""
    if not eigene_liste(): return
    wo = "In deiner eigenen sender.json"
    try:
        with open(os.path.join(DATEN, "sender.json"), encoding="utf-8-sig") as f: x = json.load(f)
    except json.JSONDecodeError as e: raise RuntimeError(f"{wo} ist ein Schreibfehler in Zeile {e.lineno} oder kurz davor. Oft ist es ein Komma zu viel oder zu wenig.") from None
    except (OSError, UnicodeDecodeError): raise RuntimeError("Deine eigene sender.json ist nicht lesbar. Speicher sie als normalen Text (UTF-8) und prüf, ob jeder sie lesen darf.") from None
    dateiname, dateien = bauwerkzeug().dateiname, {}
    liste = x.get("sender") if isinstance(x, dict) else None
    if not isinstance(liste, list) or not liste: raise RuntimeError(f"{wo} fehlt die Liste „sender“.")
    ids = set()
    for n, s in enumerate(liste, 1):
        name = s.get("name") or s.get("id") if isinstance(s, dict) else None
        wer = f"{wo} beim {n}. Sender" + (f" ({name})" if name else "")
        for k in ("id", "name", "gruppe", "art"):
            if not isinstance(s, dict) or not isinstance(s.get(k), str) or not s[k]: raise RuntimeError(f"{wer} fehlt die Angabe „{k}“.")
        if s["art"] not in ("programm", "haupt", "event", "dauer", "keins", "film"): raise RuntimeError(f"{wer} steht bei „art“ ein unbekanntes Wort: {s['art']}.")
        if not isinstance(s.get("kennung", ""), str): raise RuntimeError(f"{wer} stimmt die Angabe „kennung“ nicht. Richtig ist zum Beispiel \"kennung\": \"zdf.de\".")
        for k in {s["id"].lower(), (s.get("kennung") or s["id"]).lower()}:
            if k in ids: raise RuntimeError(f"{wer} kommt die Kennung {k} zum zweiten Mal vor. Groß oder klein geschrieben macht keinen Unterschied.")
            ids.add(k)
        if (d := dateien.setdefault(dateiname(s["id"]), s["id"])) != s["id"]: raise RuntimeError(f"{wer} ist die „id“ {s['id']} fast gleich wie {d}. Punkte, Striche und Leerzeichen machen keinen Unterschied. Nimm für einen der beiden eine andere.")
        if not isinstance(s.get("alias", []), list) or not all(isinstance(y, str) for y in s.get("alias", [])): raise RuntimeError(f"{wer} stimmt die Angabe „alias“ nicht. Die Namen gehören in eckige Klammern, zum Beispiel \"alias\": [\"ZDF HD\"].")
        for k in ("titel", "hinweis", "logo"):
            if not isinstance(s.get(k) or "", str): raise RuntimeError(f"{wer} gehört die Angabe „{k}“ in Anführungszeichen.")
        for q in [q for k in ("quellen", "infos") for q in (s.get(k, []) if isinstance(s.get(k, []), list) else [None])]:
            if not isinstance(q, list) or len(q) not in (2, 3) or not all(isinstance(y, str) for y in q[:2]) or len(q) == 3 and not isinstance(q[2], (int, float)): raise RuntimeError(f"{wer} stimmt eine Quelle nicht. Richtig ist zum Beispiel [\"freeepg\", \"ZDF.de\"].")
            if q[0] not in QUELLEN: raise RuntimeError(f"{wer} steht eine unbekannte Quelle: {q[0]}. Es gibt {', '.join(QUELLEN)}.")

def baue(ziel: str) -> int:
    """Läuft als eigener Prozess: danach ist der Speicher wieder frei, und ein Fehler reißt den Rest nicht mit."""
    if sys.stdout is None or sys.stderr is None:
        sys.stdout = sys.stderr = open(os.path.join(DATEN, "letzter-bau.txt"), "w", encoding="utf-8")
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"): s.reconfigure(encoding="utf-8", errors="replace")
    try:                                                           # fertige Apps bringen ihre Zertifikate mit
        import certifi
        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except ImportError: pass
    bauen = bauwerkzeug()
    eigene, alte = os.path.join(DATEN, "sender.json"), staende()
    arg = ["--projekt", WURZEL, "--ausgabe", ziel, "--zwischen", os.path.join(DATEN, "zwischen"), "--adresse", PLATZ, "--nur-daten",
           "--letzter", os.path.join(alte[0], "epg.xml.gz") if alte else os.path.join(DATEN, "gibt-es-noch-nicht")]
    if os.path.exists(eigene): arg += ["--sender", eigene, "--mindest", "0.01"]      # bei einer kurzen Liste darf ein einzelner Sender ohne Programm nicht alles aufhalten
    try: ergebnis = bauen.bauen(bauen.argumente().parse_args(arg))
    finally: shutil.rmtree(os.path.join(DATEN, "zwischen"), ignore_errors=True)      # die geladenen Quellen braucht danach keiner mehr
    if ergebnis == 0:
        with open(os.path.join(ziel, "stand.json"), encoding="utf-8") as f: q = json.load(f)["quellen"]
        with open(eigene if os.path.exists(eigene) else os.path.join(WURZEL, "sender.json"), encoding="utf-8-sig") as f: braucht = any(s.get("quellen") or s.get("infos") for s in json.load(f)["sender"])
        if braucht and not any(x["ok"] for x in q): return 2       # keine einzige Quelle erreicht: bald nochmal versuchen, nicht erst in vier Stunden
        teile_schreiben(ziel)
        open(os.path.join(ziel, "fertig"), "w").close()
    return ergebnis

def teile_schreiben(ordner: str):
    """Nur am Anfang der Datei stehen eigene Adressen (die Logos). Der große Rest wird einmal fertig gepackt."""
    with open(os.path.join(ordner, "epg.xml"), "rb") as f: alles = f.read()
    i = alles.find(b"<programme ")
    i = len(alles) if i < 0 else i
    if PLATZ.encode() in alles[i:]: raise ValueError("Eigene Adresse im Programmteil")
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    with open(os.path.join(ordner, "kopf.xml"), "wb") as f: f.write(alles[:i])
    with open(os.path.join(ordner, "rest.xml"), "wb") as f: f.write(alles[i:])
    with open(os.path.join(ordner, "rest.deflate"), "wb") as f: f.write(c.compress(alles[i:]) + c.flush())
    os.remove(os.path.join(ordner, "epg.xml"))

def lies(pfad: str) -> bytes:
    with open(pfad, "rb") as f: return f.read()

def packe(ordner: str, basis: str) -> bytes:
    """epg.xml.gz mit der richtigen Adresse: Kopf frisch packen, fertigen Rest anhängen. Das dauert nur einen Augenblick."""
    kopf, rest = lies(os.path.join(ordner, "kopf.xml")).replace(PLATZ.encode(), basis.encode()), lies(os.path.join(ordner, "rest.xml"))
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    vorn = c.compress(kopf) + c.flush(zlib.Z_FULL_FLUSH)
    summe, laenge = zlib.crc32(rest, zlib.crc32(kopf)), (len(kopf) + len(rest)) & 0xffffffff
    return b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff" + vorn + lies(os.path.join(ordner, "rest.deflate")) + summe.to_bytes(4, "little") + laenge.to_bytes(4, "little")


class Dienst:
    """Holt das Programm alle paar Stunden und merkt sich, wie es gelaufen ist."""
    def __init__(self):
        self.laeuft, self.fehler, self.versuche = False, "", 0
        self.sofort, self.ende = threading.Event(), threading.Event()
        self.naechstes = self.plan()
        self.liste = self.gebaute_liste()                          # hat sich die eigene Liste seit dem letzten Stand geändert, gleich neu bauen
        self.fertig: dict = {}                                     # gepackte Dateien je Adresse
        self.schloss, self.prozess = threading.Lock(), None

    def gebaute_liste(self) -> float:
        try: return float(lies(os.path.join(staende()[0], "fertig")) or 0)
        except (OSError, ValueError, IndexError): return 0

    def plan(self) -> float:
        """Etwa alle vier Stunden, bei jedem zu einer anderen Minute: Manche Quellen reichen nur fünf Stunden weit.
        War der Computer da aus, dann gleich nach dem Einschalten."""
        s = staende()
        if not s: return 0
        letzter = int(os.path.basename(s[0]))
        if letzter > time.time() + 3600: return 0                   # die Uhr ging falsch
        return letzter + random.randrange(210, 240) * 60

    def schleife(self):
        while not self.ende.is_set():
            try:
                if self.naechstes > time.time() + 6 * 3600: self.naechstes = self.plan()      # die Uhr wurde zurückgestellt
                if self.sofort.is_set() or time.time() >= self.naechstes or eigene_liste() != self.liste:
                    self.sofort.clear(); self.einmal()
            except Exception as e: notiz(f"Fehler: {e}")           # die Schleife darf nie stehen bleiben
            self.sofort.wait(20)

    def einmal(self):
        self.laeuft, self.fehler, self.liste = True, "", eigene_liste()
        nummer = int(time.time())
        ziel = os.path.join(DATEN, "stand", str(nummer))
        try:
            notiz("Programm wird geholt")
            os.makedirs(os.path.join(DATEN, "stand"), exist_ok=True)
            if shutil.disk_usage(DATEN).free < 500 * 1024 * 1024: raise RuntimeError("Auf dem Computer ist fast kein Platz mehr frei. TV&Chill braucht etwa 500 Megabyte.")
            pruefe_liste()
            befehl = [sys.executable] + ([] if FERTIG else [os.path.abspath(__file__)]) + ["--bauen", ziel]
            mehr = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}
            with open(os.path.join(DATEN, "letzter-bau.txt"), "w", encoding="utf-8") as f:
                self.prozess = subprocess.Popen(befehl, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING": "utf-8"}, **mehr)
                try: ergebnis = self.prozess.wait(45 * 60)
                except subprocess.TimeoutExpired: self.prozess.kill(); self.prozess.wait(); raise RuntimeError("Das Holen hat zu lange gedauert.") from None
            if self.ende.is_set(): return
            if ergebnis == 2: raise RuntimeError("Es kam zu wenig Programm an. Meist ist dann das Internet weg, oder die Quellen machen gerade Pause." + (" Ist dein Internet in Ordnung, dann stimmen die Kennungen in deiner eigenen sender.json nicht." if self.liste else ""))
            if ergebnis: raise RuntimeError("Beim Bauen ging etwas schief. Einzelheiten stehen in der Datei letzter-bau.txt im Daten-Ordner.")
            for p in staende():                                    # gebaut, als die Uhr vorging: gälte sonst für immer als der neueste
                if int(os.path.basename(p)) > nummer: shutil.rmtree(p, ignore_errors=True)
            with open(os.path.join(ziel, "fertig"), "w") as f: f.write(repr(self.liste))
            self.fehler, self.versuche, self.fertig, self.naechstes = "", 0, {}, self.plan()
            notiz("Fertig. Das Programm ist frisch.")
        except Exception as e:
            self.versuche += 1
            self.fehler = str(e) if isinstance(e, RuntimeError) else "TV&Chill darf nicht in seinen Daten-Ordner schreiben." + (" Gib den Ordner auf dem Server frei: sudo chown -R 1000:1000 <dein Ordner>" if DOCKER else f" Es geht um diesen Ordner: {DATEN}") if isinstance(e, PermissionError) else f"Beim Holen ging etwas schief: {e}"
            self.naechstes = time.time() + min(10 * 60 * 2 ** (self.versuche - 1), 4 * 3600)      # 10, 20, 40 Minuten … höchstens 4 Stunden
            notiz(self.fehler)
            shutil.rmtree(ziel, ignore_errors=True)
        finally:
            self.prozess, self.laeuft = None, False
            self.aufraeumen()

    def aufraeumen(self):
        """Nur eigene, alte Stände löschen. Den vorletzten lassen wir liegen, falls ihn gerade noch jemand lädt."""
        behalten = {os.path.basename(p) for p in staende()[:2]}
        ordner = os.path.join(DATEN, "stand")
        for n in os.listdir(ordner) if os.path.isdir(ordner) else []:
            if n.isdigit() and n not in behalten: shutil.rmtree(os.path.join(ordner, n), ignore_errors=True)

    def schluss(self):
        self.ende.set(); self.sofort.set()
        if (p := self.prozess) and p.poll() is None: p.terminate()

    def gepackt(self, ordner: str, basis: str) -> bytes:
        with self.schloss:
            k = (ordner, basis)
            if k not in self.fertig:
                if len(self.fertig) >= 3: self.fertig.clear()
                self.fertig[k] = packe(ordner, basis)
            return self.fertig[k]


# ---------------------------------------------------------------- Kleiner Webserver

class Seite(http.server.BaseHTTPRequestHandler):
    server_version, sys_version, protocol_version, timeout = "TVandChill", "", "HTTP/1.1", 60
    dienst: Dienst = None

    def log_message(self, *a): pass

    def parse_request(self) -> bool:
        """Schickt eine Anfrage einen Text mit, ist danach die Verbindung zu Ende. Sonst könnte eine fremde Webseite hinten
        an ihren Text einen zweiten Befehl hängen, und der sähe aus wie von unserer eigenen Seite."""
        gut = super().parse_request()
        if gut and (self.command not in ("GET", "HEAD") or self.headers.get("Content-Length", "0") != "0" or self.headers.get("Transfer-Encoding")): self.close_connection = True
        return gut

    def hier(self) -> bool:
        """Sitzt jemand direkt an diesem Computer? Hinter einem Reverse Proxy sähe jeder Besucher so aus, darum zählt auch der Name in der Adresszeile."""
        name = urlsplit("//" + self.headers.get("Host", "")).hostname or ""
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1") and ist_hier(name) and not DOCKER and not os.environ.get("TVCHILL_ADRESSE")

    def antwort(self, code: int, inhalt: bytes, typ: str, kopf: dict | None = None):
        self.send_response(code)
        for k, v in {"Content-Type": typ, "Content-Length": str(len(inhalt)), "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Cache-Control": "no-cache", **({"Connection": "close"} if self.close_connection else {}), **(kopf or {})}.items(): self.send_header(k, v)
        self.end_headers()
        if self.command == "HEAD": return
        for i in range(0, len(inhalt), 1 << 16): self.wfile.write(inhalt[i:i + (1 << 16)])      # so gilt die Zeitgrenze je Stück, auch langsame Fernseher bekommen alles

    def als_json(self, daten: dict, code: int = 200):
        self.antwort(code, json.dumps(daten, ensure_ascii=False).encode(), TYPEN[".json"])

    def lage(self) -> dict:
        d, s, host = self.dienst, staende(), self.headers.get("Host", "")
        return {"lokal": 1, "version": VERSION, "adresse": adresse_zum_zeigen(host), "docker": DOCKER, "laeuft": d.laeuft, "fehler": d.fehler, "stand": int(os.path.basename(s[0])) if s else 0,
                "naechstes": int(d.naechstes), "hier": self.hier(), "autostart": autostart_ist_an() if self.hier() else None, "ordner": DATEN if self.hier() else ""}

    def do_HEAD(self): self.do_GET()

    def do_GET(self):
        try:
            pfad = unquote(urlsplit(self.path).path).lstrip("/") or "index.html"
            if pfad == "lokal.json": return self.als_json(self.lage())
            self.datei(pfad)
        except (BrokenPipeError, ConnectionResetError): self.close_connection = True
        except socket.timeout: self.close_connection = True; notiz(f"Ein Gerät hat beim Laden aufgehört: {self.client_address[0]}")
        except OSError as e: notiz(f"Datei nicht lesbar: {e}"); self.antwort(500, "Gerade nicht lesbar. Bitte gleich nochmal versuchen.".encode(), TYPEN[".txt"])

    def datei(self, pfad: str):
        teile = pfad.split("/")
        if any(not t or t.startswith(".") or "\\" in t or ":" in t or "\0" in t for t in teile) or os.path.splitext(pfad)[1] not in TYPEN: return self.fehlt()
        s = staende()
        orte = []
        if teile[0] == "logos": orte = [os.path.join(DATEN, *teile), os.path.join(WURZEL, *teile)]
        elif s and (teile[0] == "daten" or pfad in ("epg.xml", "epg.xml.gz", "stand.json", "logos.txt")): orte = [os.path.join(s[0], *(["kopf.xml"] if pfad == "epg.xml" else teile))]
        elif len(teile) == 1 and pfad not in ("epg.xml", "epg.xml.gz", "stand.json", "logos.txt"): orte = [os.path.join(WURZEL, "seite", pfad)]
        ort = next((o for o in orte if os.path.isfile(o)), None)
        if not ort: return self.fehlt()
        endung = os.path.splitext(pfad)[1]
        stand = int(os.path.getmtime(ort))
        kopf = {"Last-Modified": formatdate(stand, usegmt=True)}
        if endung in (".png", ".svg", ".jpg", ".webp"): kopf["Cache-Control"] = "public, max-age=86400"
        if self.headers.get("If-Modified-Since") == kopf["Last-Modified"] and endung != ".html":
            self.send_response(304); self.send_header("Content-Length", "0"); self.end_headers(); return
        basis = basis_fuer(self.headers.get("Host", ""))
        if pfad == "epg.xml.gz": inhalt = self.dienst.gepackt(s[0], basis)
        elif pfad == "epg.xml": inhalt = lies(os.path.join(s[0], "kopf.xml")).replace(PLATZ.encode(), basis.encode()) + lies(os.path.join(s[0], "rest.xml"))
        else:
            inhalt = lies(ort)
            if endung in (".html", ".txt") or pfad == "stand.json": inhalt = inhalt.replace(PLATZ.encode(), basis.encode()).replace(b"__ADRESSE__", basis.encode()).replace(b"__LOKAL__", b"1")
        self.antwort(200, inhalt, TYPEN[endung], kopf)

    def fehlt(self):
        warten = self.path.split("?")[0].endswith((".gz", ".xml", "stand.json")) and not staende()
        self.antwort(503 if warten else 404, ("Das Programm wird gerade zum ersten Mal geholt. Bitte in ein paar Minuten nochmal versuchen." if warten else "Das gibt es hier nicht.").encode(), TYPEN[".txt"], {"Retry-After": "120"} if warten else None)

    def do_POST(self):
        try:
            laenge = self.headers.get("Content-Length", "0")
            self.rfile.read(min(int(laenge) if laenge.isdigit() else 0, 4096))
            # Die eigene Kopfzeile kann eine fremde Webseite nicht mitschicken
            if self.headers.get("X-TVChill") != "1" or not vertraut(self.headers.get("Host", "")): return self.als_json({"fehler": "Das geht nur über die Seite von TV&Chill."}, 403)
            befehl = urlsplit(self.path).path
            if befehl == "/lokal/erneuern":
                if not self.dienst.laeuft: self.dienst.sofort.set()
                return self.als_json({"gut": 1})
            if not self.hier(): return self.als_json({"fehler": "Das geht nur direkt an dem Computer, auf dem TV&Chill läuft."}, 403)
            if befehl in ("/lokal/autostart-an", "/lokal/autostart-aus"):
                autostart(befehl.endswith("-an")); return self.als_json({"gut": 1, "autostart": autostart_ist_an()})
            if befehl == "/lokal/beenden":
                self.als_json({"gut": 1}); threading.Thread(target=self.server.shutdown, daemon=True).start(); return
            self.als_json({"fehler": "Das kenne ich nicht."}, 404)
        except (BrokenPipeError, ConnectionResetError, socket.timeout): self.close_connection = True
        except Exception as e: notiz(f"Knopf ging nicht: {e}"); self.als_json({"fehler": str(e)}, 500)


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"                          # unter Windows könnten sonst zwei Programme denselben Anschluss nehmen
    def handle_error(self, request, client_address):
        e = sys.exc_info()[1]
        if not isinstance(e, (ConnectionError, socket.timeout)): notiz(f"Fehler bei einer Anfrage: {e}")


# ---------------------------------------------------------------- Beim Einschalten starten

def startbefehl() -> list[str]:
    return [sys.executable] + ([] if FERTIG else [os.path.abspath(__file__)]) + ["--dienst"]

def autostart_datei() -> str:
    if sys.platform == "darwin": return os.path.expanduser("~/Library/LaunchAgents/de.tvandchill.zuhause.plist")
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "autostart", "tvandchill.desktop")

RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"

def autostart_ist_an() -> bool | None:
    if DOCKER or os.environ.get("TVCHILL_SYSTEMD") == "1": return None      # darum kümmert sich dann Docker oder das Linux-System
    if os.name == "nt":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k: winreg.QueryValueEx(k, "TVandChill")
            return True
        except OSError: return False
    return os.path.exists(autostart_datei())

def autostart(an: bool):
    if "/AppTranslocation/" in sys.executable: raise RuntimeError("Zieh TV&Chill zuerst in den Ordner „Programme“ und starte es von dort. Dann klappt es.")
    befehl = startbefehl()
    if os.name == "nt":
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            if an: winreg.SetValueEx(k, "TVandChill", 0, winreg.REG_SZ, subprocess.list2cmdline(befehl))
            else:
                try: winreg.DeleteValue(k, "TVandChill")
                except FileNotFoundError: pass
        return
    datei = autostart_datei()
    if not an:
        if os.path.exists(datei): os.remove(datei)
        return
    os.makedirs(os.path.dirname(datei), exist_ok=True)
    umgebung = {k: v for k in ("TVCHILL_DATEN", "TVCHILL_ADRESSE") if (v := os.environ.get(k))}      # der Anschluss steht schon in den Einstellungen
    if sys.platform == "darwin":
        import plistlib
        with open(datei, "wb") as f: plistlib.dump({"Label": "de.tvandchill.zuhause", "ProgramArguments": befehl, "RunAtLoad": True, "ProcessType": "Background", **({"EnvironmentVariables": umgebung} if umgebung else {})}, f)
    else:
        teile = " ".join('"' + re.sub(r'(["\\$`])', r"\\\1", x).replace("%", "%%") + '"' for x in (["env"] + [f"{k}={v}" for k, v in umgebung.items()] if umgebung else []) + befehl)
        with open(datei, "w", encoding="utf-8") as f: f.write(f"[Desktop Entry]\nType=Application\nName=TV&Chill\nExec={teile}\nTerminal=false\nX-GNOME-Autostart-enabled=true\n")


# ---------------------------------------------------------------- Starten und beenden

def frage(p: int, pfad: str = "lokal.json", befehl: bool = False) -> dict | None:
    """Fragt das laufende TV&Chill auf diesem Computer. None, wenn dort keins läuft."""
    try:
        r = urllib.request.Request(f"http://127.0.0.1:{p}/{pfad}", method="POST" if befehl else "GET", headers={"X-TVChill": "1"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=5) as a: x = json.load(a)
        return x if isinstance(x, dict) and (befehl or x.get("lokal")) else None
    except (OSError, ValueError, http.client.HTTPException): return None      # auch, wenn dort etwas ganz anderes antwortet

def besetzt(p: int) -> bool:
    """Antwortet auf diesem Computer schon ein anderes Programm? Manche Systeme ließen uns sonst denselben Anschluss trotzdem nehmen."""
    try:
        with socket.create_connection(("127.0.0.1", p), timeout=1): return True
    except OSError: return False

def oeffne_server() -> Server | None:
    """Nimmt den gemerkten Anschluss. Ist er von einem anderen Programm belegt, den nächsten freien, und merkt ihn sich."""
    wunsch, fest = port(), bool(os.environ.get("TVCHILL_PORT")) or DOCKER
    for p in [wunsch] if fest else [wunsch] + [x for x in range(PORT, PORT + 20) if x != wunsch]:
        if frage(p): return None                                   # läuft schon
        try:
            if besetzt(p): raise OSError("dort läuft ein anderes Programm")
            s = Server(("127.0.0.1" if NUR_HIER else "", p), Seite)
        except OSError as e:
            if frage(p): return None                               # ein zweites TV&Chill war nur einen Moment schneller
            if fest: raise RuntimeError(f"Anschluss {p} ist belegt: {e}") from None
            continue
        if p != wunsch: notiz(f"Anschluss {wunsch} ist belegt. TV&Chill nimmt jetzt {p}. Am Fernseher muss die Adresse angepasst werden.")
        if not DOCKER: merke(port=p)
        return s
    raise RuntimeError("Kein freier Anschluss gefunden.")

def dienst_starten() -> int:
    os.makedirs(DATEN, exist_ok=True)
    server = oeffne_server()
    if not server: notiz("TV&Chill läuft schon."); return 0
    d = Seite.dienst = Dienst()
    if not NUR_HIER and autostart_ist_an():                        # die App liegt vielleicht inzwischen woanders
        try: autostart(True)
        except (OSError, RuntimeError): pass
    halt = lambda *a: threading.Thread(target=server.shutdown, daemon=True).start()
    for n in ("SIGTERM", "SIGINT", "SIGHUP"):
        if hasattr(signal, n): signal.signal(getattr(signal, n), halt)
    threading.Thread(target=d.schleife, daemon=True).start()
    ip = heim_ip()
    notiz(f"TV&Chill {VERSION} läuft. Adresse für den Fernseher: http://{ip or '<Adresse dieses Computers>'}:{server.server_port}/epg.xml.gz" if not DOCKER else f"TV&Chill {VERSION} läuft auf Anschluss {server.server_port}.")
    try: server.serve_forever()
    finally: d.schluss(); server.server_close(); notiz("TV&Chill ist beendet.")
    return 0

def melde(text: str):
    """Fertige Apps haben kein Textfenster, darum hier ein richtiges Hinweisfenster."""
    if os.environ.get("TVCHILL_OHNE_FENSTER") == "1" or not FERTIG: print(text, file=sys.stderr) if sys.stderr else None; return
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, "TV&Chill", 0x40)
    elif sys.platform == "darwin":
        subprocess.run(["osascript", "-e", "on run a", "-e", 'display alert "TV&Chill" message (item 1 of a)', "-e", "end run", text], check=False)

def starten() -> int:
    """Doppelklick: im Hintergrund starten (falls noch nicht geschehen) und die Übersicht öffnen."""
    os.makedirs(DATEN, exist_ok=True)
    x = frage(port())
    if x and x.get("version") != VERSION and x.get("autostart") is not None:      # eine andere Version ablösen, Docker und systemd in Ruhe lassen
        notiz(f"Version {x.get('version')} wird durch {VERSION} ersetzt")
        frage(port(), "lokal/beenden", True)
        for _ in range(40):
            time.sleep(.25)
            if not (x := frage(port())): break
    if not x:
        mehr = {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
        # Der Dienst soll weiterlaufen, wenn dieses Start-Programm sich beendet
        subprocess.Popen(startbefehl(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=DATEN, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"}, **mehr)
        for _ in range(120):
            time.sleep(.25)
            if frage(port()): break
        else:
            melde(f"TV&Chill ist nicht angesprungen. Was los war, steht in dieser Datei:\n{os.path.join(DATEN, 'protokoll.txt')}"); return 1
    adresse = f"http://localhost:{port()}/"
    notiz(f"Übersicht: {adresse}")
    if os.environ.get("TVCHILL_OHNE_FENSTER") != "1": webbrowser.open(adresse)
    return 0

def zeige_lage() -> int:
    x = frage(port())
    if not x: print("TV&Chill läuft gerade nicht."); return 1
    print("Adresse für den Fernseher:", (x["adresse"] or f"http://<Adresse dieses Computers>:{port()}/") + "epg.xml.gz")
    print("Zuletzt erneuert:", f"{datetime.fromtimestamp(x['stand']):%d.%m.%Y um %H:%M Uhr}" if x["stand"] else "noch nie, das erste Mal läuft gerade" if x["laeuft"] else "noch nie")
    if x["fehler"]: print("Letzter Versuch:", x["fehler"])
    return 0

def haupt() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = p.add_mutually_exclusive_group()
    for n in ("dienst", "beenden", "lage"): g.add_argument("--" + n, action="store_true")
    g.add_argument("--bauen", metavar="ORDNER", help=argparse.SUPPRESS)
    g.add_argument("--version", action="version", version=VERSION)
    a, _ = p.parse_known_args()
    try:
        if a.bauen: return baue(a.bauen)
        if a.dienst: return dienst_starten()
        if a.beenden: return 0 if frage(port(), "lokal/beenden", True) else 1
        if a.lage: return zeige_lage()
        return starten()
    except Exception as e:
        if a.bauen:
            import traceback
            traceback.print_exc()                                  # landet in letzter-bau.txt
        notiz(f"Fehler: {e}")
        if not a.dienst and not a.bauen: melde(str(e) if isinstance(e, (OSError, RuntimeError)) else f"TV&Chill konnte nicht starten. Was los war, steht in dieser Datei:\n{os.path.join(DATEN, 'protokoll.txt')}")
        return 1

if __name__ == "__main__":
    sys.exit(haupt())
