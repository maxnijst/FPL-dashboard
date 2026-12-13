"""Haalt alle FPL-data op voor de competities en schrijft per competitie een databestand.

Per competitie: stand, punten per gameweek, opstellingen (picks) per team per gameweek,
punten per speler per gameweek, spelerinformatie en de status van de lopende speelronde.
Teams die in meerdere competities zitten, worden maar één keer opgehaald.
"""
import json
import os
import time
from datetime import datetime, timezone
import urllib.request
from collections import Counter

# Competitie-id -> bestandsnaam. De eerste is de standaardcompetitie van de site.
LEAGUES = {
    624478: "data.json",          # Sit down comedy
    806733: "data-806733.json",   # Nuenen vedettes
}
BASE = os.environ.get("FPL_BASE", "https://fantasy.premierleague.com/api")


def get(path):
    req = urllib.request.Request(f"{BASE}{path}", headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


# Algemeen: speelrondes, clubs, spelers
bootstrap = get("/bootstrap-static/")
current = next((e for e in bootstrap["events"] if e["is_current"]), None)
nxt = next((e for e in bootstrap["events"] if e["is_next"]), None)
clubs = {t["id"]: t["short_name"] for t in bootstrap["teams"]}
elements = {e["id"]: e for e in bootstrap["elements"]}

# Echte dubbele speelrondes: een club speelt 2x in dezelfde GW
games = Counter()
fixtures = get("/fixtures/")
for f in fixtures:
    if f["event"]:
        games[(f["event"], f["team_h"])] += 1
        games[(f["event"], f["team_a"])] += 1
double_gws = sorted({gw for (gw, _), n in games.items() if n > 1})

# Teams per competitie; historie en opstellingen per team maar één keer ophalen
entry_cache, all_gws, league_data = {}, set(), {}


def entry(e):
    if e not in entry_cache:
        hist = get(f"/entry/{e}/history/")
        picks = {}
        for g in hist["current"]:
            gw = g["event"]
            p = get(f"/entry/{e}/event/{gw}/picks/")
            ordered = sorted(p["picks"], key=lambda k: k["position"])
            picks[str(gw)] = {
                "chip": p.get("active_chip"),
                # [speler-id, multiplier, is_captain, is_vice_captain] in volgorde van positie (1-11 basis, 12-15 bank)
                "p": [[k["element"], k["multiplier"], int(k["is_captain"]), int(k["is_vice_captain"])] for k in ordered],
            }
            time.sleep(0.15)
        entry_cache[e] = (hist, picks)
    return entry_cache[e]


for league_id in LEAGUES:
    standings = get(f"/leagues-classic/{league_id}/standings/")
    teams = []
    for t in standings["standings"]["results"]:
        hist, picks = entry(t["entry"])
        all_gws.update(g["event"] for g in hist["current"])
        teams.append({
            "entry": t["entry"],
            "team": t["entry_name"],
            "manager": t["player_name"],
            "rank": t["rank"],
            "total": t["total"],
            "gameweeks": [
                {"gw": g["event"], "points": g["points"], "hit": g["event_transfers_cost"],
                 "total": g["total_points"], "bench": g["points_on_bench"]}
                for g in hist["current"]
            ],
            "chips": [{"chip": c["name"], "gw": c["event"]} for c in hist["chips"]],
            "picks": picks,
        })
    used = {p[0] for t in teams for pk in t["picks"].values() for p in pk["p"]}
    league_data[league_id] = (standings, teams, used)

# Punten per speler per gameweek (alleen spelers die ooit in een van de teams zaten)
all_used = set().union(*(u for _, _, u in league_data.values()))
points, minutes = {}, {}
for gw in sorted(all_gws):
    for e in get(f"/event/{gw}/live/")["elements"]:
        if e["id"] in all_used:
            points.setdefault(str(e["id"]), {})[str(gw)] = e["stats"]["total_points"]
            if current and gw == current["id"]:
                minutes[str(e["id"])] = e["stats"]["minutes"]
    time.sleep(0.15)


def status(f):
    """N = nog niet begonnen, L = bezig, F = afgelopen"""
    return "F" if (f.get("finished") or f.get("finished_provisional")) else ("L" if f.get("started") else "N")


fetched = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
for league_id, filename in LEAGUES.items():
    standings, teams, used = league_data[league_id]
    keep = {str(i) for i in used}
    round_info = None
    if current:
        round_info = {
            "gw": current["id"],
            "finished": bool(current["finished"]),
            "next_deadline": nxt["deadline_time"] if nxt else None,
            "next_gw": nxt["id"] if nxt else None,
            "fixtures": [
                {"h": clubs.get(f["team_h"], "?"), "a": clubs.get(f["team_a"], "?"), "k": f["kickoff_time"],
                 "s": status(f), "hs": f["team_h_score"], "as": f["team_a_score"]}
                for f in sorted((f for f in fixtures if f["event"] == current["id"]), key=lambda f: (f["kickoff_time"] or "", f["id"]))
            ],
            "minutes": {k: v for k, v in minutes.items() if k in keep},
        }
    with open(filename, "w", encoding="utf-8") as f:
        json.dump({
            "league": standings["league"]["name"],
            "league_id": league_id,
            "fetched": fetched,
            "updated": standings["last_updated_data"],
            "current_gw": current["id"] if current else None,
            "current_finished": bool(current and current["finished"]),
            "double_gws": double_gws,
            "teams": teams,
            "players": {
                str(i): {"n": elements[i]["web_name"], "c": clubs.get(elements[i]["team"], "?"), "t": elements[i]["element_type"]}
                for i in sorted(used) if i in elements
            },
            "points": {k: v for k, v in points.items() if k in keep},
            "round": round_info,
        }, f, ensure_ascii=False, separators=(",", ":"))
    print(f"{filename} bijgewerkt: {standings['league']['name']}, {len(teams)} teams, {len(used)} spelers")
