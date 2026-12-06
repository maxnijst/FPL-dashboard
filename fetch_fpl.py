"""Haalt alle FPL-data voor de competitie op en schrijft data.json.

Bevat: stand, punten per gameweek, opstellingen (picks) per team per gameweek,
punten per speler per gameweek en spelerinformatie.
"""
import json
import os
import time
import urllib.request
from collections import Counter

LEAGUE_ID = 624478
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
clubs = {t["id"]: t["short_name"] for t in bootstrap["teams"]}
elements = {e["id"]: e for e in bootstrap["elements"]}

# Echte dubbele speelrondes: een club speelt 2x in dezelfde GW
games = Counter()
for f in get("/fixtures/"):
    if f["event"]:
        games[(f["event"], f["team_h"])] += 1
        games[(f["event"], f["team_a"])] += 1
double_gws = sorted({gw for (gw, _), n in games.items() if n > 1})

# Competitie, historie en opstellingen per team
standings = get(f"/leagues-classic/{LEAGUE_ID}/standings/")
teams, used, all_gws = [], set(), set()
for t in standings["standings"]["results"]:
    hist = get(f"/entry/{t['entry']}/history/")
    picks = {}
    for g in hist["current"]:
        gw = g["event"]
        all_gws.add(gw)
        p = get(f"/entry/{t['entry']}/event/{gw}/picks/")
        ordered = sorted(p["picks"], key=lambda k: k["position"])
        picks[str(gw)] = {
            "chip": p.get("active_chip"),
            # [speler-id, multiplier, is_captain, is_vice_captain] in volgorde van positie (1-11 basis, 12-15 bank)
            "p": [[k["element"], k["multiplier"], int(k["is_captain"]), int(k["is_vice_captain"])] for k in ordered],
        }
        used.update(k["element"] for k in ordered)
        time.sleep(0.15)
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

# Punten per speler per gameweek (alleen spelers die ooit in een van de teams zaten)
points = {}
for gw in sorted(all_gws):
    for e in get(f"/event/{gw}/live/")["elements"]:
        if e["id"] in used:
            points.setdefault(str(e["id"]), {})[str(gw)] = e["stats"]["total_points"]
    time.sleep(0.15)

players = {
    str(i): {"n": elements[i]["web_name"], "c": clubs.get(elements[i]["team"], "?"), "t": elements[i]["element_type"]}
    for i in sorted(used) if i in elements
}

with open("data.json", "w", encoding="utf-8") as f:
    json.dump({
        "league": standings["league"]["name"],
        "updated": standings["last_updated_data"],
        "current_gw": current["id"] if current else None,
        "current_finished": bool(current and current["finished"]),
        "double_gws": double_gws,
        "teams": teams,
        "players": players,
        "points": points,
    }, f, ensure_ascii=False, separators=(",", ":"))

print(f"data.json bijgewerkt: {len(teams)} teams, {len(all_gws)} speelrondes, {len(players)} spelers")
