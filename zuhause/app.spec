# Baut die fertige App für Mac und Windows: pyinstaller zuhause/app.spec
import os, re, sys
from PyInstaller.utils.hooks import collect_data_files
WURZEL = os.path.dirname(SPECPATH)
VERSION = re.search(r'^VERSION = "(.+)"', open(os.path.join(SPECPATH, "tvandchill.py"), encoding="utf-8").read(), re.M)[1]
def ordner(name):
    o = os.path.join(WURZEL, name)
    return [(os.path.join(o, d), name) for d in sorted(os.listdir(o)) if not d.startswith((".", "Icon"))]
a = Analysis([os.path.join(SPECPATH, "tvandchill.py")], pathex=[os.path.join(WURZEL, "werkzeug")], hiddenimports=["bauen", "einzelheiten", "fakten", "texte", "uebertragung", "certifi", "tzdata"],
             datas=[(os.path.join(WURZEL, "sender.json"), ".")] + ordner("logos") + ordner("seite") + collect_data_files("tzdata"), excludes=["tkinter", "unittest", "pydoc"])
symbol = os.path.join(WURZEL, "App", "AppIcon.icns") if sys.platform == "darwin" else os.path.join(SPECPATH, "symbol.ico")
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="TVandChill", console=False, icon=symbol, upx=False)
alles = COLLECT(exe, a.binaries, a.datas, name="TVandChill", upx=False)
if sys.platform == "darwin":
    BUNDLE(alles, name="TVandChill.app", icon=symbol, bundle_identifier="de.tvandchill.zuhause", version=VERSION,
           info_plist={"CFBundleDisplayName": "TV&Chill", "LSUIElement": True, "NSHighResolutionCapable": True})
