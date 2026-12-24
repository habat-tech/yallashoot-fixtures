#!/usr/bin/env python3
"""Build the fixtures snapshot JSON from ESPN + TheSportsDB."""
import json, time, urllib.request, urllib.error, datetime, sys

LEAGUES = [
    ("الدوري الإنجليزي", "eng.1", "espn"),
    ("الدوري الإسباني", "esp.1", "espn"),
    ("الدوري الإيطالي", "ita.1", "espn"),
    ("الدوري الألماني", "ger.1", "espn"),
    ("الدوري الفرنسي", "fra.1", "espn"),
    ("دوري أبطال أوروبا", "uefa.champions", "espn"),
    ("الدوري الأوروبي", "uefa.europa", "espn"),
    ("الدوري السعودي", "ksa.1", "espn"),
    ("الدوري المصري", "4829", "tsdb"),
    ("دوري الإمارات", "4678", "tsdb"),
    ("دوري قطر", "4663", "tsdb"),
    ("الدوري المغربي", "4520", "tsdb"),
    ("الدوري التونسي", "4828", "tsdb"),
    ("الدوري الجزائري", "4753", "tsdb"),
    ("الدوري العراقي", "5056", "tsdb"),
    ("الدوري الأردني", "5055", "tsdb"),
    ("الدوري الكويتي", "5213", "tsdb"),
]
TSDB_KEY = "123"
UA = "Mozilla/5.0 (compatible; yallashoot-fixtures/1.0)"


def get(url, tries=2):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=25) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except Exception as e:
            if i == tries - 1:
                print("  ! %s -> %s" % (url[:90], e), file=sys.stderr)
                return None
            time.sleep(2)


def norm_espn(events, key, name):
    out = []
    for e in events or []:
        cp = (e.get("competitions") or [{}])[0]
        cs = cp.get("competitors") or []
        h = next((x for x in cs if x.get("homeAway") == "home"), cs[0] if cs else {})
        a = next((x for x in cs if x.get("homeAway") == "away"), cs[1] if len(cs) > 1 else {})
        st = ((e.get("status") or {}).get("type") or {}).get("state", "pre")
        nm = lambda t: (t or {}).get("displayName") or (t or {}).get("name") or ""
        home, away = nm(h.get("team")), nm(a.get("team"))
        if not home or not away or not e.get("date"):
            continue
        out.append({
            "id": str(e.get("id") or (home + e["date"])),
            "league": key,
            "ts": e["date"],
            "home": home,
            "away": away,
            "hs": None if st == "pre" else h.get("score"),
            "as": None if st == "pre" else a.get("score"),
            "state": "live" if st == "in" else ("done" if st == "post" else "pre"),
            "venue": ((cp.get("venue") or {}).get("fullName") or ""),
            "round": "",
        })
    return out


def norm_tsdb(events, key):
    out = []
    for e in events or []:
        ts = e.get("strTimestamp") or ((e.get("dateEvent") or "") + "T" + str(e.get("strTime") or "00:00:00"))
        home, away = e.get("strHomeTeam") or "", e.get("strAwayTeam") or ""
        if not home or not away or not ts:
            continue
        live = str(e.get("strStatus") or "").upper()[:3] in ("1H", "2H", "HT", "ET", "BT", "PEN") or str(e.get("strStatus") or "").upper().startswith("LIVE")
        done = e.get("intHomeScore") not in (None, "") and e.get("intAwayScore") not in (None, "")
        out.append({
            "id": str(e.get("idEvent") or (home + ts)),
            "league": key,
            "ts": ts,
            "home": home,
            "away": away,
            "hs": e.get("intHomeScore") if done else None,
            "as": e.get("intAwayScore") if done else None,
            "state": "live" if live else ("done" if done else "pre"),
            "venue": e.get("strVenue") or "",
            "round": str(e.get("intRound") or ""),
        })
    return out


def main():
    today = datetime.datetime.utcnow().date()
    days = [(today + datetime.timedelta(days=d)).strftime("%Y%m%d") for d in range(-3, 8)]
    matches, seen = [], set()
    for name, lid, src in LEAGUES:
        if src == "espn":
            for d in days:
                j = get("https://site.api.espn.com/apis/site/v2/sports/soccer/%s/scoreboard?dates=%s" % (lid, d))
                if j:
                    matches += norm_espn(j.get("events"), lid, name)
            print("espn %s ok" % lid, file=sys.stderr)
        else:
            base = "https://www.thesportsdb.com/api/v1/json/%s/" % TSDB_KEY
            j1 = get(base + "eventsnextleague.php?id=" + lid)
            time.sleep(2.1)
            j2 = get(base + "eventspastleague.php?id=" + lid)
            time.sleep(2.1)
            if j1:
                matches += norm_tsdb(j1.get("events"), lid)
            if j2:
                matches += norm_tsdb(j2.get("events"), lid)
            print("tsdb %s ok" % lid, file=sys.stderr)
    clean = []
    for m in matches:
        if m["id"] in seen:
            continue
        seen.add(m["id"])
        clean.append(m)
    clean.sort(key=lambda m: m["ts"])
    data = {
        "generated_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "leagues": [{"key": lid, "name": name, "source": src, "partial": src == "tsdb"} for name, lid, src in LEAGUES],
        "matches": clean,
    }
    out = sys.argv[1] if len(sys.argv) > 1 else "fixtures.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    print("wrote %s: %d matches, %d leagues" % (out, len(clean), len(data["leagues"])))


if __name__ == "__main__":
    main()
