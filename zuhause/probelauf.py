#!/usr/bin/env python3
"""Probelauf vor dem Veröffentlichen: startet das fertige Paket, wartet auf das erste Programm und prüft es.
Aufruf: probelauf.py [Startbefehl …]   (ohne Startbefehl läuft es schon)"""
import gzip, json, os, subprocess, sys, tempfile, time, urllib.request
U = f"http://127.0.0.1:{os.environ.get('TVCHILL_PORT', '8787')}/"
hole = lambda p: urllib.request.urlopen(U + p, timeout=30).read()
if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
if sys.argv[1:]: subprocess.run(sys.argv[1:], check=True, timeout=90)
anfang, x = time.time(), {}
while time.time() - anfang < 480:
    try: x = json.loads(hole("lokal.json"))
    except OSError as e: print("wartet:", e)
    if x.get("stand") or x.get("fehler"): break
    time.sleep(3)
print(f"nach {time.time() - anfang:.0f} s:", {k: v for k, v in x.items() if k not in ("adresse", "ordner")})
if not x.get("stand"): sys.exit("Es kam kein Programm an: " + str(x.get("fehler")))
gz = hole("epg.xml.gz"); xml = gzip.decompress(gz).decode()
assert "tvandchill.invalid" not in xml and U + "logos/" in xml and xml.endswith("</tv>\n"), xml[-80:]
assert b"const LOKAL = '1'" in hole("") and hole("logos/zdf.png")[:4] == b"\x89PNG"
with tempfile.NamedTemporaryFile(suffix=".xml.gz", delete=False) as f: f.write(gz)
sys.exit(subprocess.run([sys.executable, "-B", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "werkzeug", "pruefen.py"), "--datei", f.name]).returncode)
