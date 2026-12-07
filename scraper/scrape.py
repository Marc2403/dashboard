"""Holt alle Daten fuer das Dashboard und schreibt data/data.json.

Laeuft per GitHub Action (siehe .github/workflows/update.yml).
Lokal testen:  pip install playwright fonttools brotli
               python -m playwright install chromium
               python scraper/scrape.py
"""
import io
import json
import os
import re
import sys
import traceback
import urllib.request
from datetime import datetime, timezone
from html import unescape

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
IMG_DIR = os.path.join(DATA_DIR, "img")
DEBUG_DIR = os.path.join(ROOT, "debug")
OUT = os.path.join(DATA_DIR, "data.json")      # Fussball (GitHub)
OUT_TT = os.path.join(DATA_DIR, "tt.json")     # Tischtennis + TTR (PC)

# ---------------------------------------------------------------------------
# EINSTELLUNGEN – hier kannst du alles anpassen
# ---------------------------------------------------------------------------
PLAYER = {"last": "Melzer", "first": "Marc"}
MY_TEAM = "tt1"   # in dieser Mannschaft spielst du -> dafuer werden die naechsten Gegner gesucht

TT_TABLES = [
    {
        "key": "tt1",
        "title": "TB Johannis I",
        "subtitle": "Bezirksklasse C Gr. 4 West",
        "url": "https://www.mytischtennis.de/click-tt/ByTTV/26--27/ligen/Bezirksklasse-C-Gruppe-4-West/gruppe/523925/tabelle/gesamt",
        # erste Mannschaft: "Johannis" ohne II/III/IV am Ende
        "highlight": r"Johannis(?!.*\b(II|III|IV|2|3|4)\s*$)",
    },
    {
        "key": "tt2",
        "title": "TB Johannis II",
        "subtitle": "Bezirksklasse E Gr. 5 Süd",
        "url": "https://www.mytischtennis.de/click-tt/ByTTV/26--27/ligen/Bezirksklasse-E-Gruppe-5-Sued/gruppe/523781/tabelle/gesamt",
        "highlight": r"Johannis.*\b(II|2)\s*$",
    },
]

BFV_TABLE = {
    "key": "bfv",
    "title": "TB Johannis 1888 II",
    "subtitle": "AK-Gr 7 N/F",
    "url": "https://www.bfv.de/ergebnisse/wettbewerb/-/0317T934FO00001QVS5489BUVSBBVPEU-G/tabellen",
    # nur "TB (St.) Johannis ... 2", nicht "TSV Johannis 1883"
    "highlight": r"\bTB\b.*Johannis.*\b(II|2)\s*$",
}

PRO_TABLES = [
    {
        "key": "fcn",
        "title": "1. FC Nürnberg",
        "subtitle": "2. Bundesliga",
        "espn_league": "ger.2",
        "espn_team": "269",
        "openliga": "bl2",
        "highlight": r"N(ü|ue|u)rnberg",
        "url": "https://www.bundesliga.com/de/2bundesliga/tabelle",
    },
    {
        "key": "hull",
        "title": "Hull City",
        "subtitle": "Premier League",
        "espn_league": "eng.1",
        "espn_team": "306",
        "openliga": None,
        "highlight": r"Hull",
        "url": "https://www.espn.com/soccer/standings/_/league/eng.1",
    },
]

# Kicktipp-Runde: die Ranglisten sind ohne Login lesbar. Gespeichert wird nur dein
# eigener Name, denn data/ ist oeffentlich. Von den anderen nur Platz und Punkte.
KICKTIPP = {
    "key": "kicktipp",
    "title": "Kicktipp",
    "subtitle": "In Gedenken an Fritz",
    "url": "https://www.kicktipp.de/ingedenkenanfritz/gesamtuebersicht",
    "player": "Gm",
}
# ---------------------------------------------------------------------------

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


PAGE_LOG = {}   # was jede Seite geliefert hat -> data/pages.json (zur Fehlersuche)


def log(*a):
    print(*a, flush=True)


def get_text(url, accept="text/html"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8")


def get_json(url):
    return json.loads(get_text(url, "application/json"))


def result(own, other):
    return "S" if own > other else "N" if own < other else "U"


def mark(rows, pattern):
    rx = re.compile(pattern, re.I)
    for r in rows:
        r["me"] = bool(r.get("name") and rx.search(r["name"]))
    return rows


INT = re.compile(r"^[+\-−]?\d+$")
RATIO = re.compile(r"^\d+\s*:\s*\d+$")
GUV = re.compile(r"^\d+\s*-\s*\d+\s*-\s*\d+$")
LETTERS = re.compile(r"[A-Za-zÄÖÜäöüß]{3,}")


def to_int(s):
    return int(s.replace("−", "-").replace("+", ""))


def parse_rows(raw_rows, football=False):
    """raw_rows: Liste von Zeilen, jede Zeile = Liste von Zell-Texten."""
    out = []
    for cells in raw_rows:
        cells = [re.sub(r"\s+", " ", (c or "")).strip() for c in cells]
        rank, name, rest = None, None, []
        for c in cells:
            if not c:
                continue
            if name is None and rank is None and re.fullmatch(r"\d{1,2}\.?", c):
                rank = int(c.rstrip("."))
                continue
            if name is None and LETTERS.search(c):
                name = c
                continue
            if name is not None:
                rest.append(c)
        if not name or not rest:
            continue
        ints = [to_int(x) for x in rest if INT.match(x)]
        ratios = [x.replace(" ", "") for x in rest if RATIO.match(x)]
        guv = [x.replace(" ", "") for x in rest if GUV.match(x)]
        row = {"rank": rank, "name": name}
        if football:
            if not ints:
                continue
            row["played"] = ints[0]
            if guv:
                w, d, l = guv[0].split("-")
                row.update(w=int(w), d=int(d), l=int(l))
            elif len(ints) >= 4:
                row.update(w=ints[1], d=ints[2], l=ints[3])
            if ratios:
                row["goals"] = ratios[0]
                a, b = ratios[0].split(":")
                row["diff"] = int(a) - int(b)
            row["points"] = ints[-1]
        else:
            if len(ints) < 4 or not ratios:
                continue
            row.update(played=ints[0], w=ints[1], d=ints[2], l=ints[3])
            row["points"] = ratios[-1]
            if len(ratios) > 1:
                row["games"] = ratios[0]
        out.append(row)
    # Plaetze auffuellen, falls die Seite sie bei Gleichstand weglaesst
    last = 0
    for i, r in enumerate(out):
        if r["rank"] is None:
            r["rank"] = last if last else i + 1
        last = r["rank"]
    return out


# ---------------------------------------------------------------------------
# Browser-Hilfen (Playwright)
# ---------------------------------------------------------------------------
JS_TABLES = r"""
() => {
  const res = [];
  document.querySelectorAll('table').forEach((t, ti) => {
    const rows = [];
    t.querySelectorAll('tr').forEach(tr => {
      const cells = [];
      tr.querySelectorAll('td,th').forEach(td => {
        let txt = (td.innerText || '').trim();
        if (!txt) {
          const a = td.querySelector('a[title]');
          const img = td.querySelector('img[alt]');
          if (a && a.title) txt = a.title;
          else if (img && img.alt) txt = img.alt;
        }
        const ob = td.querySelector('[data-obfuscation]');
        cells.push({t: txt, ob: ob ? ob.getAttribute('data-obfuscation') : null,
                    href: (td.querySelector('a') || {}).href || null});
      });
      rows.push(cells);
    });
    res.push({index: ti, rows});
  });
  return res;
}
"""

CONSENT_TEXTS = ["Nur notwendige", "Ablehnen", "Alle ablehnen", "Nur erforderliche",
                 "Akzeptieren", "Alle akzeptieren", "Zustimmen", "Einverstanden", "OK"]


def dismiss_consent(page):
    for txt in CONSENT_TEXTS:
        try:
            btn = page.get_by_role("button", name=txt, exact=False)
            if btn.count() > 0 and btn.first.is_visible():
                btn.first.click(timeout=2000)
                page.wait_for_timeout(800)
                return
        except Exception:
            pass


def open_page(ctx, url, key, fonts=None):
    page = ctx.new_page()
    if fonts is not None:
        def on_resp(resp):
            try:
                u = resp.url
                if resp.request.resource_type == "font" or "fontface" in u or re.search(r"\.(woff2?|ttf)(\?|$)", u):
                    fonts[u] = resp.body()
            except Exception:
                pass
        page.on("response", on_resp)
    resp = page.goto(url, wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_load_state("networkidle", timeout=20000)
    except Exception:
        pass
    dismiss_consent(page)
    try:
        page.wait_for_selector("table tr td", timeout=20000)
    except Exception:
        pass
    page.wait_for_timeout(1500)
    try:
        body = page.evaluate("() => document.body ? document.body.innerText : ''")
        PAGE_LOG[key] = {"url": url, "status": resp.status if resp else None, "title": page.title(),
                         "tables": page.locator("table").count(),
                         "text": re.sub(r"\s+", " ", body)[:400]}
    except Exception as e:
        PAGE_LOG[key] = {"url": url, "error": str(e)[:200]}
    os.makedirs(DEBUG_DIR, exist_ok=True)
    try:
        with open(os.path.join(DEBUG_DIR, key + ".html"), "w", encoding="utf-8") as f:
            f.write(page.content())
        page.screenshot(path=os.path.join(DEBUG_DIR, key + ".png"), full_page=True)
    except Exception:
        pass
    return page


def best_table(tables, min_cells=5):
    best, score = None, 0
    for t in tables:
        s = sum(1 for r in t["rows"] if len(r) >= min_cells)
        if s > score:
            best, score = t, s
    return best


def screenshot_table(page, table_index, key):
    """Notloesung: Bild der Tabelle, falls das Auslesen scheitert."""
    try:
        os.makedirs(IMG_DIR, exist_ok=True)
        path = os.path.join(IMG_DIR, key + ".png")
        page.locator("table").nth(table_index).screenshot(path=path)
        return "data/img/%s.png" % key
    except Exception as e:
        log("  Screenshot fehlgeschlagen:", e)
        return None


# ---------------------------------------------------------------------------
# BFV: Zahlen sind mit einer Schriftart verschleiert -> ueber die Schrift entschluesseln
# ---------------------------------------------------------------------------
GLYPH_NAMES = {"zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5",
               "six": "6", "seven": "7", "eight": "8", "nine": "9", "colon": ":",
               "hyphen": "-", "minus": "-", "endash": "-", "period": ".", "plus": "+",
               "space": " ", "slash": "/", "comma": ","}


def font_maps(fonts):
    from fontTools.ttLib import TTFont
    maps = {}
    for url, data in fonts.items():
        try:
            f = TTFont(io.BytesIO(data))
            cmap = f.getBestCmap() or {}
            m = {}
            for cp, gname in cmap.items():
                ch = GLYPH_NAMES.get(gname)
                if ch is None and gname.startswith("uni") and len(gname) == 7:
                    try:
                        ch = chr(int(gname[3:], 16))
                    except ValueError:
                        ch = None
                if ch is None and len(gname) == 1:
                    ch = gname
                if ch is None:
                    # z. B. "udieresis" -> "ü"
                    try:
                        from fontTools.agl import toUnicode
                        u = toUnicode(gname)
                        ch = u if len(u) == 1 else None
                    except Exception:
                        ch = None
                if ch is not None:
                    m[cp] = ch
            if m:
                maps[url] = m
        except Exception:
            pass
    return maps


def decode(text, ob, maps):
    if not text or not maps:
        return text
    m = None
    if ob:
        for u, mm in maps.items():
            if ob in u:
                m = mm
                break
    if m is None and len(maps) == 1:
        m = list(maps.values())[0]
    if m is None:
        merged = {}
        for mm in maps.values():
            merged.update(mm)
        m = merged
    return "".join(m.get(ord(c), c) for c in text)


# ---------------------------------------------------------------------------
# Einzelne Quellen
# ---------------------------------------------------------------------------
def scrape_tt(ctx, cfg):
    page = open_page(ctx, cfg["url"], cfg["key"])
    tables = page.evaluate(JS_TABLES)
    # mehrere Tabellen moeglich (z. B. Tabelle + Spielplan): die mit den meisten Tabellenzeilen nehmen
    t, rows = best_table(tables, 6), []
    for cand in tables:
        parsed = parse_rows([[c["t"] for c in r] for r in cand["rows"]], football=False)
        if len(parsed) > len(rows):
            t, rows = cand, parsed
    image = None
    if not rows and t:
        image = screenshot_table(page, t["index"], cfg["key"])
    links = page.evaluate("() => Array.from(document.querySelectorAll('a')).map(a => a.href)")
    page.close()
    return mark(rows, cfg["highlight"]), image, links


DATE_DE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{2,4})")
TIME_DE = re.compile(r"(\d{1,2}):(\d{2})")


def iso_local(d, mo, y, hh, mm):
    """Ortszeit ohne Zeitzone -> das Tablet liest sie als deutsche Zeit."""
    y = int(y)
    if y < 100:
        y += 2000
    return "%04d-%02d-%02dT%02d:%02d:00" % (y, int(mo), int(d), int(hh), int(mm))


def tt_games(ctx, cfg):
    """Gruppenspielplan von myTischtennis: {next, form, last}."""
    url = cfg["url"].split("/tabelle/")[0] + "/spielplan/gesamt"
    page = open_page(ctx, url, cfg["key"] + "_spielplan")
    tables = page.evaluate(JS_TABLES)
    page.close()
    if blocked(cfg["key"] + "_spielplan"):
        raise RuntimeError("myTischtennis verlangt eine Verifizierung")
    rx = re.compile(cfg["highlight"], re.I)
    now = datetime.now().strftime("%Y-%m-%dT%H:%M")
    date, nxt, played = None, None, []
    for t in tables:
        for r in t["rows"]:
            cells = [re.sub(r"\s+", " ", c["t"] or "").strip() for c in r]
            if len(cells) < 5:
                continue
            m = DATE_DE.search(cells[0])
            if m:
                date = m.groups()
            tm = TIME_DE.search(cells[1])
            if not date or not tm:
                continue
            home, away = cells[3], cells[4]
            when = iso_local(*date, *tm.groups())
            if not (rx.search(home) or rx.search(away)):
                continue
            me_home = bool(rx.search(home))
            game = {"date": when, "home": home, "away": away,
                    "opp": away if me_home else home, "venue": "home" if me_home else "away"}
            score = re.match(r"(\d+)\s*:\s*(\d+)", cells[5]) if len(cells) > 5 else None
            if score:
                a, b = int(score.group(1)), int(score.group(2))
                played.append(dict(game, score="%d:%d" % (a, b), res=result(a, b) if me_home else result(b, a)))
            elif when[:16] >= now and (nxt is None or when < nxt["date"]):
                nxt = game
    return dict(form_of(played), next=nxt)


def form_of(played):
    """Letzte 5 Ergebnisse (aelteste zuerst) und das letzte Spiel."""
    played = sorted(played, key=lambda g: g["date"])
    return {"form": [g["res"] for g in played[-5:]], "last": played[-1] if played else None}


BFV_GAME = re.compile(r"(\d{1,2}\.\d{1,2}\.\d{4})\s*/\s*(\d{1,2}:\d{2})\s*Uhr\s*\n\s*(.+?)\s*\n\s*-\s*:\s*-\s*\n\s*(.+?)\s*\n")


def bfv_next(ctx, team_url, cfg):
    """Naechstes Spiel von der BFV-Mannschaftsseite (Abschnitt 'Naechste Spiele')."""
    fonts = {}
    page = open_page(ctx, team_url, cfg["key"] + "_team", fonts=fonts)
    text = decode(page.evaluate("() => document.body.innerText"), None, font_maps(fonts))
    page.close()
    i = text.find("Nächste Spiele")
    if i < 0:
        return None
    rx = re.compile(cfg["highlight"], re.I)
    head = text[i:i + 6000]
    for m in BFV_GAME.finditer(head):
        d, mo, y = m.group(1).split(".")
        hh, mm = m.group(2).split(":")
        home, away = m.group(3), m.group(4)
        # Wettbewerbs-Kuerzel steht in der Zeile davor, "FS" = Freundschaftsspiel
        prev = [l.strip() for l in head[:m.start()].split("\n")[:-1] if l.strip()]
        before = prev[-1] if prev else ""
        me_home = bool(rx.search(home))
        return {"date": iso_local(d, mo, y, hh, mm), "home": home, "away": away,
                "opp": away if me_home else home, "venue": "home" if me_home else "away",
                "friendly": before.strip().startswith("FS")}
    return None


def scrape_bfv(ctx, cfg):
    fonts = {}
    page = open_page(ctx, cfg["url"], cfg["key"], fonts=fonts)
    tables = page.evaluate(JS_TABLES)
    t = best_table(tables, 4)
    rows, team_url = [], None
    rx = re.compile(cfg["highlight"], re.I)
    if t:
        maps = font_maps(fonts)
        log("  BFV: %d Schriften, %d entschluesselt" % (len(fonts), len(maps)))
        raw = []
        for r in t["rows"]:
            cells = []
            for c in r:
                txt = decode(c["t"], c["ob"], maps)
                if not LETTERS.search(txt or "") and c.get("href") and "/mannschaften/" in c["href"]:
                    slug = c["href"].split("/mannschaften/")[1].split("/")[0]
                    txt = slug.replace("-", " ").title()
                cells.append(txt)
            raw.append(cells)
            href = next((c["href"] for c in r if c.get("href") and "/mannschaften/" in c["href"]), None)
            if href and not team_url and any(rx.search(x or "") for x in cells):
                team_url = href
        rows = parse_rows(raw, football=True)
    image = None
    if not rows and t:
        image = screenshot_table(page, t["index"], cfg["key"])
    page.close()
    return mark(rows, cfg["highlight"]), image, team_url


# Meldungen: jede Mannschaft hat eine eigene Tabelle, der Mannschaftsname steht davor
JS_MELDUNG = r"""
() => Array.from(document.querySelectorAll('table')).map(t => {
  let el = t, head = '';
  for (let i = 0; i < 8 && el && !head; i++) {
    let p = el.previousElementSibling;
    while (p && !head) { const tx = (p.innerText || '').trim(); if (tx) head = tx; p = p.previousElementSibling; }
    el = el.parentElement;
  }
  return {head, rows: Array.from(t.querySelectorAll('tr')).map(tr =>
    Array.from(tr.querySelectorAll('td,th')).map(c => ({t: (c.innerText || '').trim(),
      href: (c.querySelector('a') || {}).href || null})))};
})
"""
RANG = re.compile(r"^\d+\.\d+$")


def rang_key(r):
    return tuple(int(x) for x in r.split("."))


def norm(s):
    from urllib.parse import unquote
    s = unquote(s or "").replace("_", " ").replace("-", " ").lower()
    return re.sub(r"\s+", " ", s).strip()


def blocked(page_key):
    """True, wenn myTischtennis statt der Seite eine 'Bist du ein Mensch?'-Pruefung zeigt."""
    p = PAGE_LOG.get(page_key) or {}
    return p.get("status") == 429 or p.get("title") == "Verifizierung"


def read_meldungen(ctx, cfg):
    """Alle gemeldeten Spieler der Gruppe: {Mannschaft: [{rang, qttr, name, href}]}."""
    base = cfg["url"].split("/tabelle/")[0]
    halves = ("rr", "vr") if 1 <= datetime.now().month <= 6 else ("vr", "rr")
    for half in halves:
        key = cfg["key"] + "_meldung"
        page = open_page(ctx, base + "/mannschaftsmeldungen/" + half, key)
        try:   # "Die Daten werden gerade aufbereitet" -> warten, bis Spieler da sind
            page.wait_for_function("() => Array.from(document.querySelectorAll('table tr'))"
                                   ".some(tr => tr.querySelectorAll('td').length >= 3)", timeout=60000)
            page.wait_for_timeout(1000)
        except Exception:
            pass
        tables = page.evaluate(JS_MELDUNG)
        page.close()
        teams = {}
        for t in tables:
            team = t["head"].split("\n")[0].strip()
            players = []
            for r in t["rows"]:
                if len(r) >= 3 and RANG.match(r[0]["t"]):
                    q = r[1]["t"]
                    players.append({"rang": r[0]["t"], "qttr": int(q) if q.isdigit() else None,
                                    "name": r[2]["t"], "href": r[2]["href"]})
            if team and players:
                teams[team] = players
        if teams:
            return teams
    return {}


def team_bilanz(ctx, url, key):
    """Spielerbilanzen einer Mannschaft: wer hat wie oft gespielt."""
    page = open_page(ctx, url, key)
    tables = page.evaluate(JS_TABLES)
    page.close()
    out = []
    for t in tables:
        for r in t["rows"]:
            c = [(x["t"] or "").strip() for x in r]
            if len(c) >= 3 and RANG.match(c[0]) and c[2].isdigit():
                out.append({"rang": c[0], "name": c[1], "einsaetze": int(c[2])})
    return out


def predict_opponents(ctx, cfg, rows, links, nxt, meldungen):
    """Wahrscheinliche Nr. 1 und 2 des naechsten Gegners.

    Regel: Spieler in Meldungs-Reihenfolge; wer bisher kaum gespielt hat
    (weniger als 40 % der Spiele seiner Mannschaft), wird uebersprungen.
    """
    opp = nxt["opp"]
    played = next((r.get("played") for r in rows if norm(r["name"]) == norm(opp)), None)
    url = None
    for l in links:
        m = re.search(r"^(.*/mannschaft/\d+/([^/]+))/", l or "")
        if m and norm(m.group(2)) == norm(opp):
            url = m.group(1) + "/spielerbilanzen/gesamt"
            break
    bil = team_bilanz(ctx, url, cfg["key"] + "_gegner") if url else []
    qttr = {p["name"]: p["qttr"] for ps in meldungen.values() for p in ps}
    if bil:
        played = played or max(b["einsaetze"] for b in bil)
        need = max(1, -(-played * 4 // 10))   # aufgerundet 40 %
        bil.sort(key=lambda b: rang_key(b["rang"]))
        regular = [b for b in bil if b["einsaetze"] >= need]
        pick = (regular + [b for b in bil if b not in regular])[:2]
    else:   # Saisonbeginn: noch keine Einsaetze -> die ersten zwei der Meldung
        team = next((ps for t, ps in meldungen.items() if norm(t) == norm(opp)), [])
        pick = [{"rang": p["rang"], "name": p["name"], "einsaetze": None} for p in team[:2]]
    if not pick:
        return None
    return {"team": opp, "date": nxt["date"], "venue": nxt.get("venue"), "played": played,
            "players": [dict(p, qttr=qttr.get(p["name"])) for p in pick]}


def read_portrait(ctx, url):
    page = open_page(ctx, url, "portrait")
    text = page.evaluate("() => document.body.innerText")
    page.close()
    res = {}
    m = re.search(r"Q-TTR-Wert\s*(\d{3,4})", text)
    if m:
        res["qttr"] = int(m.group(1))
    m = re.search(r"(?<!Q-)TTR-Wert\s*(\d{3,4})", text)
    # 1234 ist der Platzhalter, wenn der Wert nur mit Login/Premium sichtbar ist
    if m and m.group(1) != "1234":
        res["ttr"] = int(m.group(1))
    return res


def espn_table(cfg):
    data = get_json("https://site.api.espn.com/apis/v2/sports/soccer/%s/standings" % cfg["espn_league"])
    groups = data.get("children") or [data]
    entries = groups[0]["standings"]["entries"]
    rows = []
    for e in entries:
        st = {s.get("name") or s.get("type"): s.get("value") for s in e.get("stats", [])}
        gf, ga = st.get("pointsFor"), st.get("pointsAgainst")
        rows.append({
            "rank": int(st.get("rank") or 0) or None,
            "name": e["team"].get("displayName") or e["team"].get("name"),
            "played": int(st.get("gamesPlayed") or 0),
            "w": int(st.get("wins") or 0), "d": int(st.get("ties") or 0), "l": int(st.get("losses") or 0),
            "goals": "%d:%d" % (gf, ga) if gf is not None and ga is not None else None,
            "diff": int(st.get("pointDifferential") or 0),
            "points": int(st.get("points") or 0),
        })
    rows.sort(key=lambda r: (r["rank"] or 99, -r["points"]))
    for i, r in enumerate(rows):
        r["rank"] = r["rank"] or i + 1
    return rows


def openliga_table(cfg):
    now = datetime.now()
    season = now.year if now.month >= 7 else now.year - 1
    data = get_json("https://api.openligadb.de/getbltable/%s/%d" % (cfg["openliga"], season))
    rows = []
    for i, t in enumerate(data):
        rows.append({"rank": i + 1, "name": t["teamName"], "played": t["matches"],
                     "w": t["won"], "d": t["draw"], "l": t["lost"],
                     "goals": "%d:%d" % (t["goals"], t["opponentGoals"]),
                     "diff": t["goalDiff"], "points": t["points"]})
    return rows


def espn_next(cfg):
    try:
        d = get_json("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/teams/%s"
                     % (cfg["espn_league"], cfg["espn_team"]))
        ev = (d.get("team", {}).get("nextEvent") or [None])[0]
        if not ev:
            return None
        comp = ev["competitions"][0]
        teams = {c.get("homeAway"): c["team"].get("shortDisplayName") or c["team"].get("displayName")
                 for c in comp.get("competitors", [])}
        res = {"date": ev.get("date"), "home": teams.get("home"), "away": teams.get("away")}
        rx = re.compile(cfg["highlight"], re.I)
        if rx.search(res["home"] or ""):
            res.update(opp=res["away"], venue="home")
        elif rx.search(res["away"] or ""):
            res.update(opp=res["home"], venue="away")
        return res
    except Exception as e:
        log("  naechstes Spiel nicht gefunden:", e)
        return None


def espn_form(cfg):
    d = get_json("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/teams/%s/schedule"
                 % (cfg["espn_league"], cfg["espn_team"]))
    played = []
    for ev in d.get("events", []):
        comp = ev["competitions"][0]
        if not comp["status"]["type"].get("completed"):
            continue
        side = {c["homeAway"]: c for c in comp["competitors"]}
        if any("score" not in c for c in side.values()):   # z. B. abgesagt
            continue
        goals = {k: int(c["score"]["value"]) for k, c in side.items()}
        me = "home" if str(side["home"]["team"]["id"]) == cfg["espn_team"] else "away"
        other = "away" if me == "home" else "home"
        played.append({"date": ev["date"], "opp": side[other]["team"].get("shortDisplayName"), "venue": me,
                       "score": "%d:%d" % (goals["home"], goals["away"]), "res": result(goals[me], goals[other])})
    return form_of(played)


def table_form(rows, old):
    """Form aus der Tabelle ableiten: genau ein Spiel mehr als beim letzten Abruf -> S, U oder N.

    Fuer den BFV, dort gibt es keine einfach lesbaren Einzelergebnisse.
    """
    form = list(old.get("form") or [])
    me = next((r for r in rows if r["me"]), None)
    was = next((r for r in old.get("rows") or [] if r.get("me")), None)
    if not me or not was or me["played"] == was["played"]:
        return form
    if me["played"] < was["played"]:   # neue Saison
        return []
    new = [c for k, c in (("w", "S"), ("d", "U"), ("l", "N")) for _ in range((me.get(k) or 0) - (was.get(k) or 0))]
    # mehrere Spiele auf einmal: Reihenfolge unbekannt -> neu anfangen statt raten
    return (form + new)[-5:] if len(new) == 1 else []


def kicktipp(cfg):
    """Rangliste, eigene Punkte der letzten Spieltage und die naechsten Tippfristen."""
    from zoneinfo import ZoneInfo

    def clean(s):
        return unescape(re.sub(r"<[^>]+>", "", s)).strip()

    page = get_text(cfg["url"])
    rows, days, seen = [], [], False
    for tr in re.findall(r'<tr[^>]*\bteilnehmer\d+.*?</tr>', page, re.S):
        pos = re.search(r'<td class="position.*?</td>', tr, re.S)
        name = re.search(r'<div class="mg_name">(.*?)</div>', tr, re.S)
        pts = re.search(r'<td class="[^"]*\bpunkte\b[^"]*">(.*?)</td>', tr, re.S)
        if not name or not pts:
            continue
        rank = re.search(r"\d+", clean(pos.group(0))) if pos else None
        day = [(int(i), int(clean(v))) for i, v in
               re.findall(r'<td class="spieltag [^>]*data-index="(\d+)">(.*?)</td>', tr, re.S) if clean(v).isdigit()]
        me = clean(name.group(1)).lower() == cfg["player"].lower()
        if me:
            days, seen = day, True
        rows.append({"rank": int(rank.group(0)) if rank else (rows[-1]["rank"] if rows else 1),
                     "name": cfg["player"] if me else None, "points": int(clean(pts.group(1)).split(",")[0]),
                     "last": day[-1][1] if day else None, "me": me})
    if not seen:
        raise RuntimeError("Tipper %s nicht in der Rangliste gefunden" % cfg["player"])

    # Tippfristen: laufender und naechster Spieltag (2. Spalte im Spielplan)
    now = datetime.now(ZoneInfo("Europe/Berlin")).strftime("%Y-%m-%dT%H:%M:%S")
    base, current = cfg["url"].rsplit("/", 1)[0] + "/tippspielplan", days[-1][0] if days else 1
    deadlines = []
    for n in (current, current + 1):
        if n > 34:
            break
        for tr in re.findall(r"<tr.*?</tr>", get_text("%s?spieltagIndex=%d" % (base, n)), re.S):
            td = [clean(x) for x in re.findall(r"<td.*?</td>", tr, re.S)]
            m = re.match(r"(\d+)\.(\d+)\.(\d+) (\d+):(\d+)", td[1]) if len(td) > 1 else None
            if m:
                d = {"date": iso_local(*m.groups()), "matchday": n}
                if d["date"] > now and d not in deadlines:
                    deadlines.append(d)
    deadlines.sort(key=lambda d: d["date"])
    return {"rows": rows, "days": [{"matchday": n, "points": p} for n, p in days[-5:]], "deadlines": deadlines}


# ---------------------------------------------------------------------------
def load_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)


def write(parts, now, ttr, tt_tables, fb_tables):
    """tt -> data/tt.json (holt der PC), fb -> data/data.json (holt GitHub)."""
    if "tt" in parts:
        save_json(OUT_TT, {"updated": now, "ttr": ttr, "tables": tt_tables})
    if "fb" in parts:
        save_json(OUT, {"updated": now, "tables": fb_tables})
    save_json(os.path.join(DATA_DIR, "pages_%s.json" % "_".join(sorted(parts))), {"run": now, "pages": PAGE_LOG})
    log("Fertig:", ", ".join("%s=%d" % (t["key"], len(t["rows"])) for t in tt_tables + fb_tables))


def main(parts):
    old_fb, old_tt = load_json(OUT), load_json(OUT_TT)
    old = {"ttr": old_tt.get("ttr") or old_fb.get("ttr")}
    old_tables = {t["key"]: t for t in old_fb.get("tables", []) + old_tt.get("tables", [])}
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    def entry(cfg, sport):
        return {"key": cfg["key"], "title": cfg["title"], "subtitle": cfg["subtitle"],
                "sport": sport, "url": cfg["url"], "rows": [], "image": None,
                "next": None, "form": [], "last": None, "error": None, "updated": now}

    def keep_old(e, err):
        """Bei Fehler: alte Daten behalten und Fehler notieren."""
        o = old_tables.get(e["key"])
        e["error"] = err
        if o and (o.get("rows") or o.get("image")):
            e["rows"], e["image"] = o.get("rows", []), o.get("image")
            e["updated"] = o.get("updated")
            e["stale"] = True
        log("  FEHLER:", err)

    def get_next(e, fn, *args):
        """Naechstes Spiel holen, bei Fehler das alte behalten."""
        try:
            n = fn(*args)
            log("  naechstes Spiel:", n)
            return n
        except Exception as ex:
            log("  naechstes Spiel Fehler:", ex)
            return (old_tables.get(e["key"]) or {}).get("next")

    def get_games(e, fn, *args):
        """Form, letztes (und evtl. naechstes) Spiel holen, bei Fehler das alte behalten."""
        try:
            g = fn(*args)
            log("  Spiele:", g)
        except Exception as ex:
            log("  Spiele Fehler:", ex)
            o = old_tables.get(e["key"]) or {}
            g = {k: o[k] for k in ("next", "form", "last") if o.get(k)}
        e.update(g)

    tt_tables, fb_tables, ttr = [], [], old.get("ttr")

    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(locale="de-DE", user_agent=UA, viewport={"width": 1280, "height": 1600},
                                  timezone_id="Europe/Berlin")
        for cfg in TT_TABLES if "tt" in parts else []:
            log("Tischtennis:", cfg["title"])
            e = entry(cfg, "tt")
            rows, links = [], []
            try:
                rows, image, links = scrape_tt(ctx, cfg)
                if rows or image:
                    e["rows"], e["image"] = rows, image
                else:
                    keep_old(e, "myTischtennis verlangt eine Verifizierung" if blocked(cfg["key"])
                             else "Tabelle nicht gefunden")
            except Exception as ex:
                keep_old(e, str(ex)[:200])
            get_games(e, tt_games, ctx, cfg)
            if cfg["key"] == MY_TEAM:
                log("TTR und Gegner:", PLAYER)
                try:
                    meldungen = read_meldungen(ctx, cfg)
                    name = "%s %s" % (PLAYER["first"], PLAYER["last"])
                    me = next((pl for ps in meldungen.values() for pl in ps if norm(pl["name"]) == norm(name)), None)
                    if me:
                        ttr = {"name": name, "qttr": me["qttr"], "ttr": None, "portrait": me["href"], "updated": now}
                        if me["href"]:
                            ttr.update(read_portrait(ctx, me["href"]))
                    elif ttr:
                        ttr["stale"] = True
                    if ttr and e["next"] and e["next"].get("opp"):
                        ttr["opponents"] = predict_opponents(ctx, cfg, e["rows"], links, e["next"], meldungen)
                        log("  Gegner:", ttr["opponents"])
                except Exception as ex:
                    log("  TTR/Gegner Fehler:", ex)
            tt_tables.append(e)

        if "fb" not in parts:
            browser.close()
            return write(parts, now, ttr, tt_tables, fb_tables)

        log("Fussball BFV:", BFV_TABLE["title"])
        e = entry(BFV_TABLE, "football")
        team_url = None
        try:
            rows, image, team_url = scrape_bfv(ctx, BFV_TABLE)
            if rows or image:
                e["rows"], e["image"] = rows, image
            else:
                keep_old(e, "Tabelle nicht gefunden")
        except Exception as ex:
            keep_old(e, str(ex)[:200])
        team_url = team_url or (old_tables.get("bfv") or {}).get("team_url")
        if team_url:
            e["team_url"] = team_url
            e["next"] = get_next(e, bfv_next, ctx, team_url, BFV_TABLE)
        e["form"] = table_form(e["rows"], old_tables.get("bfv") or {})
        fb_tables.append(e)
        browser.close()

    for cfg in PRO_TABLES:
        log("Profi:", cfg["title"])
        e = entry(cfg, "football")
        rows = None
        try:
            rows = espn_table(cfg)
        except Exception as ex:
            log("  ESPN Fehler:", ex)
            if cfg.get("openliga"):
                try:
                    rows = openliga_table(cfg)
                except Exception as ex2:
                    log("  OpenLigaDB Fehler:", ex2)
        if rows:
            e["rows"] = mark(rows, cfg["highlight"])
        else:
            keep_old(e, "Tabelle nicht erreichbar")
        get_games(e, espn_form, cfg)
        e["next"] = espn_next(cfg)
        fb_tables.append(e)

    log("Kicktipp:", KICKTIPP["subtitle"])
    e = entry(KICKTIPP, "tipp")
    try:
        e.update(kicktipp(KICKTIPP))
    except Exception as ex:
        keep_old(e, str(ex)[:200])
        o = old_tables.get("kicktipp") or {}
        e.update(days=o.get("days", []), deadlines=o.get("deadlines", []))
    fb_tables.append(e)

    write(parts, now, ttr, tt_tables, fb_tables)


if __name__ == "__main__":
    # python scrape.py tt  -> nur Tischtennis (laeuft auf dem PC, myTischtennis sperrt GitHub)
    # python scrape.py fb  -> nur Fussball (laeuft auf GitHub)
    # python scrape.py     -> beides
    parts = set(a for a in sys.argv[1:] if a in ("tt", "fb")) or {"tt", "fb"}
    try:
        main(parts)
    except Exception:
        traceback.print_exc()
        sys.exit(1)
