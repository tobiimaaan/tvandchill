"""Damit keine Sendung ohne Beschreibung bleibt.

eindeutschen: die englischen Sender. Der englische Text kommt weg, Folgentitel und Art werden deutsch, dazu ein eigener kurzer Text.
ergaenzen:    alle anderen Sender. Nur wo gar keine Beschreibung steht, kommt ein eigener Text hin.
hinweis:      Sender ohne Programm. Statt „kein Programm verfügbar“ steht da, was dort läuft.

Es steht nur da, was aus Titel, Gegnern, Sportart, Art, Jahr und Sender sicher hervorgeht. Keine erfundene Handlung, keine Ergebnisse.
In den Tabellen gilt immer die erste Zeile, die passt. Darum steht das Genaue oben und das Allgemeine unten.
"""
from __future__ import annotations
import re
import fakten
import uebertragung as ut
from einzelheiten import ARTEN, kern

ENGLISCH = ("UK", "US", "CA")
def _tabelle(*zeilen): return [(re.compile(z[0], re.I), *z[1:]) for z in zeilen]
def _erste(tabelle, x: str): return next((z[1:] for z in tabelle if z[0].search(x)), None)


# ---------------------------------------------------------------- Englisch wird Deutsch

_DE = set("der die das den dem des und ist ein eine einer eines einem einen mit von vom zu zum zur im auf nicht es er sie hier sich aus bei wird werden gibt läuft sind für auch nur wer wie was um geht über als nach gegen oder".split())
_EN = set("the and of to is are with from for on at by his her their this that it its as who when after which into take takes an up out live watch coverage el la los las de que en y una se con por su un del le les et du".split())

def ist_deutsch(zeile: str) -> bool:
    w = re.findall(r"[a-zäöüß]+", zeile.lower())
    return sum(x in _DE for x in w) > sum(x in _EN for x in w)

_FREMD = set("il gli dei degli delle della dalla dall dell nella nel che una con di alla sono più sintesi the and of with from les une dans est avec pour et du".split())

def fremd(zeile: str) -> bool:
    """Italienisch, Französisch oder Englisch. Aufzählungen und Ortsnamen wie „La Punt / Zuoz“ zählen nicht."""
    w = re.findall(r"[a-zäöüßàèéìòù]+", zeile.lower())
    return (n := sum(x in _FREMD for x in w)) > 0 and n > sum(x in _DE for x in w)

STAATEN = dict(x.split("=") for x in """Australia=Australien|Austria=Österreich|Belgium=Belgien|Brazil=Brasilien|Bulgaria=Bulgarien|Cameroon=Kamerun|Canada=Kanada|Colombia=Kolumbien
Croatia=Kroatien|Cuba=Kuba|Czech Republic=Tschechien|Czechia=Tschechien|Denmark=Dänemark|Egypt=Ägypten|Finland=Finnland|France=Frankreich|Germany=Deutschland|Great Britain=Großbritannien|Greece=Griechenland
Hungary=Ungarn|Iceland=Island|India=Indien|Ireland=Irland|Italy=Italien|Ivory Coast=Elfenbeinküste|Jamaica=Jamaika|Kazakhstan=Kasachstan|Latvia=Lettland|Lithuania=Litauen|Mexico=Mexiko|Morocco=Marokko
Netherlands=Niederlande|New Zealand=Neuseeland|Northern Ireland=Nordirland|Norway=Norwegen|Poland=Polen|Romania=Rumänien|Russia=Russland|Saudi Arabia=Saudi-Arabien|Scotland=Schottland|Serbia=Serbien
Slovakia=Slowakei|Slovenia=Slowenien|South Africa=Südafrika|South Korea=Südkorea|Spain=Spanien|Sweden=Schweden|Switzerland=Schweiz|Tunisia=Tunesien|Turkey=Türkei|Türkiye=Türkei|United States=USA|Zimbabwe=Simbabwe
Bangladesh=Bangladesch|West Indies=Westindien|Philippines=Philippinen|Argentina=Argentinien|Bolivia=Bolivien|Canadá=Kanada""".replace("\n", "|").split("|"))

_TAT = "Rennen|Abfahrt|Riesenslalom|Slalom|Super-G|Finale|Halbfinale|Viertelfinale|Einzel|Doppel|Sprint|Staffel|Kombination|Springen|Verfolgung|Massenstart"
_WORTE = [(re.compile(a), b) for a, b in (
    (r"\bGiant Slalom\b", "Riesenslalom"), (r"\bDownhill\b", "Abfahrt"), (r"\bCombined\b", "Kombination"), (r"\bRelay\b", "Staffel"), (r"\bPursuit\b", "Verfolgung"), (r"\bMass Start\b", "Massenstart"),
    (r"\bQuarter-?[Ff]inals?\b", "Viertelfinale"), (r"\bSemi-?[Ff]inals?\b", "Halbfinale"), (r"\bRound of 16\b", "Achtelfinale"), (r"(?<!ATP )(?<!WTA )(?<!Tour )\bFinals?\b(?! Four)", "Finale"),
    (r"\bSingles\b", "Einzel"), (r"\bDoubles\b", "Doppel"), (r"\b(?:1st|First) Leg\b", "Hinspiel"), (r"\b(?:2nd|Second) Leg\b", "Rückspiel"), (r"\bRace\b(?! (?:to|Week|Day))", "Rennen"),
    (r"\bMen's (" + _TAT + r")\b", r"\1 der Männer"), (r"\b(?:Women|Ladies)'s? (" + _TAT + r")\b", r"\1 der Frauen"), (r"\bMen's\b(?= [A-ZÄÖÜ]|$)", "Männer:"), (r"\bWomen's\b(?= [A-ZÄÖÜ]|$)", "Frauen:"),
    (r"\bRound (\d+)", r"Runde \1"), (r"\bDay (\d+)", r"Tag \1"), (r"\bWeek (\d+)", r"Woche \1"), (r"\bGame (\d+)", r"Spiel \1"), (r"\bPart (\d+)", r"Teil \1"), (r"\bEpisode (\d+)", r"Folge \1"), (r"\bStage (\d+)", r"Etappe \1"),
    (r"\bGroup ([A-L])\b", r"Gruppe \1"), (r"\b(?:Matchday|MD) ?(\d+)", r"Spieltag \1"), (r"\b(\d+)(?:st|nd|rd|th)\b(?= (?:Test|T20|ODI|Rennen|Runde|Match|Round))", r"\1."), (r"\b(\d)(?:st|nd|rd|th) Run\b", r"\1. Lauf"), (r"\bQualification\b", "Qualifikation"), (r"\bSeason Review\b", "Saisonrückblick"),
    (r"\bExtended Highlights\b", "Lange Zusammenfassung"), (r"\bPress Conference\b", "Pressekonferenz"), (r"\bPractice\b", "Training"), (r"\bREPLAY: ", ""))]
_ORT = re.compile(r"stadium|arena|center|centre|\bpark\b|speedway|raceway|garden|bowl|track|\bthe\b", re.I)
_LIGA = re.compile(r"\b(nfl|nba|nhl|mlb|wnba|basketball|hockey|football|baseball|soccer)\b", re.I)
_GEGEN = re.compile(r"\s+vs?\.?\s+|\s+vs\.(?=[A-Z])", re.I)

def _staat(seite: str) -> str:
    """„New Zealand Women: 2. T20I“ wird „Neuseeland Frauen: 2. T20I“. Vereine wie „Ireland Lions“ bleiben, wie sie sind."""
    m = re.fullmatch(r"(.+?)( Women| Men| U-?\d\d)?(\s*(?:[:,(]| -|$).*)?", seite.strip())
    return STAATEN.get(m[1], m[1]) + {" Women": " Frauen", " Men": " Männer"}.get(m[2], m[2] or "") + (m[3] or "") if m else seite

KEINE_GEGNER = re.compile(r"golf films|graveyard carz|30 for 30|\bmnd\b|rob & romesh|\btba\b", re.I)
def _gegen(seiten: list) -> str:
    """„Section Paloise gegen ASM Clermont“"""
    a, b = (re.sub(r"^(Best of|The Best of) |\s\(.*|:? (Part|Teil) \d.*|: .*|\s--?\s.*|\s(19|20)?\d\d/\d\d$|, .*", "", x.strip()) for x in seiten)
    return " gegen ".join(_wort(x) for x in (a, b)) if all(2 < len(x) <= 60 for x in (a, b)) else ""

def _satz(u: str) -> bool:
    """„A look back at the best of …“ ist kein Folgentitel, sondern ein englischer Satz. In Folgentiteln sind die meisten Wörter groß."""
    w = re.findall(r"[^\W\d][\w'’-]*", u)
    return bool(re.match(r"(A look (back )?at|Coverage of|Action from|Relive|All the best|The best (bits|of the)|Highlights (of|from))\b", u)) or len(w) >= 8 and sum(x[0].islower() for x in w) > len(w) / 2

def untertitel(p: dict):
    """„Round 12: Ireland v Wales“ wird „Runde 12: Irland - Wales“. Gleich beim Einlesen, dann erkennt auch die Suche nach Live und Replay, wer gegen wen spielt."""
    f, u = p.get("f"), p.get("u", "")
    if f and ((f[0] or 0) > 1900 or (f[1] or 0) > 2000):      # „Staffel 2026, Folge 80808“ ist keine Folge, sondern eine Nummer im Archiv
        p.pop("f")
    t = re.escape(ut.ohne(p["t"]))
    u = re.sub(rf"^{t}\s+[-–:]\s+|\s+[-–]\s+{t}$|^Including (?=.* vs?\.? )|\s\d\d?\.\d\d?\.?(\s\d+ ?(mins?|hrs?))?$", "", u, flags=re.I)      # „Truck U - Patina“, „… 20.12 60mins“
    if re.fullmatch(rf"{t}\s*#?\d*", u, re.I): u = ""
    if not u or re.search(r"\bTBA\b", u) or not _GEGEN.search(u) and _satz(u):
        p.pop("u", None); return
    if (m := re.fullmatch(r"(.*?: )?([^:]{3,40}) at ([^:]{3,40})", u)) and _LIGA.search(p["t"]) and not _ORT.search(m[3]): u = f"{m[1] or ''}{m[2]} @ {m[3]}"
    if _GEGEN.search(u):
        kopf, trenner, rest = u.rpartition(": ")
        if not _GEGEN.search(rest): kopf, trenner, rest = "", "", u
        rest, klammer = (re.match(r"(.*?)(\s*\(.*)?$", rest).groups()) if "(" in rest else (rest, "")
        seiten = [_staat(x) for x in _GEGEN.split(rest)]
        if len(seiten) == 2 and not KEINE_GEGNER.search(p["t"] + " " + rest): p["gegen"] = _gegen(seiten)
        u = kopf + trenner + " - ".join(seiten) + (klammer or "")
    elif " @ " in u: p["gegen"] = _gegen(u.rpartition(": ")[2].split(" @ ")[:2])
    for a, b in _WORTE: u = a.sub(b, u)
    u = re.sub(r"(^|: )([^:]+)$", lambda m: m[1] + STAATEN.get(m[2], m[2]), u)      # „Folge 9: Brazil“
    p["u"] = re.sub(r"Finale der (Männer|Frauen) (Einzel|Doppel)", r"Finale der \1, \2", re.sub(r":(?=:)|:$", "", u)).strip()

_ART = dict(x.split("=") for x in """sports talk=Sporttalk|sports event=Sport|sport event=Sport|classic sport event=Sport-Klassiker|playoff sports=Sport|multi-sport event=Sport|event=Sport|anthology=Sport|sports=Sport
auto racing=Motorsport|motorsports=Motorsport|motor racing=Motorsport|drag racing=Motorsport|motorcycle racing=Motorradsport|motorcycle=Motorrad|motoring=Auto|horse racing=Pferderennen|equestrian=Reitsport|hockey=Eishockey
ice hockey=Eishockey|field hockey=Hockey|rugby union=Rugby|rugby league=Rugby|rugby=Rugby|food + home + culture=Magazin|laliga/soccer/match=Fußball|skiing=Ski|alpine skiing=Ski alpin|cycling=Radsport|mountain biking=Radsport
action sports=Actionsport|pro wrestling=Wrestling|wrestling=Wrestling|martial arts=Kampfsport|mixed martial arts=Kampfsport|boxing=Boxen|card games=Poker|poker=Poker|bingeworthy=Serie|variety=Show|interview=Gespräch
consumer=Werbung|shopping=Werbung|einkaufen=Werbung|how-to=Ratgeber|surfing=Surfen|watersports=Wassersport|snowboarding=Snowboard|skateboarding=Skateboard|auction=Auktion|pool=Billard|billiards=Billard|exercise=Fitness
crime drama=Krimiserie|boat racing=Motorboot|powerboat racing=Motorboot|boat=Motorboot|outdoors=Natur|rodeo=Rodeo|bull riding=Rodeo|sailing=Segeln|fishing=Angeln|debate=Talk|3x3 basketball=Basketball|chat shows=Talkshow
competition reality=Reality|olympics=Olympia|archery=Bogenschießen|community=Magazin|racquet=Sport|gaming=E-Sport|video games=E-Sport|esports=E-Sport|awards=Preisverleihung|explore=Magazin|newsmagazine=Magazin|dog show=Hunde
cricket=Cricket|golf=Golf|basketball=Basketball|baseball=Baseball|softball=Softball|tennis=Tennis|darts=Darts|triathlon=Triathlon|volleyball=Volleyball|lacrosse=Lacrosse|snooker=Snooker|athletics=Leichtathletik
american football=American Football|australian rules football=Australian Football|animals=Tiere|romantic comedy=Liebeskomödie|bowling=Bowling|gymnastics=Turnen|track/field=Leichtathletik|swimming=Schwimmen|rowing=Rudern""".replace("\n", "|").split("|"))
_SCHON = set(_ART.values()) | set(ARTEN.values()) - {""}

def _arten(k: list, sport: str) -> list:
    aus = []
    for x in k:
        x = _ART.get(x.lower()) or (x if x in _SCHON else "")
        if x == "Fußball" and sport == "American Football": x = sport      # die Quellen aus Amerika meinen mit „Football“ nicht unseren Fußball
        if x and x not in aus: aus.append(x)
    return aus

_NAME = r"(?:[A-Z0-9][\w.'’&ʻ-]*(?: (?:[A-Z0-9][\w.'’&ʻ-]*|of|at|the))*?)"
_VOR = r"(?:(?:the|no\. \d+|visiting|host|defending champion) )*"
_NACH = r"(?: (?:football |basketball )?teams?)?(?: \([\d-]+(?:, [\d-]+)?\))?"
_SPIEL = re.compile(rf"^(?i:{_VOR})({_NAME}){_NACH} (?:(?:will )?(?:takes? on|faces?|visits?|plays? against|plays?|plays? host to|hosts?|meets?|battles?|challenges?|welcomes?|squares? off (?:with|against)|clash(?:es)? with|(?:does|do) battle with|goes? (?:head[- ]to[- ]head|up) (?:with|against)|travels? to (?:face|meet|play)|locks? horns with)|and) "
                    rf"(?i:{_VOR})({_NAME})(?= at | in | on | for | from | during | with | as | to | who | \(|,|\.|$| (?:football |basketball )?teams?\b(?! up)| face| meet| square| clash| do | battle| go )")

def _aus_text(t: str, d: str) -> str:
    """„The Army Black Knights take on the Virginia Tech Hokies in …“: In Amerika steht nur im Text, wer spielt."""
    if not _LIGA.search(t) or not (m := _SPIEL.match(d.split("\n")[0])): return ""
    a, b = m[1], m[2]
    return "" if len(a) < 4 or len(b) < 4 or a.split()[0] in ("From", "Coverage", "Highlights", "League") or _ORT.search(b) or len(a.split()) > 6 or len(b.split()) > 6 else f"{_staat(a)} - {_staat(b)}"


# ---------------------------------------------------------------- Welche Sportart?

SPORTARTEN = _tabelle(
    (r"darts\b|\boche\b", "Dartsport"),
    (r"\bnfl\b|college football|super bowl|\bcfp\b|redzone|united football league|big noon|football (classic|podcast|in 60|insiders|championship|playoff)|(big ten|b1g|sec|acc|michigan) football|gronk|good morning football|\bfnia\b|\bmnf\b|monday night (countdown|postgame|kickoff)|saban\b|the franchise|49 hours|chris simms|dawgs", "American Football"),
    (r"soccer|fußball|fútbol|premier league|\befl\b|la ?liga|bundesliga(?! basketball)|uefa|fifa|\bfa (youth )?cup|golazo|footy|concacaf|conmebol|copa |serie [ab]\b|ligue 1|a-league|\bspfl\b|scottish (premier|football|league)|\bwsl\b|\bnwsl\b|\bmasl\b|primeira|champions league(?! t20)|europa league|carabao|super sunday|liga |futsal", "Fußball"),
    (r"\bw?nba\b|basketball|basketcast|hoops|\bfiba\b|raptors|\bnbl\b|nothing but net|full court|euroleague", "Basketball"),
    (r"\bnhl|hockey|winter classic|stadium series|on the fly|\bpwhl\b|kyper|maple leafs", "Eishockey"),
    (r"\bmlb\b|baseball|world series(?! of)|250 for 250|pennant|jackie robinson|tenth inning", "Baseball"),
    (r"cricket|\bashes\b|big bash|\bt20\b|the hundred|\bodi\b|\bicc\b|\bipl\b|greatest spells|\bw?bbl\b|super over|test match|de villiers", "Cricket"),
    (r"rugby|top 14|\burc\b|super league|state of origin|\bnrl\b|six nations|\bprem\b(?! classics)|lewis moody", "Rugby"),
    (r"\bgolf|\bl?pga\b|ryder cup|solheim|presidents cup|\btgl\b|the open\b|open championship|tee time|masters official|(18th|jack)'s glorious|glorious 18th|\brory|annika|michelle wie|justin rose|fitz 26|the improvers|world of golf|us open,", "Golf"),
    (r"tennis|\batp\b|\bwta\b|wimbl|roland[- ]garros|australian open|laver cup|davis cup|united cup|djokovic|federer|nadal|murray|serena|rublev|rune\b|backhand|us open|indian wells|hall of fame ceremony|strokes of genius|serving sunshine|(madrid|rome|miami) memories", "Tennis"),
    (r"\bwwe\b|\btna\b|pro wrestling|\baew\b|all elite|impact (wrestling|on spike|in 60)|xplosion|1 fall wrestling|wrestling", "Wrestling"),
    (r"boxing|\bboxen\b|mayweather|pacquiao|tyson\b|jake paul|canelo|klitschko|ringside|rockin' fights|24/7|\bmvpw?\b|claressa shields|sugar ray", "Boxen"),
    (r"glory|kickbox|\bisk?a\b|muay|\bone (friday|fight|heroes|numbered|championship)|friday fights|senshi", "Kickboxen"),
    (r"\bufc\b|\bmma\b|ultimate fight|\bpfl\b|bellator|\bwec\b|\bpride\b|rizin|pancrase|cage warriors|\blfa\b|octagon|knockout|fighter|\bfite?\b|fight(s|land)? (network|flashback|night)|combate|grappling|jitsu|\bbjj\b|bare knuckle|\bbk[bf]c?\b|slapfight|sumo|tuf \d|ring of combat|hexagone|mcgregor|gaethje", "Kampfsport"),
    (r"snooker|billard|billiard|\bpool\b|mosconi|eurotour|euro tour|cuesports", "Billard"),
    (r"horse racing|racing (replay|tv|specials)|(irish|australian|international|hong kong) rac|raceday|stateside|mark your card|pferderenn|jockey", "Pferderennsport"),
    (r"cyclo-?cross|\buci\b|tour de france|giro|vuelta|cycling|mountain bik|bike world|radsport|cape epic|gravel|trans madeira", "Radsport"),
    (r"\bfis\b|ski(ing)?\b|four hills|biathlon|snowboard|winter olympics|milano cortina|snowbound|\bbob\b|freeride", "Wintersport"),
    (r"\bf1\b|\bf2\b|formula|formel 1|nascar|indycar|motogp|superbike|rally|\bwrc\b|\bgt4?\b|grand prix|kart|nhra|drag rac|racing|racer|trans am|\bta2\b|speedway|motocross|supercross|arenacross|endurocross|24h series|supercars|ferrari|antonelli|leclerc|purple sectors|paddock|flat track|endurance|goodwood|chasing speed|sidecar|off[- ]road|\bfia\b|\bfim\b|motorsport", "Motorsport"),
    (r"surf|wave", "Surfen"), (r"skateboard|shred|skate", "Skateboarden"), (r"poker|no gamble", "Poker"), (r"fishing|bassmaster|\bangeln|angelsport", "Angelsport"), (r"sailgp|sailing|segel", "Segelsport"),
    (r"rodeo|\bpbr\b|western sports", "Rodeo"), (r"triathlon|ironman|\bt100\b", "Triathlon"), (r"powerboat|aquabike|boat rac|\bf1h2o\b|watercross|boat show", "Motorbootsport"), (r"equestrian|\bfei\b|jumping", "Reitsport"),
    (r"padel", "Padel"), (r"timbersports", "Holzfällersport"), (r"\be-?sports|streamer", "E-Sport"), (r"\browing|\brudern", "Rudern"), (r"australian rules", "Australian Football"),
)

KAMPF = ("Boxen", "Kampfsport", "Kickboxen", "Wrestling")

ERKLAERT = {
    "American Football": "Zwei Teams kämpfen sich Meter für Meter nach vorn, bis der Ball in der Endzone ist.",
    "Baseball": "Einer wirft, einer schlägt und rennt los. In Amerika ist das ein Volkssport.",
    "Cricket": "Ein Spiel mit Schläger und Ball, das vor allem in England, Indien und Australien riesig ist.",
    "Rugby": "Der Ball ist ein Ei, es geht hart zur Sache, und trotzdem bleibt es fair.",
    "Kampfsport": "Hier ist fast alles erlaubt: schlagen, treten, ringen.",
    "Kickboxen": "Gekämpft wird mit Fäusten und Beinen.",
    "Boxen": "Zwei im Ring, Runde für Runde, bis einer gewinnt.",
    "Wrestling": "Eine Mischung aus Kampf, Kraft und großer Show.",
    "Dartsport": "Drei Pfeile, eine Scheibe und ganz viel Nervenkitzel.",
    "Billard": "Hier zählen eine ruhige Hand und der Blick für den nächsten Stoß.",
    "Pferderennsport": "Wer hat das schnellste Pferd?",
    "Golf": "Mit möglichst wenigen Schlägen muss der Ball ins Loch.",
    "Tennis": "Aufschlag, Volley, Matchball: Hier fliegt die gelbe Kugel.",
    "Eishockey": "Der schnellste Mannschaftssport der Welt.",
    "Basketball": "Schnelle Angriffe, weite Würfe und krachende Dunks.",
    "Fußball": "Alles rund um Tore, Teams und Spieler.",
    "Motorsport": "Laute Motoren, viel Tempo und harte Zweikämpfe.",
    "Radsport": "Auf zwei Rädern bis an die Grenze.",
    "Wintersport": "Schnee, Eis und viel Tempo.",
    "Surfen": "Meer, Wellen und die perfekte Welle im Blick.",
    "Skateboarden": "Tricks, Stürze und ganz viel Übung.",
    "Poker": "Karten, Chips und ein Gesicht, das nichts verrät.",
    "Angelsport": "Raus ans Wasser und warten, bis einer anbeißt.",
    "Segelsport": "Wind, Wasser und schnelle Boote.",
    "Rodeo": "Cowboys, wilde Bullen und nur wenige Sekunden Zeit.",
    "Triathlon": "Schwimmen, Rad fahren, laufen: alles direkt hintereinander.",
    "Motorbootsport": "Schnelle Boote auf dem Wasser.",
    "Reitsport": "Pferd und Mensch müssen ein Team sein.",
    "Padel": "Eine Mischung aus Tennis und Squash, immer zwei gegen zwei.",
    "Holzfällersport": "Mit Axt und Säge gegen die Uhr.",
    "E-Sport": "Wettkampf am Computer.",
    "Australian Football": "Eine wilde Mischung aus Fußball und Rugby, die vor allem in Australien gespielt wird.",
}


# ---------------------------------------------------------------- Ligen, Turniere und Sendungen

SENDUNGEN = _tabelle(
    (r"^danke - ralph siegel", "Eine Sendung zu Ehren von Ralph Siegel. Er hat viele Schlager geschrieben, auch „Ein bißchen Frieden“. Damit gewann Nicole 1982 den Eurovision Song Contest."),
    (r"^gearing up", "Außergewöhnliche Motorsport-Rennen aus aller Welt."), (r"this is hockey", "Eine Doku-Reihe über Eishockey in Lateinamerika und der Karibik."), (r"faces of european hockey", "Geschichten aus dem europäischen Eishockey: Spieler, Vereine und ihre Fans."), (r"weird nhl", "Verrückte und seltsame Momente aus der Eishockey-Liga NHL."), (r"meet the prospects", "Junge Eishockey-Talente, die bald in der NHL spielen wollen, stellen sich vor."),
    (r"ambri total", "Geschichten über den Schweizer Eishockey-Verein HC Ambrì-Piotta."), (r"reto berra", "Ein Porträt des Schweizer Eishockey-Torwarts Reto Berra."), (r"alina müller", "Ein Porträt der Schweizer Eishockey-Spielerin Alina Müller."), (r"nhl: series rewind", "Rückblick auf spannende Playoff-Serien aus der Eishockey-Liga NHL."), (r"^pentathlon|modern pentathlon", "Moderner Fünfkampf: fünf ganz verschiedene Sportarten in einem Wettkampf."),
    # Werbung und Pausen
    (r"^programa pagado|^paid program|infomercial|teleshop|dauerwerbe|werbesendung|men's health - all-natural|transform your home today|mediashop|susi live|premiumshopping|vitalogos-shop", "Verkaufssendung: Hier werden Sachen vorgestellt, die man bestellen kann."),
    (r"^cricket filler", "Kleine Pause mit Cricket-Szenen, bis die nächste Sendung anfängt."),
    # Fußball
    (r"^premier league 2\b", "Die Premier League 2 ist die Liga der Nachwuchs-Teams. Hier spielen die Talente der großen englischen Vereine."),
    (r"under 18 premier league|fa youth cup", "Jugendfußball aus England: Hier spielen die Talente von morgen."),
    (r"premier league('s)? (greatest games|years|100|legends|icons|heroes|cult heroes|stories|fan's vote|360|classics)|prem classics|best premier league goals|the entertainers", "Rückblick auf die Premier League: große Spiele, schöne Tore und bekannte Spieler von früher."),
    (r"premier league (review|preview|netbusters|reload|highlights)|premier league (show|review show)|^sky sports fc", "Alles über die Premier League: die Tore, die Spiele und was gerade wichtig ist."),
    (r"^(saturday|friday|monday) night football|^super sunday(?! pre)", "Ein Spiel der Premier League, der höchsten Liga in England."),
    (r"super sunday pre|football night|^soccer special|whoop soccer special", "Eine Runde im Studio über den Spieltag. Dabei kommen Neuigkeiten von allen Plätzen."),
    (r"efl cup|carabao", "Der Ligapokal in England. Hier spielen alle Profi-Vereine mit, auch kleine gegen ganz große."),
    (r"efl championship", "Die EFL Championship ist die zweite Liga in England. Wer hier ganz oben steht, steigt in die Premier League auf."),
    (r"efl league one|retro league one", "Die EFL League One ist die dritte Liga in England."), (r"efl league two", "Die EFL League Two ist die vierte Liga in England."),
    (r"\befl\b", "Fußball aus den Ligen unter der Premier League. Hier spielen viele Vereine mit langer Geschichte."),
    (r"spfl|scottish (premiership football|premier league)", "Die höchste Liga in Schottland. Am bekanntesten sind Celtic und die Rangers, beide aus Glasgow."), (r"scottish league cup", "Der Ligapokal in Schottland."),
    (r"scottish football social club|edinburgh derby|celtic's invincibles|hammer of hibs", "Geschichten aus dem schottischen Fußball."),
    (r"laliga rookies|futures", "Hier spielt der Nachwuchs der spanischen Vereine."), (r"laliga (show|highlights)", "Die schönsten Tore und die besten Szenen aus der spanischen Liga."),
    (r"^la ?liga", "LaLiga ist die höchste Liga in Spanien. Es gibt sie seit 1929. Rekordmeister ist Real Madrid."), (r"copa del rey", "Der spanische Pokal. Wer verliert, ist raus."),
    (r"serie b", "Die zweite Liga in Italien."), (r"serie a|inside serie", "Alles aus der Serie A, der höchsten Liga in Italien."), (r"primeira liga|liga zon|liga portugal|portugu[eé]s", "Die höchste Liga in Portugal. Die großen Drei sind Benfica Lissabon, Sporting Lissabon und der FC Porto."),
    (r"copa de portugal", "Der Pokal in Portugal."), (r"ligue 1", "Alles aus der Ligue 1, der höchsten Liga in Frankreich."), (r"supercopa de francia", "Im Supercup trifft in Frankreich der Meister auf den Pokalsieger."),
    (r"bundesliga special", "Eine Sendung über die deutsche Bundesliga."), (r"a-league women", "Die höchste Liga der Frauen in Australien."), (r"a-league", "Die höchste Liga in Australien. Dort ist gerade Sommer, darum wird im Winter gespielt."),
    (r"\bwsl\b(?!.*surf)|(?<!rfl )women's super league(?!.*rugby)|fa women's league cup", "Frauenfußball aus England."), (r"\bnwsl\b", "Die höchste Liga der Frauen in Amerika."), (r"\bmasl\b", "Hallenfußball aus Amerika: kleines Feld, viele Tore."),
    (r"canadian premier league|canadian championship|^cpl", "Fußball aus Kanada. Die höchste Liga dort heißt Canadian Premier League, es gibt sie seit 2019."),
    (r"(?<!pool )women's champions league", "In der Champions League der Frauen spielen die besten Vereine aus Europa."), (r"caf champions league", "In der CAF Champions League spielen die besten Vereine aus Afrika."),
    (r"concacaf nations league", "Nationalmannschaften aus Nordamerika, Mittelamerika und der Karibik spielen gegeneinander."), (r"concacaf", "Hier spielen die Frauen-Nationalteams aus Nordamerika, Mittelamerika und der Karibik."),
    (r"libertadores", "Die Copa Libertadores ist das Gegenstück zur Champions League: Hier spielen die besten Vereine aus Südamerika."), (r"sudamericana", "Der zweitwichtigste Pokal für Vereine in Südamerika, so ähnlich wie bei uns die Europa League."),
    (r"champions league.*(goals|classics|stories|road to glory|top \d+)|extraordinary stories|los mejores goles", "Rückblick auf große Fußballabende in Europa, mit Toren und Geschichten."),
    (r"fifa (u-?\d+|world cup)|u-?\d+ (women's )?world cup", "Weltmeisterschaft im Fußball: Die besten Nationalteams spielen gegeneinander."), (r"shebelieves", "Ein Turnier für Frauen-Nationalteams in Amerika."),
    (r"international soccer friendl", "Ein Testspiel zwischen zwei Nationalteams. Es geht um nichts, außer um die Ehre."), (r"saudi super cup", "Der Supercup in Saudi-Arabien."), (r"globe soccer awards", "Preise für die besten Fußballer des Jahres."),
    (r"college soccer", "Fußball zwischen amerikanischen Universitäten."), (r"footvolley", "Volleyball ohne Hände: Der Ball geht mit Fuß, Brust und Kopf übers Netz."),
    (r"golazo match|scoreline|morning footy|90 in (30|60)|the xtra|express preview", "Fußball aus der ganzen Welt: Tore, Neuigkeiten und Gespräche."), (r"soccer box|boss with|the big interview|my icon|captains|a day (with|in the life)|player spotlight|sporting greats", "Ein bekannter Name aus dem Sport erzählt von sich und seiner Laufbahn."),
    (r"sunday supplement|paper talk", "Bei einem Kaffee reden Reporter darüber, was heute in den Zeitungen über Fußball steht."), (r"ref watch", "War das Elfmeter? Hier schaut ein Profi noch mal genau hin und erklärt strittige Entscheidungen."), (r"transfer 360", "Wer wechselt wohin? Hier geht es um neue Spieler und Gerüchte."),
    (r"football's greatest|football nation|take us home|one for all|academy dreams|cantona|el beatle", "Eine Dokumentation über große Namen und Geschichten aus dem Fußball."), (r"goal rush|top 20 goals|all the goals|goal of the month", "Ein Tor nach dem anderen: Hier laufen die schönsten Treffer hintereinander."),
    # American Football
    (r"redzone countdown", "Gleich geht es los: Vorschau auf den Football-Sonntag."), (r"redzone|every sunday afternoon", "Mehrere Football-Spiele auf einmal: Der Sender springt immer dorthin, wo gleich Punkte fallen."), (r"super bowl", "Rückblick auf den Super Bowl. So heißt das Endspiel der amerikanischen Football-Liga."),
    (r"^nfl (football|game re-airs)|^nfl$|weekly game recaps|game of the week", "Die NFL ist die stärkste Football-Liga der Welt. Es gibt sie seit 1920. Am Ende der Saison geht es um den Super Bowl."),
    (r"^nfl (bitesize |gameday )?highlights|race to the end zone|throwback", "Die besten Szenen aus der amerikanischen Football-Liga NFL."),
    (r"nfl (pro|live|fantasy|gameday|total|countdown|matchup|report|daily|gamecenter|films|network|players)|good morning football|the insiders|pro[- ]football talk|chris simms|power rankings|weekly game previews|monday night (countdown|kickoff|postgame)|sunday nfl|\bmnf\b|the aftermath|football night in america|\bfnia\b|fantasy (focus|show)|gronk", "Gespräche und Neues aus der amerikanischen Football-Liga NFL: Wer ist stark, wer ist verletzt, wer gewinnt?"),
    (r"the franchise|49 hours|hard knocks", "Hinter den Kulissen einer Football-Mannschaft: im Training, in der Kabine und am Spieltag."),
    (r"college football playoff|\bcfp\b", "Die besten Football-Teams der amerikanischen Universitäten spielen hier um die Meisterschaft."),
    (r"^college football$|greatest games: college|football classic|b1g football in 60", "In Amerika spielen auch die Universitäten gegeneinander. Zu den großen Spielen kommen manchmal mehr als hunderttausend Zuschauer."),
    (r"college football|\bsec\b.*football|\bacc\b.*football|joel klatt|cover 3|saban|big ten football|dawgs|14 days in gainesville|frank beamer|bobby bowden|charlie ward|clemson|michigan football", "Eine Sendung über Football an den amerikanischen Universitäten. Der ist dort fast so groß wie bei den Profis."),
    (r"united football league", "Die UFL ist eine kleinere Football-Liga in Amerika. Sie spielt im Frühling, wenn die NFL Pause hat."),
    # Basketball
    (r"college basketball|southern hoops|improbable path|ole miss basketball", "Basketball zwischen amerikanischen Universitäten. Höhepunkt ist jedes Jahr im März das große Turnier."), (r"bundesliga basketball", "Basketball aus der deutschen Bundesliga."), (r"^nbl\b", "Die höchste Basketball-Liga in Australien."),
    (r"(?<!wrestball )3 ?x ?3", "Basketball mit drei gegen drei auf nur einen Korb. Ein Spiel dauert höchstens zehn Minuten."), (r"hardwood classics|nba playback", "Alte Spiele aus der amerikanischen Basketball-Liga NBA noch einmal in voller Länge."),
    (r"\bnba\b(?! basketball)|the association|basketcast|full court|the warmup", "Alles aus der amerikanischen Basketball-Liga NBA: die besten Szenen, Gespräche und Geschichten."), (r"raptors", "Alles über die Toronto Raptors, das Team aus Kanada in der Basketball-Liga NBA."), (r"nothing but net", "Eine Runde im Studio über Basketball an den amerikanischen Universitäten."),
    # Eishockey
    (r"world junior.*(pregame|in 30)|world juniors in 30", "Die Eishockey-WM der Junioren: Vorschau und die besten Szenen."), (r"world junior", "Die Eishockey-WM der Junioren. Hier spielen die besten Talente unter zwanzig Jahren für ihr Land."),
    (r"winter classic|stadium series", "Einmal im Jahr spielt die NHL draußen unter freiem Himmel, in einem großen Stadion. Hier geht es um diesen besonderen Tag."), (r"elite ice hockey", "Die höchste Eishockey-Liga in Großbritannien."), (r"\bpwhl\b", "Die Profi-Liga der Frauen im Eishockey. Es gibt sie seit 2024."),
    (r"^nhl hockey$", "Die NHL ist die stärkste Eishockey-Liga der Welt. Es gibt sie seit 1917. Gespielt wird um den Stanley Cup."),
    (r"on the fly|nhl tonight|nhl's best|never offside|real kyper|frankly hockey|fan hockey show|hockey central|maple leafs", "Alles aus dem Eishockey: Tore, Neuigkeiten und Gespräche über die NHL."),
    # Baseball
    (r"major league baseball|world baseball classic", "Die MLB ist die stärkste Baseball-Liga der Welt. Meister wird, wer am Ende die World Series gewinnt."),
    (r"\bmlb\b|prime 9|250 for 250|games of the year|all-time games|^baseball$|tenth inning|jackie robinson|pennant|musial awards|ole miss baseball", "Eine Sendung über Baseball in Amerika: große Spiele, bekannte Spieler und Geschichten von früher."),
    # Cricket
    (r"ashes", "Bei den Ashes spielt England gegen Australien. Das ist das älteste und größte Duell im Cricket."), (r"big bash|\bw?bbl\b", "Die Big Bash League kommt aus Australien. Gespielt wird die kurze Form, da ist nach etwa drei Stunden alles vorbei."),
    (r"the hundred", "Ein Turnier aus England. Jedes Team bekommt genau hundert Bälle, darum geht es richtig schnell."), (r"^(men's |women's )?test cricket", "Test-Cricket ist die längste Form: Ein einziges Spiel kann fünf Tage dauern."), (r"one-day international", "Cricket zwischen zwei Ländern. Hier ist an einem Tag alles entschieden."),
    (r"t20 world cup", "Weltmeisterschaft im Cricket, in der kurzen Form. Ein Spiel dauert nur etwa drei Stunden."), (r"\bt20\b", "Cricket in der kurzen Form: Nach etwa drei Stunden ist alles vorbei."), (r"cricket (preview|review|highlights|reload)|the film room|greatest spells|super over|wtc final", "Die besten Szenen aus dem Cricket, dazu wird erklärt, was wichtig war."),
    # Rugby
    (r"urc in 60|united rugby", "In der United Rugby Championship spielen Teams aus Irland, Schottland, Wales, Italien und Südafrika."), (r"top 14", "Die Top 14 ist die höchste Rugby-Liga in Frankreich. Sie gilt als eine der stärksten der Welt."), (r"premiership women's rugby", "Die höchste Rugby-Liga der Frauen in England."),
    (r"^prem rugby", "Die höchste Rugby-Liga in England."), (r"rugby champions cup", "Im Champions Cup spielen die besten Rugby-Vereine aus Europa. Auch Teams aus Südafrika sind dabei."), (r"rugby challenge cup", "Der zweite große Rugby-Pokal in Europa."), (r"japan rugby", "Die höchste Rugby-Liga in Japan. Dort spielen auch viele bekannte Namen aus dem Ausland."),
    (r"lewis moody", "Der frühere Rugby-Star Lewis Moody erzählt von seiner schweren Krankheit."), (r"state of origin", "Zwei Bundesstaaten aus Australien gegeneinander: Queensland gegen New South Wales. Für viele Australier das wichtigste Spiel im Jahr."), (r"\bnrl\b", "Die höchste Liga im Rugby League in Australien."), (r"wheelchair rugby", "Rugby im Rollstuhl: schnell, hart und nichts für schwache Nerven."), (r"super league", "Die höchste Liga im Rugby League. Die meisten Teams kommen aus dem Norden von England."), (r"world rugby nations", "Rugby zwischen Nationalteams aus der ganzen Welt."),
    # Golf
    (r"official film", "Der offizielle Film zu einem der größten Golf-Turniere der Welt."), (r"ryder cup", "Beim Ryder Cup spielt Europa gegen Amerika. Den gibt es nur alle zwei Jahre."), (r"solheim", "Der Solheim Cup ist der Ryder Cup der Frauen: Europa gegen Amerika."), (r"presidents cup", "Beim Presidents Cup spielt Amerika gegen den Rest der Welt, nur ohne Europa."),
    (r"\btgl\b", "Golf in der Halle: Zwei Teams spielen auf eine riesige Leinwand. Mit dabei sind viele Stars."), (r"\bmasters\b.*(golf|highlights|film)", "Das Masters wird jedes Jahr im April in Augusta gespielt. Der Sieger bekommt ein grünes Jackett."), (r"open championship|the open\b", "Die Open Championship ist das älteste Golf-Turnier der Welt. Es gibt sie seit 1860."),
    (r"(u\.?s\.? open|pga championship).*(golf|highlights|film)", "Eines der vier großen Golf-Turniere im Jahr. Hier wollen alle gewinnen."), (r"women's open|evian|kpmg women's|ladies|lpga|\blet golf|women's (irish|scottish) open", "Golf der Frauen: Hier spielen die besten Spielerinnen."), (r"dp world tour", "Die DP World Tour ist die große Golf-Tour in Europa."), (r"pga tour", "Die PGA Tour ist die wichtigste Golf-Tour der Welt. Gespielt wird meistens in Amerika."),
    (r"school of golf|golf academy|tee time tips|the improvers|golfer's guide|playing lessons", "Tipps für alle, die selber Golf spielen: Hier zeigen Profis, wie es besser geht."), (r"wonderful world of golf|rory's greatest|glorious 18th|europe! europe!|tales of a year in golf|my ryder cup", "Große Momente aus dem Golf, noch einmal in Ruhe zum Anschauen."), (r"golf films|annika|michelle wie|justin rose|summer of '76|fitz 26", "Eine Dokumentation über Golf und die Menschen dahinter."), (r"internet invitational", "Bekannte Gesichter aus dem Internet spielen Golf gegeneinander."), (r"golf talk", "Gespräche rund um Golf."),
    # Tennis
    (r"united cup", "Beim United Cup treten Länder gegeneinander an. Männer und Frauen spielen dabei zusammen in einem Team."), (r"laver cup", "Beim Laver Cup spielt Europa gegen den Rest der Welt."), (r"wimbl", "Wimbledon ist das älteste Tennis-Turnier der Welt. Gespielt wird auf Rasen, und alle tragen Weiß."), (r"roland[- ]garros", "Roland Garros heißen die French Open in Paris. Gespielt wird auf rotem Sand."),
    (r"australian open", "Das erste große Tennis-Turnier im Jahr. Gespielt wird im Januar in Melbourne."), (r"^us open( 20\d\d$| tennis| encore|$)", "Die US Open sind das letzte der vier großen Tennis-Turniere im Jahr. Gespielt wird in New York."), (r"atp finals|wta finals", "Zum Schluss der Saison spielen hier nur die acht Besten des Jahres."),
    (r"djokovic|federer|nadal|serena|murray|rublev|rune\b|one last backhand|the match that changed tennis", "Große Momente von einem der bekanntesten Namen im Tennis."), (r"memories|classic matches|strokes of genius|season review show|tennis review|(?<!racing )hall of fame|the six$|serving sunshine|this week", "Rückblick auf große Spiele und bekannte Namen im Tennis."), (r"tennis: (atp|wta)|^(madrid|rome|indian wells|atp|wta).*(encore|wta|atp|open|\d{4})|\bencore\b", "Ein Turnier der Tennis-Profis."),
    # Darts und Billard
    (r"darts gold|pdc classics|30 years of the pdc|luke littler effect|beyond the oche", "Rückblick auf große Momente im Darts."), (r"ultimate pool", "Billard aus England, schnell und mit Zeitlimit für jeden Stoß."), (r"mosconi", "Beim Mosconi Cup spielt im Billard Europa gegen Amerika."), (r"billiard|pool association|predator|euro ?tour|sharavari|cuesports|poolplayers", "Billard-Turnier: Hier zählen eine ruhige Hand und der Blick für den nächsten Stoß."),
    # Pferde
    (r"racing (replay|tv)|irish rac|australian rac|hong kong|international rac|raceday|^racing$|stateside|horse racing", "Pferderennen: Wer kommt zuerst über die Ziellinie?"), (r"mark your card|racing specials", "Eine Sendung über Pferderennen: Welche Pferde sind stark, und welche Geschichten stecken dahinter?"), (r"\bfei\b|jumping", "Springreiten: fehlerfrei über alle Hindernisse, und das möglichst schnell."),
    # Rad und Winter
    (r"cyclo-?cross|superprestige", "Cyclocross: Radprofis fahren durch Matsch und Sand und über Hindernisse. Wenn es zu steil wird, tragen sie das Rad."), (r"mountain bik|cape epic|trans madeira", "Mountainbike: steile Wege, Wurzeln, Steine und ganz viel Tempo."), (r"tour de france", "Die Tour de France ist das größte Radrennen der Welt. Der Führende fährt im gelben Trikot."), (r"giro", "Der Giro d'Italia ist die große Rundfahrt durch Italien. Der Führende fährt in Rosa."), (r"worldtour cycling|continental circuits", "Radrennen der Profis auf der Straße."),
    (r"four hills|vierschanzen", "Die Vierschanzentournee: Skispringen in Oberstdorf, Garmisch-Partenkirchen, Innsbruck und Bischofshofen."), (r"alpine skiing", "Der Ski-Weltcup: Abfahrt, Super-G, Riesenslalom und Slalom. Jede Hundertstelsekunde zählt."), (r"tour de ski", "Die Tour de Ski ist für Langläufer das, was die Tour de France für Radfahrer ist."), (r"milano cortina", "Rückblick auf die Olympischen Winterspiele 2026 in Italien."),
    # Motorsport
    (r"fia awards", "Preisverleihung für die besten Rennfahrer des Jahres."), (r"^formula 1|f1 show|inside line", "Die Formel 1 ist die Königsklasse im Motorsport. Jedes Jahr fahren die Besten der Welt um den Titel."), (r"antonelli|purple sectors|cycle to work with|jamie chadwick|f2: chasing|suárez", "Eine Geschichte aus der Welt der Rennfahrer."), (r"motogp|bimota|guintoli|tt assen", "Motorradrennen: Die MotoGP ist dort die Königsklasse."), (r"superbike", "Motorradrennen mit Maschinen, die es so ähnlich auch auf der Straße gibt."), (r"wrc|rally", "Rallye: Auf Schotter, Schnee und Asphalt geht es gegen die Uhr."),
    (r"nascar.*o'reilly", "Die zweithöchste NASCAR-Serie in Amerika. Hier fahren viele Talente, die nach ganz oben wollen."), (r"nascar|driver cam|trackhouse|kenny conversation|crossroads with the burtons|racecentral|rising$", "NASCAR ist der große Motorsport in Amerika. Gefahren wird meistens im Oval, Stoßstange an Stoßstange."), (r"indycar|indianapolis 500", "Die IndyCar-Serie ist so etwas wie die Formel 1 von Amerika. Höhepunkt ist jedes Jahr das Rennen in Indianapolis."),
    (r"nhra|drag rac|chasing speed|pass time|pinks|nitro", "Drag Racing: zwei Autos, eine gerade Strecke. Nach wenigen Sekunden ist alles vorbei."), (r"endurance|24h series|(?<!best of )\bwec\b|imsa|world endurance", "Langstrecken-Rennen: Hier müssen Fahrer und Maschine viele Stunden durchhalten."), (r"kart", "Kartrennen: So haben fast alle großen Rennfahrer angefangen."), (r"motocross|arenacross|supercross|endurocross|sidecar|romaniacs|flat track|motorcycle racing|the moto\b|m80|firsthand|bubba's world", "Motorradsport im Gelände: Sprünge, Dreck und Vollgas."),
    (r"powerboat|aquabike|\be1 world|boat racing|f1h2o|watercross", "Rennen auf dem Wasser, mit richtig schnellen Booten."), (r"boat show|concours", "Ein Rundgang mit vielen schönen Booten und Autos."), (r"trans am|\bta2?\b|\bsvra\b|\brush\b|cota|international gt|instant classic|road to glory|inside the paddock|hendrick engine", "Motorsport aus Amerika, abseits der ganz großen Serien."), (r"\bgt4?\b|gt world|ferrari challenge|china gt|supercars|macau|formula 4|going pro", "Rennen mit schnellen Sportwagen auf bekannten Strecken."),
    # Autos und Schrauber
    (r"garage|truck u|graveyard carz|classic restos|fix it with|built to win|cafe racer|autosamaritans|unique whips|hard parts|my ride rules|battle of the builders|full force|motorhead", "Schrauber-Sendung: Hier werden alte und besondere Autos repariert und umgebaut."), (r"auction|vicari|bidding wars", "Auto-Versteigerung: Seltene alte Wagen kommen unter den Hammer. Wer bietet am meisten?"), (r"caffeine & octane|my classic car|what's in the barn|lost classics|muscle & classics|magnificent machines|the auto show|art of driving|from the vault|planet speed|joy of racing|northern tool", "Eine Sendung für alle, die alte und schöne Autos lieben."),
    (r"off-road travel|lucky no. 7|off road|dirt trax|snow trax", "Mit dem Geländewagen durch Schlamm, Sand und Schnee."), (r"trucker|dangerous drives|wrecked|dumbest stuff", "Lastwagen, schwere Ladung und Pannen auf der Straße."), (r"drag race high", "Schüler bauen ihr eigenes Rennauto und fahren gegeneinander."),
    # Kampfsport
    (r"the ultimate fighter|\btuf \d", "Reality-Show der UFC: Junge Kämpfer wohnen zusammen, trainieren und wollen einen Vertrag gewinnen."), (r"\bbjj\b|grappling|jitsu", "Kampf am Boden: Hier wird gerungen und gehebelt, aber nicht geschlagen."), (r"one friday fights|one friday night", "Kampfabend aus Bangkok in Thailand, mit Muay Thai, Kickboxen und MMA."), (r"^one\b.*(fight night|heroes|numbered|vault|weekly)|best of one", "Kampfsport von ONE Championship aus Asien: Muay Thai, Kickboxen und MMA."),
    (r"(?<!bound for )glory", "Kickboxen bei Glory. Dort kämpfen einige der besten Kickboxer der Welt."), (r"best of wec|best of pride", "Kämpfe aus einer Zeit, als es neben der UFC noch andere große Ligen gab."), (r"\bufc\b|knockouts only|greatest knockouts|25 greatest fights|knockout|mcgregor|gaethje", "Kämpfe aus der UFC, der größten Liga für Mixed Martial Arts."), (r"bellator \d", "Kämpfe von früher aus der Liga Bellator. Die gehört heute zur PFL."), (r"\bpfl\b|fighter compilation|professional fighter|world series of fighting", "Kämpfe aus der PFL, einer großen Liga für Mixed Martial Arts aus Amerika."),
    (r"bare knuckle|\bbk[bf]c?\b", "Boxen ohne Handschuhe. Das geht nur mit dünnen Bandagen und tut schon beim Zuschauen weh."), (r"slapfight", "Zwei stehen sich gegenüber und verteilen Ohrfeigen. Wer umfällt, hat verloren."), (r"sumo", "Sumo: Wer zuerst aus dem Ring gedrückt wird, hat verloren."), (r"boxing after dark|world championship boxing|classic boxing|boxing's best|24/7|boxing series|dream boxing", "Boxen: Rückblick auf große Kämpfe von früher."),
    (r"immersed|retrospective|recharged|diary|after the fight|tristar stories|greatness:|fighter showcase|baddest babes|knockout room", "Eine Sendung über Kämpfer und ihre größten Kämpfe."), (r"run nation", "Zwei rennen mit voller Kraft aufeinander zu. Mehr Regeln gibt es kaum."),
    (r"impact|\btna\b|xplosion", "Wrestling von TNA aus Amerika. Die Liga gibt es seit 2002."), (r"wwe rivals|biography: wwe", "Eine Dokumentation über die bekanntesten Wrestler der WWE und ihre größten Gegner."), (r"all elite|\baew\b", "Wrestling von All Elite Wrestling. Die Liga gibt es seit 2019, sie ist die größte neben der WWE."), (r"\bwwe\b", "Wrestling von der WWE, der größten Wrestling-Liga der Welt."),
    # Brett, Welle, Schnee
    (r"adventures of danny|standard snowboard|snowbound|paradigme|cruise control|^the list$|shades of winter|snowboard", "Snowboard und Ski: große Sprünge und tiefer Schnee."), (r"camp woodward", "Ein Sommercamp in Amerika, in dem Jugendliche Skateboard und BMX lernen."), (r"built to shred|skateboard|street league|captain (&|and) casey|bones", "Skateboard: Tricks, Stürze und die Leute dahinter."),
    (r"surf|shorebreak|drive thru|quivers|bagus lagi|boardroom|perfect waves|save the waves|mentawai|sebastian zietz|globe: year zero|island x|lisa andersen|american roundtable|riding portugal", "Surfen: unterwegs zu den schönsten Wellen der Welt."), (r"monster army|catch up with|portrait|in the mix|^custom$|^riding$|monday m\.a\.s\.s|rockstar energy|spot to spot|ultimate rider|great ride open", "Actionsport: Hier zeigen Profis auf Brett und Rad, was sie können."),
    # Karten, Kraft, Kurioses
    (r"poker|no gamble", "Poker am Fernsehtisch: Wer blufft, und wer hat wirklich die besseren Karten?"), (r"rogue invitational|strongman|strongest man", "Wettkampf der Stärksten: Hier werden riesige Gewichte gehoben und gezogen."), (r"timbersports", "Sportholzfällen: Mit Axt und Säge geht es gegen die Uhr."), (r"\bpbr\b", "Bullenreiten: Acht Sekunden muss man oben bleiben. Das klingt kurz, ist aber sehr lang."), (r"rodeo|western sports", "Rodeo: Cowboys, wilde Pferde und Bullen."), (r"\bakc\b", "Hunde-Wettbewerb: Welcher Hund ist der schönste oder der schnellste?"),
    (r"bassmaster|on the bank|fishing", "Angeln: Wer holt den größten Fisch aus dem Wasser?"), (r"sailgp", "Segelrennen mit fliegenden Booten. Die heben richtig vom Wasser ab und werden schneller als hundert Stundenkilometer."), (r"kite", "Kitesurfen: Mit Brett und Lenkdrachen übers Wasser."), (r"wing ?foil", "Wingfoilen: Mit Brett und einem Segel in der Hand übers Wasser."), (r"\browing", "Rudern: Boot gegen Boot, und alle ziehen im gleichen Takt."), (r"table tennis", "Tischtennis aus Amerika."), (r"pickleball", "Pickleball: eine Mischung aus Tennis, Badminton und Tischtennis. In Amerika spielen das gerade fast alle."), (r"\bbowling\b", "Bowling der Profis: Fallen alle zehn?"),
    (r"college volleyball", "Volleyball zwischen amerikanischen Universitäten."), (r"padel", "Padel ist eine Mischung aus Tennis und Squash. Gespielt wird immer zwei gegen zwei."), (r"t100|triathlon|canada man", "Triathlon: schwimmen, Rad fahren und laufen, alles direkt hintereinander."), (r"mass participation", "Sport-Ereignisse mit sehr vielen Teilnehmern, bei denen auch Hobby-Sportler mitmachen."), (r"hyrox", "Fitness-Wettkampf: laufen und schwere Übungen im Wechsel, bis nichts mehr geht."), (r"archery", "Bogenschießen: ruhig atmen, zielen, loslassen."), (r"taekwondo", "Taekwondo: Kampfsport aus Korea, bei dem viel getreten wird."), (r"x games", "Die X Games sind das größte Fest für Skateboard, BMX und Motocross."),
    (r"dodgeball|kickball|popdarts|pillow fight|roofball|slippery stairs|donk toss|paintball|wrestball|pop-a-shot|omegaball|flinggolf|bullshooter|corgi|flugtag|table hockey|axe|blade masters|turf wars|housekeeping games|can you hide|wjf|fire department|cherry|cornhole", "Kurioser Wettkampf: Diesen Sport gibt es wirklich, und die Leute nehmen ihn ernst."), (r"\be-?sports|streamer", "E-Sport: Hier wird am Computer um den Sieg gespielt."),
    # Nachrichten, Talk, Reihen
    (r"^sky sports (news|breakfast)|sports desk|lunchtime live|sports sunday|sports centre|^good morning sports", "Die Sportnachrichten von Sky aus England. Hier läuft alles, was gerade wichtig ist."), (r"catch-?up", "Noch einmal in Ruhe: das Wichtigste vom Sport der letzten Tage."), (r"^sportscenter|sportscenter (with|special|featured)|best of sportscenter", "SportsCenter ist die bekannteste Sportnachrichten-Sendung in Amerika. Es gibt sie seit 1979."), (r"^sportscentre|^sc$|sc with jay", "Die Sportnachrichten aus Kanada: das Neueste und die besten Szenen des Tages."), (r"sportsnet central", "Die Sportnachrichten von Sportsnet aus Kanada, mit viel Eishockey."),
    (r"misplays", "Pannen des Jahres: Hier geht im Sport alles schief. Das ist zum Lachen."), (r"plays of the (year|month)|gotta see it|why we love sports", "Countdown mit den schönsten und verrücktesten Szenen aus dem Sport."), (r"^30 for 30|\be60\b|sec storied|^untold|saving sakic", "Eine Dokumentation aus der Welt des Sports. Diese Reihe erzählt die Geschichte hinter der Schlagzeile."),
    (r"get up|first take|pat mcafee|rich eisen|the herd|first things first|unsportsmanlike|foxworth|boomer and gio|barstool|bad beats|early edge|overdrive|film never lies|by the books|fan pregame|tmz sports|sports rundown|finebaum|cbs sports hq|acc (pm|huddle)|sec now|b1g (today|show|life|story)|the journey", "Sporttalk aus Amerika: Hier wird diskutiert, gestritten und gelacht."),
    (r"temples of sport|lost grounds|groundbreaking", "Eine Reise zu berühmten Sportstätten und ihrer Geschichte."), (r"tnt sports (original|reload)|the breakdown|inside the game|under the lights|the monuments|sporting countdowns|my most memorable|what i wore", "Eine Sendung über große Momente und bekannte Gesichter im Sport."), (r"breaking down barriers|diggers & dreamers", "Eine Dokumentation über Menschen im Sport, die es nicht leicht hatten."),
    (r"rob & romesh", "Zwei Komiker probieren Sportarten aus, von denen sie keine Ahnung haben."),
    # Fernsehserien, die bei TNT in Amerika laufen
    (r"^charmed", "Drei Schwestern finden heraus, dass sie Hexen sind. Zusammen kämpfen sie gegen Dämonen."), (r"^cold case", "Krimiserie: Die Ermittler rollen alte Mordfälle auf, die nie gelöst wurden."), (r"^fbi\b", "Krimiserie über ein Team vom FBI in New York."),
)

# Nur für deutschsprachige Sender
DEUTSCHE = _tabelle(
    (r"schweiz wetter", "Das Wetter für die Schweiz: Sonne, Regen oder Schnee? Hier siehst du, wie es wird."), (r"wetter-?panorama", "Bilder von Wetterkameras aus Österreich. So sieht es dort gerade aus, dazu läuft ruhige Musik."), (r"wetter", "Das Wetter: Hier siehst du, wie es heute und in den nächsten Tagen wird."),
    (r"text aktuell", "Nachrichten zum Mitlesen aus dem Teletext vom ORF."), (r"synchrontest", "Kurze Testsendung vom ORF: Damit wird geprüft, ob Bild und Ton zusammenpassen."), (r"gleich geht es weiter|es folgt|programm wird noch", "Kurze Überbrückung. Gleich kommt die nächste Sendung."),
    (r"patty new year", "Die Sendung zum Jahreswechsel bei den Schweizer Regionalsendern. Zusammen geht es ins neue Jahr."), (r"neujahrsansprache|zum jahreswechsel|zum neuen jahr", "Gute Wünsche und ein paar ernste Worte zum neuen Jahr."), (r"neujahrskonzert", "Das Neujahrskonzert aus Wien mit viel Walzer von Johann Strauss. Es wird in über neunzig Länder übertragen."),
    (r"prosit neujahr|jahreswechsel|feuerwerk|silvester|lausitz helau|brandenburger tor|willkommen 20\d\d", "Silvester im Fernsehen: Musik, gute Laune und um Mitternacht das Feuerwerk."), (r"jahresrückblick|saisonrückblick", "Rückblick: Was war dieses Jahr los? Hier kommen die wichtigsten Momente noch einmal."),
    (r"rosenkranz|laudes|vesper|angelus|gottesdienst|messe\b|gebet|papst|bischof|bischöfin|glaube", "Zeit für Glauben und Gebet. Hier kannst du mitbeten oder einfach zuhören."), (r"hope magazin", "Das Magazin vom Hope Channel, mit Gesprächen über Glauben und Leben."), (r"gedenkfeier", "Eine Feier in Erinnerung an die Opfer."),
    (r"vitdadora", "Eine Show mit Dora auf OUTtv. Der Sender macht Programm für Schwule, Lesben und alle, die gerne zuschauen."), (r"^z one|^zone$", "Kurze Zwischensendung bei Zee One, dem Sender für Bollywood."), (r"ballermann", "Party-Hits vom Ballermann: mitsingen, tanzen, gute Laune."),
    (r"riesenrad", "Talk im Wiener Riesenrad: Kimberly Budinsky redet mit bekannten Leuten aus dem Sport über ihr Leben."), (r"bundesliga classic", "Ein altes Spiel aus der Bundesliga noch einmal zum Anschauen."), (r"mehr als 90 minuten|bundesliga features|originals|features|being mario|mehr sein als schein|vfb in team|get wild", "Doku von DAZN: Geschichten aus dem Sport, die man im Spiel nicht sieht."),
    (r"laliga|all in - bundesliga", "Alle Tore und die besten Szenen vom Spieltag."), (r"highlights xxl", "Die lange Zusammenfassung: alle wichtigen Szenen aus diesem Spiel."), (r"legenden", "Hallenfußball für den guten Zweck. Hier spielen bekannte Namen von früher noch einmal zusammen."), (r"sportbild|sport[- ]?news", "Das Neueste aus dem Sport, kurz zusammengefasst."),
    (r"spartan", "Hindernislauf: durch den Matsch, über Mauern und mit schwerem Gepäck. Hier kämpfen die Besten der Welt um den Titel."), (r"gravel burn", "Radrennen auf Schotter quer durch Südafrika."), (r"africa eco race", "Rallye quer durch Afrika, mit Motorrädern, Autos und Lastwagen."), (r"50 years of sport", "Rückblick auf fünfzig Jahre Sport mit den größten Momenten."), (r"mysports (leggende|talk)", "Gespräch mit bekannten Leuten aus dem Schweizer Sport."), (r"women's league", "Eishockey der Frauen: die höchste Liga in der Schweiz."), (r"mediterranean games", "Die Mittelmeerspiele: Sportler aus vielen Ländern rund ums Mittelmeer treten gegeneinander an."),
    (r"weltcup|\bibsf\b", "Weltcup: Die Besten der Welt kämpfen um Punkte und um jede Hundertstelsekunde."), (r"world team challenge", "Biathlon mitten im Fußballstadion auf Schalke. Immer zwei laufen und schießen zusammen im Team."), (r"handball", "Handball: schnelle Angriffe und viele Tore."),
    (r"fellner", "Politik-Talk auf oe24.TV. Hier wird offen geredet und oft gestritten."), (r"star-news|die vips", "Neues von Stars und Sternchen."), (r"stark in den tag", "Die Morgensendung von oe24.TV, mit Neuigkeiten zum Wachwerden."), (r"kunstnachrichten", "Neues aus der Welt der Kunst."), (r"genuss|mörwald kocht|iss dich|kocht|küche", "Hier geht es ums Essen und ums Kochen. Vorsicht, das macht Hunger."),
    (r"polit|special report|exklusiv|news-show|wochenshow|top news|aktuell|zib|tagesschau|zdf heute|regional kompakt|nachrichten", "Nachrichten: das Wichtigste, kurz und verständlich."), (r"euromillionen|lotto|ziehung", "Die Ziehung der Lottozahlen. Hast du gewonnen?"), (r"wirtschaft", "Neues über Geld, Firmen und Arbeit."),
    (r"reise-?doku|ein stück österreich|axel fährt weg|berggespräche", "Unterwegs an schönen Orten, zum Zurücklehnen und Träumen."), (r"tierwelten", "Eine Sendung über Tiere und die Menschen, die sich um sie kümmern."), (r"best of leben|freizeit|salon salomon|herrlich ehrlich|best of weekend|weekend", "Ein Magazin mit Tipps, Gesprächen und Geschichten für die freie Zeit."), (r"kurier tv|reportage", "Eine Reportage: Ein Thema wird in Ruhe erzählt."),
    (r"rönnberg - zenhäusern", "Eine Geschichte aus dem Schweizer Eishockey."), (r"wahre geschichte", "Eine wahre Geschichte, in Ruhe erzählt."), (r"wer lacht gewinnt", "Comedy-Show aus Österreich mit Michael Niavarani. Der Name ist Programm."), (r"ne geile zeit", "Comedy und gute Laune."), (r"karaoke", "Musikvideos mit Text zum Mitsingen. Trau dich."), (r"folx|lädle|gipfelstammtisch|oeschs|hitparade|schlagerbooom", "Volksmusik und Schlager zum Mitsingen und Schunkeln."), (r"vmas", "Die verrücktesten Momente von den Musikpreisen von MTV."), (r"crimefilm|zenith", "Dokumentation über den Weltraum und die Leute, die ihn erforschen."),
    (r"barbapapa", "Die bunte Familie Barbapapa kann jede Form annehmen, die sie will."), (r"peppa", "Peppa Wutz ist ein kleines Schwein. Mit Papa, Mama und Bruder Schorsch erlebt sie jeden Tag etwas Neues."), (r"santiago", "Santiago ist ein junger Pirat. Mit seiner Mannschaft hilft er allen, die in Not sind."), (r"blues? clues", "Der blaue Hund Blue hinterlässt Hinweise, und die Kinder dürfen mitraten."), (r"spongebob", "SpongeBob Schwammkopf lebt mit seinem Freund Patrick unten im Meer und hat immer gute Laune."), (r"blaze", "Blaze ist ein Monstertruck. Zusammen mit seinem Freund AJ löst er knifflige Aufgaben."), (r"hexvets", "Zwei junge Hexen kümmern sich um kranke magische Tiere."), (r"tim rex", "Kleine Dinos fliegen mit der Rakete durchs All."), (r"kit und sam", "Zwei junge Detektive helfen Tieren und lösen ihre Fälle."),
    (r"big bang theory", "Sitcom: Ein paar Physiker und ihre Nachbarin Penny. Klug sind sie alle, nur nicht im Alltag."), (r"two and a half men", "Sitcom: Charlie genießt das Leben in Malibu. Dann ziehen sein Bruder und dessen Sohn bei ihm ein."), (r"young sheldon", "Sitcom über Sheldon aus „The Big Bang Theory“, als er noch ein kleiner Junge in Texas war."), (r"babylon berlin", "Krimiserie aus dem Berlin der zwanziger Jahre."),
    (r"\bsale%?|men's style|wohnkollektion|smartsleep|skechers", "Verkaufssendung: Hier werden Sachen vorgestellt, die man bestellen kann."), (r"men's day|stockdale|blackout auf dem turnier|connemara", "Eine Sendung für alle, die Pferde lieben."), (r"anchored in paradise|oceans of contrast", "Unterwegs auf dem Wasser, an den schönsten Küsten der Welt."),
)

FORMEN = _tabelle(
    (r"preview|pregame|pre-?match|kickoff|warm-?up|road to|vorschau|vorbericht", "Vorschau: Was kommt als Nächstes im {}?"),
    (r"highlights?|goals|plays of|top \d+|best of|recap|round-?up|\bin (30|60)\b|bitesize|torparade", "Die besten Szenen aus dem {}."),
    (r"review|postgame|wrap|reload|rewind|classics?\b|encore|retro|greatest|vault|memories|moments|throwback|rückblick", "Rückblick auf starke Momente im {}."),
    (r"stor(y|ies)|history|legend|documentary|\bfilms?\b|doku|heroes|the season|inside|behind|journey|\blife\b|portrait|movie|special\b", "Eine Geschichte aus dem {}."),
    (r"news|central|\bshow\b|podcast|\btalk|interview|conversation|daily|tonight|today|desk|report|weekly|\blive with\b|magazin", "Gespräche und Neues aus dem {}."),
)

# Was zeigt der Sender? Für alles, was sonst nirgends passt
KANAL = _tabelle(
    (r"^lfc tv", "Fußball", "LFC TV ist der Vereinssender vom FC Liverpool."), (r"^mutv", "Fußball", "MUTV ist der Vereinssender von Manchester United."), (r"laligatv|bein sports la liga", "Fußball", "Auf diesem Sender dreht sich alles um Fußball aus Spanien und Südamerika."),
    (r"golazo|onesoccer|fox soccer|(football|premier league)$", "Fußball", "Auf diesem Sender läuft rund um die Uhr Fußball."), (r"\bnfl\b", "American Football", "Auf diesem Sender dreht sich alles um die Football-Liga NFL."), (r"\bnba\b", "Basketball", "Auf diesem Sender dreht sich alles um die Basketball-Liga NBA."),
    (r"\bmlb\b", "Baseball", "Auf diesem Sender dreht sich alles um Baseball."), (r"\bnhl\b", "Eishockey", "Auf diesem Sender dreht sich alles um Eishockey."), (r"^(sec|acc|big ten) network|espnu", "College-Sport", "Auf diesem Sender läuft Sport von amerikanischen Universitäten."),
    (r"golf", "Golf", "Auf diesem Sender läuft rund um die Uhr Golf."), (r"tennis", "Tennis", "Auf diesem Sender läuft rund um die Uhr Tennis."), (r"willow|cricket", "Cricket", "Auf diesem Sender läuft rund um die Uhr Cricket."), (r"rugby", "Rugby", "Auf diesem Sender läuft rund um die Uhr Rugby."),
    (r"racing tv|sports racing$(?<!fox sports racing)", "Pferderennsport", "Auf diesem Sender laufen Pferderennen aus aller Welt."), (r"nascar|racing america|nhra|fox sports racing|sports f1", "Motorsport", "Auf diesem Sender dreht sich alles um Motorsport."), (r"speedvision|racer network|rev tv", "Motorsport", "Auf diesem Sender geht es um Autos, Motorräder und Rennen."),
    (r"billiard", "Billard", "Auf diesem Sender läuft rund um die Uhr Billard."), (r"hbo boxing|ringside", "Boxen", "Auf diesem Sender läuft rund um die Uhr Boxen."), (r"\bufc\b|\bpfl\b|fight network|swerve|combate", "Kampfsport", "Auf diesem Sender läuft rund um die Uhr Kampfsport."), (r"glory|^one championship", "Kickboxen", "Auf diesem Sender läuft rund um die Uhr Kampfsport."),
    (r"\bwwe\b|\btna\b", "Wrestling", "Auf diesem Sender läuft rund um die Uhr Wrestling."), (r"fuel tv", "Actionsport", "Auf diesem Sender geht es um Surfen, Skateboard, Snowboard und Motocross."), (r"sportsnet", "Sport", "Sportsnet ist ein großer Sportsender aus Kanada."), (r"^tsn", "Sport", "TSN ist ein großer Sportsender aus Kanada."),
    (r"^espn|fox sports|cbs sports|bein|sky sports|tnt sports|premier sports|mysports|blue", "Sport", "Hier läuft Sport aus aller Welt."),
    # deutschsprachig
    (r"waidwerk", "Angelsport", "Waidwerk ist der Sender für Jäger und Angler."), (r"motorvision|auto motor", "Motorsport", "Hier geht es um Autos, Motorräder und Rennen."), (r"nautical", "Wassersport", "Hier geht es ums Meer, um Boote und um Wassersport."), (r"clipmyhorse", "Reitsport", "Hier läuft Reitsport rund um die Uhr."), (r"freesports", "Actionsport", "Hier geht es um Surfen, Snowboard, Klettern und andere Freiluft-Sportarten."),
    (r"silverline", "", "Ein Spielfilm. Silverline zeigt vor allem Action, Thriller und Horror."), (r"outtv", "", "OUTtv macht Programm für Schwule, Lesben und alle, die gerne zuschauen."), (r"^k-tv|bibel|hope", "", "Eine Sendung über Glauben und Leben."), (r"qvc|\bhse\b|shop lc|channel21", "", "Verkaufssendung: Hier werden Sachen vorgestellt, die man bestellen kann."), (r"oe24", "", "Nachrichten und Gespräche aus Österreich."), (r"schau tv|r9|lt1|tv1", "", "Eine Sendung aus und über Österreich."),
    (r"folx|volksmusik|schlager|musik|mtv|music|classica|djazz|iconcerts|vevo|jukebox|xite", "", "Hier läuft Musik."), (r"nick|kika|toggo|disney|cartoon|boomerang|ric$|junior", "", "Eine Sendung für Kinder."), (r"tele(züri| ?z| ?m1|bärn)|tvo|star tv|schweiz|^s1$|^[3-6]\+", "", "Eine Sendung aus der Schweiz."), (r"zee one", "", "Zee One zeigt Filme und Serien aus Indien."), (r"inplus", "", "Eine Sendung von INPLUS über Menschen und das Leben."),
)

# Art der Sendung, wenn der Titel nichts verrät. {} wird zu „ von 1995“
GENRE = _tabelle(
    (r"actionkrimi", "Ein Actionfilm{} mit viel Tempo."), (r"horror", "Ein Horrorfilm{}. Nichts für schwache Nerven."), (r"erotik", "Ein Erotikfilm{}. Der ist nur für Erwachsene."), (r"thriller", "Ein Thriller{}. Hier wird es spannend."), (r"eastern", "Ein Kampfkunst-Film{} aus Asien."), (r"western", "Ein Western{}: Revolver, Pferde und weites Land."),
    (r"krimiserie|krimidrama", "Eine Krimiserie: ein Fall, ein Team und viele offene Fragen."), (r"krimi", "Ein Krimi{}. Wer war es? Rate mit."), (r"science|sci-fi", "Ein Science-Fiction-Film{}. Hier geht es in eine andere Zeit oder Welt."), (r"fantasy", "Ein Fantasy-Film{} mit Abenteuern in einer anderen Welt."), (r"sitcom|comedyserie", "Eine lustige Serie mit kurzen Folgen und vielen Lachern."),
    (r"animationsserie|zeichentrick|kinderserie|anime|kinder$", "Eine Trickserie für Kinder, lustig und bunt."), (r"kinderfilm|jugend|familie", "Ein Film{} für die ganze Familie."), (r"kindernachrichten", "Nachrichten für Kinder, einfach erklärt."), (r"liebes|romanti", "Ein Film{} über die Liebe."), (r"komödie|comedy|dramödie", "Eine Komödie{}. Hier darf gelacht werden."), (r"krieg", "Ein Kriegsfilm{}."), (r"action", "Ein Actionfilm{} mit viel Tempo."), (r"abenteuer", "Ein Abenteuerfilm{}."),
    (r"drama|tragödie", "Ein Drama{}. Hier geht es um Menschen und ihr Schicksal."), (r"porträt|biografie", "Ein Porträt{}: Hier lernst du einen besonderen Menschen kennen."), (r"doku|geschichte|wissen|natur", "Eine Dokumentation{}. Hier lernst du etwas Neues."), (r"reportage", "Eine Reportage{}: Ein Thema wird in Ruhe erzählt."), (r"nachrichten|politik", "Nachrichten: das Wichtigste, kurz und verständlich."), (r"wetter", "Das Wetter: Hier siehst du, wie es wird."),
    (r"talk|gespräch", "Eine Gesprächsrunde mit Gästen."), (r"musik|konzert", "Hier läuft Musik."), (r"spielshow|gewinnspiel|quiz", "Eine Spielshow: Wer weiß es, wer hat Glück?"), (r"kochen", "Hier wird gekocht."), (r"reise", "Eine Reise an schöne Orte."), (r"religion|kirche", "Eine Sendung über Glauben und Leben."), (r"theater", "Theater im Fernsehen."), (r"werbe|werbung|einkaufen|shopping", "Verkaufssendung: Hier werden Sachen vorgestellt, die man bestellen kann."),
    (r"show|unterhaltung", "Eine Show zum Zurücklehnen."), (r"magazin|lifestyle|ratgeber", "Ein Magazin mit Geschichten und Tipps."), (r"serie|soap", "Eine Folge der Serie „{titel}“."), (r"film", "Ein Spielfilm{}."),
)

# Sender ohne Programm, bei denen bisher nur steht, dass es keins gibt
LEER = re.compile(r"^Für diese[nm] (Sender|Kanal) ist kein Programm verfügbar\.$")
HINWEISE = _tabelle(
    (r"detektiv conan", "Folgen von Detektiv Conan: Der kleine Junge mit der Brille löst jeden Fall."), (r"kinder|nick space", "Sendungen für Kinder: Trickserien und lustige Filme."), (r"disney junior", "Trickserien von Disney für kleine Kinder."), (r"programmübersicht", "Eine Übersicht: Hier siehst du, welche Filme bei Sky Select laufen."),
    (r"xite", "Musikvideos rund um die Uhr."), (r"horror", "Horrorfilme rund um die Uhr. Nichts für schwache Nerven."), (r"action", "Actionfilme rund um die Uhr: viel Tempo, viele Explosionen."), (r"comedy|komödie", "Komödien rund um die Uhr. Hier darf gelacht werden."), (r"familie", "Filme für die ganze Familie."), (r"animation", "Trickfilme für Kleine und Große."), (r"science", "Science-Fiction-Filme: Weltraum, Zukunft und fremde Wesen."),
    (r"drama", "Dramen rund um die Uhr: Filme über Menschen und ihr Schicksal."), (r"krieg", "Kriegsfilme rund um die Uhr."), (r"krimi", "Krimis rund um die Uhr. Rate mit, wer es war."), (r"thriller", "Thriller rund um die Uhr: Spannung bis zum Schluss."), (r"abenteuer", "Abenteuerfilme rund um die Uhr."), (r"fantasy", "Fantasy-Filme mit Magie und fremden Welten."), (r"romantisch", "Liebesfilme rund um die Uhr."), (r"mystery", "Rätselhafte und unheimliche Filme."), (r"bollywood", "Filme aus Indien mit viel Gefühl, Tanz und Musik."),
    (r"marvel", "Filme mit den Superhelden von Marvel."), (r"007", "Filme mit James Bond, dem Geheimagenten 007."), (r"star wars", "Filme aus der Welt von Star Wars."), (r"squid game", "Die Serie Squid Game aus Südkorea: Menschen mit Schulden spielen um viel Geld und um ihr Leben."), (r"histor", "Dokus über Geschichte und frühere Zeiten."), (r"doku", "Dokus rund um die Uhr: echte Geschichten zum Staunen und Lernen."),
    (r"premier", "Neue Filme, die vor Kurzem noch im Kino waren."), (r"select|kino|cinema|boxoffice|filme|max |netflix|hits", "Spielfilme rund um die Uhr."), (r"(sky|vodafone) go", "Filme und Serien rund um die Uhr."),
    (r"dazn mlb", "Baseball aus der amerikanischen Liga MLB."), (r"dazn sport", "Sport von DAZN. Der Kanal läuft nur, wenn etwas übertragen wird."), (r"bbl", "Spiele der Basketball-Bundesliga. Der Kanal läuft nur, wenn gespielt wird."), (r"futsal", "Futsal ist Fußball in der Halle: fünf gegen fünf, mit einem kleineren Ball."), (r"myteam", "Live-Sport. Der Kanal läuft nur, wenn etwas übertragen wird."),
    (r"wir 24", "Teleshopping, Talk, Kochen, Filme und Serien im Wechsel."), (r"doxx", "Dokus über Natur, Technik und Geschichte. Der Sender hat sich 2021 in Bergblick umbenannt."), (r"e! ent", "Neues von Stars und aus Hollywood, dazu Reality-Shows."), (r"sky com", "Serien und Shows zum Lachen."), (r"spannung", "Krimis, Dramen und Liebesgeschichten."), (r"mtv", "Musik und Shows von MTV."), (r"pluto|dark matter", "Ein Kanal von Pluto TV mit Serien und Shows."),
)
NICHT_VERRATEN = " Was gerade genau läuft, verrät der Sender nicht."


# ---------------------------------------------------------------- Der Text für eine Sendung

def _wort(x: str) -> str: return x[:-1] if x.endswith(".") and not re.search(r"(Jr|Sr|St)\.$", x) else x

_ARTIKEL = re.compile(r"(Der|Die|Das|Ein|Eine|Una|Mein|Meine|Unser|Unsere|Wie|Warum|Vom|Von) |(La|Il|Le|Un|The) [a-zàè]")      # „Reto Berra - La rockstar …“ ist ein Porträt
def paarung(p: dict, deutsch: bool = False) -> str:
    """„Orlando Salido gegen Miguel Roman“. Bei englischen Sendern zählt nur „v“ oder „vs“: „Truck U - Patina“ ist kein Kampf."""
    if p.get("gegen"): return p["gegen"]
    if KEINE_GEGNER.search(p["t"]): return ""
    zwischen = r"\s+(?:vs?\.?|@|gegen|-|–)\s+" if deutsch else r"\s+vs?\.?\s+|\s+vs\.(?=[A-Z])"
    for x in ((p.get("u", ""), ut.ohne(p["t"])) if deutsch else (ut.ohne(p["t"]),)):
        x = re.sub(r"\s*\([^)]*\)|\s-\s(?:\d+/\d+/\d+|full fight).*", "", x, flags=re.I)
        for teil in reversed(re.split(r": | \| |, (?=[A-Z0-9])", x)):
            s = [y.strip() for y in re.split(zwischen, teil, flags=re.I)]
            if len(s) == 2 and all(re.match(r"[A-ZÄÖÜ0-9]", y) and not ut.WORT.match(y) and not _ARTIKEL.match(y) for y in s) and not re.search(r"highlights|review|preview|\b(part|teil) \d", teil, re.I): return _gegen([_staat(y) for y in s])
    return ""

def _damals(p: dict) -> str:
    if not ut._jahr_vorbei(p): return ""
    m = list(re.finditer(r"\b(?:19[5-9]|20[0-4])\d(?:[/–-](?:20)?\d\d)?\b", ut._alles(p)))[-1][0]
    return f"Das war in der Saison {m}." if re.search(r"[/–-]", m) else f"Das war im Jahr {m}."

def sportart(p: dict, s: dict) -> str:
    """Erst der Titel, dann der Folgentitel, dann der Sender, zuletzt die Art, die in der Quelle steht"""
    t, k, fest = ut.ohne(p["t"]), " ".join(p.get("k", [])), (_erste(KANAL, s["name"]) or ("",))[0]
    if fest in KAMPF: return (_erste([z for z in SPORTARTEN if z[1] in KAMPF], t) or (fest,))[0]      # „ISKA US Open“ ist auf einem Kampfsport-Sender kein Tennis
    if s.get("land") in ("US", "CA") and re.search(r"\bfootball\b", t, re.I) and not re.search(r"soccer|women's football|football('s| nation)", t, re.I): return "American Football"
    x = _erste(SPORTARTEN, t) or _erste(SPORTARTEN, p.get("u", ""))
    if x: return x[0]
    if fest and fest != "Sport": return fest
    if "Fußball" in k and s.get("land") in ("US", "CA"): return "American Football"
    return (_erste(SPORTARTEN, k) or (fest,))[0]

def _allgemein(p: dict, s: dict) -> list:
    """Kein bekannter Titel: aus Sportart, Form und Sender etwas zusammensetzen"""
    sport, kanal = sportart(p, s), (_erste(KANAL, s["name"]) or ("", ""))[1]
    g = paarung(p, s.get("land") not in ENGLISCH)
    if not sport: return [kanal] if kanal else []
    if sport in ERKLAERT and (sport != "Fußball" or "aus aller Welt" in kanal): kanal = ERKLAERT[sport]
    form = _erste(FORMEN, ut._alles(p) + " " + " ".join(p.get("k", [])))
    erster = form[0].format(sport) if form else "" if g else f"Hier läuft {sport}." if sport not in ("Sport", "College-Sport") else ""
    return [x for x in (f"{'Zu sehen' if form or sport in ('Sport', 'College-Sport') else sport}: {g.rstrip('.')}." if g else "", _damals(p) if g else "", erster, kanal) if x]

def englischer_sender(p: dict, s: dict) -> str:
    t, g = ut.ohne(p["t"]), paarung(p)
    if {"Film", "Serie"} & set(p.get("k", [])) and re.search(r"^tnt sports usa", s["name"], re.I) and not _erste(SENDUNGEN, t) and not _erste(SPORTARTEN, t):
        return (f"Ein Spielfilm{_von(p)}" if "Film" in p["k"] else f"Eine Folge der Serie „{t}“") + ". Er läuft auf Englisch.".replace("Er", "Er" if "Film" in p["k"] else "Sie")
    kern_text = _erste(SENDUNGEN, t)
    fest = kern_text[0] if kern_text else fakten.text_fuer(p)
    teile = [x for x in (f"Zu sehen: {g.rstrip('.')}." if g else "", _damals(p) if g else "", fest) if x] if fest else _allgemein(p, s)
    return " ".join(teile) or f"Hier läuft Sport auf {s['name']}."

def _von(p: dict) -> str: return f" von {p['j']}" if p.get("j") else ""

def deutscher_sender(p: dict, s: dict) -> str:
    t, k = ut.ohne(p["t"]), " | ".join(p.get("k", []))
    if s["name"].startswith("Waidwerk"):
        angeln = re.search(r"angel|angler|fisch|karpfen|zander|hecht|forelle|barsch|wels|waller|lachs|dorsch|köder|rute|feeder|montage|marlin|rapfen|abgehakt|carp|pike|predator|butt\b|hai|thunfisch|huchen|saibling|äsche|skrei|pop up|knoten|schnüre|drop|meerforelle|topwater|permit|arapaima|balaton|donaudelta|wasser|the take|fly|spearo|see\b|fjord", t, re.I)
        jagd = re.search(r"jagd|jäg|jage|sau|hirsch|wild(?!er)|\breh|bock|pirsch|brunft|boar|bär|elch|wölfe|fasan|safari|cherokee|mink", t, re.I)
        return "Draußen am Wasser: Hier geht es ums Angeln, mit Tipps und großen Fängen." if angeln else "Unterwegs mit Jägern in Wald und Feld." if jagd else "Natur, Jagen und Angeln: Dafür ist dieser Sender da."
    if x := _erste(DEUTSCHE, t) or _erste(SENDUNGEN, t): return x[0]
    if _erste(SPORTARTEN, t + " | " + k) or re.search(r"\bsport\b", k, re.I) or ut.ist_sport(s): return " ".join(_allgemein(p, s)) or f"Hier läuft Sport auf {s['name']}."
    if x := _erste(GENRE, k) or _erste(GENRE, t): return x[0].replace("{titel}", t).replace("{}", _von(p))
    if x := _erste(KANAL, s["name"]): return x[1]
    return "Eine Folge der Serie „" + t + "“." if p.get("f") else f"Eine Sendung auf {s['name']}."

def _schluessel(p: dict):
    """Woran man dieselbe Folge oder denselben Film auf einem anderen Sender erkennt"""
    t, f = kern(p["t"]), p.get("f") or (None, None)
    if f[0] and f[1]: yield t, f[0], f[1]
    if len(u := kern(p.get("u", ""))) > 5: yield t, u
    elif p.get("j") and not f[1] and len(t) > 3: yield t, p["j"]


# ---------------------------------------------------------------- Alles auf einmal

def _von_anderen(programm: dict, fehlen: list) -> dict:
    """Läuft derselbe Film oder dieselbe Folge anderswo mit Beschreibung?"""
    gesucht, bekannt = {k for p in fehlen for k in _schluessel(p)}, {}
    for p in (p for liste in programm.values() for p in liste if p.get("d") and not p.get("h")) if gesucht else ():
        for k in _schluessel(p):
            if k in gesucht and len(p["d"]) > len(bekannt.get(k, "")): bekannt[k] = p["d"]
    return {id(p): d for p in fehlen if (d := next((bekannt[k] for k in _schluessel(p) if k in bekannt), ""))}

def eindeutschen(sender: list, programm: dict) -> int:
    """Englische Sender: englischen Text weg, deutschen hin"""
    fehlen = []
    for s in sender:
        if s.get("land") in ("AT", "CH"):       # „MySports 10“ aus der Schweiz hat italienische Texte. Den eigenen Text schreibt danach „ergaenzen“
            for p in programm[s["id"]]:
                p["t"] = re.sub(r"\bCiclismo\b", "Radsport", p["t"])
                if p.get("d") and any(map(fremd, z := p["d"].split("\n"))): p["d"] = "\n".join(x for x in z if not fremd(x))
        for p in programm[s["id"]] if s.get("land") in ENGLISCH else ():
            if p.get("h"): continue
            d = p.pop("d", "")
            if deutsch := [z for z in d.split("\n") if ist_deutsch(z)]: p["d"] = "\n".join(deutsch)
            elif not p.get("u") and (u := _aus_text(p["t"], d)): p["u"], p["gegen"] = u, _gegen(u.split(" - ", 1))
            if k := _arten(p.get("k", []), sportart(p, s)): p["k"] = k
            else: p.pop("k", None)
            if not p.get("d"): fehlen.append((p, s))
    woanders = _von_anderen(programm, [p for p, s in fehlen if {"Film", "Serie"} & set(p.get("k", [])) and "sport" not in sportart(p, s).lower()])
    for p, s in fehlen: p["d"] = woanders.get(id(p)) or englischer_sender(p, s)
    return len(fehlen)

def ergaenzen(sender: list, programm: dict) -> int:
    """Alle anderen Sender: nur wo gar nichts steht"""
    fehlen = [(p, s) for s in sender for p in programm[s["id"]] if not p.get("h") and not p.get("d")]
    woanders = _von_anderen(programm, [p for p, _ in fehlen])
    for p, s in fehlen: p["d"] = woanders.get(id(p)) or deutscher_sender(p, s)
    return len(fehlen)

def hinweis(s: dict) -> str:
    """Der Text für einen Sender ohne Programm"""
    h = s.get("hinweis") or "Für diesen Sender ist kein Programm verfügbar."
    if not LEER.match(h) or not (x := _erste(HINWEISE, s["name"])): return h
    if ut.ist_sport(s) and not re.search(r"Sport|Baseball|Basketball|Futsal", x[0]): return h      # „Sky Sports Action“ zeigt keine Actionfilme
    return x[0] + ("" if "läuft nur" in x[0] else NICHT_VERRATEN)
